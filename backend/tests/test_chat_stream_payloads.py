from __future__ import annotations

from app.graph import build_chat_graph, run_graph_stream


class FakeResp:
    def __init__(self, content: str):
        self.content = content


class FakeModel:
    def invoke(self, messages):
        text = "\n".join(str(m.get("content", "")) for m in messages if isinstance(m, dict))
        if '"reply_draft"' in text:
            if "推荐阅读" in text or "依据" in text:
                return FakeResp(
                    '{"reply_strategy":"supportive_structured","intent_frame":"explore",'
                    '"need_evidence_level":"strong","activate_skill_action":false,'
                    '"activate_skill_evidence":true,"need_profile_read":true,'
                    '"next_step":"run_agent_tool","reply_draft":"我先调取档案与文档依据。"}'
                )
            return FakeResp(
                '{"reply_strategy":"brief_support","intent_frame":"vent",'
                '"need_evidence_level":"none","activate_skill_action":false,'
                '"activate_skill_evidence":false,"need_profile_read":true,'
                '"next_step":"run_agent_tool","reply_draft":"我先看一下你的档案线索。"}'
            )
        if '"requested_tools"' in text:
            return FakeResp(
                '{"need_evidence_level":"strong","should_retrieve":true,'
                '"kb_query":"压力 拖延 指南","requested_tools":["tool_doc_retrieve"]}'
            )
        if '"risk_level"' in text and "安全分诊器" in text:
            return FakeResp('{"risk_level":"R0","route":"normal","constraints":[]}')
        return FakeResp("{}")

    def stream(self, messages):
        _ = messages
        yield FakeResp("先承接")
        yield FakeResp("再建议")


def _profile_retriever(_sid: str):
    return {"name": "小王", "content": "- 最近学业压力波动\n- 偏好具体步骤"}


def _kb_retriever(_q: str):
    return [
        {
            "guideId": "guide-1",
            "title": "压力是生活的甜点",
            "page": 5,
            "nodeId": "node-5",
            "snippet": "压力并非只有负面作用。",
        },
        {
            "guideId": "guide-2",
            "title": "走你！拖延",
            "page": 3,
            "nodeId": "node-3",
            "snippet": "拖延常由回避机制维持。",
        },
    ]


def test_kb_meta_payload_contains_hit_and_citations():
    graph = build_chat_graph(
        flash_llm=FakeModel(),
        deepseek_llm=FakeModel(),
        profile_retriever=_profile_retriever,
        kb_retriever=_kb_retriever,
    )

    events = list(run_graph_stream(graph, "s1", "有依据吗？请给我推荐阅读"))
    kb_event = next((event for event in events if event["type"] == "kb_meta"), None)

    assert kb_event is not None
    payload = kb_event["data"]
    assert payload["hit_count"] == 2
    docs = payload["docs"]
    assert isinstance(docs, list)
    assert len(docs) == 2
    for doc in docs:
        assert isinstance(doc.get("guideId"), str) and doc["guideId"]
        assert isinstance(doc.get("title"), str) and doc["title"]
        assert doc.get("page") is not None
        assert isinstance(doc.get("nodeId"), str) and doc["nodeId"]
        assert isinstance(doc.get("snippet"), str) and doc["snippet"]


def test_profile_meta_payload_contains_bubble_content():
    graph = build_chat_graph(
        flash_llm=FakeModel(),
        deepseek_llm=FakeModel(),
        profile_retriever=_profile_retriever,
        kb_retriever=lambda _q: [],
    )

    events = list(run_graph_stream(graph, "s2", "最近状态不太好"))
    profile_event = next((event for event in events if event["type"] == "profile_meta"), None)

    assert profile_event is not None
    payload = profile_event["data"]
    assert payload["name"] == "小王"
    assert "学业压力" in payload["content"]
    assert events[-1]["type"] == "done"
