from fastapi.testclient import TestClient

from app.main import create_app


class FakeServices:
    def list_guides(self):
        return []

    def list_documents_admin(self):
        return []

    def get_guide(self, guide_id: str):
        return None

    def get_index_preview(self, guide_id: str):
        return None

    def get_index_status(self, guide_id: str):
        return None

    def get_guide_pdf(self, guide_id: str):
        return None

    def get_guide_node(self, guide_id: str, node_id: str):
        return None

    def enqueue_index(self, guide_id: str):
        return {"ok": True}

    def stream_chat(self, session_id: str, message: str, user_id: str = "demo-user", selected_role: str = "owl", tool_result=None):
        _ = session_id
        _ = message
        _ = user_id
        _ = selected_role
        _ = tool_result
        yield {"type": "done", "data": {}}

    def get_profile_overview(self, user_id: str):
        return {"user_id": user_id, "display_name": "李同学", "recent_facts": []}

    def create_mood_checkin(self, user_id: str, payload: dict):
        return {"ok": True, "user_id": user_id, "payload": payload}

    def list_counseling_bookings(self, user_id: str):
        return [{"id": "b1", "user_id": user_id, "counselor_name": "王老师", "slot": "周二 10:30"}]

    def create_counseling_booking(self, payload: dict):
        return {"ok": True, "item": {"id": "b2", **payload}}

    def upload_report(self, user_id: str, filename: str, content: bytes, content_type: str):
        return {
            "ok": True,
            "item": {"id": "r1", "user_id": user_id, "title": filename},
            "parsed_summary": "报告要点：示例摘要",
            "size": len(content),
            "content_type": content_type,
        }


def test_profile_booking_and_report_routes():
    app = create_app(FakeServices())
    client = TestClient(app)

    overview = client.get("/api/profile/demo-user/overview")
    assert overview.status_code == 200
    assert overview.json()["user_id"] == "demo-user"

    mood = client.post(
        "/api/profile/demo-user/mood-checkins",
        json={"mood": "knot", "color": "#A78BFA", "note": "有点焦虑", "ai_response": "先呼吸"},
    )
    assert mood.status_code == 200
    assert mood.json()["ok"] is True

    bookings = client.get("/api/counseling/bookings", params={"user_id": "demo-user"})
    assert bookings.status_code == 200
    assert bookings.json()["items"][0]["counselor_name"] == "王老师"

    create_booking = client.post(
        "/api/counseling/bookings",
        json={
            "user_id": "demo-user",
            "counselor_name": "李老师",
            "slot": "周三 14:00",
            "note": "首次咨询",
        },
    )
    assert create_booking.status_code == 200
    assert create_booking.json()["ok"] is True

    report = client.post(
        "/api/reports/upload",
        data={"user_id": "demo-user", "title": "test-report.pdf"},
        files={"file": ("test-report.pdf", b"%PDF-1.4\n%fake", "application/pdf")},
    )
    assert report.status_code == 200
    assert report.json()["ok"] is True
    assert "parsed_summary" in report.json()
