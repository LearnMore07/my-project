from __future__ import annotations

import io
import json
import os
import re
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Protocol

import requests
from pypdf import PdfReader

from .graph import build_chat_graph, run_graph_stream
from .models import Guide, GuideNode, StreamEvent


def _as_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _load_env_files(env_files: list[Path] | None = None) -> None:
    files = env_files or [
        Path(__file__).resolve().parents[1] / ".env",
        Path(__file__).resolve().parents[2] / ".env",
    ]
    for env_path in files:
        if not env_path.exists():
            continue
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            if line.startswith("export "):
                line = line[7:].strip()
            key, value = line.split("=", 1)
            key = key.strip()
            value = value.strip().strip("\"'")
            if key and key not in os.environ:
                os.environ[key] = value


class ServiceProtocol(Protocol):
    def list_guides(self) -> list[dict[str, Any]]: ...
    def list_documents_admin(self) -> list[dict[str, Any]]: ...

    def get_guide(self, guide_id: str) -> dict[str, Any] | None: ...
    def get_index_preview(self, guide_id: str) -> dict[str, Any] | None: ...
    def get_index_status(self, guide_id: str) -> dict[str, Any] | None: ...
    def get_guide_pdf(self, guide_id: str) -> tuple[bytes, str] | None: ...

    def get_guide_node(self, guide_id: str, node_id: str) -> dict[str, Any] | None: ...

    def stream_chat(
        self,
        session_id: str,
        message: str,
        user_id: str = "demo-user",
        selected_role: str = "owl",
        tool_result: dict[str, Any] | None = None,
    ) -> Iterable[dict[str, Any]]: ...

    def enqueue_index(self, guide_id: str) -> dict[str, Any]: ...
    def get_profile_overview(self, user_id: str) -> dict[str, Any]: ...
    def create_mood_checkin(self, user_id: str, payload: dict[str, Any]) -> dict[str, Any]: ...
    def list_counseling_bookings(self, user_id: str) -> list[dict[str, Any]]: ...
    def create_counseling_booking(self, payload: dict[str, Any]) -> dict[str, Any]: ...
    def upload_report(
        self,
        user_id: str,
        filename: str,
        content: bytes,
        content_type: str,
    ) -> dict[str, Any]: ...


@dataclass
class AppConfig:
    pocketbase_url: str = "http://127.0.0.1:8090"
    pocketbase_admin_email: str = ""
    pocketbase_admin_password: str = ""
    pageindex_api_key: str = ""
    pageindex_base_url: str = "https://api.pageindex.ai"
    pageindex_local_mode: bool = True
    pageindex_local_index_dir: str = str(Path(__file__).resolve().parents[2] / "data" / "pageindex_local")
    pageindex_local_run_cmd: str = ""
    pageindex_ocr_enabled: bool = True
    pageindex_ocr_language: str = "chi_sim+eng"
    ark_base_url: str = "https://ark.cn-beijing.volces.com/api/v3"
    flash_api_key: str = ""
    flash_model: str = "doubao-seed-1-6-flash-250715"
    deepseek_api_key: str = ""
    deepseek_model: str = "deepseek-v3-1-250821"
    default_user_id: str = "demo-user"

    @classmethod
    def from_env(cls) -> "AppConfig":
        return cls(
            pocketbase_url=os.getenv("POCKETBASE_URL", "http://127.0.0.1:8090"),
            pocketbase_admin_email=os.getenv("POCKETBASE_ADMIN_EMAIL", ""),
            pocketbase_admin_password=os.getenv("POCKETBASE_ADMIN_PASSWORD", ""),
            pageindex_api_key=os.getenv("PAGEINDEX_API_KEY", ""),
            pageindex_base_url=os.getenv("PAGEINDEX_BASE_URL", "https://api.pageindex.ai"),
            pageindex_local_mode=_as_bool(os.getenv("PAGEINDEX_LOCAL_MODE"), True),
            pageindex_local_index_dir=os.getenv(
                "PAGEINDEX_LOCAL_INDEX_DIR",
                str(Path(__file__).resolve().parents[2] / "data" / "pageindex_local"),
            ),
            pageindex_local_run_cmd=os.getenv("PAGEINDEX_LOCAL_RUN_CMD", ""),
            pageindex_ocr_enabled=_as_bool(os.getenv("PAGEINDEX_OCR_ENABLED"), True),
            pageindex_ocr_language=os.getenv("PAGEINDEX_OCR_LANG", "chi_sim+eng"),
            ark_base_url=os.getenv("ARK_BASE_URL", "https://ark.cn-beijing.volces.com/api/v3"),
            flash_api_key=os.getenv("FLASH_API_KEY", ""),
            flash_model=os.getenv("FLASH_MODEL", "doubao-seed-1-6-flash-250715"),
            deepseek_api_key=os.getenv("DEEPSEEK_API_KEY", ""),
            deepseek_model=os.getenv("DEEPSEEK_MODEL", "deepseek-v3-1-250821"),
            default_user_id=os.getenv("DEFAULT_USER_ID", "demo-user"),
        )


class DefaultServices:
    def __init__(self, config: AppConfig | None = None, env_files: list[Path] | None = None) -> None:
        _load_env_files(env_files)
        self.config = config or AppConfig.from_env()
        self._token: str | None = None
        self._session_user: dict[str, str] = {}
        self._session_plan_state: dict[str, dict[str, Any]] = {}
        self._session_state: dict[str, dict[str, Any]] = {}
        self._session_messages: dict[str, list[dict[str, str]]] = {}
        self._graph = self._create_graph()

    def _normalize_recent_messages(self, raw: Any, limit: int = 12) -> list[dict[str, str]]:
        if not isinstance(raw, list):
            return []
        normalized: list[dict[str, str]] = []
        for item in raw[-limit:]:
            if not isinstance(item, dict):
                continue
            role = str(item.get("role") or "").strip().lower()
            if role in {"assistant", "agent", "bot"}:
                role = "assistant"
            elif role in {"user", "human"}:
                role = "user"
            else:
                continue
            content = str(item.get("content") or item.get("text") or "").strip()
            if not content:
                continue
            normalized.append({"role": role, "content": content})
        return normalized[-limit:]

    def _create_graph(self):
        flash_llm = None
        deepseek_llm = None
        try:
            from langchain_openai import ChatOpenAI

            if self.config.flash_api_key:
                flash_llm = ChatOpenAI(
                    model=self.config.flash_model,
                    api_key=self.config.flash_api_key,
                    base_url=self.config.ark_base_url,
                    temperature=0.3,
                )
            if self.config.deepseek_api_key:
                deepseek_llm = ChatOpenAI(
                    model=self.config.deepseek_model,
                    api_key=self.config.deepseek_api_key,
                    base_url=self.config.ark_base_url,
                    temperature=0.4,
                )
        except Exception:
            flash_llm = None
            deepseek_llm = None

        # Core requirement: chat pipeline should prefer DeepSeek end-to-end.
        chat_llm = deepseek_llm or flash_llm
        return build_chat_graph(
            flash_llm=chat_llm,
            deepseek_llm=chat_llm,
            profile_retriever=self._retrieve_profile,
            kb_retriever=self._retrieve_kb_docs,
            kb_catalog_provider=self._build_kb_catalog,
        )

    def _auth_headers(self) -> dict[str, str]:
        if self._token:
            return {"Authorization": self._token}
        if not self.config.pocketbase_admin_email or not self.config.pocketbase_admin_password:
            return {}
        payload = {
            "identity": self.config.pocketbase_admin_email,
            "password": self.config.pocketbase_admin_password,
        }
        candidates = [
            f"{self.config.pocketbase_url}/api/collections/_superusers/auth-with-password",
            f"{self.config.pocketbase_url}/api/admins/auth-with-password",
        ]
        token = None
        for url in candidates:
            try:
                resp = requests.post(url, json=payload, timeout=10)
                if resp.status_code == 404:
                    continue
                resp.raise_for_status()
                token = resp.json().get("token")
                if token:
                    break
            except requests.HTTPError:
                continue
        self._token = token
        return {"Authorization": self._token} if self._token else {}

    def _pb_get(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        headers = self._auth_headers()
        resp = requests.get(f"{self.config.pocketbase_url}{path}", params=params, headers=headers, timeout=20)
        resp.raise_for_status()
        return resp.json()

    def _pb_patch(self, collection: str, record_id: str, payload: dict[str, Any]) -> None:
        headers = self._auth_headers()
        resp = requests.patch(
            f"{self.config.pocketbase_url}/api/collections/{collection}/records/{record_id}",
            json=payload,
            headers=headers,
            timeout=20,
        )
        resp.raise_for_status()

    def _pb_post(
        self,
        path: str,
        payload: dict[str, Any] | None = None,
        files: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        headers = self._auth_headers()
        if files:
            resp = requests.post(
                f"{self.config.pocketbase_url}{path}",
                data=payload or {},
                files=files,
                headers=headers,
                timeout=60,
            )
        else:
            resp = requests.post(
                f"{self.config.pocketbase_url}{path}",
                json=payload or {},
                headers=headers,
                timeout=60,
            )
        resp.raise_for_status()
        return resp.json()

    def _safe_json_loads(self, raw: str | None) -> dict[str, Any]:
        if not raw:
            return {}
        try:
            value = json.loads(raw)
            return value if isinstance(value, dict) else {}
        except Exception:
            return {}

    def _map_pb_document(self, item: dict[str, Any]) -> dict[str, Any]:
        file_name = item.get("file")
        file_url = ""
        if file_name:
            file_url = f"{self.config.pocketbase_url}/api/files/documents/{item['id']}/{file_name}"
        return Guide(
            id=item["id"],
            title=item.get("title", "未命名指南"),
            category=item.get("category"),
            file_url=file_url,
            published=item.get("published", False),
            index_status=item.get("index_status", "pending"),
            pageindex_doc_id=item.get("pageindex_doc_id"),
            created=item.get("created"),
        ).model_dump()

    def _download_file(self, url: str) -> str:
        resp = requests.get(url, timeout=120)
        resp.raise_for_status()
        tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
        tmp.write(resp.content)
        tmp.flush()
        tmp.close()
        return tmp.name

    def _pageindex_headers(self) -> dict[str, str]:
        if not self.config.pageindex_api_key:
            return {}
        return {"Authorization": f"Bearer {self.config.pageindex_api_key}"}

    def _pageindex_upload_pdf(self, file_path: str) -> str:
        with open(file_path, "rb") as pdf:
            resp = requests.post(
                f"{self.config.pageindex_base_url}/doc/",
                headers=self._pageindex_headers(),
                files={"file": ("guide.pdf", pdf, "application/pdf")},
                timeout=300,
            )
        resp.raise_for_status()
        payload = resp.json()
        return payload.get("doc_id") or payload.get("id") or ""

    def _local_index_file(self, doc_id: str) -> Path:
        index_dir = Path(self.config.pageindex_local_index_dir)
        index_dir.mkdir(parents=True, exist_ok=True)
        return index_dir / f"{doc_id}.json"

    def _pageindex_local_index_pdf(self, guide_id: str, guide_title: str, file_path: str) -> str:
        doc_id = f"local_{guide_id}"
        index_file = self._local_index_file(doc_id)
        input_for_index = self._ocr_pdf_if_needed(file_path)
        if self.config.pageindex_local_run_cmd:
            cmd = self.config.pageindex_local_run_cmd.format(
                input_pdf=input_for_index,
                output_dir=self.config.pageindex_local_index_dir,
                doc_id=doc_id,
            )
            subprocess.run(cmd, shell=True, check=True)
            if index_file.exists():
                return doc_id

        # Default local behavior: always rebuild index from current PDF.
        payload = self._build_pdf_local_index(doc_id, guide_id, guide_title, input_for_index)
        index_file.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        return doc_id

    def _ocr_pdf_if_needed(self, input_pdf: str) -> str:
        if not self.config.pageindex_ocr_enabled:
            return input_pdf
        ocr_output = tempfile.NamedTemporaryFile(delete=False, suffix=".pdf")
        ocr_output_path = ocr_output.name
        ocr_output.close()
        cmd = [
            "ocrmypdf",
            "--skip-text",
            "--quiet",
            "-l",
            self.config.pageindex_ocr_language,
            input_pdf,
            ocr_output_path,
        ]
        try:
            subprocess.run(cmd, check=True)
            return ocr_output_path
        except Exception:
            # If OCR toolchain fails, keep original PDF flow to avoid hard block.
            return input_pdf

    def _build_pdf_local_index(
        self,
        doc_id: str,
        guide_id: str,
        guide_title: str,
        file_path: str,
    ) -> dict[str, Any]:
        nodes: list[dict[str, Any]] = []
        tree_children: list[dict[str, Any]] = []
        try:
            reader = PdfReader(file_path)
            total_pages = len(reader.pages)
            for idx, page in enumerate(reader.pages, start=1):
                raw_text = page.extract_text() or ""
                normalized = re.sub(r"\s+", " ", raw_text).strip()
                if not normalized:
                    continue
                snippet = normalized[:120]
                node_id = f"page-{idx}"
                nodes.append(
                    {
                        "node_id": node_id,
                        "page": idx,
                        "snippet": snippet,
                        "content": normalized,
                    }
                )
                tree_children.append(
                    {
                        "title": f"第 {idx} 页",
                        "node_id": node_id,
                        "children": [],
                    }
                )

            if not nodes:
                nodes.append(
                    {
                        "node_id": "page-1",
                        "page": 1,
                        "snippet": "未提取到文本（可能是扫描件，需 OCR）。",
                        "content": "未提取到文本（可能是扫描件，需 OCR）。",
                    }
                )
                tree_children.append({"title": "第 1 页", "node_id": "page-1", "children": []})

            return {
                "doc_id": doc_id,
                "guide_id": guide_id,
                "title": guide_title,
                "total_pages": total_pages,
                "tree": {"title": guide_title, "children": tree_children},
                "nodes": nodes,
            }
        except Exception as exc:
            return {
                "doc_id": doc_id,
                "guide_id": guide_id,
                "title": guide_title,
                "tree": {"title": guide_title, "children": []},
                "nodes": [
                    {
                        "node_id": "error-1",
                        "page": 1,
                        "snippet": "索引失败",
                        "content": f"本地索引失败：{exc}",
                    }
                ],
            }

    def list_guides(self) -> list[dict[str, Any]]:
        docs = self.list_documents_admin()
        return [
            doc
            for doc in docs
            if doc.get("published") is True and doc.get("index_status") == "ready"
        ]

    def list_documents_admin(self) -> list[dict[str, Any]]:
        try:
            data = self._pb_get(
                "/api/collections/documents/records",
                params={
                    "perPage": 100,
                },
            )
            items = data.get("items", [])
            return [self._map_pb_document(item) for item in items]
        except Exception:
            return []

    def _retrieve_profile(self, session_id: str) -> dict[str, str] | None:
        user_id = self._session_user.get(session_id, self.config.default_user_id)
        overview = self.get_profile_overview(user_id)
        highlights = overview.get("highlights", [])
        if isinstance(highlights, list) and highlights:
            bullet_lines = [f"• {str(item)}" for item in highlights[:3]]
            return {"name": str(overview.get("display_name", "用户")), "content": "\n".join(bullet_lines)}

        return {
            "name": "用户",
            "content": "• 最近学业压力偏高\n• 对未来不确定性感到焦虑\n• 更偏好温和、分步骤建议",
        }

    def _write_profile_fact(
        self,
        user_id: str,
        fact_type: str,
        summary: str,
        payload: dict[str, Any] | None = None,
        session_id: str = "",
    ) -> dict[str, Any]:
        body = {
            "user_id": user_id,
            "fact_type": fact_type,
            "summary": summary,
            "payload": json.dumps(payload or {}, ensure_ascii=False),
            "session_id": session_id,
            "happened_at": datetime.now(timezone.utc).isoformat(),
        }
        try:
            item = self._pb_post("/api/collections/profile_facts/records", payload=body)
            return {"ok": True, "id": item.get("id")}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def _store_tool_result_fact(
        self,
        user_id: str,
        session_id: str,
        tool_result: dict[str, Any],
    ) -> dict[str, Any]:
        tool_id = str(tool_result.get("tool_id") or "tool")
        status = str(tool_result.get("status") or "completed")
        summary = str(tool_result.get("summary") or "").strip() or f"{tool_id} 已执行"
        scale_type = str(tool_result.get("scale_type") or "").strip().lower()
        level = str(tool_result.get("level") or "").strip()
        category = str(tool_result.get("category") or "").strip()
        recommendation = str(tool_result.get("recommendation") or "").strip()
        score_raw = tool_result.get("score")
        score: int | None = None
        if isinstance(score_raw, (int, float)):
            score = int(score_raw)
        elif isinstance(score_raw, str):
            stripped = score_raw.strip()
            if stripped.isdigit():
                score = int(stripped)
        payload = {
            "tool_id": tool_id,
            "status": status,
            "summary": summary,
            "extra": tool_result.get("extra") if isinstance(tool_result.get("extra"), dict) else {},
            "score_delta": tool_result.get("score_delta"),
        }
        if scale_type:
            payload["scale_type"] = scale_type
        if score is not None:
            payload["score"] = score
        if level:
            payload["level"] = level
        if category:
            payload["category"] = category
        if recommendation:
            payload["recommendation"] = recommendation
        return self._write_profile_fact(
            user_id=user_id,
            fact_type="tool_result",
            summary=summary,
            payload=payload,
            session_id=session_id,
        )

    def _tokenize_query(self, query: str) -> list[str]:
        normalized = (query or "").lower().strip()
        if not normalized:
            return []
        ascii_tokens = re.findall(r"[a-z0-9]{2,}", normalized)
        cjk_chars = [ch for ch in normalized if "\u4e00" <= ch <= "\u9fff"]
        cjk_bigrams = [f"{cjk_chars[i]}{cjk_chars[i + 1]}" for i in range(len(cjk_chars) - 1)]
        tokens = set(ascii_tokens + cjk_chars + cjk_bigrams)
        stopwords = {"的", "了", "是", "我", "你", "他", "她", "它", "吗", "呢", "啊"}
        return [token for token in tokens if token and token not in stopwords]

    def _local_nodes_for_doc(self, doc_id: str) -> list[dict[str, Any]]:
        if not doc_id or not self.config.pageindex_local_mode:
            return []
        try:
            payload = json.loads(self._local_index_file(doc_id).read_text(encoding="utf-8"))
            nodes = payload.get("nodes")
            return nodes if isinstance(nodes, list) else []
        except Exception:
            return []

    def _score_node(self, tokens: list[str], node: dict[str, Any]) -> int:
        if not tokens:
            return 0
        snippet = str(node.get("snippet", "")).lower()
        content = str(node.get("content", "")).lower()
        haystack = f"{snippet}\n{content}"
        score = 0
        for token in tokens:
            if token in snippet:
                score += 3
            elif token in haystack:
                score += 1
        return score

    def _retrieve_kb_docs(self, query: str) -> list[dict[str, Any]]:
        guides = self.list_guides()
        if not guides:
            return []

        tokens = self._tokenize_query(query)
        ranked: list[dict[str, Any]] = []
        for guide in guides:
            guide_id = str(guide.get("id", ""))
            title = str(guide.get("title", "未命名指南"))
            doc_id = str(guide.get("pageindex_doc_id") or "")
            if not guide_id or not doc_id:
                continue

            nodes = self._local_nodes_for_doc(doc_id)
            for node in nodes:
                score = self._score_node(tokens, node)
                if score <= 0:
                    continue
                ranked.append(
                    {
                        "guideId": guide_id,
                        "title": title,
                        "page": node.get("page"),
                        "nodeId": node.get("node_id"),
                        "snippet": node.get("snippet") or str(node.get("content", ""))[:140],
                        "_score": score,
                    }
                )

        ranked.sort(key=lambda item: (int(item.get("_score", 0)), -int(item.get("page") or 0)), reverse=True)
        top_docs = ranked[:5]
        for doc in top_docs:
            doc.pop("_score", None)
        return top_docs

    def _compact_catalog_text(self, value: Any, *, limit: int = 42) -> str:
        text = re.sub(r"\s+", " ", str(value or "")).strip()
        if not text:
            return ""
        if len(text) <= limit:
            return text
        return f"{text[: limit - 1]}…"

    def _build_kb_catalog(self) -> list[dict[str, Any]]:
        guides = self.list_guides()
        if not guides:
            return []

        catalog: list[dict[str, Any]] = []
        for guide in guides[:12]:
            guide_id = str(guide.get("id") or "").strip()
            doc_id = str(guide.get("pageindex_doc_id") or "").strip()
            title = self._compact_catalog_text(guide.get("title") or "未命名指南", limit=32)
            category = self._compact_catalog_text(guide.get("category") or "", limit=20)
            nodes = self._local_nodes_for_doc(doc_id)
            hints: list[str] = []
            for node in nodes:
                hint = self._compact_catalog_text(node.get("snippet") or node.get("content"), limit=48)
                if not hint or hint in hints:
                    continue
                if "未提取到文本" in hint or "索引失败" in hint:
                    continue
                hints.append(hint)
                if len(hints) >= 3:
                    break
            entry = {
                "guide_id": guide_id,
                "title": title,
                "category": category,
                "node_count": len(nodes),
                "hints": hints,
            }
            if guide_id and title:
                catalog.append(entry)
        return catalog

    def get_guide(self, guide_id: str) -> dict[str, Any] | None:
        try:
            item = self._pb_get(f"/api/collections/documents/records/{guide_id}")
            return self._map_pb_document(item)
        except Exception:
            return None

    def get_index_preview(self, guide_id: str) -> dict[str, Any] | None:
        guide = self.get_guide(guide_id)
        if not guide:
            return None
        doc_id = guide.get("pageindex_doc_id")
        if not doc_id:
            return {"doc_id": None, "tree": {"title": "未索引", "children": []}, "nodes": []}

        if self.config.pageindex_local_mode:
            try:
                payload = json.loads(self._local_index_file(doc_id).read_text(encoding="utf-8"))
                tree = payload.get("tree", {"title": guide.get("title", "root"), "children": []})
                nodes = payload.get("nodes", [])
                return {"doc_id": doc_id, "tree": tree, "nodes": nodes}
            except Exception:
                return {"doc_id": doc_id, "tree": {"title": "索引读取失败", "children": []}, "nodes": []}

        return {"doc_id": doc_id, "tree": {"title": "云端索引", "children": []}, "nodes": []}

    def get_index_status(self, guide_id: str) -> dict[str, Any] | None:
        guide = self.get_guide(guide_id)
        if not guide:
            return None
        status = guide.get("index_status", "pending")
        progress_map = {"pending": 0, "processing": 60, "ready": 100, "failed": 0}
        preview = self.get_index_preview(guide_id) or {"nodes": []}
        nodes = preview.get("nodes") or []
        message_map = {
            "pending": "待索引",
            "processing": "索引处理中",
            "ready": "索引完成",
            "failed": guide.get("error_message") or "索引失败",
        }
        return {
            "guide_id": guide_id,
            "index_status": status,
            "progress": progress_map.get(status, 0),
            "node_count": len(nodes),
            "message": message_map.get(status, "未知状态"),
            "updated": guide.get("created"),
        }

    def get_guide_pdf(self, guide_id: str) -> tuple[bytes, str] | None:
        guide = self.get_guide(guide_id)
        if not guide:
            return None
        file_url = guide.get("file_url")
        if not file_url:
            return None
        resp = requests.get(file_url, timeout=120)
        resp.raise_for_status()
        return resp.content, resp.headers.get("content-type", "application/pdf")

    def get_guide_node(self, guide_id: str, node_id: str) -> dict[str, Any] | None:
        guide = self.get_guide(guide_id)
        if not guide:
            return None
        pageindex_doc_id = guide.get("pageindex_doc_id")
        if pageindex_doc_id and self.config.pageindex_local_mode:
            try:
                payload = json.loads(self._local_index_file(pageindex_doc_id).read_text(encoding="utf-8"))
                nodes = payload.get("nodes", [])
                matched = next((n for n in nodes if n.get("node_id") == node_id), None)
                if matched:
                    return GuideNode(
                        guide_id=guide_id,
                        node_id=node_id,
                        page=matched.get("page"),
                        content=matched.get("content", ""),
                    ).model_dump()
            except Exception:
                pass
        if pageindex_doc_id and self.config.pageindex_api_key:
            try:
                resp = requests.get(
                    f"{self.config.pageindex_base_url}/doc/{pageindex_doc_id}",
                    headers=self._pageindex_headers(),
                    params={"type": "ocr", "format": "node", "node_id": node_id},
                    timeout=60,
                )
                resp.raise_for_status()
                payload = resp.json()
                page = payload.get("page")
                content = payload.get("content") or payload.get("text") or "未返回节点文本。"
                return GuideNode(
                    guide_id=guide_id,
                    node_id=node_id,
                    page=page if isinstance(page, int) else None,
                    content=content,
                ).model_dump()
            except Exception:
                pass
        return GuideNode(
            guide_id=guide_id,
            node_id=node_id,
            page=None,
            content="节点详情请接入 PageIndex 节点查询接口。",
        ).model_dump()

    def list_counseling_bookings(self, user_id: str) -> list[dict[str, Any]]:
        try:
            data = self._pb_get(
                "/api/collections/counseling_bookings/records",
                params={
                    "perPage": 100,
                    "filter": f'user_id="{user_id}"',
                },
            )
            items = data.get("items", [])
            if isinstance(items, list):
                items.sort(key=lambda item: str(item.get("created") or ""), reverse=True)
                return items
            return []
        except Exception:
            return []

    def create_counseling_booking(self, payload: dict[str, Any]) -> dict[str, Any]:
        body = {
            "user_id": payload.get("user_id") or self.config.default_user_id,
            "counselor_name": payload.get("counselor_name") or "咨询师",
            "slot": payload.get("slot") or "",
            "note": payload.get("note") or "",
            "status": "booked",
        }
        if not body["slot"]:
            return {"ok": False, "error": "slot required"}
        try:
            item = self._pb_post("/api/collections/counseling_bookings/records", payload=body)
            self._write_profile_fact(
                user_id=str(body["user_id"]),
                fact_type="booking",
                summary=f"预约咨询：{body['counselor_name']} {body['slot']}",
                payload={"booking_id": item.get("id"), **body},
            )
            return {"ok": True, "item": item}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def _extract_report_text(self, filename: str, content: bytes, content_type: str) -> str:
        lowered = filename.lower()
        if lowered.endswith(".pdf") or "pdf" in content_type:
            try:
                reader = PdfReader(io.BytesIO(content))
                texts: list[str] = []
                for page in reader.pages[:8]:
                    text = (page.extract_text() or "").strip()
                    if text:
                        texts.append(re.sub(r"\s+", " ", text))
                return "\n".join(texts)
            except Exception:
                return ""
        if lowered.endswith(".txt") or content_type.startswith("text/"):
            try:
                return content.decode("utf-8", errors="ignore")
            except Exception:
                return ""
        return ""

    def _summarize_report_text(self, text: str) -> str:
        cleaned = re.sub(r"\s+", " ", text).strip()
        if not cleaned:
            return "报告已上传，但未提取到可解析文本。"
        sentences = re.split(r"[。！？.!?]", cleaned)
        top = [s.strip() for s in sentences if s.strip()][:3]
        joined = "；".join(top)
        if not joined:
            joined = cleaned[:160]
        return f"报告要点：{joined[:220]}"

    def upload_report(
        self,
        user_id: str,
        filename: str,
        content: bytes,
        content_type: str,
    ) -> dict[str, Any]:
        title = filename.strip() or "report"
        extracted = self._extract_report_text(title, content, content_type)
        parsed_summary = self._summarize_report_text(extracted)
        body = {
            "user_id": user_id or self.config.default_user_id,
            "title": title,
            "status": "parsed",
            "parsed_summary": parsed_summary,
            "extracted_excerpt": extracted[:2000],
        }
        files = {"file": (title, content, content_type)}
        try:
            item = self._pb_post("/api/collections/report_uploads/records", payload=body, files=files)
            self._write_profile_fact(
                user_id=str(body["user_id"]),
                fact_type="report_upload",
                summary=f"上传并解析报告：{title}",
                payload={
                    "report_id": item.get("id"),
                    "title": title,
                    "parsed_summary": parsed_summary,
                },
            )
            return {
                "ok": True,
                "item": item,
                "parsed_summary": parsed_summary,
            }
        except Exception as exc:
            return {"ok": False, "error": str(exc), "parsed_summary": parsed_summary}

    def create_mood_checkin(self, user_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        mood = str(payload.get("mood") or "").strip()
        if not mood:
            return {"ok": False, "error": "mood required"}
        summary = f"情绪打卡：{mood}"
        fact = self._write_profile_fact(
            user_id=user_id or self.config.default_user_id,
            fact_type="mood_checkin",
            summary=summary,
            payload=payload,
        )
        if not fact.get("ok"):
            return fact
        return {"ok": True, "id": fact.get("id"), "summary": summary}

    def get_profile_overview(self, user_id: str) -> dict[str, Any]:
        user = user_id or self.config.default_user_id
        try:
            data = self._pb_get(
                "/api/collections/profile_facts/records",
                params={
                    "perPage": 200,
                    "filter": f'user_id="{user}"',
                },
            )
            fact_items = data.get("items", [])
            if isinstance(fact_items, list):
                fact_items.sort(
                    key=lambda item: str(item.get("happened_at") or item.get("created") or ""),
                    reverse=True,
                )
        except Exception:
            fact_items = []

        mood_records: list[dict[str, Any]] = []
        scale_results: list[dict[str, Any]] = []
        recent_facts: list[dict[str, Any]] = []
        tool_count = 0
        report_count = 0
        tool_usage: dict[str, int] = {}

        for item in fact_items:
            payload = self._safe_json_loads(item.get("payload"))
            fact_type = str(item.get("fact_type") or "")
            summary = str(item.get("summary") or "")
            happened_at = item.get("happened_at") or item.get("created")
            recent_facts.append(
                {
                    "id": item.get("id"),
                    "type": fact_type,
                    "summary": summary,
                    "happened_at": happened_at,
                    "payload": payload,
                }
            )

            if fact_type == "mood_checkin":
                mood_records.append(
                    {
                        "id": item.get("id"),
                        "mood": payload.get("mood"),
                        "color": payload.get("color") or "#A7F3D0",
                        "note": payload.get("note") or "",
                        "aiResponse": payload.get("ai_response") or payload.get("aiResponse"),
                        "date": happened_at,
                    }
                )
            elif fact_type == "tool_result":
                tool_count += 1
                tid = str(payload.get("tool_id") or "unknown")
                tool_usage[tid] = tool_usage.get(tid, 0) + 1
                if payload.get("scale_type") or payload.get("score"):
                    scale_results.append(
                        {
                            "id": item.get("id"),
                            "scale_type": payload.get("scale_type"),
                            "score": payload.get("score"),
                            "level": payload.get("level"),
                            "category": payload.get("category"),
                            "recommendation": payload.get("recommendation"),
                            "summary": summary,
                            "happened_at": happened_at,
                        }
                    )
            elif fact_type == "report_upload":
                report_count += 1

        bookings = self.list_counseling_bookings(user)

        highlights: list[str] = []
        if mood_records:
            highlights.append(f"已记录情绪打卡 {len(mood_records)} 次")
        if tool_count:
            highlights.append(f"已完成工具练习 {tool_count} 次")
        if bookings:
            highlights.append(f"已有咨询预约 {len(bookings)} 条")
        if report_count:
            highlights.append(f"已上传报告 {report_count} 份")
        if not highlights:
            highlights.append("还没有事实层记录，先从一次简单打卡开始。")

        # --- Build personality tags from latest scale results (deduplicated by scale_type) ---
        personality_tags: list[dict[str, str]] = []
        seen_scales: set[str] = set()
        for sr in scale_results:
            st = str(sr.get("scale_type") or "")
            if st and st not in seen_scales:
                seen_scales.add(st)
                personality_tags.append({
                    "scale_type": st,
                    "level": str(sr.get("level") or ""),
                    "category": str(sr.get("category") or ""),
                })

        # --- Build radar dimensions from scale scores ---
        # Map scale types to 5 persona axes; use latest score for each axis
        RADAR_AXES: dict[str, list[str]] = {
            "情绪力": ["emotion_regulation", "emotion_recovery", "emotion_expression"],
            "抗压力": ["stress_perception", "resilience", "study_burnout"],
            "社交力": ["social_anxiety", "social_battery", "conflict_style"],
            "自驱力": ["learning_motivation", "procrastination_type", "decision_style"],
            "内省力": ["self_esteem", "wellbeing", "focus_style"],
        }
        latest_scale_score: dict[str, int] = {}
        for sr in scale_results:
            st = str(sr.get("scale_type") or "")
            sc = sr.get("score")
            if st and sc is not None and st not in latest_scale_score:
                try:
                    latest_scale_score[st] = int(sc)
                except (ValueError, TypeError):
                    pass

        radar_dimensions: list[dict[str, Any]] = []
        for axis_name, axis_scales in RADAR_AXES.items():
            scores = [latest_scale_score[s] for s in axis_scales if s in latest_scale_score]
            if scores:
                avg = round(sum(scores) / len(scores))
                # Normalize to 0-100 scale (max raw score per scale is 24)
                value = min(100, round(avg / 24 * 100))
            else:
                value = 0
            radar_dimensions.append({"name": axis_name, "value": value})

        # --- Build training progress ---
        TOOL_LABELS: dict[str, str] = {
            "tool_breathing": "呼吸练习",
            "tool_sleep_micro": "睡眠改善",
            "tool_behavior_training": "行为训练",
            "tool_problem_solving": "问题解决",
            "tool_scale_assessment": "量表评估",
        }
        training_progress: list[dict[str, Any]] = []
        for tid, label in TOOL_LABELS.items():
            count = tool_usage.get(tid, 0)
            training_progress.append({
                "tool_id": tid,
                "label": label,
                "count": count,
            })

        return {
            "user_id": user,
            "display_name": "李同学",
            "highlights": highlights,
            "mood_records": mood_records[:20],
            "scale_results": scale_results[:20],
            "recent_facts": recent_facts[:20],
            "bookings": bookings[:20],
            "personality_tags": personality_tags,
            "radar_dimensions": radar_dimensions,
            "training_progress": training_progress,
        }

    def stream_chat(
        self,
        session_id: str,
        message: str,
        user_id: str = "demo-user",
        selected_role: str = "owl",
        tool_result: dict[str, Any] | None = None,
    ) -> Iterable[dict[str, Any]]:
        user = user_id or self.config.default_user_id
        self._session_user[session_id] = user
        if isinstance(tool_result, dict) and tool_result:
            self._store_tool_result_fact(user, session_id, tool_result)
        current_plan_state = dict(self._session_plan_state.get(session_id) or {})
        current_session_state = dict(self._session_state.get(session_id) or {})
        current_recent_messages = self._normalize_recent_messages(self._session_messages.get(session_id) or [])
        assistant_parts: list[str] = []
        assistant_final = ""
        for event in run_graph_stream(
            self._graph,
            session_id,
            message,
            selected_role=selected_role,
            tool_result=tool_result,
            plan_state=current_plan_state,
            session_state=current_session_state,
            recent_messages=current_recent_messages,
        ):
            if str(event.get("type") or "") == "answer_delta":
                data = event.get("data")
                if isinstance(data, dict):
                    text = str(data.get("text") or "")
                    if text:
                        assistant_parts.append(text)
            if str(event.get("type") or "") == "answer_final":
                data = event.get("data")
                if isinstance(data, dict):
                    assistant_final = str(data.get("text") or "").strip()
            yield StreamEvent(type=event["type"], data=event["data"]).model_dump()
        self._session_plan_state[session_id] = current_plan_state
        self._session_state[session_id] = current_session_state
        updated_recent = list(current_recent_messages)
        user_text = str(message or "").strip()
        if user_text:
            updated_recent.append({"role": "user", "content": user_text})
        assistant_text = assistant_final or "".join(assistant_parts).strip()
        if assistant_text:
            updated_recent.append({"role": "assistant", "content": assistant_text})
        self._session_messages[session_id] = self._normalize_recent_messages(updated_recent)

    def enqueue_index(self, guide_id: str) -> dict[str, Any]:
        try:
            self._pb_patch("documents", guide_id, {"index_status": "processing", "error_message": ""})
            guide = self.get_guide(guide_id)
            if not guide or not guide.get("file_url"):
                self._pb_patch(
                    "documents",
                    guide_id,
                    {"index_status": "failed", "error_message": "missing file_url"},
                )
                return {"ok": False, "guide_id": guide_id, "status": "failed", "error": "missing file_url"}

            file_path = self._download_file(guide["file_url"])
            if self.config.pageindex_local_mode:
                doc_id = self._pageindex_local_index_pdf(guide_id, guide.get("title", "未命名指南"), file_path)
            elif self.config.pageindex_api_key:
                doc_id = self._pageindex_upload_pdf(file_path)
            else:
                doc_id = f"px_{guide_id}"
            if not doc_id:
                raise RuntimeError("pageindex doc id is empty")

            if self.config.pageindex_local_mode:
                try:
                    payload = json.loads(self._local_index_file(doc_id).read_text(encoding="utf-8"))
                    nodes = payload.get("nodes", [])
                    no_text = nodes and all(
                        "未提取到文本" in str(n.get("content", "")) for n in nodes
                    )
                    if no_text:
                        self._pb_patch(
                            "documents",
                            guide_id,
                            {
                                "index_status": "failed",
                                "pageindex_doc_id": doc_id,
                                "error_message": "PDF 文本提取失败（扫描件），请先做 OCR 后再索引。",
                            },
                        )
                        return {
                            "ok": False,
                            "guide_id": guide_id,
                            "status": "failed",
                            "error": "ocr_required",
                            "pageindex_doc_id": doc_id,
                        }
                except Exception:
                    pass
            self._pb_patch(
                "documents",
                guide_id,
                {"index_status": "ready", "pageindex_doc_id": doc_id},
            )
            return {"ok": True, "guide_id": guide_id, "status": "ready", "pageindex_doc_id": doc_id}
        except Exception as exc:
            try:
                self._pb_patch("documents", guide_id, {"index_status": "failed", "error_message": str(exc)})
            except Exception:
                pass
            return {"ok": False, "guide_id": guide_id, "status": "failed", "error": str(exc)}


def encode_sse_event(event_type: str, data: dict[str, Any]) -> str:
    return f"event: {event_type}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
