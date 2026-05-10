# 领航心语 Demo

前端是 React + Vite，后端是 FastAPI，支持：
- 心理指南真数据（来自 PocketBase `documents`）
- 聊天流式返回（SSE）
- 聊天检索命中后，点击直接进入半弹窗阅读器并定位引用页
- Streamlit 后台上传 PDF 并触发索引
- 本地 / 自托管 PageIndex 索引
- OCR 兜底（适合扫描版 PDF）

## 目录

- `src/`: 前端
- `backend/app/`: FastAPI API 服务
- `backend/admin/`: Streamlit 管理后台
- `backend/tests/`: 后端接口测试

## 系统架构

线上部署默认由 4 个常驻服务组成：

1. `health-web`
- React + Vite 产物预览服务
- 默认端口：`3000`

2. `health-api`
- FastAPI + LangGraph API
- 默认端口：`8787`

3. `health-admin`
- Streamlit 文档管理后台
- 默认端口：`8501`

4. `health-pocketbase`
- PocketBase 数据与文件存储
- 默认监听：`127.0.0.1:8090`

运行时依赖关系：

```text
Browser
  -> 3000 health-web
  -> 8787 health-api
  -> 8501 health-admin

health-api / health-admin
  -> 127.0.0.1:8090 PocketBase

health-api
  -> data/pageindex_local 本地索引
  -> ARK / DeepSeek 模型服务
```

## 环境变量

### 前端

- `VITE_API_BASE`
  - 线上建议显式配置，例如 `http://146.56.235.247:8787`
  - 如果不配，前端会回退为“当前页面同 hostname 的 `:8787`”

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
- `DEEPSEEK_MODEL` (默认 `deepseek-v3-1-terminus`)
- `LLM_DEBUG_IO` (可选，`true/1` 时记录 LLM 提示词输入输出)
- `LLM_DEBUG_FILE` (可选，默认 `/tmp/health-llm-debug.log`)

### 推荐的后端 `.env`

`backend/.env` 示例：

```env
POCKETBASE_URL=http://127.0.0.1:8090
POCKETBASE_ADMIN_EMAIL=admin@health.local
POCKETBASE_ADMIN_PASSWORD=HealthDemo#2026!

PAGEINDEX_LOCAL_MODE=true
PAGEINDEX_LOCAL_INDEX_DIR=data/pageindex_local
PAGEINDEX_OCR_ENABLED=true
PAGEINDEX_OCR_LANG=chi_sim+eng

ARK_BASE_URL=https://ark.cn-beijing.volces.com/api/v3
FLASH_API_KEY=your_flash_key
FLASH_MODEL=doubao-seed-1-6-flash-250715
DEEPSEEK_API_KEY=your_deepseek_key
DEEPSEEK_MODEL=deepseek-v3-1-terminus

BACKEND_API_BASE=http://127.0.0.1:8787
```

根目录 `.env` 示例：

```env
VITE_API_BASE=http://your-server-ip:8787
```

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

## 部署文档

下面这部分按“可交接执行”来写，默认目标环境是：

- 操作系统：`Ubuntu Server 24.04 LTS`
- 部署用户：`ubuntu`
- 项目目录：`/home/ubuntu/health`
- Python 虚拟环境：`/home/ubuntu/.venvs/health`

### 1. 首次部署前准备

#### 1.1 安装系统依赖

```bash
sudo apt update
sudo apt install -y \
  git curl unzip rsync build-essential \
  python3 python3-venv python3-pip \
  tesseract-ocr tesseract-ocr-chi-sim tesseract-ocr-eng \
  ghostscript qpdf unpaper
```

说明：

- `tesseract-ocr` + `ghostscript` 是 OCR 兜底链路必需。
- 如果服务器没有 Node.js 20，请先安装 Node.js 20+。

#### 1.2 创建 Python 虚拟环境

```bash
mkdir -p /home/ubuntu/.venvs
python3 -m venv /home/ubuntu/.venvs/health
/home/ubuntu/.venvs/health/bin/pip install --upgrade pip
```

#### 1.3 准备 PocketBase

要求服务器已能直接运行 `pocketbase` 命令。如果未安装，可按 PocketBase 官方发布包安装到 `/usr/local/bin/pocketbase`。

建议检查：

```bash
which pocketbase
pocketbase --version
```

#### 1.4 初始化目录

```bash
mkdir -p /home/ubuntu/health
mkdir -p /home/ubuntu/health/backend/pb_data
mkdir -p /home/ubuntu/health/data/pageindex_local
```

### 2. 首次部署代码

在本地项目根目录执行：

```bash
rsync -avz \
  --delete \
  --exclude .git \
  --exclude node_modules \
  --exclude dist \
  --exclude .runlogs \
  --exclude backend/.pytest_cache \
  --exclude backend/pb_data \
  --exclude data/pageindex_local \
  --exclude '*.log' \
  --exclude '__pycache__' \
  --exclude '.DS_Store' \
  --exclude '*.pyc' \
  --exclude '*.zip' \
  -e "ssh -o StrictHostKeyChecking=accept-new" \
  ./ ubuntu@YOUR_SERVER_IP:/home/ubuntu/health/
```

注意：

- 这条命令会 `--delete` 目标目录中本地不存在的文件。
- 如果服务器根目录 `.env` 只存在于服务器而本地没有，`--delete` 会把它删掉。
- 因此，推荐把服务器根目录 `.env` 与 `backend/.env` 都纳入部署脚本补写步骤，或者在 `rsync` 时额外排除：

```bash
--exclude .env
--exclude backend/.env
```

### 3. 服务器环境文件

#### 3.1 根目录 `.env`

文件位置：

```bash
/home/ubuntu/health/.env
```

示例：

```env
VITE_API_BASE=http://YOUR_SERVER_IP:8787
```

#### 3.2 后端 `.env`

文件位置：

```bash
/home/ubuntu/health/backend/.env
```

至少确认这些变量正确：

```env
POCKETBASE_URL=http://127.0.0.1:8090
POCKETBASE_ADMIN_EMAIL=admin@health.local
POCKETBASE_ADMIN_PASSWORD=HealthDemo#2026!
PAGEINDEX_LOCAL_MODE=true
PAGEINDEX_OCR_ENABLED=true
PAGEINDEX_OCR_LANG=chi_sim+eng
ARK_BASE_URL=https://ark.cn-beijing.volces.com/api/v3
FLASH_API_KEY=...
FLASH_MODEL=doubao-seed-1-6-flash-250715
DEEPSEEK_API_KEY=...
DEEPSEEK_MODEL=deepseek-v3-1-terminus
```

### 4. 安装依赖并构建

在服务器执行：

```bash
cd /home/ubuntu/health
/home/ubuntu/.venvs/health/bin/pip install -r backend/requirements.txt

cd /home/ubuntu/health/backend
pocketbase migrate up --dir pb_data --migrationsDir pb_migrations || true

cd /home/ubuntu/health
npm install --include=optional --no-fund --no-audit
npm run build
```

说明：

- `npm install --include=optional` 不能省，Vite / Tailwind 在某些机器上需要可选依赖。
- `pocketbase migrate up ... || true` 是为了避免“无新迁移”时中断发布。

### 5. systemd 服务配置

线上默认使用 4 个服务：

- `health-pocketbase`
- `health-api`
- `health-admin`
- `health-web`

#### 5.1 `health-pocketbase.service`

```ini
[Unit]
Description=Health PocketBase
After=network.target

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/health/backend
ExecStart=/usr/local/bin/pocketbase serve --http=127.0.0.1:8090 --dir=/home/ubuntu/health/backend/pb_data
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

#### 5.2 `health-api.service`

```ini
[Unit]
Description=Health FastAPI
After=network.target health-pocketbase.service

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/health/backend
EnvironmentFile=/home/ubuntu/health/backend/.env
ExecStart=/home/ubuntu/.venvs/health/bin/uvicorn app.main:app --host 0.0.0.0 --port 8787
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

#### 5.3 `health-admin.service`

```ini
[Unit]
Description=Health Streamlit Admin
After=network.target health-pocketbase.service health-api.service

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/health/backend
EnvironmentFile=/home/ubuntu/health/backend/.env
ExecStart=/home/ubuntu/.venvs/health/bin/streamlit run admin/app.py --server.address 0.0.0.0 --server.port 8501
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

#### 5.4 `health-web.service`

```ini
[Unit]
Description=Health Web
After=network.target health-api.service

[Service]
User=ubuntu
WorkingDirectory=/home/ubuntu/health
EnvironmentFile=/home/ubuntu/health/.env
ExecStart=/usr/bin/npm run preview -- --host 0.0.0.0 --port 3000 --strictPort
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

#### 5.5 启用服务

```bash
sudo systemctl daemon-reload
sudo systemctl enable health-pocketbase health-api health-admin health-web
sudo systemctl restart health-pocketbase health-api health-admin health-web
```

### 6. 防火墙放行

如果服务器启用了 `ufw`，必须放行：

```bash
sudo ufw allow 3000/tcp
sudo ufw allow 8501/tcp
sudo ufw allow 8787/tcp
```

建议检查：

```bash
sudo ufw status
```

说明：

- `8090` 是 PocketBase 内部服务端口，通常不对公网开放。
- 如果公网访问报 `connection reset by peer`，优先检查是否漏放行 `3000/8501/8787`。

### 7. 日常发布流程

后续发布建议固定为下面 7 步：

1. 本地确认代码状态

```bash
git status --short
```

2. 同步代码到服务器

```bash
rsync -avz \
  --delete \
  --exclude .git \
  --exclude node_modules \
  --exclude dist \
  --exclude .runlogs \
  --exclude backend/.pytest_cache \
  --exclude backend/pb_data \
  --exclude data/pageindex_local \
  --exclude '.env' \
  --exclude 'backend/.env' \
  --exclude '*.log' \
  --exclude '__pycache__' \
  --exclude '.DS_Store' \
  --exclude '*.pyc' \
  --exclude '*.zip' \
  -e "ssh -o StrictHostKeyChecking=accept-new" \
  ./ ubuntu@YOUR_SERVER_IP:/home/ubuntu/health/
```

3. 登录服务器并安装依赖 / 构建

```bash
cd /home/ubuntu/health
/home/ubuntu/.venvs/health/bin/pip install -r backend/requirements.txt
cd /home/ubuntu/health/backend
pocketbase migrate up --dir pb_data --migrationsDir pb_migrations || true
cd /home/ubuntu/health
npm install --include=optional --no-fund --no-audit
npm run build
```

4. 重启服务

```bash
sudo systemctl restart health-pocketbase health-api health-admin health-web
```

5. 查看状态

```bash
systemctl is-active health-pocketbase health-api health-admin health-web
```

6. 本机健康检查

```bash
curl -sS http://127.0.0.1:8787/api/health
curl -sS -I http://127.0.0.1:3000 | head -n 1
curl -sS -I http://127.0.0.1:8501 | head -n 1
```

7. 公网验收

```bash
curl -sS http://YOUR_SERVER_IP:8787/api/health
curl -sS -I http://YOUR_SERVER_IP:3000 | head -n 1
curl -sS -I http://YOUR_SERVER_IP:8501 | head -n 1
```

### 8. 文档与索引数据同步

代码发布默认不会覆盖以下运行数据：

- `backend/pb_data`
- `data/pageindex_local`

如果需要把本地上传的 PDF、PocketBase 记录、PageIndex 本地索引一并同步到服务器，可单独同步：

```bash
rsync -avz -e "ssh -o StrictHostKeyChecking=accept-new" \
  /Users/yourname/project/health/backend/pb_data/ \
  ubuntu@YOUR_SERVER_IP:/home/ubuntu/health/backend/pb_data/

rsync -avz -e "ssh -o StrictHostKeyChecking=accept-new" \
  /Users/yourname/project/health/data/pageindex_local/ \
  ubuntu@YOUR_SERVER_IP:/home/ubuntu/health/data/pageindex_local/
```

同步这两类数据前，建议先停服务并备份：

```bash
sudo systemctl stop health-pocketbase health-api health-admin
cp -R /home/ubuntu/health/backend/pb_data /home/ubuntu/health/backups/pb_data_$(date +%F_%H%M%S)
cp -R /home/ubuntu/health/data/pageindex_local /home/ubuntu/health/backups/pageindex_local_$(date +%F_%H%M%S)
```

### 9. 运维命令

查看服务状态：

```bash
systemctl status health-pocketbase health-api health-admin health-web
```

实时看日志：

```bash
sudo journalctl -u health-api -f
sudo journalctl -u health-web -f
sudo journalctl -u health-admin -f
sudo journalctl -u health-pocketbase -f
```

检查端口监听：

```bash
sudo ss -ltnp | egrep ':3000|:8501|:8787|:8090'
```

查看最终生效的 systemd 配置：

```bash
systemctl cat health-api
systemctl cat health-admin
systemctl cat health-web
```

### 10. 常见问题排查

#### 10.1 前端打开后一直报“稍后再试一次”

优先检查：

1. 根目录 `.env` 是否丢失
2. `VITE_API_BASE` 是否指向正确公网地址
3. 是否重新执行了 `npm run build`
4. `health-web` 是否已重启

#### 10.2 外网访问 `3000/8501/8787` 失败，但本机 `127.0.0.1` 正常

按顺序检查：

1. `ufw` 是否放行端口
2. 服务是否监听 `0.0.0.0` 而不是 `127.0.0.1`
3. 是否存在 systemd drop-in override 把地址改成了 `127.0.0.1`

检查命令：

```bash
sudo ufw status
sudo ss -ltnp | egrep ':3000|:8501|:8787'
systemctl cat health-api
systemctl cat health-admin
systemctl cat health-web
```

#### 10.3 本次代码没问题，但文档数据丢了

通常是因为错误同步了：

- `backend/pb_data`
- `data/pageindex_local`

默认代码发布不应覆盖这两个目录。

#### 10.4 上传的是扫描版 PDF，索引质量很差

优先确认：

- `PAGEINDEX_OCR_ENABLED=true`
- 服务器已安装 `tesseract-ocr`
- 服务器已安装 `ghostscript`
- 中文 OCR 语言包已安装：`tesseract-ocr-chi-sim`

### 11. 当前线上默认端口

- 前端：`3000`
- API：`8787`
- 管理后台：`8501`
- PocketBase：`8090`（仅本机）

## 当前实现说明

- 默认走本地 PageIndex 适配：上传后在 `PAGEINDEX_LOCAL_INDEX_DIR` 生成索引 JSON，并回写 `pageindex_doc_id`。
- 如果配置了 `PAGEINDEX_LOCAL_RUN_CMD`，会执行该命令构建本地索引；否则使用内置本地索引占位实现。
- 前端聊天事件支持：`archive_meta`、`kb_meta`、`reasoning_meta`、`answer_delta`、`done`。
- 首屏初始欢迎语是前端静态问候，不会附带思考/档案/文档状态。
