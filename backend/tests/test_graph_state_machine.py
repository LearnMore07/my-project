from __future__ import annotations

from app.graph import build_chat_graph, run_graph_stream


class FakeResp:
    def __init__(self, content: str):
        self.content = content


class FakeModel:
    def __init__(self, name: str):
        self.name = name

    def invoke(self, messages):
        _ = messages
        return FakeResp(f"INV_{self.name}")

    def stream(self, messages):
        _ = messages
        yield FakeResp(f"STREAM_{self.name}_A")
        yield FakeResp(f"STREAM_{self.name}_B")


class PlanJsonModel:
    def invoke(self, messages):
        text = "\n".join(str(m.get("content", "")) for m in messages if isinstance(m, dict))
        if '"reply_draft"' in text:
            if "我做完了" in text:
                return FakeResp(
                    '{"risk_level":"R0","route":"normal","constraints":[],'
                    '"activate_skill_action":true,"activate_skill_evidence":false,"need_profile_read":false,'
                    '"next_step":"offer_user_tool","user_tool_intent":"tool_breathing","scale_intent":"",'
                    '"plan_summary":"按新进度继续","plan_state_delta":{},'
                    '"reply_draft":"做得好，我们继续下一步。"}'
                )
            return FakeResp(
                '{"risk_level":"R0","route":"normal","constraints":[],'
                '"activate_skill_action":true,"activate_skill_evidence":false,"need_profile_read":false,'
                '"next_step":"offer_user_tool","user_tool_intent":"tool_breathing","scale_intent":"",'
                '"plan_summary":"先稳定再复盘",'
                '"plan_state_delta":{"goal":"先稳定再复盘","step_idx":0,"done":false,'
                '"steps":[{"id":"s1","text":"先做呼吸练习","status":"in_progress"},'
                '{"id":"s2","text":"完成后记录状态","status":"pending"}]},'
                '"reply_draft":"先做一个短时呼吸练习，完成后告诉我。"}'
            )
        if '"user_tool_intent"' in text:
            return FakeResp(
                '{"user_tool_intent":"tool_breathing","scale_intent":"",'
                '"action_card":{"title":"2分钟呼吸","description":"先把节律降下来","primary_label":"开始","secondary_label":"稍后"}}'
            )
        return FakeResp("{}")

    def stream(self, messages):
        _ = messages
        yield FakeResp("A")
        yield FakeResp("B")


class SemanticReplanModel:
    def invoke(self, messages):
        text = "\n".join(str(m.get("content", "")) for m in messages if isinstance(m, dict))
        if '"reply_draft"' in text:
            if "第二轮" in text:
                return FakeResp(
                    '{"risk_level":"R0","route":"normal","constraints":[],'
                    '"activate_skill_action":true,"activate_skill_evidence":false,"need_profile_read":false,'
                    '"next_step":"offer_user_tool","user_tool_intent":"tool_breathing","scale_intent":"",'
                    '"plan_summary":"重排后继续",'
                    '"plan_state_delta":{"goal":"重排后继续","step_idx":0,"done":false,'
                    '"steps":[{"id":"s2","text":"记录状态并复盘","status":"in_progress"},'
                    '{"id":"s1","text":"先做呼吸练习","status":"done"}]},'
                    '"reply_draft":"继续执行下一步。"}'
                )
            return FakeResp(
                '{"risk_level":"R0","route":"normal","constraints":[],'
                '"activate_skill_action":true,"activate_skill_evidence":false,"need_profile_read":false,'
                '"next_step":"offer_user_tool","user_tool_intent":"tool_breathing","scale_intent":"",'
                '"plan_summary":"初始计划",'
                '"plan_state_delta":{"goal":"初始计划","step_idx":0,"done":false,'
                '"steps":[{"id":"s1","text":"先做呼吸练习","status":"in_progress"},'
                '{"id":"s2","text":"记录状态并复盘","status":"pending"}]},'
                '"reply_draft":"按计划开始。"}'
            )
        if '"user_tool_intent"' in text:
            return FakeResp(
                '{"user_tool_intent":"tool_breathing","scale_intent":"",'
                '"action_card":{"title":"2分钟呼吸","description":"先把节律降下来","primary_label":"开始","secondary_label":"稍后"}}'
            )
        return FakeResp("{}")

    def stream(self, messages):
        _ = messages
        yield FakeResp("A")
        yield FakeResp("B")


class PromptCapturePlanModel(PlanJsonModel):
    def __init__(self):
        self.last_prompt = ""

    def invoke(self, messages):
        self.last_prompt = "\n".join(str(m.get("content", "")) for m in messages if isinstance(m, dict))
        return super().invoke(messages)


class SceneStageLockModel:
    def __init__(self):
        self.reply_call_count = 0

    def invoke(self, messages):
        text = "\n".join(str(m.get("content", "")) for m in messages if isinstance(m, dict))
        if '"reply_draft"' in text:
            self.reply_call_count += 1
            if self.reply_call_count == 1:
                return FakeResp(
                    '{"scene":"venting","stage":"rapport","technique":"validation",'
                    '"decision_note":"先承接情绪","risk_level":"R0","route":"normal","constraints":[],'
                    '"activate_skill_action":false,"activate_skill_evidence":false,"need_profile_read":true,'
                    '"next_step":"run_agent_tool","agent_tool":{"name":"profile_read","args":{}},'
                    '"reply_draft":"我先结合你的档案线索回应。"}'
                )
            return FakeResp(
                '{"scene":"counseling","stage":"plan","technique":"behavioral_activation",'
                '"decision_note":"尝试进入行动","risk_level":"R0","route":"normal","constraints":[],'
                '"activate_skill_action":false,"activate_skill_evidence":false,"need_profile_read":false,'
                '"next_step":"respond_now","reply_draft":"我们现在定计划。"}'
            )
        return FakeResp("{}")

    def stream(self, messages):
        _ = messages
        yield FakeResp("A")
        yield FakeResp("B")


def _profile_retriever(_sid: str):
    return {"name": "测试用户", "content": "- 压力偏高"}


def _kb_retriever(_q: str):
    return [
        {
            "guideId": "guide-1",
            "title": "压力指南",
            "page": 3,
            "nodeId": "node-3",
            "snippet": "压力管理建议",
        }
    ]


def test_core_optional_loop_budget_caps():
    graph = build_chat_graph(
        flash_llm=FakeModel("FLASH"),
        deepseek_llm=FakeModel("DEEP"),
        profile_retriever=_profile_retriever,
        kb_retriever=_kb_retriever,
    )

    result = graph.invoke(
        {
            "session_id": "s1",
            "message": "我想要有依据的解释，并且也想做个量表看看。",
        }
    )

    assert int(result.get("llm_call_count", 999)) <= 3
    tool_counts = result.get("agent_tool_counts") or {}
    assert int(tool_counts.get("tool_doc_retrieve", 0)) <= 1
    assert int(tool_counts.get("tool_profile_read", 0)) <= 1


def test_defer_output_is_predictable_and_safe():
    graph = build_chat_graph(
        flash_llm=FakeModel("FLASH"),
        deepseek_llm=FakeModel("DEEP"),
        profile_retriever=_profile_retriever,
        kb_retriever=_kb_retriever,
    )

    result = graph.invoke(
        {
            "session_id": "s2",
            "message": "我想要依据、量表、再详细解释一次。",
        }
    )

    assert isinstance(result.get("defer_reason"), str)
    if result.get("defer_reason"):
        assert result.get("activate_skill_action") is False
        assert result.get("activate_skill_evidence") is False


def test_defer_round_still_completes_stream():
    graph = build_chat_graph(
        flash_llm=FakeModel("FLASH"),
        deepseek_llm=FakeModel("DEEP"),
        profile_retriever=_profile_retriever,
        kb_retriever=_kb_retriever,
    )

    events = list(
        run_graph_stream(
            graph,
            "s3",
            "我想看依据，还想做量表并得到完整分析。",
        )
    )

    assert events
    assert events[-1]["type"] == "done"


def test_executable_plan_state_is_generated_with_step_status():
    graph = build_chat_graph(
        flash_llm=PlanJsonModel(),
        deepseek_llm=PlanJsonModel(),
        profile_retriever=_profile_retriever,
        kb_retriever=_kb_retriever,
    )

    result = graph.invoke({"session_id": "plan-s1", "message": "最近状态很乱"})
    plan_state = result.get("plan_state")

    assert isinstance(plan_state, dict)
    assert plan_state.get("goal") == "先稳定再复盘"
    steps = plan_state.get("steps")
    assert isinstance(steps, list) and len(steps) == 2
    assert steps[0]["status"] == "in_progress"
    assert plan_state.get("current_step_index") == 0
    assert plan_state.get("status") == "active"


def test_plan_state_advances_after_tool_result_completed():
    graph = build_chat_graph(
        flash_llm=PlanJsonModel(),
        deepseek_llm=PlanJsonModel(),
        profile_retriever=_profile_retriever,
        kb_retriever=_kb_retriever,
    )

    shared_plan: dict[str, object] = {}
    list(run_graph_stream(graph, "plan-s2", "我很焦虑", plan_state=shared_plan))

    assert shared_plan.get("status") == "active"
    steps_before = shared_plan.get("steps")
    assert isinstance(steps_before, list) and steps_before[0]["status"] == "in_progress"

    events = list(
        run_graph_stream(
            graph,
            "plan-s2",
            "我做完了",
            tool_result={"tool_id": "tool_breathing", "status": "completed", "summary": "完成练习"},
            plan_state=shared_plan,
        )
    )

    steps_after = shared_plan.get("steps")
    assert isinstance(steps_after, list)
    assert steps_after[0]["status"] == "done"
    assert any(event["type"] == "plan_meta" for event in events)


def test_plan_state_does_not_advance_with_unrelated_tool_result():
    graph = build_chat_graph(
        flash_llm=PlanJsonModel(),
        deepseek_llm=PlanJsonModel(),
        profile_retriever=_profile_retriever,
        kb_retriever=_kb_retriever,
    )

    shared_plan: dict[str, object] = {}
    list(run_graph_stream(graph, "plan-s3", "我很焦虑", plan_state=shared_plan))
    before_steps = shared_plan.get("steps")
    assert isinstance(before_steps, list)
    assert before_steps[0]["status"] == "in_progress"

    list(
        run_graph_stream(
            graph,
            "plan-s3",
            "我先做了别的",
            tool_result={"tool_id": "tool_problem_solving", "status": "completed", "summary": "完成了问题卡"},
            plan_state=shared_plan,
        )
    )
    after_steps = shared_plan.get("steps")
    assert isinstance(after_steps, list)
    assert after_steps[0]["status"] == "in_progress"


def test_semantic_replan_keeps_completed_step_mapping():
    graph = build_chat_graph(
        flash_llm=SemanticReplanModel(),
        deepseek_llm=SemanticReplanModel(),
        profile_retriever=_profile_retriever,
        kb_retriever=_kb_retriever,
    )

    shared_plan: dict[str, object] = {}
    list(run_graph_stream(graph, "plan-s4", "第一轮", plan_state=shared_plan))
    list(
        run_graph_stream(
            graph,
            "plan-s4",
            "第二轮重排",
            tool_result={"tool_id": "tool_breathing", "status": "completed", "summary": "完成呼吸"},
            plan_state=shared_plan,
        )
    )

    steps = shared_plan.get("steps")
    assert isinstance(steps, list) and len(steps) == 2
    breathing_step = next((step for step in steps if "呼吸" in str(step.get("text"))), None)
    assert isinstance(breathing_step, dict)
    assert breathing_step.get("status") == "done"


def test_graph_passes_recent_messages_into_core_context():
    model = PromptCapturePlanModel()
    graph = build_chat_graph(
        flash_llm=model,
        deepseek_llm=model,
        profile_retriever=_profile_retriever,
        kb_retriever=_kb_retriever,
    )

    list(
        run_graph_stream(
            graph,
            "plan-s5",
            "今天还是有点睡不着",
            recent_messages=[
                {"role": "user", "content": "我昨晚也失眠"},
                {"role": "assistant", "content": "我们先做一个短呼吸练习"},
            ],
        )
    )

    assert "recent_messages" in model.last_prompt
    assert "我昨晚也失眠" in model.last_prompt


def test_scene_and_stage_should_remain_locked_within_round():
    model = SceneStageLockModel()
    graph = build_chat_graph(
        flash_llm=model,
        deepseek_llm=model,
        profile_retriever=_profile_retriever,
        kb_retriever=_kb_retriever,
    )

    result = graph.invoke({"session_id": "scene-lock-1", "message": "我现在很难受"})

    assert result.get("scene") == "venting"
    assert result.get("stage") == "supportive_inquiry"
    assert isinstance(result.get("technique"), str)
