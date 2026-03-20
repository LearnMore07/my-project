# 领航心语 Demo

前端是 React + Vite，后端是 FastAPI，支持：
- 心理指南真数据（来自 PocketBase `documents`）
- 聊天流式返回（SSE）
- 聊天检索命中后，点击直接进入半弹窗阅读器并定位引用页
- Streamlit 后台上传 PDF 并触发索引

## 目录

- `src/`: 前端
- `backend/app/`: FastAPI API 服务
- `backend/admin/`: Streamlit 管理后台
- `backend/tests/`: 后端接口测试

## 环境变量

### 前端

- `VITE_API_BASE` (默认 `http://127.0.0.1:8787`)

### 后端（FastAPI / Streamlit）

- `POCKETBASE_URL` (例如 `http://127.0.0.1:8090`)
- `POCKETBASE_ADMIN_EMAIL`
- `POCKETBASE_ADMIN_PASSWORD`
- `PAGEINDEX_API_KEY` (后续接真实 PageIndex 可用)
- `PAGEINDEX_BASE_URL` (默认 `https://api.pageindex.ai`)
- `PAGEINDEX_LOCAL_MODE` (默认 `true`，启用本地适配)
- `PAGEINDEX_LOCAL_INDEX_DIR` (默认 `data/pageindex_local`，保存本地索引 JSON)
- `PAGEINDEX_LOCAL_RUN_CMD` (可选，本地 PageIndex 命令模板；可用占位符 `{input_pdf}` `{output_dir}` `{doc_id}`)
- `PAGEINDEX_OCR_ENABLED` (默认 `true`，索引前先走 ocrmypdf)
- `PAGEINDEX_OCR_LANG` (默认 `chi_sim+eng`)
- `BACKEND_API_BASE` (Streamlit 触发索引时使用，默认 `http://127.0.0.1:8787`)
- `ARK_BASE_URL` (默认 `https://ark.cn-beijing.volces.com/api/v3`)
- `FLASH_API_KEY` (豆包 Flash，用于路由/复杂度判定/简单回答)
- `FLASH_MODEL` (默认 `doubao-seed-1-6-flash-250715`)
- `DEEPSEEK_API_KEY` (DeepSeek，用于复杂回答)
- `DEEPSEEK_MODEL` (默认 `deepseek-v3-1-250821`)
- `LLM_DEBUG_IO` (可选，`true/1` 时记录 LLM 提示词输入输出)
- `LLM_DEBUG_FILE` (可选，默认 `/tmp/health-llm-debug.log`)

## 运行

### 1) 前端

```bash
npm install
npm run dev
```

### 2) 后端 API

```bash
cd backend
python3 -m pip install -r requirements.txt
pocketbase migrate up --dir pb_data --migrationsDir pb_migrations
python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8787 --reload
```

### 3) 管理后台（上传 PDF）

```bash
cd backend
streamlit run admin/app.py --server.port 8501
```

## API 概览

- `GET /api/health`
- `GET /api/guides`
- `GET /api/guides/{guide_id}`
- `GET /api/guides/{guide_id}/node/{node_id}`
- `POST /api/chat/stream` (SSE, LangGraph execution graph)
- `GET /api/profile/{user_id}/overview`
- `POST /api/profile/{user_id}/mood-checkins`
- `GET /api/counseling/bookings?user_id=...`
- `POST /api/counseling/bookings`
- `POST /api/reports/upload` (multipart)
- `POST /admin/index/{guide_id}`
- `GET /admin/documents` (管理端文档列表)
- `GET /admin/documents/{guide_id}/index-preview` (索引树+节点预览)
- `POST /admin/documents/{guide_id}/reindex` (重建索引)

## 测试与构建

```bash
cd backend && python3 -m pytest -q
npm run lint
npm run build
```

## 当前实现说明

- 默认走本地 PageIndex 适配：上传后在 `PAGEINDEX_LOCAL_INDEX_DIR` 生成索引 JSON，并回写 `pageindex_doc_id`。
- 如果配置了 `PAGEINDEX_LOCAL_RUN_CMD`，会执行该命令构建本地索引；否则使用内置本地索引占位实现。
- 前端聊天事件支持：`archive_meta`、`kb_meta`、`reasoning_meta`、`answer_delta`、`done`。
- 首屏初始欢迎语是前端静态问候，不会附带思考/档案/文档状态。
