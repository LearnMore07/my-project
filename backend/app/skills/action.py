from __future__ import annotations

import json
from typing import Any

from .utils import as_text, llm_text, parse_json_block


ALLOWED_USER_TOOLS = {
    "tool_breathing",
    "tool_sleep_micro",
    "tool_behavior_activation",
    "tool_problem_solving",
    "tool_emotion_narrative",
    "tool_scale_assessment",
}

CANONICAL_SCALES = {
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

SCALE_ALIASES = {
    "phq2": "depression_state",
    "phq9": "depression_state",
    "gad2": "anxiety_level",
    "gad7": "anxiety_level",
    "isi": "sleep_quality",
    "stress_index": "stress_perception",
    "burnout_index": "study_burnout",
    "personality_style": "animal_personality",
    "procrastination_index": "procrastination_type",
}

ALLOWED_SCALES = {"", *CANONICAL_SCALES, *SCALE_ALIASES.keys()}

SCALE_CARD_META: dict[str, dict[str, str]] = {
    "depression_state": {
        "name": "抑郁状态评估",
        "description": "6 题快速评估近期情绪低落和动力状态。",
        "category": "专业心理",
    },
    "anxiety_level": {
        "name": "焦虑水平评估",
        "description": "6 题评估紧张、担忧和不安程度。",
        "category": "专业心理",
    },
    "sleep_quality": {
        "name": "睡眠质量评估",
        "description": "6 题评估入睡、夜醒与白天状态影响。",
        "category": "专业心理",
    },
    "stress_perception": {
        "name": "压力感知量表",
        "description": "6 题评估近期压力负荷与失控感。",
        "category": "专业心理",
    },
    "study_burnout": {
        "name": "学习倦怠量表",
        "description": "6 题评估学习疲惫和动力衰减。",
        "category": "专业心理",
    },
    "wellbeing": {
        "name": "心理幸福感",
        "description": "6 题评估积极情绪与生活满足度。",
        "category": "专业心理",
    },
    "resilience": {
        "name": "心理韧性",
        "description": "6 题评估面对挑战时的恢复能力。",
        "category": "专业心理",
    },
    "self_esteem": {
        "name": "自尊水平",
        "description": "6 题评估自我价值感与自信程度。",
        "category": "专业心理",
    },
    "social_anxiety": {
        "name": "社交焦虑",
        "description": "6 题评估社交回避与评价担忧程度。",
        "category": "专业心理",
    },
    "emotion_regulation": {
        "name": "情绪调节能力",
        "description": "6 题评估情绪识别与调节稳定性。",
        "category": "专业心理",
    },
    "social_battery": {
        "name": "社交电量测试",
        "description": "趣味测评你是高社交能量还是偏独处恢复。",
        "category": "趣味心理",
    },
    "procrastination_type": {
        "name": "拖延类型测试",
        "description": "趣味识别你的任务启动与拖延模式。",
        "category": "趣味心理",
    },
    "learning_motivation": {
        "name": "学习动力类型",
        "description": "趣味评估你的学习驱动力来源。",
        "category": "趣味心理",
    },
    "emotion_expression": {
        "name": "情绪表达方式",
        "description": "趣味评估你更偏开放表达还是内隐保留。",
        "category": "趣味心理",
    },
    "conflict_style": {
        "name": "冲突处理方式",
        "description": "趣味识别你在争执场景的默认风格。",
        "category": "趣味心理",
    },
    "emotion_recovery": {
        "name": "情绪恢复方式",
        "description": "趣味识别更适合你的情绪恢复渠道。",
        "category": "趣味心理",
    },
    "schedule_persona": {
        "name": "作息型人格",
        "description": "趣味判断你是早鸟、中间型还是夜猫子。",
        "category": "趣味心理",
    },
    "decision_style": {
        "name": "决策风格",
        "description": "趣味评估你更偏分析决策还是直觉决策。",
        "category": "趣味心理",
    },
    "focus_style": {
        "name": "专注力类型",
        "description": "趣味识别你的专注稳定性和分心倾向。",
        "category": "趣味心理",
    },
    "animal_personality": {
        "name": "心理动物人格",
        "description": "趣味映射你的心理风格原型。",
        "category": "趣味心理",
    },
}

SCALE_PROMPT_LIST = "\n".join([f"- {item}" for item in sorted(CANONICAL_SCALES)])

TOOL_CARD_META: dict[str, dict[str, str]] = {
    "tool_breathing": {
        "title": "2分钟呼吸",
        "description": "先停下来，跟随节律做一次短时呼吸稳定。",
        "primary_label": "开始呼吸",
        "secondary_label": "先不做",
    },
    "tool_sleep_micro": {
        "title": "睡前安定流程",
        "description": "先放松身心、降速节律，再决定要不要继续深入分析睡眠问题。",
        "primary_label": "开始放松",
        "secondary_label": "先不做",
    },
    "tool_behavior_activation": {
        "title": "学习专注微实验",
        "description": "只做一个最小启动动作，先把状态拉起来。",
        "primary_label": "开始实验",
        "secondary_label": "先不做",
    },
    "tool_problem_solving": {
        "title": "问题解决卡",
        "description": "把困扰拆成可执行的一步，先解决最可控部分。",
        "primary_label": "开始解决",
        "secondary_label": "先不做",
    },
    "tool_emotion_narrative": {
        "title": "情绪叙事卡",
        "description": "先把此刻感受说出来，再决定下一步。",
        "primary_label": "开始叙事",
        "secondary_label": "先不做",
    },
    "tool_scale_assessment": {
        "title": "量表评估",
        "description": "先做一个简短量表，快速了解当前心理状态。",
        "primary_label": "开始量表",
        "secondary_label": "先不做",
    },
}

ACTION_PROMPT = """你是大学生心理领航助手的行动编排 skill。
请只返回 JSON。

目标：
1) 选择一个 user_tool_intent（从白名单）
2) 可选给出 scale_intent（从白名单）
3) 生成简短 action_card

可用 user tools:
- tool_breathing
- tool_sleep_micro
- tool_behavior_activation
- tool_problem_solving
- tool_emotion_narrative
- tool_scale_assessment

可用 scale intents（必须命中以下之一）：
{scale_list}

输入：
{payload}

输出 JSON schema：
{{
  "user_tool_intent": "tool_breathing",
  "scale_intent": "depression_state",
  "action_card": {{
    "title": "string",
    "description": "string",
    "primary_label": "string",
    "secondary_label": "string"
  }}
}}
"""


def _canonical_scale(scale_intent: str | None) -> str | None:
    if not scale_intent:
        return None
    value = str(scale_intent).strip().lower()
    if not value:
        return None
    if value in SCALE_ALIASES:
        return SCALE_ALIASES[value]
    if value in CANONICAL_SCALES:
        return value
    return None


def _select_user_tool(message: str) -> str:
    if any(k in message for k in ["不想说", "不想聊", "不想讲", "不想回答"]):
        return "tool_breathing"
    if any(k in message for k in ["啥都不想做", "什么都不想做", "不想做", "没动力", "提不起劲"]):
        return "tool_behavior_activation"
    if any(k in message for k in ["焦虑", "紧张", "心慌", "呼吸"]):
        return "tool_breathing"
    if any(k in message for k in ["失眠", "睡不着", "睡眠", "夜里"]):
        return "tool_sleep_micro"
    if any(k in message for k in ["拖延", "没动力", "动力不足"]):
        return "tool_behavior_activation"
    if any(k in message for k in ["怎么办", "没头绪", "很乱", "如何处理"]):
        return "tool_problem_solving"
    return "tool_emotion_narrative"


def _select_scale_intent(message: str) -> str | None:
    text = message or ""
    trigger = any(k in text for k in ["量表", "评估", "筛查", "测评", "测试", "测压", "测一下", "测测"])
    if not trigger:
        return None

    wants_professional = any(k in text for k in ["专业", "临床", "详细", "完整版", "深度"])
    wants_fun = any(k in text for k in ["趣味", "有趣", "好玩", "探索", "大学生"])

    if any(k in text for k in ["抑郁", "低落", "无望", "无精打采"]):
        return "depression_state"
    if any(k in text for k in ["焦虑", "担忧", "不安", "紧张"]):
        return "anxiety_level"
    if any(k in text for k in ["睡眠", "失眠", "入睡", "夜醒", "睡不着"]):
        return "sleep_quality"
    if any(k in text for k in ["压力", "测压", "压得喘不过气", "难以掌控"]):
        return "stress_perception"
    if any(k in text for k in ["倦怠", "疲惫", "厌学", "学不动"]):
        return "study_burnout"
    if any(k in text for k in ["幸福感", "满意", "乐观", "意义感"]):
        return "wellbeing"
    if any(k in text for k in ["韧性", "挫折", "恢复力"]):
        return "resilience"
    if any(k in text for k in ["自尊", "价值感", "自信"]):
        return "self_esteem"
    if any(k in text for k in ["社交焦虑", "别人评价", "社交紧张"]):
        return "social_anxiety"
    if any(k in text for k in ["情绪调节", "调节能力", "情绪管理"]):
        return "emotion_regulation"

    if any(k in text for k in ["社交电量", "社交风格"]):
        return "social_battery"
    if any(k in text for k in ["拖延类型", "拖延"]):
        return "procrastination_type"
    if any(k in text for k in ["学习动力", "学习动机"]):
        return "learning_motivation"
    if any(k in text for k in ["情绪表达", "表达方式"]):
        return "emotion_expression"
    if any(k in text for k in ["冲突", "争执"]):
        return "conflict_style"
    if any(k in text for k in ["情绪恢复", "恢复方式"]):
        return "emotion_recovery"
    if any(k in text for k in ["作息", "夜猫子", "早起"]):
        return "schedule_persona"
    if any(k in text for k in ["决策", "做决定"]):
        return "decision_style"
    if any(k in text for k in ["专注", "分心", "注意力"]):
        return "focus_style"
    if any(k in text for k in ["动物人格", "性格", "人格"]):
        return "animal_personality"

    if wants_professional and not wants_fun:
        return "depression_state"
    return "social_battery"


def _scale_action_card(scale_intent: str) -> dict[str, str]:
    canonical = _canonical_scale(scale_intent) or "depression_state"
    meta = SCALE_CARD_META.get(canonical, SCALE_CARD_META["depression_state"])
    return {
        "title": f"开始{meta['category']}量表：{meta['name']}",
        "description": meta["description"],
        "primary_label": "开始量表",
        "secondary_label": "先不做",
    }


def _tool_action_card(tool_id: str) -> dict[str, str]:
    return dict(TOOL_CARD_META.get(tool_id, TOOL_CARD_META["tool_emotion_narrative"]))


def _build_context(context: dict[str, Any] | None, message: str) -> dict[str, Any]:
    if isinstance(context, dict):
        return {
            "message": as_text(context.get("message"), message),
            "active_ip": as_text(context.get("active_ip"), "owl") or "owl",
            "risk_level": as_text(context.get("risk_level"), "R0").upper(),
            "intent_frame": as_text(context.get("intent_frame"), "solve"),
            # Core-first hints: action skill only normalizes/validates.
            "tool_hint": as_text(context.get("tool_hint")),
            "scale_hint": as_text(context.get("scale_hint")),
        }
    return {
        "message": message,
        "active_ip": "owl",
        "risk_level": "R0",
        "intent_frame": "solve",
        "tool_hint": "",
        "scale_hint": "",
    }


def _fallback(ctx: dict[str, Any]) -> dict[str, Any]:
    message = as_text(ctx.get("message"))
    hinted_tool = as_text(ctx.get("tool_hint"))
    hinted_scale = _canonical_scale(as_text(ctx.get("scale_hint")))

    user_tool_intent = hinted_tool if hinted_tool in ALLOWED_USER_TOOLS else _select_user_tool(message)
    scale_intent = hinted_scale or _select_scale_intent(message)
    if scale_intent:
        user_tool_intent = "tool_scale_assessment"
    if user_tool_intent not in ALLOWED_USER_TOOLS:
        user_tool_intent = "tool_emotion_narrative"
    action_card = (
        _scale_action_card(scale_intent)
        if scale_intent
        else _tool_action_card(user_tool_intent)
    )
    return {
        "user_tool_intent": user_tool_intent,
        "scale_intent": scale_intent,
        "action_card": action_card,
    }


def _validate_output(data: dict[str, Any] | None, fallback: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(data, dict):
        return fallback

    tool_id = as_text(data.get("user_tool_intent"), fallback["user_tool_intent"])
    if tool_id not in ALLOWED_USER_TOOLS:
        tool_id = fallback["user_tool_intent"]

    # Only accept scale suggestion when the current message itself has scale-trigger context.
    fallback_scale = fallback["scale_intent"] or ""
    raw_scale_intent = as_text(data.get("scale_intent"), fallback_scale)
    if not fallback_scale:
        raw_scale_intent = ""
    if raw_scale_intent not in ALLOWED_SCALES:
        raw_scale_intent = fallback_scale
    scale_intent = _canonical_scale(raw_scale_intent)
    if scale_intent:
        tool_id = "tool_scale_assessment"

    action_card = _scale_action_card(scale_intent) if scale_intent else _tool_action_card(tool_id)
    return {
        "user_tool_intent": tool_id,
        "scale_intent": scale_intent,
        "action_card": action_card,
    }


def run_skill_action(
    message: str = "",
    *,
    context: dict[str, Any] | None = None,
    llm: Any = None,
) -> dict[str, Any]:
    ctx = _build_context(context, message)
    fallback = _fallback(ctx)
    llm_result: dict[str, Any] | None = None
    if llm is not None:
        payload = json.dumps(ctx, ensure_ascii=False)
        prompt = ACTION_PROMPT.format(payload=payload, scale_list=SCALE_PROMPT_LIST)
        llm_result = parse_json_block(llm_text(llm, prompt))

    result = _validate_output(llm_result, fallback)

    # Hard safety override.
    if as_text(ctx.get("risk_level")) in {"R2", "R3"}:
        result["scale_intent"] = None
        result["user_tool_intent"] = "tool_emotion_narrative"
        result["action_card"] = {
            "title": "先确保情绪稳定",
            "description": "我们先不做复杂任务，先做短时稳定，再继续。",
            "primary_label": "开始执行",
            "secondary_label": "先不做",
        }

    return result
