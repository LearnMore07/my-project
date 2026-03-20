# Executable Plan State Machine Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 将 `turn_plan` 从展示型文本升级为可执行、可推进、可跨轮延续的计划状态机。  

**Architecture:** 在 `graph` 内维护结构化 `plan_state`（steps/status/current_step），由 core 每轮输出计划草案并合并；工具完成结果驱动步骤推进；服务层按 `session_id` 持久化 `plan_state` 并在下一轮注入。  

**Tech Stack:** Python, FastAPI, LangGraph, pytest

---

### Task 1: 定义 plan_state 数据结构与推进规则

**Files:**
- Modify: `backend/app/graph.py`
- Test: `backend/tests/test_graph_state_machine.py`

**Step 1: Write the failing test**
- 新增断言：首次回合产生结构化 `plan_state`，且有 `steps/current_step_index/status`。

**Step 2: Run test to verify it fails**
- Run: `cd backend && PYTHONPATH=. pytest tests/test_graph_state_machine.py -q`
- Expected: 缺少字段导致失败。

**Step 3: Write minimal implementation**
- 新增计划状态机 helper：初始化、状态归一化、按 `tool_result` 推进、按 core 新计划重构。

**Step 4: Run test to verify it passes**
- Run: `cd backend && PYTHONPATH=. pytest tests/test_graph_state_machine.py -q`
- Expected: PASS

**Step 5: Commit**
- `git add backend/app/graph.py backend/tests/test_graph_state_machine.py`
- `git commit -m "feat: add executable plan state machine in graph"`

### Task 2: 打通跨轮持久化

**Files:**
- Modify: `backend/app/services.py`
- Modify: `backend/app/graph.py`
- Test: `backend/tests/test_llm_routing.py`

**Step 1: Write the failing test**
- 增加回合级测试：第一轮生成计划，第二轮传入 `tool_result` 后计划步进。

**Step 2: Run test to verify it fails**
- Run: `cd backend && PYTHONPATH=. pytest tests/test_llm_routing.py -q`

**Step 3: Write minimal implementation**
- `DefaultServices` 增加 `_session_plan_state`；
- `stream_chat` 调用 `run_graph_stream(..., plan_state=...)` 并回写更新。

**Step 4: Run test to verify it passes**
- Run: `cd backend && PYTHONPATH=. pytest tests/test_llm_routing.py -q`

**Step 5: Commit**
- `git add backend/app/services.py backend/app/graph.py backend/tests/test_llm_routing.py`
- `git commit -m "feat: persist executable plan state across turns"`

### Task 3: 可观测输出与回归

**Files:**
- Modify: `backend/app/graph.py`
- Modify: `src/App.tsx` (optional parse only, no UI breaking)
- Test: `backend/tests/test_chat_stream_skeleton.py`

**Step 1: Write the failing test**
- 断言 SSE 含 `plan_meta`，且骨架顺序不破坏 `done` 收口。

**Step 2: Run test to verify it fails**
- Run: `cd backend && PYTHONPATH=. pytest tests/test_chat_stream_skeleton.py -q`

**Step 3: Write minimal implementation**
- `run_graph_stream` 增加 `plan_meta` 事件；
- 前端可选解析事件（不改现有交互）。

**Step 4: Run test to verify it passes**
- Run: `cd backend && PYTHONPATH=. pytest tests/test_chat_stream_skeleton.py -q`

**Step 5: Commit**
- `git add backend/app/graph.py src/App.tsx backend/tests/test_chat_stream_skeleton.py`
- `git commit -m "feat: emit plan_meta for executable plan observability"`

### Task 4: Full verification

**Files:**
- Test only

**Step 1: backend full tests**
- Run: `cd backend && PYTHONPATH=. pytest -q`

**Step 2: frontend build**
- Run: `npm run build`

**Step 3: report residual risk**
- 说明仍未实现的策略（例如自然语言 step 匹配误差）与后续优化方向。
