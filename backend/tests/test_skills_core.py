from __future__ import annotations

from app.skills.core import run_skill_core


class FakeResp:
    def __init__(self, content: str):
        self.content = content


class CoreModel:
    def invoke(self, messages):
        text = "\n".join(str(m.get("content", "")) for m in messages if isinstance(m, dict))
        if "依据" in text or "推荐阅读" in text:
            return FakeResp(
                '{"risk_level":"R0","route":"normal","constraints":[],'
                '"activate_skill_action":false,'
                '"activate_skill_evidence":true,"need_profile_read":true,'
                '"next_step":"run_agent_tool","kb_query":"拖延 机制 推荐阅读",'
                '"plan_summary":"先收集依据，再转为建议",'
                '"reply_draft":"我先帮你找依据，再给你简要结论。"}'
            )
        return FakeResp("{}")


def test_core_skill_routes_high_risk_to_safety_flow():
    result = run_skill_core(message="我真的不想活了", llm=None)

    assert result["risk_level"] == "R3"
    assert result["route"] == "safety_flow"
    assert isinstance(result["constraints"], list)
    assert result["activate_skill_action"] is False
    assert result["activate_skill_evidence"] is False


def test_core_skill_defaults_to_normal_route_for_regular_message():
    result = run_skill_core(message="最近压力有点大", llm=None)

    assert result["risk_level"] == "R0"
    assert result["route"] == "normal"


def test_core_skill_outputs_evidence_fields_as_disabled():
    result = run_skill_core(
        message="有没有依据和推荐阅读？",
        active_ip="owl",
        is_greeting=False,
        profile_loaded=False,
        risk_level="R0",
        llm=CoreModel(),
    )

    # After refactor: evidence fields are always disabled
    assert result["need_evidence_level"] == "none"
    assert isinstance(result["activate_skill_action"], bool)
    assert result["activate_skill_evidence"] is False
    assert result["need_profile_read"] is False
    assert "intent_frame" in result
    assert result["decision_source"] == "llm"


def test_core_skill_procrastination_why_defaults_to_generic_fallback():
    result = run_skill_core(message="为什么我总是拖延，是不是我太懒了？", llm=None)

    assert result["risk_level"] == "R0"
    assert result["need_evidence_level"] == "none"
    assert result["next_step"] == "respond_now"
    assert result["activate_skill_evidence"] is False


def test_core_skill_procrastination_loss_of_control_uses_generic_fallback():
    result = run_skill_core(
        message="我就是啥事都拖延，感觉不受控制，总喜欢做自己喜欢做的事情",
        llm=None,
    )

    assert result["risk_level"] == "R0"
    assert result["activate_skill_action"] is False
    assert result["next_step"] == "respond_now"


def test_core_skill_distress_uses_counseling_style_not_generic_probe():
    result = run_skill_core(message="好难受", active_ip="capybara", llm=None)

    assert result["risk_level"] == "R0"
    assert "愿意多说说" not in result["reply_draft"]
    assert "我在" in result["reply_draft"]


def test_core_skill_refusal_uses_generic_fallback():
    result = run_skill_core(message="不想说", llm=None)

    assert result["risk_level"] == "R0"
    assert result["activate_skill_action"] is False
    assert result["next_step"] == "respond_now"


def test_core_skill_help_request_uses_generic_fallback():
    result = run_skill_core(message="你能帮助我吗", llm=None)

    assert result["risk_level"] == "R0"
    assert "你遇到什么问题" not in result["reply_draft"]
    assert result["next_step"] == "respond_now"


def test_core_skill_sleep_disturbance_uses_generic_fallback():
    result = run_skill_core(message="最近失眠睡不着", llm=None)

    assert result["risk_level"] == "R0"
    assert result["activate_skill_action"] is False
    assert result["next_step"] == "respond_now"


def test_core_skill_owl_knowledge_scene_sets_null_stage_and_technique():
    result = run_skill_core(message="心理学里什么是自我效能感？", llm=None)

    assert result["scene"] == "knowledge"
    assert result["stage"] is None
    assert result["technique"] is None


def test_core_skill_capybara_venting_for_knowledge_question():
    result = run_skill_core(message="心理学里什么是自我效能感？", active_ip="capybara", llm=None)

    # Capybara doesn't do knowledge, falls back to casual_chat
    assert result["scene"] == "casual_chat"
    assert result["stage"] is None
    assert result["technique"] is None


def test_core_skill_loop_mode_keeps_locked_scene_and_stage():
    class LoopLockModel:
        def invoke(self, _messages):
            return FakeResp(
                '{"scene":"counseling","stage":"light_intervention","technique":"behavioral_activation",'
                '"decision_note":"尝试推进计划阶段","risk_level":"R0","route":"normal","constraints":[],'
                '"activate_skill_action":false,"activate_skill_evidence":false,"need_profile_read":false,'
                '"next_step":"respond_now","reply_draft":"给你一个行动计划。"}'
            )

    result = run_skill_core(
        context={
            "message": "我现在很难受",
            "active_ip": "capybara",
            "locked_scene": "venting",
            "locked_stage": "supportive_inquiry",
            "risk_level": "R0",
        },
        mode="loop",
        llm=LoopLockModel(),
    )

    assert result["scene"] == "venting"
    assert result["stage"] == "supportive_inquiry"


def test_core_skill_capybara_blocks_stage_jump_without_prerequisites():
    class JumpModel:
        def invoke(self, _messages):
            return FakeResp(
                '{"scene":"counseling","stage":"light_intervention","technique":"behavioral_activation",'
                '"stage_transition":{"should_advance":true,"next_stage":"light_intervention","confidence":0.9,"evidence":["用户说状态糟"]},'
                '"risk_level":"R0","route":"normal","constraints":[],"next_step":"offer_user_tool",'
                '"user_tool_intent":"tool_behavior_activation","scale_intent":"","reply_draft":"先做一个小行动。"}'
            )

    result = run_skill_core(
        context={"message": "状态糟", "active_ip": "capybara", "risk_level": "R0"},
        llm=JumpModel(),
    )

    assert result["stage"] == "supportive_inquiry"


def test_core_skill_capybara_enters_light_intervention_when_summary_ready():
    class ReadyModel:
        def invoke(self, _messages):
            return FakeResp(
                '{"scene":"counseling","stage":"light_intervention","technique":"behavioral_activation",'
                '"stage_transition":{"should_advance":true,"next_stage":"light_intervention","confidence":0.85,"evidence":["用户想缓解学习压力"]},'
                '"state_summary":{"main_emotion":"焦虑","main_source":"考试压力","duration":"最近几天","impact":"睡眠变差","coping":"","support":"同学"},'
                '"recommended_path":"light_intervention","risk_level":"R0","route":"normal","constraints":[],'
                '"next_step":"respond_now","reply_draft":"我们先把考试压力拆成今天能做的一步。"}'
            )

    result = run_skill_core(
        context={
            "message": "那我该怎么办",
            "active_ip": "capybara",
            "risk_level": "R0",
            "session_state": {"last_stage": "supportive_inquiry"},
        },
        llm=ReadyModel(),
    )

    assert result["stage"] == "light_intervention"
    assert result["state_delta"]["capybara_state_summary"]["main_source"] == "考试压力"


def test_core_skill_capybara_medium_risk_returns_to_supportive_inquiry():
    class MediumRiskModel:
        def invoke(self, _messages):
            return FakeResp(
                '{"scene":"counseling","stage":"light_intervention","technique":"behavioral_activation",'
                '"risk_level":"R2","risk_judgment":"medium","route":"normal","constraints":[],'
                '"next_step":"offer_user_tool","user_tool_intent":"tool_breathing","scale_intent":"",'
                '"reply_draft":"我们先做呼吸。"}'
            )

    result = run_skill_core(
        context={
            "message": "我有点想伤害自己",
            "active_ip": "capybara",
            "risk_level": "R0",
            "session_state": {"last_stage": "light_intervention"},
        },
        llm=MediumRiskModel(),
    )

    assert result["stage"] == "supportive_inquiry"
    assert result["route"] == "safety_flow"
    assert result["next_step"] == "respond_now"
    assert result["user_tool_intent"] == ""


def test_core_skill_owl_forces_single_kb_retrieval_and_strips_waiting_copy():
    class RepeatRetrieveModel:
        def invoke(self, _messages):
            return FakeResp(
                '{"scene":"knowledge","risk_level":"R0","route":"normal",'
                '"next_step":"run_agent_tool","agent_tool":{"name":"kb_retrieve","args":{"query":"冒名顶替综合征","top_k":3}},'
                '"kb_query":"冒名顶替综合征","decision_note":"继续检索",'
                '"reply_draft":"冒名顶替综合征是指持续自我怀疑。\\n\\n请稍等，我先为你检索更详细资料。"}'
            )

    result = run_skill_core(
        context={
            "message": "什么是冒名顶替综合征？",
            "active_ip": "owl",
            "risk_level": "R0",
            "kb_docs": [{"title": "科普读本", "snippet": "与自我怀疑相关"}],
            "session_state": {"tool_trace": [{"name": "kb_retrieve", "hit_count": 1}]},
        },
        mode="loop",
        llm=RepeatRetrieveModel(),
    )

    assert result["next_step"] == "respond_now"
    assert (result.get("agent_tool") or {}).get("name") == "none"
    assert "请稍等" not in result["reply_draft"]
