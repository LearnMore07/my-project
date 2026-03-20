from fastapi.testclient import TestClient

from app.main import create_app


class FakeServices:
    def stream_chat(
        self,
        session_id: str,
        message: str,
        user_id: str = "demo-user",
        selected_role: str = "owl",
        tool_result=None,
    ):
        _ = user_id
        _ = selected_role
        _ = tool_result
        events = [
            {"type": "profile_meta", "data": {"name": "默认档案", "content": "- 压力较高"}},
            {
                "type": "kb_meta",
                "data": {
                    "hit_count": 1,
                    "docs": [
                        {
                            "guideId": "guide-1",
                            "title": "焦虑自助手册",
                            "page": 5,
                            "nodeId": "node-1",
                            "snippet": "呼吸训练",
                        }
                    ],
                },
            },
            {"type": "reasoning_meta", "data": {"steps": ["识别焦虑", "检索心理指南"]}},
            {"type": "answer_delta", "data": {"text": "我们先一起深呼吸。"}},
            {"type": "done", "data": {}},
        ]
        for event in events:
            yield event


def test_chat_stream_emits_expected_sse_events():
    app = create_app(FakeServices())
    client = TestClient(app)

    with client.stream("POST", "/api/chat/stream", json={"session_id": "s1", "message": "我很焦虑"}) as response:
        assert response.status_code == 200
        body = "".join(chunk.decode("utf-8") for chunk in response.iter_raw())

    assert "event: kb_meta" in body
    assert "event: answer_delta" in body
    assert "event: done" in body
    assert "guide-1" in body
