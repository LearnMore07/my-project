from __future__ import annotations

import os
from typing import Any

import requests
import streamlit as st

POCKETBASE_URL = os.getenv("POCKETBASE_URL", "http://127.0.0.1:8090")
POCKETBASE_ADMIN_EMAIL = os.getenv("POCKETBASE_ADMIN_EMAIL", "")
POCKETBASE_ADMIN_PASSWORD = os.getenv("POCKETBASE_ADMIN_PASSWORD", "")
BACKEND_API_BASE = os.getenv("BACKEND_API_BASE", "http://127.0.0.1:8787")


@st.cache_data(ttl=30)
def auth_token() -> str:
    if not POCKETBASE_ADMIN_EMAIL or not POCKETBASE_ADMIN_PASSWORD:
        return ""
    payload = {"identity": POCKETBASE_ADMIN_EMAIL, "password": POCKETBASE_ADMIN_PASSWORD}
    candidates = [
        f"{POCKETBASE_URL}/api/collections/_superusers/auth-with-password",
        f"{POCKETBASE_URL}/api/admins/auth-with-password",
    ]
    for url in candidates:
        try:
            resp = requests.post(url, json=payload, timeout=10)
            if resp.status_code == 404:
                continue
            resp.raise_for_status()
            return resp.json().get("token", "")
        except requests.HTTPError:
            continue
    raise requests.HTTPError("PocketBase admin auth failed for all known endpoints")


def pb_headers() -> dict[str, str]:
    token = auth_token()
    return {"Authorization": token} if token else {}


def list_documents_admin() -> list[dict[str, Any]]:
    resp = requests.get(f"{BACKEND_API_BASE}/admin/documents", timeout=20)
    resp.raise_for_status()
    return resp.json().get("items", [])


def get_index_preview(doc_id: str) -> dict[str, Any]:
    resp = requests.get(f"{BACKEND_API_BASE}/admin/documents/{doc_id}/index-preview", timeout=20)
    resp.raise_for_status()
    return resp.json()


def get_index_status(doc_id: str) -> dict[str, Any]:
    resp = requests.get(f"{BACKEND_API_BASE}/admin/documents/{doc_id}/status", timeout=20)
    resp.raise_for_status()
    return resp.json()


def create_document(title: str, category: str, publish: bool, pdf_file: Any) -> str:
    files = {"file": (pdf_file.name, pdf_file.getvalue(), "application/pdf")}
    data = {
        "title": title,
        "category": category,
        "published": str(publish).lower(),
        "index_status": "pending",
    }
    resp = requests.post(
        f"{POCKETBASE_URL}/api/collections/documents/records",
        data=data,
        files=files,
        headers=pb_headers(),
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()["id"]


def trigger_reindex(document_id: str) -> None:
    resp = requests.post(f"{BACKEND_API_BASE}/admin/documents/{document_id}/reindex", timeout=30)
    resp.raise_for_status()


def render_tree(node: dict[str, Any], depth: int = 0) -> None:
    title = node.get("title", "(untitled)")
    node_id = node.get("node_id")
    prefix = "  " * depth + ("- " if depth > 0 else "")
    label = f"{prefix}{title}"
    if node_id:
        label += f" (`{node_id}`)"
    st.markdown(label)
    for child in node.get("children", []):
        render_tree(child, depth + 1)


st.set_page_config(page_title="心理指南管理后台", layout="wide")
st.title("心理指南管理后台")

left, right = st.columns([1, 2], gap="large")

with left:
    st.subheader("上传新文档")
    with st.form("upload_form"):
        title = st.text_input("标题", placeholder="例如：焦虑自助手册")
        category = st.text_input("分类", placeholder="情绪调节")
        publish = st.checkbox("上传后立即发布", value=True)
        pdf = st.file_uploader("PDF 文件", type=["pdf"])
        submitted = st.form_submit_button("上传并索引")

    if submitted:
        if not title or pdf is None:
            st.error("请填写标题并选择 PDF 文件")
        else:
            try:
                doc_id = create_document(title, category, publish, pdf)
                trigger_reindex(doc_id)
                st.success(f"上传成功，已触发索引：{doc_id}")
                st.cache_data.clear()
            except Exception as exc:
                st.exception(exc)

with right:
    st.subheader("文档列表")
    refresh_col, _ = st.columns([1, 4])
    with refresh_col:
        if st.button("刷新状态与节点", use_container_width=True):
            st.rerun()
    try:
        docs = list_documents_admin()
        rows = [
            {
                "id": d.get("id"),
                "title": d.get("title"),
                "category": d.get("category"),
                "index_status": d.get("index_status"),
                "published": d.get("published"),
                "pageindex_doc_id": d.get("pageindex_doc_id"),
                "created": d.get("created"),
            }
            for d in docs
        ]
        st.dataframe(rows, use_container_width=True, hide_index=True)

        if docs:
            options = {f"{d.get('title', '未命名')} ({d.get('id')})": d for d in docs}
            selected_label = st.selectbox("选择文档查看详情", list(options.keys()))
            selected = options[selected_label]

            c1, c2 = st.columns([1, 1])
            with c1:
                if st.button("重试索引", use_container_width=True):
                    trigger_reindex(selected["id"])
                    st.success("已触发重试")
                    st.cache_data.clear()
                    st.rerun()
            with c2:
                if selected.get("file_url"):
                    st.link_button("新窗口打开 PDF", selected["file_url"], use_container_width=True)

            status = get_index_status(selected["id"])
            st.caption(f"索引状态：{status.get('index_status')} · {status.get('message')}")
            st.progress(int(status.get("progress", 0)))
            st.caption(f"节点数：{status.get('node_count', 0)}")

            tabs = st.tabs(["PDF 预览", "索引树", "节点明细"])
            with tabs[0]:
                proxy_url = f"{BACKEND_API_BASE}/admin/documents/{selected['id']}/pdf"
                if selected.get("file_url"):
                    st.markdown(
                        f'<iframe src="{proxy_url}#page=1" width="100%" height="640" style="border:1px solid #e2e8f0;border-radius:12px"></iframe>',
                        unsafe_allow_html=True,
                    )
                else:
                    st.info("当前文档无可用 PDF 文件链接")

            preview = get_index_preview(selected["id"]) if selected.get("id") else {"tree": {}, "nodes": []}

            with tabs[1]:
                tree = preview.get("tree") or {}
                if tree:
                    render_tree(tree)
                else:
                    st.info("暂无索引树")

            with tabs[2]:
                nodes = preview.get("nodes") or []
                if nodes:
                    st.dataframe(
                        [
                            {
                                "node_id": n.get("node_id"),
                                "page": n.get("page"),
                                "snippet": n.get("snippet", ""),
                            }
                            for n in nodes
                        ],
                        use_container_width=True,
                        hide_index=True,
                    )
                    node_ids = [n.get("node_id") for n in nodes if n.get("node_id")]
                    if node_ids:
                        selected_node = st.selectbox("查看节点内容", node_ids)
                        node = next((n for n in nodes if n.get("node_id") == selected_node), None)
                        if node:
                            st.text_area("节点内容", value=node.get("content", ""), height=240)
                else:
                    st.info("暂无节点明细")
        else:
            st.info("暂无文档，请先上传 PDF。")
    except Exception as exc:
        st.warning("读取文档失败，请检查 PocketBase 配置")
        st.exception(exc)
