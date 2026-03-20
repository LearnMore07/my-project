from __future__ import annotations

from app.graph import build_chat_graph, run_graph_stream


class FakeResp:
    def __init__(self, content: str):
        self.content = content


class FakeModel:
    def invoke(self, messages):
        text = "\n".join(str(m.get("content", "")) for m in messages if isinstance(m, dict))
        if '"reply_draft"' in text:
            if "依据" in text or "推荐阅读" in text:
                return FakeResp(
                    '{"reply_strategy":"supportive_structured","intent_frame":"explore",'
                    '"need_evidence_level":"strong","activate_skill_action":false,'
                    '"activate_skill_evidence":true,"need_profile_read":true,'
                    '"next_step":"run_agent_tool","reply_draft":"我先调取相关依据。"}'
                )
            return FakeResp(
                '{"reply_strategy":"brief_support","intent_frame":"vent",'
                '"need_evidence_level":"none","activate_skill_action":false,'
                '"activate_skill_evidence":false,"need_profile_read":true,'
                '"next_step":"run_agent_tool","reply_draft":"我先看看你的档案重点。"}'
            )
        if '"requested_tools"' in text:
            return FakeResp(
                '{"need_evidence_level":"strong","should_retrieve":true,'
                '"kb_query":"压力 推荐阅读","requested_tools":["tool_doc_retrieve"]}'
            )
        if '"risk_level"' in text and "安全分诊器" in text:
            return FakeResp('{"risk_level":"R0","route":"normal","constraints":[]}')
        if '"user_tool_intent"' in text:
            return FakeResp(
                '{"user_tool_intent":"tool_problem_solving","scale_intent":"",'
                '"action_card":{"title":"先做一步","description":"先拆一件小事","primary_label":"开始","secondary_label":"稍后"}}'
            )
        return FakeResp("{}")

    def stream(self, messages):
        _ = messages
        yield FakeResp("A")
        yield FakeResp("B")


class FailingModel:
    def invoke(self, messages):
        _ = messages
        raise RuntimeError("invoke failed")

    def stream(self, messages):
        _ = messages
        raise RuntimeError("stream failed")


def _profile_retriever(_sid: str):
    return {"name": "测试用户", "content": "- 事实层摘要"}


def _kb_retriever(_q: str):
    return [
        {
            "guideId": "guide-1",
            "title": "压力指南",
            "page": 2,
            "nodeId": "node-2",
            "snippet": "相关建议",
        }
    ]


def test_stream_event_skeleton_order_non_greeting():
    graph = build_chat_graph(
        flash_llm=FakeModel(),
        deepseek_llm=FakeModel(),
        profile_retriever=_profile_retriever,
        kb_retriever=_kb_retriever,
    )

    events = list(run_graph_stream(graph, "s1", "给我一些依据和推荐阅读"))
    event_types = [event["type"] for event in events]

    assert event_types[0] == "round_start"
    assert "profile_meta" in event_types
    assert "kb_meta" in event_types
    assert "plan_meta" in event_types
    assert "answer_delta" in event_types
    assert event_types[-1] == "done"

    # Canonical skeleton should not emit deprecated archive_meta.
    assert "archive_meta" not in event_types


def test_stream_done_is_always_emitted_when_answer_llm_fails():
    graph = build_chat_graph(
        flash_llm=FailingModel(),
        deepseek_llm=FailingModel(),
        profile_retriever=_profile_retriever,
        kb_retriever=_kb_retriever,
    )

    events = list(run_graph_stream(graph, "s2", "我有点难受"))
    assert events
    assert events[-1]["type"] == "done"
