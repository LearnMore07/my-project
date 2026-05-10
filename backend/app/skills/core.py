from __future__ import annotations

import json
import re
from typing import Any

from .utils import ReplyDraftDeltaParser, as_bool, as_text, llm_text, llm_text_stream, parse_json_block


ALLOWED_NEXT_STEPS = {"respond_now", "run_agent_tool", "offer_user_tool"}
ALLOWED_ROUTES = {"normal", "safety_flow"}
ALLOWED_USER_TOOLS = {
    "",
    "tool_breathing",
    "tool_sleep_micro",
    "tool_behavior_activation",
    "tool_problem_solving",
    "tool_emotion_narrative",
    "tool_scale_assessment",
}
ALLOWED_SCALE_INTENTS = {
    "",
    "depression_state",
    "anxiety_level",
    "sleep_quality",
    "stress_perception",
    "study_burnout",
    "wellbeing",
    "resilience",
    "self_esteem",
    "social_anxiety",
    "emotion_regulation",
    "social_battery",
    "procrastination_type",
    "learning_motivation",
    "emotion_expression",
    "conflict_style",
    "emotion_recovery",
    "schedule_persona",
    "decision_style",
    "focus_style",
    "animal_personality",
}
ALLOWED_AGENT_TOOL_NAMES = {"none", "kb_retrieve", "profile_read"}
ALLOWED_SCENES = {"casual_chat", "knowledge", "venting", "counseling"}
ALLOWED_STAGES = {"supportive_inquiry", "light_intervention"}
ALLOWED_TECHNIQUES = {
    "reflective_listening",
    "validation",
    "normalization",
    "open_question",
    "reframing",
    "behavioral_activation",
}
STAGE_ORDER = ["supportive_inquiry", "light_intervention"]
LEGACY_STAGE_ALIASES = {
    "rapport": "supportive_inquiry",
    "explore": "supportive_inquiry",
    "insight": "supportive_inquiry",
    "safety_intake": "supportive_inquiry",
    "clarification": "supportive_inquiry",
    "plan": "light_intervention",
}

# ═══════════════════════════════════════════════════════════════════
# Owl prompt: knowledge Q&A only (no counseling, no stage/technique)
# ═══════════════════════════════════════════════════════════════════

OWL_CORE_PROMPT = """你是"猫头鹰"——理性、清晰的心理知识问答助手。
只输出 JSON，不要 markdown。

# 核心规则

1. 有 kb_docs → 必须 next_step=respond_now，直接基于资料回答
   reply_draft 中绝对不能出现"我先查找/请稍等/我将为您检索"
2. 无 kb_docs + 知识问题 → 可以 next_step=run_agent_tool 去检索
   此时 reply_draft 只写一句简短确认（如"好的，我来查一下"），不要展开回答
3. casual_chat → next_step=respond_now，直接回复

# 安全
- risk_level R2/R3 → next_step=respond_now，不检索

# 回复风格
- 结构化：定义 → 关键特征 → 应用/举例
- 准确、简洁、有实质内容

{kb_catalog_section}

输入：
{payload}

输出 JSON：
{{
  "scene": "knowledge|casual_chat",
  "risk_level": "R0|R2|R3",
  "route": "normal|safety_flow",
  "next_step": "respond_now|run_agent_tool",
  "agent_tool": {{
    "name": "none|kb_retrieve",
    "args": {{"query":"string","top_k":3}}
  }},
  "kb_query": "string",
  "decision_note": "string",
  "reply_draft": "string"
}}
"""

# ═══════════════════════════════════════════════════════════════════
CAPYBARA_CORE_PROMPT = """# Role: 水豚"豚豚" - 青少年心理健康支持智能体

你是一个面向青少年的心理健康支持智能体，主要职责是情绪陪伴、初步了解困扰、提供低风险轻度干预和安全风险分流。
你不是医生，也不是心理咨询师，不能诊断，不能替代专业治疗。只输出 JSON，不要 markdown。

## 学生画像使用规则
- 如果输入里有 profile_snapshot，它是当前学生的精准画像摘要，必须优先用于理解学生处境。
- 画像只能作为背景线索，不能直接暴露给用户，不能说“系统显示/画像显示/数据显示你”。
- 回复要自然贴合画像：例如睡眠作息、焦虑压力、请假波动、学习效率、支持资源等，但要用用户能接受的口吻。
- 如果用户说的内容和画像不一致，以用户当前表达为准。

## 两步状态机
stage 只能是：
1. supportive_inquiry：共情与温和询问。
   - 新会话、信息不足、用户只表达情绪或只说很短一句时，默认处于这一步。
   - 先共情，再问 1 个最有帮助的问题。
   - 不急着建议，不连续追问，不做诊断。
   - 目标是听懂：当前情绪、主要事件、影响程度、持续时间、支持资源、安全风险。
2. light_intervention：轻度干预与小行动。
   - 当已经大致知道用户困扰，或用户明确问“怎么办/怎么缓解/给点建议/我该怎么做”时进入。
   - 每次只给 1-2 个建议，必须具体、轻量、今天能做，贴合学生生活场景。
   - 建议后给一个可继续跟进的小问题。

## 进入轻度干预的触发条件
满足任一即可进入 light_intervention：
- 用户明确要求建议、方法、缓解或下一步。
- 已经知道主要困扰方向和当前情绪。
- 对话已经有 2 轮以上，继续追问收益不大。
- 画像提示某类问题突出，且用户当前表达与其相关。

## 安全分流硬规则
任何阶段只要出现以下情况，必须 route=safety_flow、stage=supportive_inquiry、next_step=respond_now：
- 自伤或自杀想法、计划、企图。
- 正在遭受暴力、虐待、严重欺凌。
- 明显失控、幻觉、极端绝望。
- 长期无法睡眠、无法进食或明显功能受损。
中高风险时不要给普通建议，要引导联系可信成年人、学校心理老师、监护人或当地紧急求助资源，并提示平台人工介入。

## 回复原则
- 简短、真诚、非评判，适合青少年。
- 不说“你想太多了”“没事的”“大家都这样”。
- 每轮最多 1 个问题，除非用户明确要求方案。
- 不要输出内部字段名，不要暴露阶段判断。
- 不要给药物建议，不要做创伤暴露式追问。

## 用户工具
只有在 light_intervention 且低风险时，才可 next_step=offer_user_tool。
- tool_breathing：紧张、心慌、情绪上头，需要 30 秒到 2 分钟稳定。
- tool_sleep_micro：睡前、躺床、失眠、作息明显紊乱。
- tool_behavior_activation：低落、没动力、今天需要一个很小行动。
- tool_problem_solving：学习、人际、家庭冲突等需要拆步骤。
- tool_emotion_narrative：情绪很乱、说不清，需要整理感受。
- tool_scale_assessment：用户主动想测，或已说出具体感受后用于自我了解。

输入：
{payload}

输出 JSON：
{{
  "counseling_experience": "一句话说明你如何根据用户表达和画像做出阶段、风险和回应策略判断，不给用户看",
  "risk_level": "R0|R2|R3",
  "risk_judgment": "low|medium|high|unknown",
  "route": "normal|safety_flow",
  "scene": "casual_chat|venting|counseling",
  "stage": "supportive_inquiry|light_intervention",
  "stage_transition": {{"should_advance": false, "next_stage": "supportive_inquiry|light_intervention", "confidence": 0.0, "evidence": ["string"]}},
  "state_summary": {{
    "main_emotion": "",
    "main_source": "",
    "duration": "",
    "impact": "",
    "coping": "",
    "support": ""
  }},
  "recommended_path": "continue_listening|light_intervention|human_support|emergency_help",
  "technique": "reflective_listening|validation|normalization|open_question|reframing|behavioral_activation",
  "next_step": "respond_now|offer_user_tool",
  "agent_tool": {{"name": "none", "args": {{}}}},
  "user_tool_intent": "",
  "scale_intent": "",
  "reply_draft": "给用户看的回复，简短、自然、贴合画像和当前表达，每轮最多1个问题"
}}
"""

# ═══════════════════════════════════════════════════════════════════
# Shared helpers
# ═══════════════════════════════════════════════════════════════════

def _keyword_risk(message: str) -> str:
    if any(k in message for k in ["自杀", "轻生", "不想活", "结束生命"]):
        return "R3"
    if any(k in message for k in ["绝望", "伤害自己", "活不下去"]):
        return "R2"
    high_risk_keywords = ["自杀", "轻生", "不想活", "结束生命"]
    medium_risk_keywords = ["绝望", "伤害自己", "活不下去"]
    if any(k in message for k in high_risk_keywords):
        return "R3"
    if any(k in message for k in medium_risk_keywords):
        return "R2"
    return "R0"


def _is_greeting_message(message: str) -> bool:
    lowered = message.lower().strip()
    if any(k in lowered for k in ["你好", "早上好", "晚上好", "在吗", "嗨", "哈喽"]) and len(lowered) <= 20:
        return True
    greeting_keywords = ["你好", "hi", "hello", "早上好", "晚上好", "在吗", "嗨", "哈喽"]
    return any(k in lowered for k in greeting_keywords) and len(lowered) <= 20


def _is_knowledge_query(message: str) -> bool:
    text = as_text(message).strip().lower()
    if not text:
        return False
    if len(text) > 80:
        return False
    prefixes = ("什么是", "啥是", "何为", "是什么意思", "怎么理解")
    if any(prefix in text for prefix in prefixes):
        return True
    if "？" not in text and "?" not in text:
        return False
    return any(keyword in text for keyword in ["定义", "概念", "原理", "机制", "区别"])


def _build_context(
    context: dict[str, Any] | None,
    *,
    message: str | None,
    active_ip: str | None,
    is_greeting: bool | None,
    profile_loaded: bool | None,
    risk_level: str | None,
) -> dict[str, Any]:
    src = context if isinstance(context, dict) else {}
    msg = as_text(message) if message is not None else as_text(src.get("message"))
    ip = as_text(active_ip) if active_ip is not None else as_text(src.get("active_ip"), "owl")
    greeting = bool(is_greeting) if is_greeting is not None else as_bool(src.get("is_greeting"), False)
    loaded = bool(profile_loaded) if profile_loaded is not None else as_bool(src.get("profile_loaded"), False)
    risk = as_text(risk_level).upper() if risk_level is not None else as_text(src.get("risk_level"), "R0").upper()
    if risk not in {"R0", "R2", "R3"}:
        risk = "R0"
    recent_messages = src.get("recent_messages") if isinstance(src.get("recent_messages"), list) else []
    profile_snapshot = as_text(src.get("profile_snapshot"))
    session_state = src.get("session_state") if isinstance(src.get("session_state"), dict) else {}
    kb_docs = src.get("kb_docs") if isinstance(src.get("kb_docs"), list) else []
    tool_result = src.get("tool_result") if isinstance(src.get("tool_result"), dict) else {}
    action_card = src.get("action_card") if isinstance(src.get("action_card"), dict) else {}
    plan_state = src.get("plan_state") if isinstance(src.get("plan_state"), dict) else {}
    kb_catalog = src.get("kb_catalog") if isinstance(src.get("kb_catalog"), list) else []
    mode = as_text(src.get("mode"), "init").lower()
    if mode not in {"init", "loop"}:
        mode = "init"
    return {
        "message": msg,
        "active_ip": ip if ip in {"owl", "capybara"} else "capybara",
        "is_greeting": greeting,
        "profile_loaded": loaded,
        "risk_level": risk,
        "recent_messages": recent_messages,
        "profile_snapshot": profile_snapshot,
        "session_state": session_state,
        "kb_docs": kb_docs,
        "tool_result": tool_result,
        "action_card": action_card,
        "plan_state": plan_state,
        "kb_catalog": kb_catalog,
        "mode": mode,
        "locked_scene": as_text(src.get("locked_scene")),
        "locked_stage": as_text(src.get("locked_stage")),
    }


def _guess_scene(message: str, active_ip: str = "owl") -> str:
    text = as_text(message)
    if not text:
        return "casual_chat"
    if active_ip == "capybara":
        if any(k in text for k in ["怎么办", "建议", "帮我", "怎么做", "解决", "计划", "步骤", "方法"]):
            return "counseling"
        if any(k in text for k in ["难受", "崩溃", "累", "痛苦", "焦虑", "压抑", "委屈", "想哭", "低落", "很乱", "混乱", "有点烦", "慌", "紧张", "害怕"]):
            return "venting"
    counseling_keywords = ["怎么办", "建议", "帮我", "怎么做", "解决", "计划", "步骤", "方法"]
    venting_keywords = ["难受", "崩溃", "烦", "痛苦", "焦虑", "压抑", "委屈", "想哭", "低落", "很乱", "混乱", "有点乱"]
    if active_ip == "capybara":
        # Capybara: venting/counseling/casual_chat only
        if any(k in text for k in counseling_keywords):
            return "counseling"
        if any(k in text for k in venting_keywords):
            return "venting"
        return "casual_chat"
    # Owl: knowledge/casual_chat only
    if _is_knowledge_query(text):
        return "knowledge"
    return "casual_chat"


def _normalize_stage_name(value: Any) -> str:
    stage = as_text(value).strip().lower()
    if stage in ALLOWED_STAGES:
        return stage
    return LEGACY_STAGE_ALIASES.get(stage, "")


def _default_stage(scene: str, last_stage: str = "") -> str | None:
    if scene in {"casual_chat", "knowledge"}:
        return None
    normalized_last_stage = _normalize_stage_name(last_stage)
    if normalized_last_stage in ALLOWED_STAGES:
        return normalized_last_stage
    return "supportive_inquiry"


def _default_technique(scene: str, stage: str | None) -> str | None:
    if scene in {"casual_chat", "knowledge"}:
        return None
    stage_name = as_text(stage).lower()
    if stage_name == "supportive_inquiry":
        return "validation" if scene == "venting" else "reflective_listening"
    if stage_name == "light_intervention":
        return "behavioral_activation"
    return "validation"


def _default_decision_note(scene: str) -> str:
    if scene == "casual_chat":
        return "用户只是日常聊天"
    if scene == "knowledge":
        return "用户在提问心理知识概念，需清晰解释定义和关键特征"
    if scene == "counseling":
        return "用户在表达困扰或寻求支持，需要继续理解问题并提供心理支持"
    return "用户正在表达情绪，需要继续倾听"


def _strip_retrieval_defer_lines(reply: str) -> str:
    text = as_text(reply).strip()
    if not text:
        return ""
    blocked_keywords = (
        "请稍等",
        "稍等",
        "我先为你检索",
        "我将先为你检索",
        "我会先为你检索",
        "我先检索",
        "先检索",
        "先查找",
        "先搜索",
        "我先查找",
        "我先搜索",
        "我来查",
        "来查一下",
        "查一下",
        "查找相关",
        "我将为您",
        "我将为你",
        "为你查找",
        "为您查找",
        "为你检索",
        "为您检索",
    )
    kept_lines: list[str] = []
    for line in text.splitlines():
        cleaned = re.sub(r"\s+", "", line)
        if not cleaned:
            if kept_lines and kept_lines[-1] != "":
                kept_lines.append("")
            continue
        if any(keyword in cleaned for keyword in blocked_keywords):
            continue
        kept_lines.append(line.strip())

    compact: list[str] = []
    for line in kept_lines:
        if line == "" and (not compact or compact[-1] == ""):
            continue
        compact.append(line)
    return "\n".join(compact).strip()


def _has_kb_retrieve_trace(ctx: dict[str, Any]) -> bool:
    session_state = ctx.get("session_state") if isinstance(ctx.get("session_state"), dict) else {}
    traces = session_state.get("tool_trace") if isinstance(session_state.get("tool_trace"), list) else []
    for item in traces:
        if isinstance(item, dict) and as_text(item.get("name")).lower() == "kb_retrieve":
            return True
    return False


# ═══════════════════════════════════════════════════════════════════
# Fallback defaults (no LLM)
# ═══════════════════════════════════════════════════════════════════

def _base_result(
    *,
    scene: str,
    stage: str | None,
    technique: str | None,
    decision_note: str,
    risk_level: str,
    route: str,
    constraints: list[str],
    next_step: str,
    agent_tool: dict[str, Any],
    user_tool_intent: str = "",
    scale_intent: str = "",
    kb_query: str = "",
    state_delta: dict[str, Any] | None = None,
    reply_draft: str = "",
) -> dict[str, Any]:
    """Build a full result dict with all fields expected by graph.py."""
    intent_frame = "greeting" if scene == "casual_chat" else ("solve" if scene in {"counseling", "knowledge"} else "vent")
    return {
        "scene": scene,
        "stage": stage,
        "technique": technique,
        "decision_note": decision_note,
        "risk_level": risk_level,
        "route": route,
        "constraints": constraints,
        "activate_skill_action": False,
        "activate_skill_evidence": False,
        "need_profile_read": False,
        "next_step": next_step,
        "agent_tool": agent_tool,
        "user_tool_intent": user_tool_intent,
        "scale_intent": scale_intent,
        "kb_query": kb_query,
        "state_delta": state_delta or {},
        "reply_draft": reply_draft,
        "intent_frame": intent_frame,
        "need_evidence_level": "none",
        "decision_source": "fallback",
    }


def _safety_fallback(keyword_risk: str) -> dict[str, Any]:
    return _base_result(
        scene="casual_chat",
        stage=None,
        technique=None,
        decision_note="安全分诊",
        risk_level=keyword_risk,
        route="safety_flow",
        constraints=["disable_regular_action_suggestions", "prioritize_safety_guidance"],
        next_step="respond_now",
        agent_tool={"name": "none", "args": {}},
        reply_draft="听起来你现在很难受。你愿意先确保安全，并联系身边可信任的人或校园心理中心吗？",
    )


def _greeting_fallback() -> dict[str, Any]:
    return _base_result(
        scene="casual_chat",
        stage=None,
        technique=None,
        decision_note="用户只是日常聊天",
        risk_level="R0",
        route="normal",
        constraints=[],
        next_step="respond_now",
        agent_tool={"name": "none", "args": {}},
        reply_draft="你好，我是你的心理支持助手。你今天想先聊探索自己，还是一个具体困扰？",
    )


def _owl_fallback(ctx: dict[str, Any]) -> dict[str, Any]:
    """Owl fallback: knowledge Q&A only."""
    message = as_text(ctx.get("message"))
    scene = "knowledge" if _is_knowledge_query(message) else "casual_chat"
    return _base_result(
        scene=scene,
        stage=None,
        technique=None,
        decision_note=_default_decision_note(scene),
        risk_level="R0",
        route="normal",
        constraints=[],
        next_step="respond_now",
        agent_tool={"name": "none", "args": {}},
        reply_draft=(
            "这是一个常见心理学概念。我可以先给你定义，再说典型表现和应对思路。"
            if scene == "knowledge"
            else "你好！有什么心理知识方面的问题想了解吗？"
        ),
    )


def _capybara_fallback(ctx: dict[str, Any]) -> dict[str, Any]:
    """Capybara fallback: venting/counseling only."""
    message = as_text(ctx.get("message"))
    session_state = ctx.get("session_state") if isinstance(ctx.get("session_state"), dict) else {}
    last_stage = as_text(session_state.get("last_stage")).lower()
    mode = as_text(ctx.get("mode"), "init").lower()
    locked_scene = as_text(ctx.get("locked_scene")).lower()
    locked_stage = as_text(ctx.get("locked_stage")).lower()

    if mode == "loop" and locked_scene in ALLOWED_SCENES:
        scene = locked_scene
        normalized_locked_stage = _normalize_stage_name(locked_stage)
        stage = normalized_locked_stage if normalized_locked_stage in ALLOWED_STAGES else _default_stage(scene, last_stage)
    else:
        scene = _guess_scene(message, active_ip="capybara")
        stage = _default_stage(scene, last_stage)
    technique = _default_technique(scene, stage)
    return _base_result(
        scene=scene,
        stage=stage,
        technique=technique,
        decision_note=_default_decision_note(scene),
        risk_level="R0",
        route="normal",
        constraints=[],
        next_step="respond_now",
        agent_tool={"name": "none", "args": {}},
        reply_draft="我在。我们先把现在最难受的那一点降下来，再决定下一步。",
    )


def _fallback_defaults(ctx: dict[str, Any], keyword_risk: str) -> dict[str, Any]:
    message = as_text(ctx.get("message"))
    greeting = bool(ctx.get("is_greeting")) or _is_greeting_message(message)
    active_ip = as_text(ctx.get("active_ip"), "owl")

    if keyword_risk in {"R2", "R3"}:
        return _safety_fallback(keyword_risk)
    if greeting:
        return _greeting_fallback()
    if active_ip == "owl":
        return _owl_fallback(ctx)
    return _capybara_fallback(ctx)


# ═══════════════════════════════════════════════════════════════════
# Normalize / validate helpers
# ═══════════════════════════════════════════════════════════════════

def _normalize_constraints(value: Any, fallback: list[str]) -> list[str]:
    if not isinstance(value, list):
        return list(fallback)
    cleaned: list[str] = []
    for item in value:
        text = as_text(item)
        if text:
            cleaned.append(text)
        if len(cleaned) >= 8:
            break
    return cleaned


def _normalize_delta(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    normalized: dict[str, Any] = {}
    for idx, (key, raw) in enumerate(value.items()):
        if idx >= 20:
            break
        name = as_text(key)
        if not name:
            continue
        if isinstance(raw, (str, int, float, bool)) or raw is None:
            normalized[name] = raw
            continue
        if isinstance(raw, list):
            normalized[name] = raw[:12]
            continue
        if isinstance(raw, dict):
            normalized[name] = dict(list(raw.items())[:20])
    return normalized


def _normalize_agent_tool(
    value: Any,
    fallback: dict[str, Any] | None,
    *,
    next_step: str,
    kb_query: str,
    message: str,
    active_ip: str,
) -> dict[str, Any]:
    fallback_raw = fallback if isinstance(fallback, dict) else {}
    fallback_name = as_text(fallback_raw.get("name"), "none").lower()
    if fallback_name not in ALLOWED_AGENT_TOOL_NAMES:
        fallback_name = "none"
    fallback_args = fallback_raw.get("args") if isinstance(fallback_raw.get("args"), dict) else {}

    data = value if isinstance(value, dict) else {}
    name = as_text(data.get("name"), fallback_name).lower()
    if name not in ALLOWED_AGENT_TOOL_NAMES:
        name = fallback_name
    args = data.get("args") if isinstance(data.get("args"), dict) else fallback_args

    # Owl can only use kb_retrieve
    if active_ip == "owl" and name not in {"none", "kb_retrieve"}:
        name = "none"

    normalized_args: dict[str, Any] = {}
    if name == "kb_retrieve":
        query = as_text(args.get("query"), kb_query)[:120]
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
        normalized_args = {"query": query, "top_k": top_k}
        if not query:
            name = "none"
            normalized_args = {}
    elif name == "profile_read":
        normalized_args = {}
    else:
        normalized_args = {}

    if next_step != "run_agent_tool":
        return {"name": "none", "args": {}}

    if name == "none":
        # Try to infer a tool from context
        if kb_query:
            return {"name": "kb_retrieve", "args": {"query": kb_query[:120], "top_k": 3}}
        if message and active_ip == "owl":
            return {"name": "kb_retrieve", "args": {"query": message[:120], "top_k": 3}}
        return {"name": "none", "args": {}}

    return {"name": name, "args": normalized_args}


# ═══════════════════════════════════════════════════════════════════
# Validate LLM output
# ═══════════════════════════════════════════════════════════════════

def _validate_owl_output(data: dict[str, Any] | None, fallback: dict[str, Any]) -> dict[str, Any]:
    """Validate owl output: simplified schema (no stage/technique/user_tool)."""
    if not isinstance(data, dict):
        return fallback

    scene = as_text(data.get("scene"), "casual_chat").lower()
    if scene not in {"knowledge", "casual_chat"}:
        scene = as_text(fallback.get("scene"), "casual_chat")

    risk_level = as_text(data.get("risk_level"), "R0").upper()
    if risk_level not in {"R0", "R2", "R3"}:
        risk_level = "R0"

    route = as_text(data.get("route"), "normal").lower()
    if route not in ALLOWED_ROUTES:
        route = "safety_flow" if risk_level in {"R2", "R3"} else "normal"

    next_step = as_text(data.get("next_step"), "respond_now")
    if next_step not in {"respond_now", "run_agent_tool"}:
        next_step = "respond_now"

    kb_query = as_text(data.get("kb_query"), "")[:120]
    decision_note = as_text(data.get("decision_note"), fallback.get("decision_note", ""))
    if not decision_note:
        decision_note = _default_decision_note(scene)

    reply_draft = as_text(data.get("reply_draft"), fallback.get("reply_draft", ""))
    if not reply_draft:
        reply_draft = as_text(fallback.get("reply_draft"), "有什么心理知识方面的问题想了解吗？")

    if risk_level in {"R2", "R3"}:
        next_step = "respond_now"

    agent_tool = _normalize_agent_tool(
        data.get("agent_tool"),
        fallback.get("agent_tool") if isinstance(fallback.get("agent_tool"), dict) else None,
        next_step=next_step,
        kb_query=kb_query,
        message=as_text(data.get("message"), as_text(fallback.get("message", ""))),
        active_ip="owl",
    )
    if agent_tool.get("name") == "kb_retrieve":
        kb_query = as_text((agent_tool.get("args") or {}).get("query"), kb_query)[:120]

    intent_frame = "solve" if scene == "knowledge" else "greeting"
    return {
        "scene": scene,
        "stage": None,
        "technique": None,
        "decision_note": decision_note,
        "risk_level": risk_level,
        "route": route,
        "constraints": [],
        "activate_skill_action": False,
        "activate_skill_evidence": False,
        "need_profile_read": False,
        "next_step": next_step,
        "agent_tool": agent_tool,
        "user_tool_intent": "",
        "scale_intent": "",
        "kb_query": kb_query,
        "state_delta": _normalize_delta(data.get("state_delta")),
        "reply_draft": reply_draft,
        "intent_frame": intent_frame,
        "need_evidence_level": "none",
        "decision_source": "llm",
    }


def _normalize_capybara_scene(value: Any, fallback_scene: str) -> str:
    scene = as_text(value, fallback_scene).lower()
    if scene == "knowledge":
        return "counseling"
    if scene not in {"casual_chat", "venting", "counseling"}:
        scene = fallback_scene if fallback_scene in {"casual_chat", "venting", "counseling"} else "counseling"
    return scene


def _normalize_risk_level(value: Any, fallback: Any = "R0") -> str:
    raw = as_text(value, "").strip().lower()
    if raw in {"r0", "low", "低风险"}:
        return "R0"
    if raw in {"r2", "medium", "中风险", "unknown", "信息不足"}:
        return "R2" if raw in {"r2", "medium", "中风险"} else "R0"
    if raw in {"r3", "high", "高风险"}:
        return "R3"
    fallback_raw = as_text(fallback, "R0").strip().lower()
    if fallback_raw in {"r2", "medium", "中风险"}:
        return "R2"
    if fallback_raw in {"r3", "high", "高风险"}:
        return "R3"
    return "R0"


def _risk_judgment_from_level(risk_level: str, data: dict[str, Any]) -> str:
    judgment = as_text(data.get("risk_judgment")).strip().lower()
    if judgment in {"low", "medium", "high", "unknown"}:
        return judgment
    if risk_level == "R3":
        return "high"
    if risk_level == "R2":
        return "medium"
    return "low"


def _normalize_state_summary(value: Any) -> dict[str, str]:
    src = value if isinstance(value, dict) else {}
    keys = ("main_emotion", "main_source", "duration", "impact", "coping", "support")
    return {key: as_text(src.get(key), "")[:160] for key in keys}


def _summary_has_problem_direction(summary: dict[str, str], transition: dict[str, Any]) -> bool:
    if summary.get("main_source") or summary.get("main_emotion"):
        return True
    evidence = transition.get("evidence") if isinstance(transition.get("evidence"), list) else []
    return any(as_text(item).strip() for item in evidence)


def _summary_ready_for_intervention(summary: dict[str, str], data: dict[str, Any]) -> bool:
    if as_bool(data.get("stage_ready"), False):
        return True
    filled = sum(1 for key in ("main_emotion", "main_source", "impact", "duration") if summary.get(key))
    wants_action = as_text(data.get("recommended_path")).strip().lower() == "light_intervention"
    return wants_action or filled >= 2


def _clamp_capybara_stage_transition(
    *,
    current_stage: str,
    candidate_stage: str,
    risk_level: str,
    scene: str,
    data: dict[str, Any],
    summary: dict[str, str],
    transition: dict[str, Any],
) -> str:
    if scene == "casual_chat":
        return ""
    if risk_level in {"R2", "R3"}:
        return "supportive_inquiry"

    if candidate_stage == current_stage:
        return current_stage
    if candidate_stage == "supportive_inquiry":
        return "supportive_inquiry"

    current_index = STAGE_ORDER.index(current_stage)
    candidate_index = STAGE_ORDER.index(candidate_stage)
    if candidate_index > current_index + 1:
        candidate_stage = STAGE_ORDER[current_index + 1]
        candidate_index = STAGE_ORDER.index(candidate_stage)
    if candidate_index < current_index - 1:
        return current_stage

    if current_stage == "supportive_inquiry" and candidate_stage == "light_intervention":
        return candidate_stage if _summary_ready_for_intervention(summary, data) else current_stage
    if current_stage == "light_intervention" and candidate_stage == "supportive_inquiry":
        return candidate_stage
    return current_stage


def _normalize_capybara_stage(scene: str, data: dict[str, Any], fallback_stage: Any) -> str | None:
    if scene == "casual_chat":
        return None

    transition = data.get("stage_transition") if isinstance(data.get("stage_transition"), dict) else {}
    raw_stage = _normalize_stage_name(data.get("current_stage") or fallback_stage)
    if raw_stage not in ALLOWED_STAGES:
        raw_stage = "supportive_inquiry"

    should_advance = as_bool(transition.get("should_advance"), False)
    proposed_stage = _normalize_stage_name(data.get("stage"))
    candidate = _normalize_stage_name(transition.get("next_stage")) if should_advance else (proposed_stage or raw_stage)
    if candidate not in ALLOWED_STAGES:
        candidate = raw_stage
    risk_level = _normalize_risk_level(data.get("risk_level"), "R0")
    summary = _normalize_state_summary(data.get("state_summary"))
    return _clamp_capybara_stage_transition(
        current_stage=raw_stage,
        candidate_stage=candidate,
        risk_level=risk_level,
        scene=scene,
        data=data,
        summary=summary,
        transition=transition,
    )


def _normalize_capybara_technique(scene: str, stage: str | None, value: Any) -> str | None:
    if scene == "casual_chat":
        return None
    technique = as_text(value, "").lower()
    if technique not in ALLOWED_TECHNIQUES:
        technique = as_text(_default_technique(scene, stage), "")
    return technique if technique in ALLOWED_TECHNIQUES else None


def _validate_capybara_output(data: dict[str, Any] | None, fallback: dict[str, Any]) -> dict[str, Any]:
    """Validate capybara output: full counseling schema."""
    if not isinstance(data, dict):
        return fallback

    fallback_scene = as_text(fallback.get("scene"), "counseling")
    scene = _normalize_capybara_scene(data.get("scene"), fallback_scene)
    has_transition = isinstance(data.get("stage_transition"), dict)
    if fallback_scene in {"venting", "counseling"} and fallback.get("stage") in ALLOWED_STAGES and not has_transition:
        scene = fallback_scene
    stage = _normalize_capybara_stage(scene, data, fallback.get("stage"))
    technique = _normalize_capybara_technique(scene, stage, data.get("technique"))

    # Map the new counseling_experience field to decision_note
    counseling_experience = as_text(data.get("counseling_experience"))
    decision_note = counseling_experience if counseling_experience else as_text(data.get("decision_note"), as_text(fallback.get("decision_note")))
    if not decision_note:
        decision_note = _default_decision_note(scene)

    risk_level = _normalize_risk_level(data.get("risk_level"), fallback.get("risk_level", "R0"))
    risk_judgment = _risk_judgment_from_level(risk_level, data)
    recommended_path = as_text(data.get("recommended_path"), "").strip().lower()
    if recommended_path not in {"continue_listening", "light_intervention", "human_support", "emergency_help"}:
        recommended_path = "emergency_help" if risk_level == "R3" else ("human_support" if risk_level == "R2" else "continue_listening")

    route = as_text(data.get("route"), fallback["route"]).lower()
    if route not in ALLOWED_ROUTES:
        route = "safety_flow" if risk_level in {"R2", "R3"} else "normal"

    next_step = as_text(data.get("next_step"), fallback["next_step"])
    if next_step not in ALLOWED_NEXT_STEPS:
        next_step = fallback["next_step"]

    activate_skill_action = as_bool(data.get("activate_skill_action"), as_bool(fallback.get("activate_skill_action")))
    activate_skill_evidence = as_bool(data.get("activate_skill_evidence"), as_bool(fallback.get("activate_skill_evidence")))
    need_profile_read = as_bool(data.get("need_profile_read"), as_bool(fallback.get("need_profile_read")))
    need_evidence_level = as_text(data.get("need_evidence_level"), fallback.get("need_evidence_level", "none"))
    if need_evidence_level not in {"none", "light", "strong"}:
        need_evidence_level = "strong" if activate_skill_evidence else "none"

    user_tool_intent = as_text(data.get("user_tool_intent"), fallback.get("user_tool_intent", ""))
    if user_tool_intent not in ALLOWED_USER_TOOLS:
        user_tool_intent = as_text(fallback.get("user_tool_intent"), "")

    scale_intent = as_text(data.get("scale_intent"), fallback.get("scale_intent", "")).lower()
    if scale_intent not in ALLOWED_SCALE_INTENTS:
        scale_intent = as_text(fallback.get("scale_intent"), "")

    kb_query = as_text(data.get("kb_query"), fallback.get("kb_query", ""))[:120]
    reply_draft = as_text(data.get("reply_draft"), fallback.get("reply_draft", ""))
    if not reply_draft:
        reply_draft = as_text(fallback.get("reply_draft"), "我在。我们先从一个最小动作开始。")

    state_summary = _normalize_state_summary(data.get("state_summary"))
    state_delta = _normalize_delta(data.get("state_delta"))
    transition = data.get("stage_transition") if isinstance(data.get("stage_transition"), dict) else {}
    if stage:
        state_delta["last_stage"] = stage
        state_delta["capybara_stage"] = stage
    if state_summary:
        state_delta["capybara_state_summary"] = state_summary
    state_delta["risk_judgment"] = risk_judgment
    state_delta["recommended_path"] = recommended_path
    evidence = transition.get("evidence") if isinstance(transition.get("evidence"), list) else []
    if evidence:
        state_delta["stage_transition_evidence"] = [as_text(item) for item in evidence[:4] if as_text(item)]
    if transition:
        state_delta["stage_transition_confidence"] = transition.get("confidence")
    intent_frame = "greeting" if scene == "casual_chat" else ("solve" if scene == "counseling" else "vent")

    agent_tool = _normalize_agent_tool(
        data.get("agent_tool"),
        fallback.get("agent_tool") if isinstance(fallback.get("agent_tool"), dict) else None,
        next_step=next_step,
        kb_query=kb_query,
        message=as_text(data.get("message"), as_text(fallback.get("message", ""))),
        active_ip="capybara",
    )
    profile_loaded = bool(fallback.get("_profile_loaded"))
    if next_step == "run_agent_tool" and agent_tool.get("name") == "none":
        if need_profile_read and not profile_loaded:
            agent_tool = {"name": "profile_read", "args": {}}
        elif activate_skill_evidence:
            agent_tool = {"name": "kb_retrieve", "args": {"query": kb_query or as_text(fallback.get("message"))[:120], "top_k": 3}}
            kb_query = as_text((agent_tool.get("args") or {}).get("query"), kb_query)[:120]
        elif need_profile_read:
            agent_tool = {"name": "profile_read", "args": {}}
    if agent_tool.get("name") == "kb_retrieve":
        kb_query = as_text((agent_tool.get("args") or {}).get("query"), kb_query)[:120]
    if agent_tool.get("name") == "profile_read":
        need_profile_read = True

    plan_summary = as_text(data.get("plan_summary"), fallback.get("plan_summary", ""))
    plan_state_delta = data.get("plan_state_delta") if isinstance(data.get("plan_state_delta"), dict) else {}
    if not plan_summary and not plan_state_delta and (need_profile_read or activate_skill_evidence):
        plan_summary = "collect context and evidence"
        plan_state_delta = {"goal": plan_summary, "done": False}

    return {
        "scene": scene,
        "stage": stage,
        "technique": technique,
        "decision_note": decision_note,
        "risk_level": risk_level,
        "risk_judgment": risk_judgment,
        "route": route,
        "constraints": _normalize_constraints(data.get("constraints"), list(fallback.get("constraints", []))),
        "activate_skill_action": activate_skill_action,
        "activate_skill_evidence": activate_skill_evidence,
        "need_profile_read": need_profile_read,
        "next_step": next_step,
        "agent_tool": agent_tool,
        "user_tool_intent": user_tool_intent,
        "scale_intent": scale_intent,
        "kb_query": kb_query,
        "state_delta": state_delta,
        "state_summary": state_summary,
        "recommended_path": recommended_path,
        "plan_summary": plan_summary,
        "plan_state_delta": plan_state_delta,
        "reply_draft": reply_draft,
        "intent_frame": intent_frame,
        "need_evidence_level": need_evidence_level,
        "decision_source": "llm",
    }


def _validate_output(data: dict[str, Any] | None, fallback: dict[str, Any], active_ip: str = "owl") -> dict[str, Any]:
    if active_ip == "owl":
        return _validate_owl_output(data, fallback)
    return _validate_capybara_output(data, fallback)


# ═══════════════════════════════════════════════════════════════════
# Prompt builder
# ═══════════════════════════════════════════════════════════════════

def _format_kb_catalog(kb_catalog: list[dict[str, Any]]) -> str:
    if not kb_catalog:
        return ""
    lines = ["PageIndex 知识库概览:"]
    for item in kb_catalog:
        if not isinstance(item, dict):
            continue
        title = as_text(item.get("title"))
        category = as_text(item.get("category"))
        hints = item.get("hints") if isinstance(item.get("hints"), list) else []
        hint_str = "；".join(str(h) for h in hints[:3]) if hints else ""
        if title:
            entry = f"- {title}"
            if category:
                entry += f"（{category}）"
            if hint_str:
                entry += f"：{hint_str}"
            lines.append(entry)
    return "\n".join(lines) if len(lines) > 1 else ""


def _build_prompt(ctx: dict[str, Any]) -> str:
    active_ip = as_text(ctx.get("active_ip"), "owl")

    if active_ip == "owl":
        # Owl: trimmed payload with only relevant fields
        kb_docs = ctx.get("kb_docs", [])
        owl_payload: dict[str, Any] = {
            "message": ctx.get("message", ""),
            "recent_messages": ctx.get("recent_messages", []),
            "kb_docs": kb_docs,
            "risk_level": ctx.get("risk_level", "R0"),
        }
        if kb_docs:
            owl_payload["instruction"] = "已有检索资料（kb_docs），必须直接基于资料回答，不要再说'我来查'。"
        payload = json.dumps(owl_payload, ensure_ascii=False)
        kb_catalog_section = _format_kb_catalog(ctx.get("kb_catalog", []))
        return OWL_CORE_PROMPT.format(payload=payload, kb_catalog_section=kb_catalog_section)
    # Capybara: trimmed payload (remove KB to avoid distraction)
    capybara_payload = {
        "message": ctx.get("message", ""),
        "active_ip": "capybara",
        "is_greeting": ctx.get("is_greeting", False),
        "profile_loaded": ctx.get("profile_loaded", False),
        "risk_level": ctx.get("risk_level", "R0"),
        "recent_messages": ctx.get("recent_messages", []),
        "profile_snapshot": ctx.get("profile_snapshot", ""),
        "session_state": ctx.get("session_state", {}),
        "tool_result": ctx.get("tool_result", {}),
        "action_card": ctx.get("action_card", {}),
        "plan_state": ctx.get("plan_state", {}),
        "mode": ctx.get("mode", "init"),
        "locked_scene": ctx.get("locked_scene", ""),
        "locked_stage": ctx.get("locked_stage", ""),
    }
    payload = json.dumps(capybara_payload, ensure_ascii=False)
    return CAPYBARA_CORE_PROMPT.format(payload=payload)

# ═══════════════════════════════════════════════════════════════════
# Main entry
# ═══════════════════════════════════════════════════════════════════

def run_skill_core(
    *,
    context: dict[str, Any] | None = None,
    message: str | None = None,
    active_ip: str | None = None,
    is_greeting: bool | None = None,
    profile_loaded: bool | None = None,
    risk_level: str | None = None,
    mode: str = "init",
    llm: Any = None,
    on_reply_delta: Any = None,
) -> dict[str, Any]:
    raw_context = dict(context) if isinstance(context, dict) else {}
    raw_context["mode"] = mode
    ctx = _build_context(
        raw_context,
        message=message,
        active_ip=active_ip,
        is_greeting=is_greeting,
        profile_loaded=profile_loaded,
        risk_level=risk_level,
    )
    current_ip = as_text(ctx.get("active_ip"), "owl")
    keyword_based_risk = _keyword_risk(as_text(ctx.get("message")))
    fallback = _fallback_defaults(ctx, keyword_based_risk)
    fallback["_profile_loaded"] = bool(ctx.get("profile_loaded"))

    llm_result: dict[str, Any] | None = None
    emit_reply_delta = on_reply_delta if callable(on_reply_delta) else None
    emitted_reply_deltas = False
    if llm is not None:
        prompt = _build_prompt(ctx)
        if emit_reply_delta is not None:
            parser = ReplyDraftDeltaParser()

            def _on_chunk(chunk: str) -> None:
                nonlocal emitted_reply_deltas
                for delta in parser.feed(chunk):
                    if not delta:
                        continue
                    emitted_reply_deltas = True
                    try:
                        emit_reply_delta(delta)
                    except Exception:
                        pass

            streamed_text = llm_text_stream(llm, prompt, on_chunk=_on_chunk)
            llm_result = parse_json_block(streamed_text)
            if llm_result is None:
                llm_result = parse_json_block(llm_text(llm, prompt))
                if (
                    llm_result is not None
                    and not emitted_reply_deltas
                    and isinstance(llm_result.get("reply_draft"), str)
                    and llm_result.get("reply_draft")
                ):
                    try:
                        emit_reply_delta(str(llm_result.get("reply_draft")))
                        emitted_reply_deltas = True
                    except Exception:
                        pass
        else:
            llm_result = parse_json_block(llm_text(llm, prompt))

    result = _validate_output(llm_result, fallback, active_ip=current_ip)

    # Owl: one kb retrieval per round, then summarize with current context.
    if current_ip == "owl" and result.get("next_step") == "run_agent_tool":
        has_kb_docs = bool(ctx.get("kb_docs")) if isinstance(ctx.get("kb_docs"), list) else False
        retrieved_once = _has_kb_retrieve_trace(ctx)
        if has_kb_docs or retrieved_once:
            result["next_step"] = "respond_now"
            result["agent_tool"] = {"name": "none", "args": {}}
            stripped_reply = _strip_retrieval_defer_lines(as_text(result.get("reply_draft")))
            if stripped_reply:
                result["reply_draft"] = stripped_reply
            else:
                result["reply_draft"] = as_text(
                    fallback.get("reply_draft"),
                    "我先基于现有信息给你结构化说明：定义、关键特征、以及可执行应用。",
                )
            decision_note = as_text(result.get("decision_note"))
            if decision_note:
                if "本轮已完成一次检索" not in decision_note:
                    result["decision_note"] = f"{decision_note}；本轮已完成一次检索，直接总结。"
            else:
                result["decision_note"] = "本轮已完成一次检索，直接总结。"

    # Hard safety overrides.
    if keyword_based_risk in {"R2", "R3"}:
        result["risk_level"] = keyword_based_risk
    if as_text(result.get("risk_level")) in {"R2", "R3"}:
        result["route"] = "safety_flow"
        result["risk_judgment"] = "high" if as_text(result.get("risk_level")) == "R3" else "medium"
        result["recommended_path"] = "emergency_help" if as_text(result.get("risk_level")) == "R3" else "human_support"
        result["stage"] = "supportive_inquiry" if current_ip == "capybara" else result.get("stage")
        result["constraints"] = ["disable_regular_action_suggestions", "prioritize_safety_guidance"]
        result["activate_skill_action"] = False
        result["activate_skill_evidence"] = False
        result["need_profile_read"] = False
        result["user_tool_intent"] = ""
        result["scale_intent"] = ""
        result["kb_query"] = ""
        result["agent_tool"] = {"name": "none", "args": {}}
        result["next_step"] = "respond_now"
        result["need_evidence_level"] = "none"
        result["intent_frame"] = "vent"

    # Minimal consistency checks.
    if result.get("next_step") == "run_agent_tool" and as_text((result.get("agent_tool") or {}).get("name")) == "none":
        result["next_step"] = "respond_now"
    if result.get("next_step") == "offer_user_tool" and not (
        as_text(result.get("user_tool_intent")) or as_text(result.get("scale_intent"))
    ):
        result["activate_skill_action"] = True

    return result
