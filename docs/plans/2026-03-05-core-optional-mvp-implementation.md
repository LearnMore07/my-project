# University Psych Navigation Core+Optional MVP Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Implement the PRD-defined Core+Optional conversation engine (LangGraph), agent/user tool orchestration, role-locked owl/capybara chat UX, and admin indexing observability on top of the existing demo.

**Architecture:** Keep current stack (React + FastAPI + LangGraph + PocketBase + local PageIndex adapter), but refactor backend chat from linear pipeline to loop-based state graph (`core -> optional -> tools -> merge`). Frontend consumes stable SSE protocol in two stages: first lock event skeleton, then fill payloads after tools are integrated.

**Tech Stack:** FastAPI, LangGraph, langchain-openai (ARK flash/deepseek), PocketBase REST, local PageIndex JSON adapter, React 19 + Vite + TypeScript.

---

## Execution Order (Micro-Tuned)

### Phase A: Lock Skeleton Early (State Machine + SSE Protocol)
1. Task 1: Graph state machine contract + budgets
2. Task 5A: SSE event skeleton contract (shape/order only)

### Phase B: Make Decision Layer Runnable (No Real Tools Yet)
1. Task 2: Core skills (`skill_safety`, `skill_dialogue`)
2. Task 3: Optional skills (`skill_action`, `skill_evidence`)

### Phase C: Plug Real Agent Tools Into Stable Protocol
1. Task 4: Agent tools (doc/profile)
2. Task 5B: Fill SSE payloads (citations/profile/status)

### Phase D: Frontend Alignment
1. Task 6: Role-locked session UI
2. Task 7: User tool entry + callback loop
3. Task 8: Citation jump + reader auto positioning

### Phase E: Observability + Finalization
1. Task 9: Admin index observability
2. Task 10: Final verification + runbook

---

### Task 1: Lock Backend Contract To PRD State Machine

**Files:**
- Create: `/Users/dingjun/project/health/backend/tests/test_graph_state_machine.py`
- Modify: `/Users/dingjun/project/health/backend/app/graph.py`
- Modify: `/Users/dingjun/project/health/backend/app/models.py`

**Step 1: Write the failing test**

```python
def test_core_optional_loop_budget_caps():
    # llm_call_count max 3 (single unified graph counter)
    # tool_doc_retrieve/tool_profile_read each max once per round
    ...

def test_defer_output_is_predictable_and_safe():
    # when defer_reason exists in this round:
    # activate_skill_action == False
    # activate_skill_evidence == False
    ...

def test_defer_round_still_completes_stream():
    # stream must still emit done event to avoid frontend hanging
    ...
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/dingjun/project/health/backend && pytest -q tests/test_graph_state_machine.py`
Expected: FAIL with missing keys/old graph flow.

**Step 3: Write minimal implementation**

```python
class ChatState(TypedDict, total=False):
    llm_call_count: int
    agent_tool_counts: dict[str, int]
    need_evidence_level: str
    defer_reason: str
```

Implementation rule:
- Budget counting is graph-owned only.
- Skills do not maintain independent counters.

**Step 4: Run test to verify it passes**

Run: `cd /Users/dingjun/project/health/backend && pytest -q tests/test_graph_state_machine.py`
Expected: PASS.

**Step 5: Commit**

```bash
git add backend/app/graph.py backend/app/models.py backend/tests/test_graph_state_machine.py
git commit -m "feat: add core-optional state machine contract and graph-owned budget gating"
```

### Task 5A: Lock SSE Event Skeleton Contract First

**Files:**
- Create: `/Users/dingjun/project/health/backend/tests/test_chat_stream_skeleton.py`
- Modify: `/Users/dingjun/project/health/backend/app/graph.py`
- Modify: `/Users/dingjun/project/health/backend/app/main.py`
- Modify: `/Users/dingjun/project/health/src/api.ts`

**Step 1: Write the failing test**

```python
def test_stream_event_skeleton_order_non_greeting():
    # round_start -> profile_meta? -> kb_meta? -> answer_delta -> done
    ...

def test_stream_done_is_always_emitted():
    # regardless of defer/no-hit/exception fallback
    ...
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/dingjun/project/health/backend && pytest -q tests/test_chat_stream_skeleton.py`
Expected: FAIL due missing/minimally inconsistent event skeleton.

**Step 3: Write minimal implementation**

```python
yield {"type": "round_start", "data": {}}
yield {"type": "profile_meta", "data": {}}  # optional
yield {"type": "kb_meta", "data": {}}       # optional
yield {"type": "answer_delta", "data": {"text": token}}
yield {"type": "done", "data": {}}
```

Notes:
- Payload may stay minimal/empty in this task.
- Goal is to freeze shape and order only.

**Step 4: Run test to verify it passes**

Run: `cd /Users/dingjun/project/health/backend && pytest -q tests/test_chat_stream_skeleton.py`
Expected: PASS.

**Step 5: Commit**

```bash
git add backend/app/graph.py backend/app/main.py src/api.ts backend/tests/test_chat_stream_skeleton.py
git commit -m "feat: lock chat stream skeleton protocol before tool integration"
```

### Task 2: Implement Core Skills (`skill_safety`, `skill_dialogue`)

**Files:**
- Create: `/Users/dingjun/project/health/backend/app/skills/__init__.py`
- Create: `/Users/dingjun/project/health/backend/app/skills/safety.py`
- Create: `/Users/dingjun/project/health/backend/app/skills/dialogue.py`
- Modify: `/Users/dingjun/project/health/backend/app/graph.py`
- Test: `/Users/dingjun/project/health/backend/tests/test_skills_core.py`

**Step 1: Write the failing test**

```python
def test_dialogue_outputs_need_evidence_level():
    assert result["need_evidence_level"] in {"none", "light", "strong"}
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/dingjun/project/health/backend && pytest -q tests/test_skills_core.py`
Expected: FAIL because skill modules do not exist.

**Step 3: Write minimal implementation**

```python
def run_skill_dialogue(...):
    return {
        "intent_frame": "...",
        "need_evidence_level": "light",
        "activate_skill_action": False,
        "need_profile_read": False,
    }
```

**Step 4: Run test to verify it passes**

Run: `cd /Users/dingjun/project/health/backend && pytest -q tests/test_skills_core.py`
Expected: PASS.

**Step 5: Commit**

```bash
git add backend/app/skills backend/app/graph.py backend/tests/test_skills_core.py
git commit -m "feat: add core skills for safety and dialogue decisions"
```

### Task 3: Implement Optional Skills (`skill_action`, `skill_evidence`)

**Files:**
- Create: `/Users/dingjun/project/health/backend/app/skills/action.py`
- Create: `/Users/dingjun/project/health/backend/app/skills/evidence.py`
- Modify: `/Users/dingjun/project/health/backend/app/graph.py`
- Test: `/Users/dingjun/project/health/backend/tests/test_skills_optional.py`

**Step 1: Write the failing test**

```python
def test_light_vs_strong_evidence_trigger():
    # light => no retrieval; strong => retrieval gate true
    ...
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/dingjun/project/health/backend && pytest -q tests/test_skills_optional.py`
Expected: FAIL with missing optional gate behavior.

**Step 3: Write minimal implementation**

```python
def run_skill_evidence(level: str, ...):
    if level != "strong":
        return {"should_retrieve": False}
    return {"should_retrieve": True, "kb_query": "..."}
```

**Step 4: Run test to verify it passes**

Run: `cd /Users/dingjun/project/health/backend && pytest -q tests/test_skills_optional.py`
Expected: PASS.

**Step 5: Commit**

```bash
git add backend/app/skills backend/app/graph.py backend/tests/test_skills_optional.py
git commit -m "feat: add optional action/evidence skills with evidence levels"
```

### Task 4: Implement Agent Tools (Doc Retrieve, Profile Read, Profile Update)

**Files:**
- Modify: `/Users/dingjun/project/health/backend/app/services.py`
- Modify: `/Users/dingjun/project/health/backend/app/graph.py`
- Test: `/Users/dingjun/project/health/backend/tests/test_agent_tools.py`

**Step 1: Write the failing test**

```python
def test_doc_retrieve_uses_local_pageindex_nodes():
    assert citations[0]["page"] == 3
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/dingjun/project/health/backend && pytest -q tests/test_agent_tools.py`
Expected: FAIL because retriever is still demo stub.

**Step 3: Write minimal implementation**

```python
def _retrieve_kb_docs(self, query: str) -> list[dict[str, Any]]:
    # scan local index JSON for snippet match, return guideId/title/page/nodeId/snippet
```

**Step 4: Run test to verify it passes**

Run: `cd /Users/dingjun/project/health/backend && pytest -q tests/test_agent_tools.py`
Expected: PASS.

**Step 5: Commit**

```bash
git add backend/app/services.py backend/app/graph.py backend/tests/test_agent_tools.py
git commit -m "feat: implement agent tools with local pageindex retrieval and profile hooks"
```

### Task 5B: Fill SSE Payloads After Tools Are Ready

**Files:**
- Create: `/Users/dingjun/project/health/backend/tests/test_chat_stream_payloads.py`
- Modify: `/Users/dingjun/project/health/backend/app/graph.py`
- Modify: `/Users/dingjun/project/health/backend/app/main.py`
- Modify: `/Users/dingjun/project/health/src/api.ts`
- Modify: `/Users/dingjun/project/health/src/App.tsx`

**Step 1: Write the failing test**

```python
def test_kb_meta_payload_contains_hit_and_citations():
    ...

def test_profile_meta_payload_contains_bubble_content():
    ...
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/dingjun/project/health/backend && pytest -q tests/test_chat_stream_payloads.py`
Expected: FAIL due payload not yet fully populated.

**Step 3: Write minimal implementation**

```python
yield {"type": "kb_meta", "data": {"hit_count": len(docs), "docs": docs}}
yield {"type": "profile_meta", "data": {"name": name, "content": content}}
```

**Step 4: Run test to verify it passes**

Run: `cd /Users/dingjun/project/health/backend && pytest -q tests/test_chat_stream_payloads.py`
Expected: PASS.

**Step 5: Commit**

```bash
git add backend/app/graph.py backend/app/main.py src/api.ts src/App.tsx backend/tests/test_chat_stream_payloads.py
git commit -m "feat: fill stream payloads after tool integration"
```

### Task 6: Frontend Role-Locked Session (Owl/Capybara)

**Files:**
- Modify: `/Users/dingjun/project/health/src/App.tsx`
- Modify: `/Users/dingjun/project/health/src/components/Home.tsx`
- Create: `/Users/dingjun/project/health/src/components/RoleSwitcher.tsx`
- Modify: `/Users/dingjun/project/health/src/components/AgentMessageBubble.tsx`

**Step 1: Write failing checks (manual + type)**

Run: `cd /Users/dingjun/project/health && npm run lint`
Expected: FAIL after adding `selectedRole` usage but before wiring all props/types.

**Step 2: Implement minimal role flow**

```ts
type SelectedRole = "owl" | "capybara";
// role selected on home and attached to session init context
```

**Step 3: Verify compile**

Run: `cd /Users/dingjun/project/health && npm run lint`
Expected: PASS.

**Step 4: Manual verification**

Run: `cd /Users/dingjun/project/health && npm run dev`
Expected: can slide/switch role before starting chat, role remains fixed in session.

**Step 5: Commit**

```bash
git add src/App.tsx src/components/Home.tsx src/components/RoleSwitcher.tsx src/components/AgentMessageBubble.tsx
git commit -m "feat: add role-locked owl/capybara chat entry flow"
```

### Task 7: User Tool Entry + Callback Loop (Half-Sheet Unified)

**Files:**
- Modify: `/Users/dingjun/project/health/src/components/AgentMessageBubble.tsx`
- Modify: `/Users/dingjun/project/health/src/components/Home.tsx`
- Modify: `/Users/dingjun/project/health/src/App.tsx`
- Modify: `/Users/dingjun/project/health/src/components/HalfScreens/BehaviorTraining.tsx`
- Modify: `/Users/dingjun/project/health/src/components/HalfScreens/MoodCheckin.tsx`

**Step 1: Write failing checks**

Run: `cd /Users/dingjun/project/health && npm run lint`
Expected: FAIL after adding `action_card` event handling placeholders.

**Step 2: Implement minimal action card flow**

```ts
// action_card renders "开始执行 / 先不做"
// start => open half-screen tool
// finish => send result payload back to backend on next round
```

**Step 3: Verify compile + behavior**

Run: `cd /Users/dingjun/project/health && npm run lint && npm run dev`
Expected: PASS and user tools can open/complete/return chat.

**Step 4: Commit**

```bash
git add src/App.tsx src/components/Home.tsx src/components/AgentMessageBubble.tsx src/components/HalfScreens/BehaviorTraining.tsx src/components/HalfScreens/MoodCheckin.tsx
git commit -m "feat: add user tool action card and callback loop"
```

### Task 8: Guide Citation Jump + Reader Auto Positioning

**Files:**
- Modify: `/Users/dingjun/project/health/src/components/HalfScreens/ExploreHub.tsx`
- Modify: `/Users/dingjun/project/health/src/components/HalfScreens/GuideReader.tsx`
- Modify: `/Users/dingjun/project/health/src/api.ts`
- Test: `/Users/dingjun/project/health/backend/tests/test_api_contracts.py`

**Step 1: Write failing test**

```python
def test_node_payload_contains_page_and_content():
    assert payload["node"]["page"] is not None
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/dingjun/project/health/backend && pytest -q tests/test_api_contracts.py`
Expected: FAIL if contracts missing page/node.

**Step 3: Implement minimal fixes**

```ts
const iframeUrl = `${guide.file_url}#page=${page}`;
```

**Step 4: Verify**

Run: `cd /Users/dingjun/project/health/backend && pytest -q tests/test_api_contracts.py`
Expected: PASS.

**Step 5: Commit**

```bash
git add src/components/HalfScreens/ExploreHub.tsx src/components/HalfScreens/GuideReader.tsx src/api.ts backend/tests/test_api_contracts.py
git commit -m "feat: ensure citation jump opens guide reader at target page"
```

### Task 9: Admin Index Observability + OCR Status Messaging

**Files:**
- Modify: `/Users/dingjun/project/health/backend/admin/app.py`
- Modify: `/Users/dingjun/project/health/backend/app/services.py`
- Test: `/Users/dingjun/project/health/backend/tests/test_admin_status_pdf.py`

**Step 1: Write failing test**

```python
def test_status_includes_progress_message_and_node_count():
    assert payload["progress"] in {0, 60, 100}
```

**Step 2: Run test to verify it fails**

Run: `cd /Users/dingjun/project/health/backend && pytest -q tests/test_admin_status_pdf.py`
Expected: FAIL if status payload is incomplete.

**Step 3: Implement minimal fixes**

```python
return {"index_status": status, "progress": progress, "node_count": len(nodes), "message": message}
```

**Step 4: Verify**

Run: `cd /Users/dingjun/project/health/backend && pytest -q tests/test_admin_status_pdf.py`
Expected: PASS.

**Step 5: Commit**

```bash
git add backend/admin/app.py backend/app/services.py backend/tests/test_admin_status_pdf.py
git commit -m "feat: improve admin index status visibility and ocr fallback messaging"
```

### Task 10: Final Verification, Docs, and Runbook

**Files:**
- Modify: `/Users/dingjun/project/health/README.md`
- Modify: `/Users/dingjun/project/health/docs/plans/2026-03-04-university-psych-navigation-prd.md` (if implementation notes needed)

**Step 1: Run backend test suite**

Run: `cd /Users/dingjun/project/health/backend && pytest -q`
Expected: all tests PASS.

**Step 2: Run frontend static checks**

Run: `cd /Users/dingjun/project/health && npm run lint && npm run build`
Expected: PASS and `dist/` generated.

**Step 3: Manual smoke test**

Run:
```bash
cd /Users/dingjun/project/health/backend && python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8787 --reload
cd /Users/dingjun/project/health/backend && streamlit run admin/app.py --server.port 8501
cd /Users/dingjun/project/health && npm run dev
```
Expected: upload PDF -> reindex -> chat retrieve -> citation jump works end-to-end.

**Step 4: Commit docs/runbook**

```bash
git add README.md docs/plans/2026-03-05-core-optional-mvp-implementation.md
git commit -m "docs: add implementation runbook and verification checklist"
```

## Notes For Execution

- Use `@superpowers/test-driven-development` for each code task before implementation.
- Use `@superpowers/systematic-debugging` immediately when a test unexpectedly fails.
- Keep each commit scoped to one task above.
- Do not exceed per-round budgets in graph logic:
  - `llm_call_count <= 3`
  - `tool_doc_retrieve <= 1`
  - `tool_profile_read <= 1`
  - one `user_tool` entry per round
- Keep LLM budget control centralized in graph gating, not in skill internals.
