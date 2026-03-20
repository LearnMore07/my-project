from __future__ import annotations

import json
from pathlib import Path

from app.services import AppConfig, DefaultServices


class KBStubServices(DefaultServices):
    def __init__(self, config: AppConfig, guides: list[dict]):
        self._guides = guides
        super().__init__(config)

    def _create_graph(self):
        return None

    def list_guides(self):
        return self._guides


def test_doc_retrieve_uses_local_pageindex_nodes(tmp_path: Path):
    doc_id = "local_guide-1"
    index_payload = {
        "doc_id": doc_id,
        "nodes": [
            {
                "node_id": "node-3",
                "page": 3,
                "snippet": "拖延常见成因：回避失败焦虑",
                "content": "拖延并不一定是懒，常见机制是回避焦虑和完美主义压力。",
            },
            {
                "node_id": "node-8",
                "page": 8,
                "snippet": "睡眠节律建议",
                "content": "固定起床时间，避免睡前高唤醒活动。",
            },
        ],
    }
    (tmp_path / f"{doc_id}.json").write_text(json.dumps(index_payload, ensure_ascii=False), encoding="utf-8")

    guides = [
        {
            "id": "guide-1",
            "title": "走你！拖延",
            "pageindex_doc_id": doc_id,
            "published": True,
            "index_status": "ready",
        }
    ]
    config = AppConfig(pageindex_local_mode=True, pageindex_local_index_dir=str(tmp_path))
    services = KBStubServices(config, guides)

    docs = services._retrieve_kb_docs("为什么我总是拖延")

    assert docs
    top = docs[0]
    assert top["guideId"] == "guide-1"
    assert top["title"] == "走你！拖延"
    assert top["page"] == 3
    assert top["nodeId"] == "node-3"
    assert "拖延" in top["snippet"]


def test_kb_catalog_should_expose_pageindex_coverage_hints(tmp_path: Path):
    doc_id = "local_guide-2"
    (tmp_path / f"{doc_id}.json").write_text(
        json.dumps(
            {
                "doc_id": doc_id,
                "nodes": [
                    {
                        "node_id": "node-1",
                        "page": 2,
                        "snippet": "焦虑躯体反应与呼吸节律",
                        "content": "焦虑会带来心跳变快、呼吸急促，可用呼气更长来降速。",
                    },
                    {
                        "node_id": "node-2",
                        "page": 5,
                        "snippet": "考试前晚睡眠微步骤",
                        "content": "固定起床点，睡前降低唤醒，避免长时间刷手机。",
                    },
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    guides = [
        {
            "id": "guide-2",
            "title": "焦虑与睡眠",
            "pageindex_doc_id": doc_id,
            "published": True,
            "index_status": "ready",
        }
    ]
    config = AppConfig(pageindex_local_mode=True, pageindex_local_index_dir=str(tmp_path))
    services = KBStubServices(config, guides)

    catalog = services._build_kb_catalog()

    assert len(catalog) == 1
    entry = catalog[0]
    assert entry["title"] == "焦虑与睡眠"
    assert entry["node_count"] == 2
    assert any("焦虑躯体反应" in hint for hint in entry["hints"])
