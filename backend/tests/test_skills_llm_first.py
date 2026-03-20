from __future__ import annotations

from app.skills.action import run_skill_action
from app.skills.core import run_skill_core


class FakeResp:
    def __init__(self, content: str):
        self.content = content


class StaticModel:
    def __init__(self, content: str):
        self.content = content

    def invoke(self, messages):
        _ = messages
        return FakeResp(self.content)


class PromptCaptureModel:
    def __init__(self, content: str):
        self.content = content
        self.last_prompt = ""

    def invoke(self, messages):
        joined = "\n".join(str(m.get("content", "")) for m in messages if isinstance(m, dict))
        self.last_prompt = joined
        return FakeResp(self.content)


def test_core_skill_prefers_llm_json_when_valid():
    model = StaticModel(
        '{"risk_level":"R0","route":"normal","constraints":[],'
        '"activate_skill_action":true,"activate_skill_evidence":true,"need_profile_read":false,'
        '"next_step":"respond_now","user_tool_intent":"tool_problem_solving","scale_intent":"",'
        '"kb_query":"拖延 机制","plan_summary":"先稳住再行动",'
        '"reply_draft":"先从一个最小动作开始。"}'
    )

    result = run_skill_core(
        context={
            "message": "我有点乱",
            "active_ip": "owl",
            "is_greeting": False,
            "profile_loaded": True,
            "risk_level": "R0",
        },
        llm=model,
    )

    assert result["intent_frame"] == "greeting"
    assert result["activate_skill_evidence"] is False
    assert result["need_evidence_level"] == "none"


def test_core_skill_uses_different_role_prompts_for_owl_and_capybara():
    content = (
        '{"risk_level":"R0","route":"normal","constraints":[],'
        '"activate_skill_action":false,'
        '"activate_skill_evidence":false,"need_profile_read":false,"next_step":"respond_now",'
        '"plan_summary":"本轮计划","reply_draft":"先从一个小步骤开始。"}'
    )
    owl_model = PromptCaptureModel(content)
    capy_model = PromptCaptureModel(content)

    run_skill_core(
        context={
            "message": "最近状态一般",
            "active_ip": "owl",
            "risk_level": "R0",
            "plan_state": {"goal": "先稳定", "steps": [{"id": "s1", "text": "先呼吸", "status": "in_progress"}]},
        },
        llm=owl_model,
    )
    run_skill_core(
        context={
            "message": "最近状态一般",
            "active_ip": "capybara",
            "risk_level": "R0",
            "plan_state": {"goal": "先稳定", "steps": [{"id": "s1", "text": "先呼吸", "status": "in_progress"}]},
        },
        llm=capy_model,
    )

    assert "猫头鹰" in owl_model.last_prompt
    assert "水豚" in capy_model.last_prompt
    # Owl prompt should NOT contain counseling-specific options
    assert "venting" not in owl_model.last_prompt
    assert "counseling" not in owl_model.last_prompt
    # Capybara prompt should NOT contain knowledge
    assert "knowledge" not in capy_model.last_prompt


def test_core_prompt_includes_pageindex_kb_catalog_overview():
    model = PromptCaptureModel(
        '{"risk_level":"R0","route":"normal","constraints":[],"activate_skill_action":false,'
        '"activate_skill_evidence":false,"need_profile_read":false,"next_step":"respond_now",'
        '"plan_summary":"本轮计划","reply_draft":"先稳定一下。"}'
    )

    run_skill_core(
        context={
            "message": "我总是拖延怎么办",
            "active_ip": "owl",
            "risk_level": "R0",
            "kb_catalog": [
                {
                    "guide_id": "guide-1",
                    "title": "走你！拖延",
                    "category": "学习",
                    "node_count": 42,
                    "hints": ["拖延常见成因：回避失败焦虑", "启动技巧：先做2分钟任务"],
                }
            ],
        },
        llm=model,
    )

    assert "PageIndex 知识库概览" in model.last_prompt
    assert "走你！拖延" in model.last_prompt
    assert "拖延常见成因" in model.last_prompt


def test_capybara_prompt_should_include_completed_tool_result_details():
    model = PromptCaptureModel(
        '{"scene":"counseling","stage":"explore","technique":"open_question","decision_note":"ok",'
        '"risk_level":"R0","route":"normal","constraints":[],"next_step":"respond_now",'
        '"agent_tool":{"name":"none","args":{}},"user_tool_intent":"","scale_intent":"",'
        '"kb_query":"","state_delta":{},"reply_draft":"我看到了你写下的内容。"}'
    )

    run_skill_core(
        context={
            "message": "我已完成情绪叙事。",
            "active_ip": "capybara",
            "risk_level": "R0",
            "tool_result": {
                "tool_id": "tool_emotion_narrative",
                "status": "completed",
                "summary": "情绪徽章：blue。我写下：今天很压抑。",
                "extra": {"note": "今天很压抑，怕自己跟不上"},
            },
        },
        llm=model,
    )

    assert '"tool_result"' in model.last_prompt
    assert "今天很压抑，怕自己跟不上" in model.last_prompt


def test_core_skill_keeps_hard_safety_override():
    model = StaticModel(
        '{"risk_level":"R3","route":"normal","constraints":[],'
        '"activate_skill_action":true,"activate_skill_evidence":true,"need_profile_read":true,'
        '"next_step":"offer_user_tool","reply_draft":"我们先做一个量表。"}'
    )

    result = run_skill_core(
        context={
            "message": "我很绝望",
            "active_ip": "capybara",
            "is_greeting": False,
            "profile_loaded": False,
            "risk_level": "R3",
        },
        llm=model,
    )

    assert result["activate_skill_action"] is False
    assert result["activate_skill_evidence"] is False
    assert result["next_step"] == "respond_now"
    assert result["route"] == "safety_flow"



def test_action_skill_uses_llm_json_and_applies_safety_override():
    model = StaticModel(
        '{"user_tool_intent":"tool_problem_solving","scale_intent":"phq2",'
        '"action_card":{"title":"先做一步","description":"先写 1 条可控事项","primary_label":"开始","secondary_label":"稍后"}}'
    )
    normal = run_skill_action(
        context={"message": "我想做量表，怎么办", "risk_level": "R0", "active_ip": "owl", "intent_frame": "solve"},
        llm=model,
    )
    assert normal["user_tool_intent"] == "tool_scale_assessment"
    assert normal["scale_intent"] == "depression_state"
    assert "量表" in normal["action_card"]["title"]

    high_risk = run_skill_action(
        context={"message": "怎么办", "risk_level": "R3", "active_ip": "owl", "intent_frame": "solve"},
        llm=model,
    )
    assert high_risk["user_tool_intent"] == "tool_emotion_narrative"
    assert high_risk["scale_intent"] is None


def test_action_skill_should_keep_llm_tool_choice_when_valid():
    model = StaticModel(
        '{"user_tool_intent":"tool_problem_solving","scale_intent":"phq2",'
        '"action_card":{"title":"问题卡","description":"先拆分问题","primary_label":"开始","secondary_label":"稍后"}}'
    )
    result = run_skill_action(
        context={"message": "我不想说", "risk_level": "R0", "active_ip": "owl", "intent_frame": "vent"},
        llm=model,
    )
    assert result["user_tool_intent"] == "tool_problem_solving"
    assert result["scale_intent"] is None


def test_action_skill_should_keep_llm_tool_choice_without_scale_trigger():
    model = StaticModel(
        '{"user_tool_intent":"tool_breathing","scale_intent":"sleep_quality",'
        '"action_card":{"title":"睡眠指南","description":"xxx","primary_label":"开始","secondary_label":"稍后"}}'
    )
    result = run_skill_action(
        context={"message": "最近失眠睡不着", "risk_level": "R0", "active_ip": "capybara", "intent_frame": "solve"},
        llm=model,
    )
    assert result["user_tool_intent"] == "tool_breathing"
    assert result["scale_intent"] is None
    assert result["action_card"]["title"] == "2分钟呼吸"


def test_core_skill_distress_keeps_llm_reply_without_strategy_repair():
    model = StaticModel(
        '{"risk_level":"R0","route":"normal","constraints":[],'
        '"activate_skill_action":false,"activate_skill_evidence":false,"need_profile_read":false,'
        '"next_step":"respond_now","reply_draft":"你现在感觉很难受，我在这里听你说。"}'
    )
    result = run_skill_core(
        context={"message": "好难受", "active_ip": "owl", "risk_level": "R0"},
        llm=model,
    )
    assert "听你说" in result["reply_draft"]


def test_core_skill_offer_tool_without_hints_keeps_offer_path():
    model = StaticModel(
        '{"risk_level":"R0","route":"normal","constraints":[],'
        '"activate_skill_action":false,"activate_skill_evidence":false,"need_profile_read":false,'
        '"next_step":"offer_user_tool","user_tool_intent":"","scale_intent":"",'
        '"reply_draft":"我给你一张工具卡。"}'
    )
    result = run_skill_core(
        context={"message": "有什么工具可以缓解", "active_ip": "capybara", "risk_level": "R0"},
        llm=model,
    )
    assert result["next_step"] == "offer_user_tool"
    assert result["activate_skill_action"] is True


def test_core_skill_should_accept_scale_assessment_as_user_tool_intent():
    model = StaticModel(
        '{"risk_level":"R0","route":"normal","constraints":[],'
        '"activate_skill_action":false,"activate_skill_evidence":false,"need_profile_read":false,'
        '"next_step":"offer_user_tool","user_tool_intent":"tool_scale_assessment","scale_intent":"anxiety_level",'
        '"reply_draft":"先做一个焦虑量表。"}'
    )
    result = run_skill_core(
        context={"message": "想测一下焦虑", "active_ip": "capybara", "risk_level": "R0"},
        llm=model,
    )
    assert result["next_step"] == "offer_user_tool"
    assert result["user_tool_intent"] == "tool_scale_assessment"
    assert result["scale_intent"] == "anxiety_level"
