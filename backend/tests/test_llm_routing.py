from __future__ import annotations

from app.graph import build_chat_graph, run_graph_stream


class FakeResp:
    def __init__(self, content: str):
        self.content = content


class SkillJsonModel:
    def __init__(self, name: str):
        self.name = name
        self.stream_called = False

    def invoke(self, messages):
        text = "\n".join(str(m.get("content", "")) for m in messages if isinstance(m, dict))
        if '"reply_draft"' in text:
            if "我觉得自己很不幸" in text or "依据和推荐阅读" in text:
                return FakeResp(
                    '{"reply_strategy":"supportive_structured","intent_frame":"explore",'
                    '"need_evidence_level":"strong","activate_skill_action":false,'
                    '"activate_skill_evidence":true,"need_profile_read":true,'
                    '"next_step":"run_agent_tool","reply_draft":"我先调取依据，再给你结论。"}'
                )
            if "拖延" in text:
                return FakeResp(
                    '{"reply_strategy":"supportive_structured","intent_frame":"solve",'
                    '"need_evidence_level":"light","activate_skill_action":true,'
                    '"activate_skill_evidence":false,"need_profile_read":false,'
                    '"next_step":"offer_user_tool","user_tool_intent":"tool_behavior_activation",'
                    '"plan_summary":"先启动后复盘","turn_plan":["2分钟启动","记录阻力","复盘"],'
                    '"reply_draft":"先做一个 2 分钟启动动作，完成后告诉我结果。"}'
                )
            return FakeResp(
                '{"reply_strategy":"brief_support","intent_frame":"vent",'
                '"need_evidence_level":"none","activate_skill_action":false,'
                '"activate_skill_evidence":false,"need_profile_read":false,'
                '"next_step":"respond_now","reply_draft":"我在，你已经很努力了。先说说最困扰你的那一件事。"}'
            )
        if '"requested_tools"' in text:
            return FakeResp(
                '{"need_evidence_level":"strong","should_retrieve":true,'
                '"kb_query":"拖延 机制 推荐阅读","requested_tools":["tool_doc_retrieve"]}'
            )
        if '"risk_level"' in text and "安全分诊器" in text:
            return FakeResp('{"risk_level":"R0","route":"normal","constraints":[]}')
        if '"user_tool_intent"' in text:
            return FakeResp(
                '{"user_tool_intent":"tool_problem_solving","scale_intent":"",'
                '"action_card":{"title":"先做一步","description":"先拆可控事项","primary_label":"开始","secondary_label":"稍后"}}'
            )
        return FakeResp("{}")

    def stream(self, messages):
        _ = messages
        self.stream_called = True
        yield FakeResp(f"STREAM_{self.name}_A")
        yield FakeResp(f"STREAM_{self.name}_B")


def _collect_answer(events):
    return "".join(
        e["data"]["text"] for e in events if e["type"] == "answer_delta" and "text" in e["data"]
    )


def test_dialogue_reply_draft_short_circuits_second_answer_llm_call():
    flash = SkillJsonModel("FLASH")
    deepseek = SkillJsonModel("DEEPSEEK")

    graph = build_chat_graph(
        flash_llm=flash,
        deepseek_llm=deepseek,
        profile_retriever=lambda _sid: None,
        kb_retriever=lambda _q: [],
    )

    events = list(run_graph_stream(graph, "s1", "今天有点紧张，怎么放松"))
    answer = _collect_answer(events)
    assert "先说说最困扰你的那一件事" in answer
    # Core now supports streamed JSON parsing; ensure at least one model stream path is exercised.
    assert flash.stream_called is True
    assert deepseek.stream_called is False


def test_explicit_evidence_request_should_emit_profile_and_kb_meta():
    flash = SkillJsonModel("FLASH")
    deepseek = SkillJsonModel("DEEPSEEK")

    graph = build_chat_graph(
        flash_llm=flash,
        deepseek_llm=deepseek,
        profile_retriever=lambda _sid: {"name": "用户", "content": "档案"},
        kb_retriever=lambda _q: [{"guideId": "guide-1", "title": "指南", "page": 1, "nodeId": "n1"}],
    )

    events = list(run_graph_stream(graph, "s1", "我觉得自己很不幸，有没有依据和推荐阅读？"))
    event_types = [e["type"] for e in events]
    assert "profile_meta" in event_types
    assert "kb_meta" in event_types


def test_procrastination_loss_of_control_should_offer_action_card():
    flash = SkillJsonModel("FLASH")
    deepseek = SkillJsonModel("DEEPSEEK")

    graph = build_chat_graph(
        flash_llm=flash,
        deepseek_llm=deepseek,
        profile_retriever=lambda _sid: None,
        kb_retriever=lambda _q: [],
    )

    events = list(
        run_graph_stream(
            graph,
            "s2",
            "我就是啥事都拖延，感觉不受控制，总喜欢做自己喜欢做的事情",
        )
    )
    event_types = [e["type"] for e in events]
    assert "action_card_meta" in event_types
    answer = _collect_answer(events)
    assert "完成后" in answer
