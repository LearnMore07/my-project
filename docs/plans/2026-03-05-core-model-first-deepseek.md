# Core Model-First DeepSeek Routing Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 让聊天全链路优先使用 DeepSeek，并把本轮是否检索/是否 action/下一步 plan 的决策最大化交给 core 模型。  

**Architecture:** 保留 graph 状态机作为执行框架，但把“意图+计划+路由”收敛到 core 的单次结构化输出；action/evidence 仅做控制器（执行参数整理与最小安全兜底）。按角色拆分 Owl/Capybara 的核心提示词，让模型主导心理策略。  

**Tech Stack:** FastAPI, LangGraph, LangChain OpenAI-compatible models, pytest

---

### Task 1: 定义 Model-First 核心决策协议

**Files:**
- Modify: `backend/app/skills/core.py`
- Modify: `backend/app/graph.py`
- Test: `backend/tests/test_skills_core.py`

**Step 1: 写失败测试（plan 输出字段）**
- 为 `run_skill_core` 增加 `turn_plan`、`action_decision`、`evidence_decision` 字段断言。

**Step 2: 运行测试确认失败**
- Run: `cd backend && pytest tests/test_skills_core.py -q`
- Expected: 缺少新字段导致失败。

**Step 3: 实现最小代码**
- 在 core prompt 的 JSON schema 中加入可动态调整计划字段。
- 统一 `next_step` 决策为模型输出主导，规则只保留高风险硬兜底与枚举校验。

**Step 4: 重新运行测试确认通过**
- Run: `cd backend && pytest tests/test_skills_core.py -q`
- Expected: PASS

**Step 5: Commit**
- `git add backend/app/skills/core.py backend/app/graph.py backend/tests/test_skills_core.py`
- `git commit -m "feat: make core model-first with dynamic turn plan"`

### Task 2: 角色分 Prompt（猫头鹰/水豚）并下沉心理策略

**Files:**
- Modify: `backend/app/skills/core.py`
- Test: `backend/tests/test_skills_llm_first.py`

**Step 1: 写失败测试（角色差异）**
- 针对 `active_ip=owl/capybara` 断言 prompt 构造路径不同。

**Step 2: 运行测试确认失败**
- Run: `cd backend && pytest tests/test_skills_llm_first.py -q`

**Step 3: 实现最小代码**
- 添加 Owl（理性探索/科学认知）与 Capybara（感性陪伴/情绪支持）独立 system prompt 模板。
- 保持输出 schema 一致，避免前端协议变更。

**Step 4: 重新运行测试确认通过**
- Run: `cd backend && pytest tests/test_skills_llm_first.py -q`

**Step 5: Commit**
- `git add backend/app/skills/core.py backend/tests/test_skills_llm_first.py`
- `git commit -m "feat: split core prompts for owl and capybara"`

### Task 3: action/evidence 降级为 controller，core 放权

**Files:**
- Modify: `backend/app/graph.py`
- Modify: `backend/app/skills/action.py`
- Modify: `backend/app/skills/evidence.py`
- Test: `backend/tests/test_graph_new_routing.py`
- Test: `backend/tests/test_skills_optional.py`

**Step 1: 写失败测试（core 决策优先）**
- 用假 LLM 返回 `offer_user_tool/run_agent_tool` 场景，断言 graph 按 core 输出执行。

**Step 2: 运行测试确认失败**
- Run: `cd backend && pytest tests/test_graph_new_routing.py tests/test_skills_optional.py -q`

**Step 3: 实现最小代码**
- `next_step_gate` 改成优先消费 core 的 `action/evidence` 决策。
- action/evidence 仅校验白名单并生成执行参数，不再主动“反决策”。

**Step 4: 重新运行测试确认通过**
- Run: `cd backend && pytest tests/test_graph_new_routing.py tests/test_skills_optional.py -q`

**Step 5: Commit**
- `git add backend/app/graph.py backend/app/skills/action.py backend/app/skills/evidence.py backend/tests/test_graph_new_routing.py backend/tests/test_skills_optional.py`
- `git commit -m "refactor: keep action and evidence as controllers under core decisions"`

### Task 4: 聊天链路改为 DeepSeek-only（可配置）

**Files:**
- Modify: `backend/app/services.py`
- Modify: `backend/app/graph.py`
- Test: `backend/tests/test_chat_stream_payloads.py`

**Step 1: 写失败测试（模型选择）**
- 断言未提供 Flash 时系统仍可完整跑通，并优先 deepseek 实例。

**Step 2: 运行测试确认失败**
- Run: `cd backend && pytest tests/test_chat_stream_payloads.py -q`

**Step 3: 实现最小代码**
- `_create_graph` 使用 deepseek 作为 core/optional/answer 默认模型。
- 移除复杂度分流到 flash 的默认逻辑。

**Step 4: 重新运行测试确认通过**
- Run: `cd backend && pytest tests/test_chat_stream_payloads.py -q`

**Step 5: Commit**
- `git add backend/app/services.py backend/app/graph.py backend/tests/test_chat_stream_payloads.py`
- `git commit -m "feat: use deepseek across chat pipeline by default"`

### Task 5: 回归验证

**Files:**
- Test only

**Step 1: 运行后端关键测试集**
- Run: `cd backend && pytest tests/test_skills_core.py tests/test_skills_llm_first.py tests/test_skills_optional.py tests/test_graph_new_routing.py tests/test_chat_stream_payloads.py tests/test_llm_routing.py -q`

**Step 2: 运行前端构建验证协议未破坏**
- Run: `npm run build`

**Step 3: 记录结果**
- 汇总失败项/剩余风险并返回用户。
