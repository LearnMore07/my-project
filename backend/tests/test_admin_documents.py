from fastapi.testclient import TestClient

from app.main import create_app


class FakeServices:
    def list_guides(self):
        return []

    def get_guide(self, guide_id: str):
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

    def list_documents_admin(self):
        return [
            {
                "id": "doc-1",
                "title": "焦虑自助手册",
                "category": "情绪调节",
                "published": True,
                "index_status": "ready",
                "pageindex_doc_id": "local_doc-1",
                "file_url": "http://files/doc-1.pdf",
                "created": "2026-03-04T11:00:00Z",
            }
        ]

    def get_index_preview(self, guide_id: str):
        return {
            "doc_id": "local_doc-1",
            "tree": {"title": "root", "children": [{"title": "第1章", "node_id": "n1", "children": []}]},
            "nodes": [{"node_id": "n1", "page": 3, "snippet": "呼吸练习", "content": "详细内容"}],
        }


def test_admin_documents_list_and_preview():
    app = create_app(FakeServices())
    client = TestClient(app)

    docs = client.get("/admin/documents")
    preview = client.get("/admin/documents/doc-1/index-preview")

    assert docs.status_code == 200
    assert docs.json()["items"][0]["id"] == "doc-1"

    assert preview.status_code == 200
    assert preview.json()["doc_id"] == "local_doc-1"
    assert preview.json()["nodes"][0]["node_id"] == "n1"


def test_admin_reindex_endpoint():
    app = create_app(FakeServices())
    client = TestClient(app)

    response = client.post("/admin/documents/doc-1/reindex")

    assert response.status_code == 200
    assert response.json()["ok"] is True
