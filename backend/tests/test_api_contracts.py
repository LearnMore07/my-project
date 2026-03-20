from fastapi.testclient import TestClient

from app.main import create_app


class FakeServices:
    def list_guides(self):
        return [
            {
                "id": "guide-1",
                "title": "焦虑自助手册",
                "category": "情绪调节",
                "file_url": "http://files/guide-1.pdf",
                "published": True,
                "index_status": "ready",
            }
        ]

    def get_guide(self, guide_id: str):
        return {
            "id": guide_id,
            "title": "焦虑自助手册",
            "category": "情绪调节",
            "file_url": f"http://files/{guide_id}.pdf",
            "published": True,
            "index_status": "ready",
        }

    def get_guide_node(self, guide_id: str, node_id: str):
        return {
            "guide_id": guide_id,
            "node_id": node_id,
            "page": 12,
            "content": "这是一段引用内容",
        }


def test_list_guides_returns_ready_published_guides():
    app = create_app(FakeServices())
    client = TestClient(app)

    response = client.get("/api/guides")

    assert response.status_code == 200
    payload = response.json()
    assert len(payload["guides"]) == 1
    assert payload["guides"][0]["id"] == "guide-1"


def test_get_guide_detail_and_node_lookup():
    app = create_app(FakeServices())
    client = TestClient(app)

    guide_response = client.get("/api/guides/guide-1")
    node_response = client.get("/api/guides/guide-1/node/node-99")

    assert guide_response.status_code == 200
    assert guide_response.json()["guide"]["file_url"].endswith("guide-1.pdf")

    assert node_response.status_code == 200
    node = node_response.json()["node"]
    assert node["page"] == 12
    assert node["node_id"] == "node-99"
