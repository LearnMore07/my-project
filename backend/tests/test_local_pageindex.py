from __future__ import annotations

import tempfile
from pathlib import Path

from app.services import AppConfig, DefaultServices


class LocalStubServices(DefaultServices):
    def __init__(self, config: AppConfig, guide: dict):
        self._guide = guide
        self.patches: list[tuple[str, str, dict]] = []
        super().__init__(config)

    def _create_graph(self):
        return None

    def get_guide(self, guide_id: str):
        return self._guide if guide_id == self._guide["id"] else None

    def _download_file(self, url: str) -> str:
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
        tmp.write(b"fake-pdf")
        tmp.flush()
        tmp.close()
        return tmp.name

    def _pb_patch(self, collection: str, record_id: str, payload: dict):
        self.patches.append((collection, record_id, payload))


def test_local_enqueue_index_creates_local_doc_and_marks_ready(tmp_path: Path):
    guide = {
        "id": "guide-1",
        "title": "焦虑自助手册",
        "file_url": "http://example.com/guide-1.pdf",
        "pageindex_doc_id": None,
    }
    config = AppConfig(
        pageindex_local_mode=True,
        pageindex_local_index_dir=str(tmp_path),
    )
    services = LocalStubServices(config, guide)

    result = services.enqueue_index("guide-1")

    assert result["ok"] is True
    assert result["status"] == "ready"
    assert result["pageindex_doc_id"].startswith("local_")
    assert any(p[2].get("index_status") == "ready" for p in services.patches)
    index_file = tmp_path / f"{result['pageindex_doc_id']}.json"
    assert index_file.exists()


def test_get_guide_node_reads_local_index_file(tmp_path: Path):
    doc_id = "local_guide-1"
    (tmp_path / f"{doc_id}.json").write_text(
        '{"doc_id":"local_guide-1","nodes":[{"node_id":"node-1","page":7,"content":"呼吸训练步骤"}]}'
    )

    guide = {
        "id": "guide-1",
        "title": "焦虑自助手册",
        "file_url": "http://example.com/guide-1.pdf",
        "pageindex_doc_id": doc_id,
    }
    config = AppConfig(pageindex_local_mode=True, pageindex_local_index_dir=str(tmp_path))
    services = LocalStubServices(config, guide)

    node = services.get_guide_node("guide-1", "node-1")

    assert node is not None
    assert node["page"] == 7
    assert "呼吸训练" in node["content"]
