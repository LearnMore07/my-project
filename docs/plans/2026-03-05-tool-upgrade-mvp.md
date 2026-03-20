# Tool Upgrade (Breathing/Sleep/Problem-Solving) Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Upgrade product-design tools from demo prototype to usable MVP flows with distinct breathing/sleep experiences and a real problem-solving card workflow.

**Architecture:** Keep existing half-screen architecture and `tool_result` callback contract, but add per-tool variant metadata so each tool can render a dedicated flow and return structured summaries. Replace the current `tool_problem_solving -> report parser` mapping with a dedicated action workflow component while preserving backward compatibility for other tools.

**Tech Stack:** React 19 + TypeScript + Vite + Tailwind, existing App-level action-card routing and chat stream callback.

---

### Task 1: Route tools by variant instead of shared placeholder behavior

**Files:**
- Modify: `/Users/dingjun/project/health/src/App.tsx`
- Modify: `/Users/dingjun/project/health/src/components/Home.tsx`

**Step 1: Write the failing test**

```bash
npm run lint
```

Expected: FAIL after introducing new types/props that are not wired yet.

**Step 2: Implement minimal routing upgrade**

- Extend `ActionCard` and `PendingTool` with `toolVariant?: string`.
- Map:
  - `tool_breathing` -> `toolVariant: "breathing"`
  - `tool_sleep_micro` -> `toolVariant: "sleep"`
  - `tool_problem_solving` -> `problem-solving` half-screen
- Keep existing scale and mood tool behavior unchanged.

**Step 3: Re-run type check**

```bash
npm run lint
```

Expected: PASS.

### Task 2: Upgrade breathing/sleep to dedicated interactive flow

**Files:**
- Modify: `/Users/dingjun/project/health/src/components/HalfScreens/AudioPlayer.tsx`
- Modify: `/Users/dingjun/project/health/src/App.tsx`

**Step 1: Write the failing test**

```bash
npm run lint
```

Expected: FAIL if new `mode` prop is required but not provided by caller.

**Step 2: Implement minimal productized behavior**

- Add `mode: "breathing" | "sleep"` prop.
- `breathing` mode:
  - Guided phase loop (吸气/停留/呼气/停留)
  - 2-minute session countdown
  - Completion summary includes cycles and elapsed duration.
- `sleep` mode:
  - Sleep wind-down checklist (3 steps)
  - Optional ambient playback controls
  - Completion summary includes finished steps and session duration.

**Step 3: Re-run type check**

```bash
npm run lint
```

Expected: PASS.

### Task 3: Implement dedicated “问题解决卡” workflow

**Files:**
- Create: `/Users/dingjun/project/health/src/components/HalfScreens/ProblemSolvingCard.tsx`
- Modify: `/Users/dingjun/project/health/src/App.tsx`

**Step 1: Write the failing test**

```bash
npm run lint
```

Expected: FAIL before `ProblemSolvingCard` is created and imported.

**Step 2: Implement minimal workflow**

- 4-step guided flow:
  - 定义问题
  - 缩小到可控范围
  - 列出可执行方案
  - 确认 24 小时内第一步
- Submit callback returns one-line summary + key metadata in `extra`.
- Replace `tool_problem_solving` rendering from `ReportParser` to new component.

**Step 3: Re-run type check**

```bash
npm run lint
```

Expected: PASS.

### Task 4: Verification

**Files:**
- Modify: `/Users/dingjun/project/health/src/App.tsx`
- Modify: `/Users/dingjun/project/health/src/components/HalfScreens/AudioPlayer.tsx`
- Create: `/Users/dingjun/project/health/src/components/HalfScreens/ProblemSolvingCard.tsx`
- Modify: `/Users/dingjun/project/health/src/components/Home.tsx`

**Step 1: Run full frontend verification**

```bash
npm run lint && npm run build
```

Expected: PASS.

**Step 2: Manual flow checklist**

- Home action card “2分钟呼吸” enters breathing flow and can complete.
- Home action card “睡前安定流程” enters sleep flow and can complete.
- Home action card “问题解决卡” enters dedicated 4-step problem-solving flow.
- Completion returns to dialogue and sends `tool_result` payload.

