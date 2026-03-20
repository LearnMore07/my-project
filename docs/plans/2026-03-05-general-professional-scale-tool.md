# General/Professional Scale Tool Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Implement a user-run scale tool that supports both 泛心理 and 专业心理 scales, integrates with action-card `scale_intent`, computes result levels, and writes structured scale facts back to profile overview.

**Architecture:** Add a new frontend half-screen scale runner with deterministic local scoring and category tabs. Route chat action cards with `scale_intent` into that runner, then submit structured `tool_result` payload (`scale_type/score/level/...`) through the existing chat loop. Extend backend fact persistence to store and expose scale metadata in `profile_overview.scale_results`, while keeping backward compatibility for non-scale tools.

**Tech Stack:** React 19 + TypeScript + Vite, FastAPI, LangGraph optional-skill flow, PocketBase profile_facts.

---

### Task 1: Build Scale Tool UI (泛心理/专业心理)

**Files:**
- Create: `/Users/dingjun/project/health/src/components/HalfScreens/ScaleAssessment.tsx`
- Modify: `/Users/dingjun/project/health/src/App.tsx`
- Modify: `/Users/dingjun/project/health/src/components/Home.tsx`

**Step 1: Write the failing test**

```bash
npm run build
```

Expected: FAIL (new component/type usage not yet implemented).

**Step 2: Implement minimal UI flow**

- Add category tabs: 泛心理 / 专业心理.
- Add scale catalog:
  - 泛心理: PHQ-2, GAD-2
  - 专业心理: PHQ-9, GAD-7, ISI
- Add question flow, option scoring, progress, and result page with:
  - 分数
  - 分层说明
  - 下一步建议
  - “筛查不是诊断”提示

**Step 3: Wire tool callback**

- In App action-card handling, when `scaleIntent` exists route to `scale-assessment` half-screen.
- Add Home快捷入口（泛心理量表、专业心理量表）触发该工具。

**Step 4: Re-run build**

```bash
npm run build
```

Expected: PASS.

### Task 2: Connect Scale Result Payload To Chat Loop

**Files:**
- Modify: `/Users/dingjun/project/health/src/App.tsx`
- Modify: `/Users/dingjun/project/health/src/api.ts`

**Step 1: Write the failing test**

```bash
npm run build
```

Expected: FAIL if scale payload types are incomplete.

**Step 2: Implement payload contract**

- Extend `ToolResultPayload` type with scale fields:
  - `scale_type`
  - `score`
  - `level`
  - `category`
  - `recommendation`
- On scale completion, send structured `tool_result` + chat text summary.

**Step 3: Re-run build**

```bash
npm run build
```

Expected: PASS.

### Task 3: Backend Persistence + Overview Extraction For Scale Facts

**Files:**
- Modify: `/Users/dingjun/project/health/backend/app/services.py`
- Modify: `/Users/dingjun/project/health/backend/app/skills/action.py`

**Step 1: Write the failing test**

```bash
cd /Users/dingjun/project/health/backend && pytest -q tests/test_services_profile_overview.py tests/test_skills_optional.py tests/test_skills_llm_first.py
```

Expected: FAIL for missing scale metadata expectations.

**Step 2: Implement minimal backend changes**

- Persist scale fields from `tool_result` into `profile_facts.payload` top-level keys.
- Keep non-scale tool flow unchanged.
- Tune action skill fallback to provide stable scale recommendation and scale-oriented action-card copy when scale intent exists.

**Step 3: Re-run targeted tests**

```bash
cd /Users/dingjun/project/health/backend && pytest -q tests/test_services_profile_overview.py tests/test_skills_optional.py tests/test_skills_llm_first.py
```

Expected: PASS.

### Task 4: End-to-End Verification

**Files:**
- Modify: `/Users/dingjun/project/health/backend/tests/test_services_profile_overview.py`
- Modify: `/Users/dingjun/project/health/backend/tests/test_skills_optional.py`

**Step 1: Add coverage for new behavior**

- Assert scale payload fields are surfaced in profile overview.
- Assert scale-intent card generation uses量表文案 when fallback path is used.

**Step 2: Run full checks**

```bash
npm run build
cd /Users/dingjun/project/health/backend && pytest -q
```

Expected: PASS.

