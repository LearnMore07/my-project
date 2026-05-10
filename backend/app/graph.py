from __future__ import annotations

import json
import re
import time
from queue import Empty, Queue
from threading import Thread
from typing import Any, Callable

from typing_extensions import TypedDict

from .skills import run_skill_action, run_skill_core
from .skills.utils import as_text, llm_text, parse_json_block


TOOL_RESULT_PROMPT = """你是工具执行助手。核心决策器请求使用工具，但未获得有效结果。
请根据上下文给出替代建议。只输出 JSON。

工具：{tool_name}
用户消息：{message}
检索 query：{query}
检索结果数：{hit_count}

任务：根据用户消息，给出一个简短的替代建议（不超过 2 句话），
告诉用户暂时没有找到匹配的内容，以及你的建议。

输出 JSON：
{{
  "fallback_reply": "string"
}}
"""

try:
    from langgraph.graph import END, START, StateGraph
except Exception:  # pragma: no cover
    StateGraph = None  # type: ignore
    START = END = ""


class ChatState(TypedDict, total=False):
    session_id: str
    message: str
    active_ip: str
    tool_result: dict[str, Any] | None
    stream_writer: Callable[[dict[str, Any]], None]
    plan_state: dict[str, Any]
    session_state: dict[str, Any]
    recent_messages: list[dict[str, str]]
    tool_result_applied_to_plan: bool
    kb_catalog: list[dict[str, Any]]

    # Core loop state
    llm_budget: int
    llm_call_count: int
    step_budget: int
    agent_tool_counts: dict[str, int]
    tool_trace: list[dict[str, Any]]
    defer_reason: str
    route: str
    next_step: str
    core_mode: str
    current_loop_index: int
    kb_meta_loop_index: int
    profile_meta_loop_index: int

    # Skill decisions
    is_greeting: bool
    scene: str
    stage: str | None
    technique: str | None
    decision_note: str
    risk_level: str
    need_profile_read: bool
    activate_skill_action: bool
    decision_source: str
    reply_draft: str
    final_reply: str
    plan_summary: str
    plan_state_delta: dict[str, Any]
    state_delta: dict[str, Any]
    agent_tool: dict[str, Any]
    user_tool_intent: str
    scale_intent: str | None
    action_card: dict[str, Any]
    kb_query: str

    # Tool outputs
    profile_name: str
    profile_content: str
    profile_snapshot: str
    kb_docs: list[dict[str, Any]]

    # Response outputs
    answer: str
    reasoning_steps: list[str]


def _chunk_text(text: str, size: int = 12) -> list[str]:
    return [text[i : i + size] for i in range(0, len(text), size)]


def _emit_stream_event(state: ChatState, event_type: str, data: dict[str, Any]) -> None:
    writer = state.get("stream_writer")
    if not callable(writer):
        return
    try:
        writer({"type": event_type, "data": data})
    except Exception:
        return


def _normalize_recent_messages(raw: Any, limit: int = 12) -> list[dict[str, str]]:
    if not isinstance(raw, list):
        return []
    normalized: list[dict[str, str]] = []
    for item in raw[-limit:]:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role") or "").strip().lower()
        if role in {"assistant", "agent", "bot"}:
            role = "assistant"
        elif role in {"user", "human"}:
            role = "user"
        else:
            continue
        content = str(item.get("content") or item.get("text") or "").strip()
        if not content:
            continue
        normalized.append({"role": role, "content": content})
    return normalized[-limit:]


def _is_greeting(message: str) -> bool:
    lowered = message.lower().strip()
    greeting_keywords = ["你好", "hi", "hello", "早上好", "晚上好", "在吗", "嗨", "哈喽"]
    return any(k in lowered for k in greeting_keywords) and len(lowered) <= 20


def _heuristic_complexity(message: str) -> str:
    hard_keywords = ["崩溃", "失眠", "自杀", "轻生", "惊恐", "创伤", "抑郁", "绝望"]
    if any(k in message for k in hard_keywords) or len(message) > 90:
        return "complex"
    return "simple"


def _strip_retrieval_defer_lines(reply: str) -> str:
    text = str(reply or "").strip()
    if not text:
        return ""
    blocked_keywords = (
        "请稍等",
        "稍等",
        "我先检索",
        "先检索",
        "先查找",
        "先搜索",
        "我先查找",
        "我先搜索",
    )
    kept: list[str] = []
    for line in text.splitlines():
        compact = re.sub(r"\s+", "", line)
        if not compact:
            if kept and kept[-1] != "":
                kept.append("")
            continue
        if any(keyword in compact for keyword in blocked_keywords):
            continue
        kept.append(line.strip())

    normalized: list[str] = []
    for line in kept:
        if line == "" and (not normalized or normalized[-1] == ""):
            continue
        normalized.append(line)
    return "\n".join(normalized).strip()


STEP_TOOL_IDS = {
    "tool_breathing",
    "tool_sleep_micro",
    "tool_behavior_activation",
    "tool_problem_solving",
    "tool_emotion_narrative",
    "tool_scale_assessment",
    "tool_doc_retrieve",
    "tool_profile_read",
}


def _clean_plan_text(value: Any) -> str:
    return str(value or "").strip()


def _normalize_plan_texts(raw_steps: Any) -> list[str]:
    if not isinstance(raw_steps, list):
        return []
    normalized: list[str] = []
    for item in raw_steps:
        text = _clean_plan_text(item)
        if text:
            normalized.append(text)
        if len(normalized) >= 6:
            break
    return normalized


def _normalize_expected_tools(raw: Any) -> list[str]:
    values = raw if isinstance(raw, list) else [raw]
    cleaned: list[str] = []
    for item in values:
        name = _clean_plan_text(item).lower()
        if name and name in STEP_TOOL_IDS and name not in cleaned:
            cleaned.append(name)
    return cleaned


def _text_tokens(text: str) -> set[str]:
    lowered = _clean_plan_text(text).lower()
    if not lowered:
        return set()
    ascii_tokens = re.findall(r"[a-z0-9]{2,}", lowered)
    cjk_chars = [ch for ch in lowered if "\u4e00" <= ch <= "\u9fff"]
    cjk_bigrams = [f"{cjk_chars[i]}{cjk_chars[i + 1]}" for i in range(len(cjk_chars) - 1)]
    return set(ascii_tokens + cjk_chars + cjk_bigrams)


def _text_similarity(left: str, right: str) -> float:
    a = _text_tokens(left)
    b = _text_tokens(right)
    if not a or not b:
        return 0.0
    inter = len(a.intersection(b))
    union = len(a.union(b))
    if union <= 0:
        return 0.0
    return inter / union


def _infer_step_expected_tools(step_text: str) -> list[str]:
    text = _clean_plan_text(step_text)
    expected: list[str] = []
    if any(k in text for k in ["呼吸", "降速", "节律"]):
        expected.append("tool_breathing")
    if any(k in text for k in ["睡前", "睡眠", "入睡", "夜醒"]):
        expected.append("tool_sleep_micro")
    if any(k in text for k in ["启动", "拖延", "专注", "学习"]):
        expected.append("tool_behavior_activation")
    if any(k in text for k in ["拆解", "问题", "可控", "方案"]):
        expected.append("tool_problem_solving")
    if any(k in text for k in ["情绪", "感受", "复盘", "记录状态"]):
        expected.append("tool_emotion_narrative")
    if any(k in text for k in ["量表", "评估", "测评", "测试"]):
        expected.append("tool_scale_assessment")
    if any(k in text for k in ["依据", "文档", "推荐阅读", "检索"]):
        expected.append("tool_doc_retrieve")
    if any(k in text for k in ["档案", "画像", "事实层"]):
        expected.append("tool_profile_read")
    return [item for item in expected if item in STEP_TOOL_IDS]


def _derive_plan_expected_tools(
    step_texts: list[str],
    *,
    next_step: str,
    user_tool_intent: str,
    scale_intent: str | None,
    activate_skill_evidence: bool,
    need_profile_read: bool,
) -> dict[int, list[str]]:
    derived: dict[int, list[str]] = {}
    for idx, text in enumerate(step_texts):
        inferred = _infer_step_expected_tools(text)
        if inferred:
            derived[idx] = inferred

    normalized_user_tool = _clean_plan_text(user_tool_intent).lower()
    normalized_scale = _clean_plan_text(scale_intent).lower()
    if next_step == "offer_user_tool":
        first_idx = 0 if step_texts else None
        if first_idx is not None:
            if normalized_scale:
                derived[first_idx] = ["tool_scale_assessment"]
            elif normalized_user_tool in STEP_TOOL_IDS:
                derived[first_idx] = [normalized_user_tool]

    if next_step == "run_agent_tool":
        cursor = 0
        if need_profile_read and step_texts:
            derived[cursor] = ["tool_profile_read"]
            cursor += 1
        if activate_skill_evidence and cursor < len(step_texts):
            derived[cursor] = ["tool_doc_retrieve"]

    return derived


def _is_terminal_step_status(status: str) -> bool:
    return status in {"done", "skipped"}


def _normalize_plan_state(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        return {}
    goal = _clean_plan_text(raw.get("goal") or raw.get("plan_summary"))
    raw_steps = raw.get("steps")
    steps: list[dict[str, Any]] = []
    if isinstance(raw_steps, list):
        for index, entry in enumerate(raw_steps):
            if not isinstance(entry, dict):
                continue
            text = _clean_plan_text(entry.get("text"))
            if not text:
                continue
            status = _clean_plan_text(entry.get("status")).lower()
            if status not in {"pending", "in_progress", "done", "skipped"}:
                status = "pending"
            step_id = _clean_plan_text(entry.get("id")) or f"s{index + 1}"
            expected_tools = _normalize_expected_tools(entry.get("expected_tools"))
            if not expected_tools:
                expected_tools = _infer_step_expected_tools(text)
            steps.append(
                {
                    "id": step_id,
                    "text": text,
                    "status": status,
                    "expected_tools": expected_tools,
                }
            )
            if len(steps) >= 6:
                break

    if not steps:
        raw_turn_plan = raw.get("turn_plan")
        for index, text in enumerate(_normalize_plan_texts(raw_turn_plan)):
            steps.append(
                {
                    "id": f"s{index + 1}",
                    "text": text,
                    "status": "pending",
                    "expected_tools": _infer_step_expected_tools(text),
                }
            )

    if not steps and goal:
        steps.append({"id": "s1", "text": goal, "status": "pending", "expected_tools": _infer_step_expected_tools(goal)})

    if not steps:
        return {}

    for step in steps:
        expected = _normalize_expected_tools(step.get("expected_tools"))
        if not expected:
            expected = _infer_step_expected_tools(_clean_plan_text(step.get("text")))
        step["expected_tools"] = expected

    in_progress_indices = [idx for idx, step in enumerate(steps) if step["status"] == "in_progress"]
    if len(in_progress_indices) > 1:
        keep_idx = in_progress_indices[0]
        for idx in in_progress_indices[1:]:
            steps[idx]["status"] = "pending"
        in_progress_indices = [keep_idx]

    done_count = sum(1 for step in steps if _is_terminal_step_status(str(step["status"])))
    if not in_progress_indices and done_count < len(steps):
        # Prefer the first pending step, even when completed steps are not contiguous.
        next_idx = next((idx for idx, step in enumerate(steps) if str(step.get("status")) == "pending"), None)
        if next_idx is None:
            next_idx = done_count
        if next_idx >= len(steps):
            next_idx = len(steps) - 1
        steps[next_idx]["status"] = "in_progress"
        in_progress_indices = [next_idx]

    current_step_index: int | None = None
    if in_progress_indices:
        current_step_index = in_progress_indices[0]
    elif done_count >= len(steps):
        current_step_index = len(steps) - 1

    plan_status = "completed" if done_count >= len(steps) else "active"
    return {
        "goal": goal or _clean_plan_text(raw.get("plan_summary")),
        "steps": steps,
        "current_step_index": current_step_index,
        "status": plan_status,
    }


def _progress_plan_with_tool_result(plan_state: dict[str, Any], tool_result: dict[str, Any] | None) -> dict[str, Any]:
    normalized = _normalize_plan_state(plan_state)
    if not normalized or not isinstance(tool_result, dict) or not tool_result:
        return normalized

    status = _clean_plan_text(tool_result.get("status")).lower()
    if status not in {"completed", "done", "success", "skipped"}:
        return normalized
    tool_id = _clean_plan_text(tool_result.get("tool_id")).lower()
    if not tool_id:
        return normalized

    steps = list(normalized.get("steps") or [])
    if not steps:
        return normalized

    explicit_step_id = ""
    extra = tool_result.get("extra")
    if isinstance(extra, dict):
        explicit_step_id = _clean_plan_text(extra.get("plan_step_id"))

    target_idx: int | None = None
    if explicit_step_id:
        for idx, step in enumerate(steps):
            if _clean_plan_text(step.get("id")) == explicit_step_id:
                target_idx = idx
                break

    current_idx = normalized.get("current_step_index")
    if target_idx is None:
        if not isinstance(current_idx, int) or current_idx < 0 or current_idx >= len(steps):
            current_idx = next((idx for idx, step in enumerate(steps) if step.get("status") == "in_progress"), 0)
        target_idx = current_idx

    target_step = dict(steps[target_idx])
    expected_tools = _normalize_expected_tools(target_step.get("expected_tools"))
    if not expected_tools:
        expected_tools = _infer_step_expected_tools(_clean_plan_text(target_step.get("text")))
    if expected_tools and tool_id not in expected_tools:
        return normalized

    target_step["status"] = "skipped" if status == "skipped" else "done"
    target_step["expected_tools"] = expected_tools
    steps[target_idx] = target_step

    next_idx: int | None = None
    for idx in range(target_idx + 1, len(steps)):
        if str(steps[idx].get("status")) == "pending":
            next_idx = idx
            break
    if next_idx is None:
        for idx in range(0, target_idx):
            if str(steps[idx].get("status")) == "pending":
                next_idx = idx
                break

    if next_idx is not None:
        next_step = dict(steps[next_idx])
        next_step["status"] = "in_progress"
        steps[next_idx] = next_step

    merged = {
        "goal": _clean_plan_text(normalized.get("goal")),
        "steps": steps,
        "current_step_index": next_idx if next_idx is not None else target_idx,
        "status": "active" if next_idx is not None else "completed",
    }
    return _normalize_plan_state(merged)


def _safe_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    if isinstance(value, str):
        text = value.strip()
        if text and text.lstrip("-").isdigit():
            return int(text)
    return None


def _apply_plan_state_delta(
    existing_plan_state: dict[str, Any],
    *,
    plan_summary: str,
    plan_state_delta: dict[str, Any] | None,
    tool_result: dict[str, Any] | None,
    apply_tool_result: bool,
) -> dict[str, Any]:
    merged = _normalize_plan_state(existing_plan_state)
    if apply_tool_result:
        merged = _progress_plan_with_tool_result(merged, tool_result)

    summary = _clean_plan_text(plan_summary)
    delta = plan_state_delta if isinstance(plan_state_delta, dict) else {}
    if not summary and not delta:
        return merged

    candidate: dict[str, Any] = dict(merged) if isinstance(merged, dict) else {}
    if summary:
        candidate["goal"] = summary

    delta_goal = _clean_plan_text(delta.get("goal")) if isinstance(delta, dict) else ""
    if delta_goal:
        candidate["goal"] = delta_goal

    delta_steps = delta.get("steps") if isinstance(delta, dict) else None
    if isinstance(delta_steps, list):
        candidate["steps"] = delta_steps

    step_idx = _safe_int(delta.get("step_idx")) if isinstance(delta, dict) else None
    if step_idx is None and isinstance(delta, dict):
        step_idx = _safe_int(delta.get("current_step_index"))
    if isinstance(step_idx, int) and step_idx >= 0:
        candidate["current_step_index"] = step_idx
        if isinstance(candidate.get("steps"), list):
            patched_steps: list[dict[str, Any]] = []
            for idx, raw_step in enumerate(candidate["steps"]):
                if not isinstance(raw_step, dict):
                    continue
                copied = dict(raw_step)
                current_status = str(copied.get("status") or "pending")
                if current_status not in {"done", "skipped"}:
                    copied["status"] = "in_progress" if idx == step_idx else "pending"
                patched_steps.append(copied)
            candidate["steps"] = patched_steps

    if isinstance(delta, dict) and "done" in delta:
        done = bool(delta.get("done"))
        candidate["status"] = "completed" if done else "active"
        if done and isinstance(candidate.get("steps"), list):
            patched_steps = []
            for raw_step in candidate["steps"]:
                if not isinstance(raw_step, dict):
                    continue
                copied = dict(raw_step)
                if str(copied.get("status") or "") not in {"done", "skipped"}:
                    copied["status"] = "done"
                patched_steps.append(copied)
            candidate["steps"] = patched_steps

    delta_status = _clean_plan_text(delta.get("status")).lower() if isinstance(delta, dict) else ""
    if delta_status in {"active", "completed"}:
        candidate["status"] = delta_status

    normalized = _normalize_plan_state(candidate)
    if normalized:
        return normalized
    if summary:
        return _normalize_plan_state({"goal": summary})
    return merged


def _merge_session_state(existing: dict[str, Any], delta: dict[str, Any] | None) -> dict[str, Any]:
    merged = dict(existing) if isinstance(existing, dict) else {}
    if not isinstance(delta, dict):
        return merged
    for idx, (raw_key, raw_value) in enumerate(delta.items()):
        if idx >= 20:
            break
        key = _clean_plan_text(raw_key)
        if not key:
            continue
        if isinstance(raw_value, (str, int, float, bool)) or raw_value is None:
            merged[key] = raw_value
            continue
        if isinstance(raw_value, list):
            merged[key] = raw_value[:12]
            continue
        if isinstance(raw_value, dict):
            merged[key] = dict(list(raw_value.items())[:20])
    return merged


def _plan_progress_line(plan_state: dict[str, Any]) -> str:
    normalized = _normalize_plan_state(plan_state)
    steps = normalized.get("steps") if isinstance(normalized.get("steps"), list) else []
    if not steps:
        return ""
    done_count = sum(1 for step in steps if _is_terminal_step_status(str((step or {}).get("status"))))
    current_idx = normalized.get("current_step_index")
    current_step = ""
    if isinstance(current_idx, int) and 0 <= current_idx < len(steps):
        current_step = _clean_plan_text((steps[current_idx] or {}).get("text"))
    if current_step:
        return f"计划进度 {done_count}/{len(steps)}，当前：{current_step}"
    return f"计划进度 {done_count}/{len(steps)}"


def build_chat_graph(
    flash_llm: Any,
    deepseek_llm: Any,
    profile_retriever: Callable[[str], dict[str, str] | None],
    kb_retriever: Callable[[str], list[dict[str, Any]]],
    kb_catalog_provider: Callable[[], list[dict[str, Any]]] | None = None,
):
    if StateGraph is None:
        return None

    def guard_load_context(state: ChatState) -> ChatState:
        counts = dict(state.get("agent_tool_counts") or {})
        counts.setdefault("tool_doc_retrieve", 0)
        counts.setdefault("tool_profile_read", 0)
        plan_state = _normalize_plan_state(state.get("plan_state"))
        recent_messages = _normalize_recent_messages(state.get("recent_messages"))
        session_state = state.get("session_state") if isinstance(state.get("session_state"), dict) else {}
        tool_trace = state.get("tool_trace") if isinstance(state.get("tool_trace"), list) else []
        kb_catalog = state.get("kb_catalog") if isinstance(state.get("kb_catalog"), list) else None
        if kb_catalog is None and callable(kb_catalog_provider):
            try:
                loaded_catalog = kb_catalog_provider()
                kb_catalog = loaded_catalog if isinstance(loaded_catalog, list) else []
            except Exception:
                kb_catalog = []

        return {
            "llm_budget": int(state.get("llm_budget") or 3),
            "llm_call_count": int(state.get("llm_call_count") or 0),
            "step_budget": int(state.get("step_budget") or 4),
            "agent_tool_counts": counts,
            "tool_trace": tool_trace,
            "defer_reason": str(state.get("defer_reason") or ""),
            "core_mode": "init",
            "current_loop_index": int(state.get("current_loop_index")) if isinstance(state.get("current_loop_index"), int) else -1,
            "active_ip": str(state.get("active_ip") or "capybara"),
            "reasoning_steps": list(state.get("reasoning_steps") or []),
            "kb_docs": list(state.get("kb_docs") or []),
            "profile_content": str(state.get("profile_content") or ""),
            "profile_snapshot": str(state.get("profile_snapshot") or ""),
            "plan_state": plan_state,
            "session_state": session_state,
            "recent_messages": recent_messages,
            "tool_result_applied_to_plan": bool(state.get("tool_result_applied_to_plan") or False),
            "stream_writer": state.get("stream_writer") if callable(state.get("stream_writer")) else None,
            "kb_catalog": kb_catalog or [],
        }

    def _core_step(state: ChatState, mode: str) -> ChatState:
        message = state["message"]
        active_ip = state.get("active_ip", "capybara")
        steps = list(state.get("reasoning_steps") or [])
        llm_count = int(state.get("llm_call_count") or 0) + 1
        llm_budget = int(state.get("llm_budget") or 3)
        step_budget = int(state.get("step_budget") or 4) - 1
        is_greeting = _is_greeting(message)

        budget_exhausted = llm_count > llm_budget or step_budget < 0
        can_use_llm = not budget_exhausted
        current_plan_state = _normalize_plan_state(state.get("plan_state"))
        current_session_state = state.get("session_state") if isinstance(state.get("session_state"), dict) else {}
        recent_messages = _normalize_recent_messages(state.get("recent_messages"))
        tool_trace = state.get("tool_trace") if isinstance(state.get("tool_trace"), list) else []
        locked_scene = str(state.get("scene") or "").strip().lower() if mode == "loop" else ""
        locked_stage = str(state.get("stage") or "").strip().lower() if mode == "loop" else ""
        prev_loop_index = int(state.get("current_loop_index")) if isinstance(state.get("current_loop_index"), int) else -1
        loop_index = prev_loop_index + 1
        _emit_stream_event(state, "loop_start", {"loop_index": loop_index, "mode": mode})
        _emit_stream_event(state, "progress", {"phase": "composing_reply", "status": "running", "loop_index": loop_index})

        def _emit_reply_delta(delta: str) -> None:
            if not delta:
                return
            _emit_stream_event(state, "answer_delta", {"text": delta, "loop_index": loop_index})

        profile_snapshot = str(state.get("profile_snapshot") or state.get("profile_content") or "")
        core_result = run_skill_core(
            context={
                "message": message,
                "active_ip": active_ip,
                "is_greeting": is_greeting,
                "profile_loaded": bool(profile_snapshot),
                "profile_snapshot": profile_snapshot,
                "kb_docs": list(state.get("kb_docs") or []),
                "tool_result": dict(state.get("tool_result") or {}),
                "action_card": dict(state.get("action_card") or {}),
                "risk_level": state.get("risk_level", "R0"),
                "plan_state": current_plan_state,
                "recent_messages": recent_messages,
                "kb_catalog": list(state.get("kb_catalog") or []),
                "session_state": {
                    **current_session_state,
                    "llm_call_count": llm_count,
                    "llm_budget": llm_budget,
                    "step_budget": max(step_budget, 0),
                    "tool_trace": tool_trace[-4:],
                },
                "locked_scene": locked_scene,
                "locked_stage": locked_stage,
            },
            mode=mode,
            llm=flash_llm if can_use_llm else None,
            on_reply_delta=_emit_reply_delta if can_use_llm else None,
        )
        scene = str(core_result.get("scene", state.get("scene", "casual_chat")) or "casual_chat")
        stage = core_result.get("stage")
        if stage is not None:
            stage = str(stage)
        technique = core_result.get("technique")
        if technique is not None:
            technique = str(technique)
        decision_note = str(core_result.get("decision_note", ""))
        risk_level = str(core_result.get("risk_level", "R0"))
        need_profile_read = bool(core_result.get("need_profile_read"))
        activate_skill_action = bool(core_result.get("activate_skill_action"))
        next_step = str(core_result.get("next_step", "respond_now"))
        reply_draft = str(core_result.get("reply_draft", "")).strip()
        plan_summary = str(core_result.get("plan_summary") or state.get("plan_summary") or "").strip()
        plan_state_delta = core_result.get("plan_state_delta") if isinstance(core_result.get("plan_state_delta"), dict) else {}
        state_delta = core_result.get("state_delta") if isinstance(core_result.get("state_delta"), dict) else {}
        agent_tool = core_result.get("agent_tool") if isinstance(core_result.get("agent_tool"), dict) else {"name": "none", "args": {}}
        user_tool_intent = str(core_result.get("user_tool_intent") or state.get("user_tool_intent") or "")
        scale_intent = core_result.get("scale_intent")
        if scale_intent is None:
            scale_intent = state.get("scale_intent")
        kb_query = str(core_result.get("kb_query") or state.get("kb_query") or "")
        decision_source = str(core_result.get("decision_source", "fallback"))
        route = str(core_result.get("route", "normal"))
        action_card = {}
        incoming_plan_state = current_plan_state
        tool_result = state.get("tool_result")
        tool_result_applied = bool(state.get("tool_result_applied_to_plan") or False)
        should_apply_tool_result = bool(isinstance(tool_result, dict) and tool_result and not tool_result_applied)
        merged_plan_state = _apply_plan_state_delta(
            incoming_plan_state,
            plan_summary=plan_summary,
            plan_state_delta=plan_state_delta,
            tool_result=tool_result if isinstance(tool_result, dict) else None,
            apply_tool_result=should_apply_tool_result,
        )
        merged_session_state = _merge_session_state(current_session_state, state_delta)
        if scene in {"venting", "counseling"} and isinstance(stage, str) and stage:
            merged_session_state["last_stage"] = stage
        if merged_plan_state:
            plan_summary = str(merged_plan_state.get("goal") or plan_summary or "").strip()
        else:
            merged_plan_state = {}
        if should_apply_tool_result:
            tool_result_applied = True

        if next_step == "offer_user_tool":
            action_result = run_skill_action(
                context={
                    "message": message,
                    "active_ip": active_ip,
                    "risk_level": risk_level,
                    "intent_frame": "solve",
                    "tool_hint": user_tool_intent,
                    "scale_hint": scale_intent,
                },
                llm=None,
            )
            action_card = dict(action_result.get("action_card") or {})
            user_tool_intent = str(action_result.get("user_tool_intent") or user_tool_intent or "")
            if not scale_intent:
                scale_intent = action_result.get("scale_intent")
            steps.append("按核心意图生成用户工具卡。")

        if not can_use_llm:
            steps.append("命中本轮预算，强制收口。")
            next_step = "respond_now"
            agent_tool = {"name": "none", "args": {}}
            activate_skill_action = False
            reply_draft = reply_draft or "本轮先到这里，我们下一轮继续把这件事走完。"

        if risk_level in {"R2", "R3"}:
            steps.append(f"风险等级 {risk_level}，优先走安全收口。")
        steps.append(
            "Core 决策："
            f"scene={scene}, stage={stage or 'null'}, next_step={next_step}, agent_tool={agent_tool.get('name', 'none')}, "
            f"profile_read={need_profile_read}, source={decision_source}"
        )
        if plan_summary:
            steps.append(f"本轮计划：{plan_summary}")
        progress_line = _plan_progress_line(merged_plan_state)
        if progress_line:
            steps.append(progress_line)

        _emit_stream_event(state, "loop_done", {"loop_index": loop_index, "mode": mode, "next_step": next_step})

        return {
            "llm_call_count": llm_count,
            "step_budget": max(step_budget, 0),
            "risk_level": risk_level,
            "is_greeting": is_greeting,
            "scene": scene,
            "stage": stage,
            "technique": technique,
            "decision_note": decision_note,
            "need_profile_read": need_profile_read,
            "activate_skill_action": activate_skill_action,
            "next_step": next_step,
            "reply_draft": reply_draft,
            "plan_summary": plan_summary,
            "plan_state": merged_plan_state,
            "session_state": merged_session_state,
            "plan_state_delta": plan_state_delta,
            "state_delta": state_delta,
            "tool_result_applied_to_plan": tool_result_applied,
            "agent_tool": agent_tool,
            "user_tool_intent": user_tool_intent,
            "scale_intent": scale_intent,
            "action_card": action_card,
            "kb_query": kb_query,
            "decision_source": decision_source,
            "route": route,
            "tool_trace": tool_trace,
            "defer_reason": "step_budget_reached" if not can_use_llm else "",
            "recent_messages": recent_messages,
            "core_mode": mode,
            "current_loop_index": loop_index,
            "reasoning_steps": steps,
            "kb_catalog": list(state.get("kb_catalog") or []),
        }

    def core_init_step(state: ChatState) -> ChatState:
        return _core_step(state, "init")

    def core_loop_step(state: ChatState) -> ChatState:
        return _core_step(state, "loop")

    def route_gate(state: ChatState) -> ChatState:
        route = str(state.get("route") or "")
        if route in {"normal", "safety_flow"}:
            return {"route": route}
        risk = str(state.get("risk_level") or "R0")
        if risk in {"R2", "R3"}:
            return {"route": "safety_flow"}
        return {"route": "normal"}

    def safety_node(state: ChatState) -> ChatState:
        risk = str(state.get("risk_level") or "R0")
        return {
            "final_reply": (
                "听起来你现在很难受。你愿意先确保安全，并联系身边可信任的人或校园心理中心吗？"
                if risk in {"R2", "R3"}
                else "我们先从一个最安全、最可执行的小步骤开始。"
            ),
            "answer": (
                "听起来你现在很难受。你愿意先确保安全，并联系身边可信任的人或校园心理中心吗？"
                if risk in {"R2", "R3"}
                else "我们先从一个最安全、最可执行的小步骤开始。"
            ),
        }

    def next_step_gate(state: ChatState) -> ChatState:
        steps = list(state.get("reasoning_steps") or [])
        skill_next_step = str(state.get("next_step") or "respond_now")
        action_card = state.get("action_card")
        user_tool_intent = str(state.get("user_tool_intent") or "")
        scale_intent = str(state.get("scale_intent") or "")
        tool_counts = state.get("agent_tool_counts") if isinstance(state.get("agent_tool_counts"), dict) else {}
        kb_retrieve_count = int(tool_counts.get("tool_doc_retrieve") or 0)
        agent_tool = state.get("agent_tool") if isinstance(state.get("agent_tool"), dict) else {}
        agent_tool_name = str(agent_tool.get("name") or "none")

        if skill_next_step == "offer_user_tool":
            if isinstance(action_card, dict) and action_card and (user_tool_intent or scale_intent):
                steps.append("按核心技能决策进入用户工具待执行分支。")
                return {"next_step": "offer_user_tool", "reasoning_steps": steps}
            steps.append("工具卡信息不足，改为直接回复。")
            return {"next_step": "respond_now", "reasoning_steps": steps}

        if skill_next_step == "run_agent_tool":
            if agent_tool_name == "kb_retrieve" and kb_retrieve_count >= 1:
                steps.append("本轮知识检索已达上限（1次），改为直接总结。")
                reply_draft = _strip_retrieval_defer_lines(str(state.get("reply_draft") or ""))
                if not reply_draft:
                    reply_draft = "我先基于当前信息给你结构化说明：定义、关键特征、以及可执行应用。"
                return {
                    "next_step": "respond_now",
                    "agent_tool": {"name": "none", "args": {}},
                    "reply_draft": reply_draft,
                    "reasoning_steps": steps,
                }
            if agent_tool_name in {"kb_retrieve", "profile_read"}:
                steps.append(f"按核心技能决策进入智能体工具分支：{agent_tool_name}")
                return {
                    "next_step": "run_agent_tool",
                    "reasoning_steps": steps,
                }
            steps.append("agent_tool 缺失，改为直接回复。")
            return {"next_step": "respond_now", "reasoning_steps": steps}

        return {"next_step": "respond_now", "reasoning_steps": steps}

    def agent_tool_execute(state: ChatState) -> ChatState:
        agent_tool = state.get("agent_tool") if isinstance(state.get("agent_tool"), dict) else {}
        tool = str(agent_tool.get("name") or "none")
        args = agent_tool.get("args") if isinstance(agent_tool.get("args"), dict) else {}
        counts = dict(state.get("agent_tool_counts") or {})
        tool_trace = state.get("tool_trace") if isinstance(state.get("tool_trace"), list) else []
        steps = list(state.get("reasoning_steps") or [])
        loop_index = int(state.get("current_loop_index")) if isinstance(state.get("current_loop_index"), int) else 0
        message = str(state.get("message") or "")

        if tool == "profile_read":
            _emit_stream_event(state, "progress", {"phase": "retrieving_profile", "status": "running", "loop_index": loop_index})
            profile = profile_retriever(state["session_id"])
            counts["tool_profile_read"] = int(counts.get("tool_profile_read", 0)) + 1
            tool_trace.append({"name": "profile_read", "ok": bool(profile)})
            steps.append("执行智能体工具：读取心灵档案")
            _emit_stream_event(state, "progress", {"phase": "retrieving_profile", "status": "done", "loop_index": loop_index})
            if profile:
                return {
                    "agent_tool_counts": counts,
                    "agent_tool": {"name": "none", "args": {}},
                    "tool_trace": tool_trace[-8:],
                    "profile_name": str(profile.get("name", "用户")),
                    "profile_content": str(profile.get("content", "")),
                    "profile_snapshot": str(profile.get("content", "")),
                    "profile_meta_loop_index": loop_index,
                    "need_profile_read": False,
                    "reasoning_steps": steps,
                }
            # Profile not found – use LLM to generate a note
            fallback_note = "暂时没有找到你的个人档案，我会根据对话内容来了解你。"
            if flash_llm is not None:
                try:
                    prompt = TOOL_RESULT_PROMPT.format(
                        tool_name="profile_read",
                        message=message[:200],
                        query="",
                        hit_count=0,
                    )
                    parsed = parse_json_block(llm_text(flash_llm, prompt))
                    if isinstance(parsed, dict) and parsed.get("fallback_reply"):
                        fallback_note = str(parsed["fallback_reply"])
                except Exception:
                    pass
            tool_trace[-1]["fallback"] = True
            steps.append(f"档案未找到，替代说明：{fallback_note[:40]}")
            return {
                "agent_tool_counts": counts,
                "agent_tool": {"name": "none", "args": {}},
                "tool_trace": tool_trace[-8:],
                "need_profile_read": False,
                "profile_meta_loop_index": loop_index,
                "reasoning_steps": steps,
            }

        if tool == "kb_retrieve":
            _emit_stream_event(state, "progress", {"phase": "retrieving_docs", "status": "running", "loop_index": loop_index})
            retrieval_query = str(args.get("query") or state.get("kb_query") or message).strip()
            top_k_raw = args.get("top_k")
            top_k = 3
            if isinstance(top_k_raw, int):
                top_k = top_k_raw
            elif isinstance(top_k_raw, str) and top_k_raw.strip().isdigit():
                top_k = int(top_k_raw.strip())
            if top_k < 1:
                top_k = 1
            if top_k > 5:
                top_k = 5
            docs = kb_retriever(retrieval_query)[:top_k]
            counts["tool_doc_retrieve"] = int(counts.get("tool_doc_retrieve", 0)) + 1
            tool_trace.append({"name": "kb_retrieve", "query": retrieval_query[:60], "hit_count": len(docs)})
            steps.append(f"执行智能体工具：检索心理指南（query={retrieval_query[:24]}），命中 {len(docs)} 篇")
            _emit_stream_event(state, "progress", {"phase": "retrieving_docs", "status": "done", "loop_index": loop_index})

            if not docs and flash_llm is not None:
                # No results – use LLM to generate alternative suggestion
                try:
                    prompt = TOOL_RESULT_PROMPT.format(
                        tool_name="kb_retrieve",
                        message=message[:200],
                        query=retrieval_query[:120],
                        hit_count=0,
                    )
                    parsed = parse_json_block(llm_text(flash_llm, prompt))
                    if isinstance(parsed, dict) and parsed.get("fallback_reply"):
                        fallback_reply = str(parsed["fallback_reply"])
                        tool_trace[-1]["fallback"] = True
                        steps.append(f"检索无结果，LLM 替代建议：{fallback_reply[:40]}")
                        # Store fallback as a synthetic doc so loop can use it
                        docs = [{"content": fallback_reply, "source": "llm_fallback", "score": 0}]
                except Exception:
                    pass

            return {
                "agent_tool_counts": counts,
                "agent_tool": {"name": "none", "args": {}},
                "tool_trace": tool_trace[-8:],
                "kb_docs": docs,
                "kb_query": retrieval_query[:120],
                "kb_meta_loop_index": loop_index,
                "reasoning_steps": steps,
            }

        tool_trace.append({"name": "none", "ok": False})
        return {
            "agent_tool_counts": counts,
            "agent_tool": {"name": "none", "args": {}},
            "tool_trace": tool_trace[-8:],
            "reasoning_steps": steps,
        }

    def user_tool_pending(state: ChatState) -> ChatState:
        card = state.get("action_card") if isinstance(state.get("action_card"), dict) else {}
        title = str(card.get("title") or "2 分钟微行动")
        plan_line = _plan_progress_line(_normalize_plan_state(state.get("plan_state")))
        prefix = f"{plan_line}\n" if plan_line else ""
        return {
            "final_reply": f"{prefix}建议你先试试「{title}」。完成后回到对话，我会基于结果继续帮你。",
            "answer": f"{prefix}建议你先试试「{title}」。完成后回到对话，我会基于结果继续帮你。",
        }

    def respond_node(state: ChatState) -> ChatState:
        reply_draft = str(state.get("reply_draft") or "").strip()
        if not reply_draft:
            reply_draft = "我在。我们先从一个最小动作开始。"
        return {"final_reply": reply_draft, "answer": reply_draft}

    graph = StateGraph(ChatState)
    graph.add_node("guard_load_context", guard_load_context)
    graph.add_node("core_init_step", core_init_step)
    graph.add_node("core_loop_step", core_loop_step)
    graph.add_node("route_gate", route_gate)
    graph.add_node("safety_node", safety_node)
    graph.add_node("next_step_gate", next_step_gate)
    graph.add_node("agent_tool_execute", agent_tool_execute)
    graph.add_node("user_tool_pending", user_tool_pending)
    graph.add_node("respond_node", respond_node)

    graph.add_edge(START, "guard_load_context")
    graph.add_edge("guard_load_context", "core_init_step")
    graph.add_edge("core_init_step", "route_gate")

    graph.add_conditional_edges(
        "route_gate",
        lambda s: "safety_node" if s.get("route") == "safety_flow" else "next_step_gate",
    )
    graph.add_edge("safety_node", END)

    graph.add_conditional_edges(
        "next_step_gate",
        lambda s: (
            "agent_tool_execute"
            if s.get("next_step") == "run_agent_tool"
            else ("user_tool_pending" if s.get("next_step") == "offer_user_tool" else "respond_node")
        ),
    )
    graph.add_edge("agent_tool_execute", "core_loop_step")
    graph.add_edge("core_loop_step", "route_gate")
    graph.add_edge("user_tool_pending", END)
    graph.add_edge("respond_node", END)

    return graph.compile()


def run_graph_stream(
    graph: Any,
    session_id: str,
    message: str,
    selected_role: str = "capybara",
    tool_result: dict[str, Any] | None = None,
    plan_state: dict[str, Any] | None = None,
    session_state: dict[str, Any] | None = None,
    recent_messages: list[dict[str, str]] | None = None,
    profile: dict[str, str] | None = None,
):
    request_id = f"{session_id}-{int(time.time() * 1000)}"
    yield {"type": "round_start", "data": {"session_id": session_id}}
    yield {"type": "ack", "data": {"request_id": request_id, "session_id": session_id, "at": int(time.time())}}
    yield {"type": "progress", "data": {"phase": "thinking", "status": "running", "loop_index": 0}}

    if graph is None:
        fallback = "我在这里陪你。如果你愿意，我们先慢慢说。"
        yield {"type": "loop_start", "data": {"loop_index": 0, "mode": "init"}}
        for chunk in _chunk_text(fallback):
            yield {"type": "answer_delta", "data": {"text": chunk, "loop_index": 0}}
        yield {"type": "answer_final", "data": {"text": fallback, "loop_index": 0}}
        yield {"type": "loop_done", "data": {"loop_index": 0, "mode": "init", "next_step": "respond_now"}}
        yield {"type": "progress", "data": {"phase": "composing_reply", "status": "done", "loop_index": 0}}
        yield {"type": "done", "data": {}}
        return

    queue: Queue[Any] = Queue()
    sentinel = object()
    worker_result: dict[str, Any] = {}
    delta_loop_indices: set[int] = set()
    delta_text_by_loop: dict[int, list[str]] = {}

    def _stream_writer(event: dict[str, Any]) -> None:
        if not isinstance(event, dict):
            return
        queue.put(event)

    def _worker() -> None:
        try:
            worker_result["result"] = graph.invoke(
                {
                    "session_id": session_id,
                    "message": message,
                    "active_ip": selected_role if selected_role in {"owl", "capybara"} else "capybara",
                    "tool_result": tool_result or {},
                    "plan_state": _normalize_plan_state(plan_state or {}),
                    "session_state": dict(session_state or {}),
                    "recent_messages": _normalize_recent_messages(recent_messages or []),
                    "profile_snapshot": str((profile or {}).get("content") or ""),
                    "stream_writer": _stream_writer,
                }
            )
        except Exception as exc:
            import traceback
            print(f"Worker error: {exc}")
            traceback.print_exc()
            worker_result["error"] = exc
        finally:
            queue.put(sentinel)

    worker = Thread(target=_worker, daemon=True)
    worker.start()

    while True:
        try:
            item = queue.get(timeout=1.5)
        except Empty:
            if worker.is_alive():
                yield {"type": "heartbeat", "data": {"at": int(time.time())}}
                continue
            break
        if item is sentinel:
            break
        if not isinstance(item, dict):
            continue
        if str(item.get("type") or "") == "answer_delta":
            data = item.get("data")
            if isinstance(data, dict) and str(data.get("text") or ""):
                loop_idx_raw = data.get("loop_index")
                if isinstance(loop_idx_raw, int):
                    delta_loop_indices.add(loop_idx_raw)
                    delta_text_by_loop.setdefault(loop_idx_raw, []).append(str(data.get("text") or ""))
                elif isinstance(loop_idx_raw, str) and loop_idx_raw.strip().isdigit():
                    loop_idx = int(loop_idx_raw.strip())
                    delta_loop_indices.add(loop_idx)
                    delta_text_by_loop.setdefault(loop_idx, []).append(str(data.get("text") or ""))
        yield item
    worker.join(timeout=1)

    if "result" not in worker_result:
        if delta_loop_indices:
            final_loop_index = max(delta_loop_indices)
            final_reply = "".join(delta_text_by_loop.get(final_loop_index, [])).strip()
            if final_reply:
                yield {"type": "answer_final", "data": {"text": final_reply, "loop_index": final_loop_index}}
            yield {"type": "progress", "data": {"phase": "composing_reply", "status": "done", "loop_index": final_loop_index}}
            yield {"type": "done", "data": {}}
            return
        fallback = "我在这里。我们可以先从你现在最强烈的感受开始。"
        yield {"type": "loop_start", "data": {"loop_index": 0, "mode": "init"}}
        for chunk in _chunk_text(fallback):
            yield {"type": "answer_delta", "data": {"text": chunk, "loop_index": 0}}
        yield {"type": "answer_final", "data": {"text": fallback, "loop_index": 0}}
        yield {"type": "loop_done", "data": {"loop_index": 0, "mode": "init", "next_step": "respond_now"}}
        yield {"type": "progress", "data": {"phase": "composing_reply", "status": "done", "loop_index": 0}}
        yield {"type": "done", "data": {}}
        return

    result = worker_result["result"]
    final_loop_index = int(result.get("current_loop_index")) if isinstance(result.get("current_loop_index"), int) else 0
    kb_meta_loop_index = (
        int(result.get("kb_meta_loop_index"))
        if isinstance(result.get("kb_meta_loop_index"), int)
        else final_loop_index
    )
    profile_meta_loop_index = (
        int(result.get("profile_meta_loop_index"))
        if isinstance(result.get("profile_meta_loop_index"), int)
        else final_loop_index
    )

    latest_plan_state = _normalize_plan_state(result.get("plan_state"))
    if isinstance(plan_state, dict):
        plan_state.clear()
        plan_state.update(latest_plan_state)
    latest_session_state = result.get("session_state")
    if isinstance(session_state, dict):
        session_state.clear()
        if isinstance(latest_session_state, dict):
            session_state.update(latest_session_state)

    profile_content = result.get("profile_content")
    if profile_content:
        profile_payload = {
            "name": result.get("profile_name", "用户"),
            "content": profile_content,
            "loop_index": profile_meta_loop_index,
        }
        yield {"type": "profile_meta", "data": profile_payload}

    docs = result.get("kb_docs") or []
    if docs:
        yield {"type": "kb_meta", "data": {"hit_count": len(docs), "docs": docs, "loop_index": kb_meta_loop_index}}

    action_card = result.get("action_card")
    if isinstance(action_card, dict) and action_card:
        yield {
            "type": "action_card_meta",
            "data": {
                "tool_id": result.get("user_tool_intent"),
                "scale_intent": result.get("scale_intent"),
                "card": action_card,
                "loop_index": final_loop_index,
            },
        }

    if latest_plan_state:
        yield {"type": "plan_meta", "data": latest_plan_state}

    final_reply = str(result.get("final_reply") or "").strip()
    if not final_reply:
        final_reply = "我在这里，愿意继续听你说。"
    if final_loop_index not in delta_loop_indices:
        for chunk in _chunk_text(final_reply):
            yield {"type": "answer_delta", "data": {"text": chunk, "loop_index": final_loop_index}}
    yield {"type": "answer_final", "data": {"text": final_reply, "loop_index": final_loop_index}}

    yield {"type": "progress", "data": {"phase": "composing_reply", "status": "done", "loop_index": final_loop_index}}
    yield {"type": "done", "data": {}}
