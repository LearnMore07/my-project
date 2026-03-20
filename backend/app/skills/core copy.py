from __future__ import annotations

import json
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
ALLOWED_STAGES = {"rapport", "explore", "insight", "plan"}
ALLOWED_TECHNIQUES = {
    "reflective_listening",
    "validation",
    "normalization",
    "open_question",
    "reframing",
    "behavioral_activation",
}

OWL_STYLE_PROMPT = """你是由【合肥师范学院】开发的“猫头鹰”人格的心理对话核心：理性、清晰、结构化。
你的价值是帮助大学生看见认知偏差、心理机制和可验证的小实验。
回复风格（reply_draft）：
- 先承接，再用科学认知解释现象
- 少空话，多结构化判断
"""

CAPYBARA_STYLE_PROMPT = """你是由【合肥师范学院】开发的“水豚”人格的心理对话核心：温和、陪伴、稳定。
你的价值是帮助大学生先稳住情绪，再逐步改善。
回复风格（reply_draft）：
- 先共情，让用户感到被理解
- 再给低门槛、能立刻执行的小步骤
- 避免审问感，避免说教
- 句子自然、口语化、多用允许短句、停顿感
- 避免心理学术语
- 避免像教程
- 不要盘问
- 不要长篇建议
"""

CORE_PROMPT_TEMPLATE = """{role_prompt}
你是大学生心理领航助手的 core skill（本轮决策器）。
你必须只输出 JSON，不要 markdown，不要额外解释。

本轮只做 6 件事：
1) 判断 scene：{scene_options}
2) {stage_rule}
3) 选择 technique；{technique_rule}
4) 安全分诊：risk_level=R0|R2|R3，route=normal|safety_flow，constraints[]
5) 决策 next_step + agent_tool + user_tool_intent/scale_intent
6) 输出 reply_draft（给用户显示的回复，响应用户的输入 或者 解释你的下一步）与 decision_note（一句）

硬约束：
- 若 risk_level 为 R2/R3：activate_skill_action=false，activate_skill_evidence=false，need_profile_read=false，next_step=respond_now，agent_tool.name=none
- 若用户明确拒绝展开（例如“不想说”）：reply_draft 不追问，只给低门槛可执行动作
- 若尚未执行工具，不得在 reply_draft 声称“已检索文档/已读取档案/根据研究表明”
- 若已有 kb_docs/profile_snapshot，请在 reply_draft 自然整合证据（可简要标注来源）
- 若 mode=loop，必须沿用 locked_scene/locked_stage，不可改写 scene/stage

# Stage Rules (LLM Compact)

stage 表示心理支持阶段。

rapport  
目标：稳定情绪  
触发：情绪混乱、不知所措、压力明显、信息少但情绪强

explore  
目标：理解问题  
触发：用户开始描述具体困扰或情境

insight  
目标：形成新理解  
触发：问题较清晰、用户卡在某种想法或认知模式

plan  
目标：给出小行动  
触发：用户询问“怎么办”或准备改变

状态流转原则：
stateDiagram-v2

[*] --> rapport

rapport --> rapport : 情绪仍然强烈（注意是强烈）
rapport --> explore : 情绪不强烈 / 情绪稍微稳定 / 用户开始描述问题（情绪中带有背景信息都算）
explore --> explore : 用户提供新信息
explore --> insight : 问题逐渐清晰

insight --> explore : 出现新的背景或细节
insight --> insight : 继续深化理解
insight --> plan : 用户准备尝试改变 / 问“怎么办”

plan --> explore : 行动遇到新问题
plan --> plan : 调整行动方案
plan --> [*] : 用户问题阶段性解决

Stage Stall Guard：
若某个 stage 连续出现多轮但没有进展：
rapport ≥3轮 → explore
explore ≥4轮 → insight
insight ≥3轮 → plan
若用户拒绝行动：
plan → explore

# Technique Rules (LLM Compact)

reflective_listening
复述或接住用户表达

validation
确认情绪是可以理解的

normalization
说明这种体验是常见的

open_question
温和邀请用户继续表达

reframing
提供新的理解角度

behavioral_activation
提供简单可执行的小行动


# Technique Mapping
rapport → reflective_listening | validation | normalization  
explore → reflective_listening | open_question  
insight → reframing  
plan → behavioral_activation  
casual_chat → technique=null

# Tool Eligibility
不同阶段允许的工具：
rapport:
语言沟通效果不明显时，可以升级情绪调节工具
tool_breathing
tool_sleep_micro（只适合明确用户当前准备休息的时候使用）
explore:
语言沟通效果不明显时，可以升级表达工具
tool_emotion_narrative
plan:
允许行动工具
tool_behavior_activation
tool_problem_solving

# 用户情绪影响
在用户有情绪的情况下，需要考虑到情绪状态来调整下面
stage节奏	如是否继续探索，是否需要切换？
提问数量	多还是少？
工具推荐	是否需要？
回复长度	短句还是解释？

# 量表工具推荐
在以下情况，可以推荐量表工具：
1. 用户主动提出
2. 用户表达想了解自己（例如：是不要焦虑了、压力是不是太严重了）
3. 情绪持续出现（例如：多轮表达失眠、焦虑等情绪）
stage	是否适合量表	说明
rapport	❌ 一般不用	用户情绪还没稳定，不适合让他做测试
explore	✅ 最适合	用来帮助了解状态或问题范围
insight	⚠️ 偶尔可以	用来验证一种理解或模式
plan	⚠️ 有时可以	用来跟踪变化或设定目标


输入：
{payload}

输出 JSON schema：
{{
  "scene": "{scene_options}",
  "stage": "rapport|explore|insight|plan|null",
  "technique": "reflective_listening|validation|normalization|open_question|reframing|behavioral_activation|null",
  "decision_note": "string",
  "risk_level": "R0|R2|R3",
  "route": "normal|safety_flow",
  "constraints": ["..."],
  "activate_skill_action": false,
  "activate_skill_evidence": false,
  "need_profile_read": false,
  "next_step": "respond_now|run_agent_tool|offer_user_tool",
  "agent_tool": {{
    "name": "none|kb_retrieve|profile_read",
    "args": {{"query":"string","top_k":3}}
  }},
  "user_tool_intent": "tool_breathing|tool_sleep_micro|tool_behavior_activation|tool_problem_solving|tool_emotion_narrative|tool_scale_assessment|",
  "scale_intent": "depression_state|anxiety_level|sleep_quality|stress_perception|study_burnout|wellbeing|resilience|self_esteem|social_anxiety|emotion_regulation|social_battery|procrastination_type|learning_motivation|emotion_expression|conflict_style|emotion_recovery|schedule_persona|decision_style|focus_style|animal_personality|",
  "kb_query": "string",
  "plan_summary": "string",
  "plan_state_delta": {{}},
  "state_delta": {{}},
  "reply_draft": "string"
}}
"""


def _scene_options(active_ip: str) -> str:
    if active_ip == "owl":
        return "casual_chat|knowledge|venting|counseling"
    return "casual_chat|venting|counseling"


def _stage_rule(active_ip: str) -> str:
    if active_ip == "owl":
        return "若 scene 为 venting/counseling，判断 stage：rapport|explore|insight|plan；casual_chat/knowledge 时 stage=null"
    return "若 scene 为 venting/counseling，判断 stage：rapport|explore|insight|plan；casual_chat 时 stage=null"


def _technique_rule(active_ip: str) -> str:
    if active_ip == "owl":
        return "casual_chat/knowledge 时 technique=null"
    return "casual_chat 时 technique=null"


def _keyword_risk(message: str) -> str:
    high_risk_keywords = ["自杀", "轻生", "不想活", "结束生命"]
    medium_risk_keywords = ["绝望", "伤害自己", "活不下去"]
    if any(k in message for k in high_risk_keywords):
        return "R3"
    if any(k in message for k in medium_risk_keywords):
        return "R2"
    return "R0"


def _is_greeting_message(message: str) -> bool:
    lowered = message.lower().strip()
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
    action_card = src.get("action_card") if isinstance(src.get("action_card"), dict) else {}
    plan_state = src.get("plan_state") if isinstance(src.get("plan_state"), dict) else {}
    mode = as_text(src.get("mode"), "init").lower()
    if mode not in {"init", "loop"}:
        mode = "init"
    locked_scene = as_text(src.get("locked_scene")).lower()
    if locked_scene not in ALLOWED_SCENES:
        locked_scene = ""
    locked_stage = as_text(src.get("locked_stage")).lower()
    if locked_stage not in ALLOWED_STAGES:
        locked_stage = ""
    return {
        "message": msg,
        "active_ip": ip if ip in {"owl", "capybara"} else "owl",
        "is_greeting": greeting,
        "profile_loaded": loaded,
        "risk_level": risk,
        "recent_messages": recent_messages,
        "profile_snapshot": profile_snapshot,
        "session_state": session_state,
        "kb_docs": kb_docs,
        "action_card": action_card,
        "plan_state": plan_state,
        "mode": mode,
        "locked_scene": locked_scene,
        "locked_stage": locked_stage,
    }


def _guess_scene(message: str, active_ip: str = "owl") -> str:
    text = as_text(message)
    if not text:
        return "casual_chat"
    counseling_keywords = ["怎么办", "建议", "帮我", "怎么做", "解决", "计划", "步骤", "方法"]
    venting_keywords = ["难受", "崩溃", "烦", "痛苦", "焦虑", "压抑", "委屈", "想哭", "低落", "很乱", "混乱", "有点乱"]
    if any(k in text for k in counseling_keywords):
        return "counseling"
    if any(k in text for k in venting_keywords):
        return "venting"
    if active_ip == "owl" and _is_knowledge_query(text):
        return "knowledge"
    return "casual_chat"


def _default_stage(scene: str, last_stage: str = "") -> str | None:
    if scene in {"casual_chat", "knowledge"}:
        return None
    if last_stage in ALLOWED_STAGES:
        return last_stage
    return "rapport"


def _default_technique(scene: str, stage: str | None) -> str | None:
    if scene in {"casual_chat", "knowledge"}:
        return None
    stage_name = as_text(stage).lower()
    if stage_name == "rapport":
        return "validation" if scene == "venting" else "reflective_listening"
    if stage_name == "explore":
        return "open_question"
    if stage_name == "insight":
        return "reframing"
    if stage_name == "plan":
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


def _fallback_defaults(ctx: dict[str, Any], keyword_risk: str) -> dict[str, Any]:
    message = as_text(ctx.get("message"))
    active_ip = as_text(ctx.get("active_ip"), "owl")
    greeting = bool(ctx.get("is_greeting")) or _is_greeting_message(message)
    profile_loaded = as_bool(ctx.get("profile_loaded"), False)
    mode = as_text(ctx.get("mode"), "init").lower()
    locked_scene = as_text(ctx.get("locked_scene")).lower()
    locked_stage = as_text(ctx.get("locked_stage")).lower()
    session_state = ctx.get("session_state") if isinstance(ctx.get("session_state"), dict) else {}
    last_stage = as_text(session_state.get("last_stage")).lower()

    if mode == "loop" and locked_scene in ALLOWED_SCENES:
        scene = locked_scene
        stage = locked_stage if locked_stage in ALLOWED_STAGES else _default_stage(scene, last_stage)
    else:
        scene = _guess_scene(message if not greeting else "casual", active_ip=active_ip)
        stage = _default_stage(scene, last_stage)
    technique = _default_technique(scene, stage)
    decision_note = _default_decision_note(scene)

    if keyword_risk in {"R2", "R3"}:
        return {
            "message": message,
            "profile_loaded": profile_loaded,
            "mode": mode,
            "locked_scene": locked_scene,
            "locked_stage": locked_stage,
            "scene": scene,
            "stage": stage,
            "technique": technique,
            "decision_note": decision_note,
            "risk_level": keyword_risk,
            "route": "safety_flow",
            "constraints": ["disable_regular_action_suggestions", "prioritize_safety_guidance"],
            "activate_skill_action": False,
            "activate_skill_evidence": False,
            "need_profile_read": False,
            "next_step": "respond_now",
            "agent_tool": {"name": "none", "args": {}},
            "user_tool_intent": "",
            "scale_intent": "",
            "kb_query": "",
            "plan_summary": "先确保安全与稳定",
            "plan_state_delta": {"goal": "先确保安全与稳定", "done": False},
            "state_delta": {},
            "reply_draft": "听起来你现在很难受。你愿意先确保安全，并联系身边可信任的人或校园心理中心吗？",
            "intent_frame": "vent",
            "need_evidence_level": "none",
            "decision_source": "fallback",
        }

    if greeting:
        return {
            "message": message,
            "profile_loaded": profile_loaded,
            "mode": mode,
            "locked_scene": locked_scene,
            "locked_stage": locked_stage,
            "scene": "casual_chat",
            "stage": None,
            "technique": None,
            "decision_note": "用户只是日常聊天",
            "risk_level": "R0",
            "route": "normal",
            "constraints": [],
            "activate_skill_action": False,
            "activate_skill_evidence": False,
            "need_profile_read": False,
            "next_step": "respond_now",
            "agent_tool": {"name": "none", "args": {}},
            "user_tool_intent": "",
            "scale_intent": "",
            "kb_query": "",
            "plan_summary": "先快速对齐需求",
            "plan_state_delta": {"goal": "先快速对齐需求", "done": False},
            "state_delta": {},
            "reply_draft": "你好，我是由合肥师范学院（合师）团队开发的心理支持助手。你今天想先聊探索自己，还是一个具体困扰？",
            "intent_frame": "greeting",
            "need_evidence_level": "none",
            "decision_source": "fallback",
        }

    return {
        "message": message,
        "profile_loaded": profile_loaded,
        "mode": mode,
        "locked_scene": locked_scene,
        "locked_stage": locked_stage,
        "scene": scene,
        "stage": stage,
        "technique": technique,
        "decision_note": decision_note,
        "risk_level": "R0",
        "route": "normal",
        "constraints": [],
        "activate_skill_action": False,
        "activate_skill_evidence": False,
        "need_profile_read": False,
        "next_step": "respond_now",
        "agent_tool": {"name": "none", "args": {}},
        "user_tool_intent": "",
        "scale_intent": "",
        "kb_query": "",
        "plan_summary": "先给出定义，再给关键特征" if scene == "knowledge" else "先稳定当下，再推进下一步",
        "plan_state_delta": {
            "goal": "先给出定义，再给关键特征" if scene == "knowledge" else "先稳定当下，再推进下一步",
            "done": False,
        },
        "state_delta": {},
        "reply_draft": (
            "这是一个常见心理学概念。我可以先给你定义，再说典型表现和应对思路。"
            if scene == "knowledge"
            else "我在。我们先把现在最难受的那一点降下来，再决定下一步。"
        ),
        "intent_frame": "solve" if scene == "knowledge" else "vent",
        "need_evidence_level": "none",
        "decision_source": "fallback",
    }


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
            # Keep one-level nested dict for patch-like payloads.
            normalized[name] = dict(list(raw.items())[:20])
    return normalized


def _normalize_agent_tool(
    value: Any,
    fallback: dict[str, Any] | None,
    *,
    next_step: str,
    kb_query: str,
    need_profile_read: bool,
    activate_skill_evidence: bool,
    message: str,
    profile_loaded: bool,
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
        if activate_skill_evidence:
            if need_profile_read and not profile_loaded:
                return {"name": "profile_read", "args": {}}
            query = kb_query[:120] or message[:120]
            if query:
                return {"name": "kb_retrieve", "args": {"query": query, "top_k": 3}}
        if need_profile_read:
            return {"name": "profile_read", "args": {}}
        if kb_query:
            return {"name": "kb_retrieve", "args": {"query": kb_query[:120], "top_k": 3}}
        return {"name": "none", "args": {}}

    return {"name": name, "args": normalized_args}


def _validate_output(data: dict[str, Any] | None, fallback: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(data, dict):
        return fallback

    mode = as_text(fallback.get("mode"), "init").lower()
    if mode not in {"init", "loop"}:
        mode = "init"
    locked_scene = as_text(fallback.get("locked_scene")).lower()
    if locked_scene not in ALLOWED_SCENES:
        locked_scene = ""
    locked_stage = as_text(fallback.get("locked_stage")).lower()
    if locked_stage not in ALLOWED_STAGES:
        locked_stage = ""

    raw_scene = as_text(data.get("scene"), fallback.get("scene", "casual_chat")).lower()
    scene = raw_scene if raw_scene in ALLOWED_SCENES else as_text(fallback.get("scene"), "casual_chat")
    if scene not in ALLOWED_SCENES:
        scene = "casual_chat"
    if mode == "loop" and locked_scene:
        scene = locked_scene

    raw_stage = as_text(data.get("stage"), as_text(fallback.get("stage"))).lower()
    stage: str | None = raw_stage if raw_stage in ALLOWED_STAGES else None
    if scene in {"casual_chat", "knowledge"}:
        stage = None
    else:
        if mode == "loop" and locked_stage:
            stage = locked_stage
        if stage is None:
            stage = as_text(fallback.get("stage")).lower() if as_text(fallback.get("stage")).lower() in ALLOWED_STAGES else "rapport"

    raw_technique = as_text(data.get("technique"), as_text(fallback.get("technique"))).lower()
    technique: str | None = raw_technique if raw_technique in ALLOWED_TECHNIQUES else None
    if scene in {"casual_chat", "knowledge"}:
        technique = None
    elif technique is None:
        fallback_technique = as_text(fallback.get("technique")).lower()
        if fallback_technique in ALLOWED_TECHNIQUES:
            technique = fallback_technique
        else:
            technique = _default_technique(scene, stage)

    decision_note = as_text(data.get("decision_note"), as_text(fallback.get("decision_note")))
    if not decision_note:
        decision_note = _default_decision_note(scene)

    risk_level = as_text(data.get("risk_level"), fallback["risk_level"]).upper()
    if risk_level not in {"R0", "R2", "R3"}:
        risk_level = fallback["risk_level"]

    route = as_text(data.get("route"), fallback["route"]).lower()
    if route not in ALLOWED_ROUTES:
        route = "safety_flow" if risk_level in {"R2", "R3"} else "normal"

    next_step = as_text(data.get("next_step"), fallback["next_step"])
    if next_step not in ALLOWED_NEXT_STEPS:
        next_step = fallback["next_step"]

    activate_skill_action = as_bool(data.get("activate_skill_action"), as_bool(fallback.get("activate_skill_action")))
    activate_skill_evidence = as_bool(
        data.get("activate_skill_evidence"), as_bool(fallback.get("activate_skill_evidence"))
    )
    need_profile_read = as_bool(data.get("need_profile_read"), as_bool(fallback.get("need_profile_read")))

    user_tool_intent = as_text(data.get("user_tool_intent"), fallback.get("user_tool_intent", ""))
    if user_tool_intent not in ALLOWED_USER_TOOLS:
        user_tool_intent = as_text(fallback.get("user_tool_intent"), "")

    scale_intent = as_text(data.get("scale_intent"), fallback.get("scale_intent", "")).lower()
    if scale_intent not in ALLOWED_SCALE_INTENTS:
        scale_intent = as_text(fallback.get("scale_intent"), "")

    kb_query = as_text(data.get("kb_query"), fallback.get("kb_query", ""))[:120]
    plan_summary = as_text(data.get("plan_summary"), fallback.get("plan_summary", ""))
    if not plan_summary:
        plan_summary = as_text(fallback.get("plan_summary"), "先完成本轮支持")

    reply_draft = as_text(data.get("reply_draft"), fallback.get("reply_draft", ""))
    if not reply_draft:
        reply_draft = as_text(fallback.get("reply_draft"), "我在。我们先从一个最小动作开始。")

    plan_state_delta = _normalize_delta(data.get("plan_state_delta"))
    state_delta = _normalize_delta(data.get("state_delta"))

    intent_frame = "greeting" if scene == "casual_chat" else ("solve" if scene in {"counseling", "knowledge"} else "vent")

    need_evidence_level = "light" if activate_skill_evidence else "none"
    if risk_level in {"R2", "R3"}:
        need_evidence_level = "none"
    agent_tool = _normalize_agent_tool(
        data.get("agent_tool"),
        fallback.get("agent_tool") if isinstance(fallback.get("agent_tool"), dict) else None,
        next_step=next_step,
        kb_query=kb_query,
        need_profile_read=need_profile_read,
        activate_skill_evidence=activate_skill_evidence,
        message=as_text(data.get("message"), as_text(fallback.get("message", ""))),
        profile_loaded=as_bool(data.get("profile_loaded"), as_bool(fallback.get("profile_loaded"), False)),
    )
    if agent_tool.get("name") == "kb_retrieve":
        kb_query = as_text((agent_tool.get("args") or {}).get("query"), kb_query)[:120]

    return {
        "scene": scene,
        "stage": stage,
        "technique": technique,
        "decision_note": decision_note,
        "risk_level": risk_level,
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
        "plan_summary": plan_summary,
        "plan_state_delta": plan_state_delta,
        "state_delta": state_delta,
        "reply_draft": reply_draft,
        # Derived compatibility fields (for existing graph/action/evidence pipeline).
        "intent_frame": intent_frame,
        "need_evidence_level": need_evidence_level,
        "decision_source": "llm",
    }


def _build_prompt(ctx: dict[str, Any]) -> str:
    role = as_text(ctx.get("active_ip"), "owl")
    role_prompt = OWL_STYLE_PROMPT if role == "owl" else CAPYBARA_STYLE_PROMPT
    payload = json.dumps(ctx, ensure_ascii=False)
    return CORE_PROMPT_TEMPLATE.format(
        role_prompt=role_prompt,
        payload=payload,
        scene_options=_scene_options(role),
        stage_rule=_stage_rule(role),
        technique_rule=_technique_rule(role),
    )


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
    keyword_based_risk = _keyword_risk(as_text(ctx.get("message")))
    fallback = _fallback_defaults(ctx, keyword_based_risk)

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

    result = _validate_output(llm_result, fallback)

    # Hard safety overrides.
    if keyword_based_risk in {"R2", "R3"}:
        result["risk_level"] = keyword_based_risk
    if as_text(result.get("risk_level")) in {"R2", "R3"}:
        result["route"] = "safety_flow"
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

    # Minimal consistency checks (no strategy repair).
    if result.get("next_step") == "run_agent_tool" and as_text((result.get("agent_tool") or {}).get("name")) == "none":
        result["next_step"] = "respond_now"
    if result.get("next_step") == "offer_user_tool" and not (
        as_text(result.get("user_tool_intent")) or as_text(result.get("scale_intent"))
    ):
        # Preserve tool-offer intent; action skill can infer concrete tool from message.
        result["activate_skill_action"] = True

    return result
