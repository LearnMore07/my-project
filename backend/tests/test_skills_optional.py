from __future__ import annotations

from app.skills.action import run_skill_action



def test_skill_action_generates_single_user_tool_intent():
    result = run_skill_action(message="我现在很乱，怎么办")

    assert isinstance(result["user_tool_intent"], str)
    assert result["user_tool_intent"]
    assert isinstance(result["action_card"], dict)


def test_skill_action_refusal_prefers_breathing():
    result = run_skill_action(message="我不想说")

    assert result["user_tool_intent"] == "tool_breathing"


def test_skill_action_low_energy_prefers_behavior_activation():
    result = run_skill_action(message="我现在啥都不想做")

    assert result["user_tool_intent"] == "tool_behavior_activation"


def test_skill_action_general_scale_request_prefers_quick_screening():
    result = run_skill_action(message="我想做个泛心理量表，先简单测一下")

    assert result["scale_intent"] == "social_battery"
    assert "量表" in result["action_card"]["title"]
    assert result["action_card"]["primary_label"] == "开始量表"


def test_skill_action_professional_scale_request_prefers_deep_assessment():
    result = run_skill_action(message="我想做专业心理量表，焦虑评估想要详细版")

    assert result["scale_intent"] == "anxiety_level"
    assert "专业心理" in result["action_card"]["title"]


def test_skill_action_personality_request_should_return_fun_general_scale():
    result = run_skill_action(message="想做个性格测评，看看我是什么风格")

    assert result["scale_intent"] == "animal_personality"
    assert "开始量表" == result["action_card"]["primary_label"]


def test_skill_action_stress_request_should_return_pressure_scale():
    result = run_skill_action(message="最近压力大，想做个测压看看")

    assert result["scale_intent"] == "stress_perception"


def test_skill_action_sleep_message_should_offer_sleep_tool_without_scale():
    result = run_skill_action(message="最近失眠睡不着")

    assert result["user_tool_intent"] == "tool_sleep_micro"
    assert result["scale_intent"] is None
    assert result["action_card"]["title"] == "睡前安定流程"


def test_skill_action_scale_hint_should_inject_scale_assessment_tool():
    result = run_skill_action(
        context={
            "message": "我想了解下现在的焦虑状态",
            "tool_hint": "tool_scale_assessment",
            "scale_hint": "anxiety_level",
        }
    )

    assert result["user_tool_intent"] == "tool_scale_assessment"
    assert result["scale_intent"] == "anxiety_level"
    assert "量表" in result["action_card"]["title"]
