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

    def get_guide_node(self, guide_id: str, node_id: str):
        return None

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
        yield {"type": "done", "data": {}}

    def enqueue_index(self, guide_id: str):
        return {"ok": True, "guide_id": guide_id, "status": "ready"}

    def get_index_status(self, guide_id: str):
        return {
            "guide_id": guide_id,
            "index_status": "processing",
            "progress": 60,
            "node_count": 0,
            "message": "索引处理中",
        }

    def get_guide_pdf(self, guide_id: str):
        return b"%PDF-1.4\n%fake\n", "application/pdf"


def test_admin_status_and_pdf_preview_routes():
    app = create_app(FakeServices())
    client = TestClient(app)

    status_resp = client.get("/admin/documents/doc-1/status")
    pdf_resp = client.get("/admin/documents/doc-1/pdf")

    assert status_resp.status_code == 200
    assert status_resp.json()["progress"] == 60

    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"].startswith("application/pdf")
    assert pdf_resp.content.startswith(b"%PDF")
