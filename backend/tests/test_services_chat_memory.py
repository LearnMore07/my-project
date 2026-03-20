from __future__ import annotations

from app import services as services_module
from app.services import AppConfig, DefaultServices


class MemoryStubServices(DefaultServices):
    def _create_graph(self):
        return object()


def test_stream_chat_reuses_recent_messages_by_session(monkeypatch):
    captured_recent_messages: list[list[dict[str, str]]] = []

    def fake_run_graph_stream(
        graph,
        session_id,
        message,
        selected_role="owl",
        tool_result=None,
        plan_state=None,
        session_state=None,
        recent_messages=None,
    ):
        _ = graph
        _ = session_id
        _ = selected_role
        _ = tool_result
        _ = plan_state
        _ = session_state
        captured_recent_messages.append(list(recent_messages or []))
        yield {"type": "answer_delta", "data": {"text": f"答复:{message}"}}
        yield {"type": "done", "data": {}}

    monkeypatch.setattr(services_module, "run_graph_stream", fake_run_graph_stream)
    services = MemoryStubServices(AppConfig())

    list(services.stream_chat("session-1", "第一句"))
    list(services.stream_chat("session-1", "第二句"))

    assert captured_recent_messages[0] == []
    assert len(captured_recent_messages[1]) == 2
    assert captured_recent_messages[1][0]["role"] == "user"
    assert captured_recent_messages[1][0]["content"] == "第一句"
    assert captured_recent_messages[1][1]["role"] == "assistant"
    assert "答复:第一句" in captured_recent_messages[1][1]["content"]
