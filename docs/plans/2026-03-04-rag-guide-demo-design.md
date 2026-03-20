# RAG Guide Demo Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Deliver an end-to-end demo where admin uploads PDF guides, guides are indexed for RAG, chat returns citations, and students can jump from chat citations to guide reader positioned on the referenced page.

**Architecture:** Keep current React Vite UI, add Python FastAPI backend for API/SSE orchestration, Streamlit admin uploader, PocketBase for document state, and PageIndex integration adapter. Frontend consumes streaming chat events and renders citation bubbles that open guide reader in half-screen mode.

**Tech Stack:** React + TypeScript + Vite, FastAPI + pytest, Streamlit, PocketBase REST API, PageIndex API, LangGraph-compatible event contract.

---

### Task 1: Backend contracts and failing API tests

**Files:**
- Create: `backend/tests/test_api_contracts.py`
- Create: `backend/tests/test_chat_stream.py`

**Step 1: Write failing tests for guide listing/details/node lookup and chat SSE contract.**
**Step 2: Run pytest and confirm tests fail due to missing app/services.**

### Task 2: FastAPI minimal implementation to satisfy tests

**Files:**
- Create: `backend/app/main.py`
- Create: `backend/app/models.py`
- Create: `backend/app/services.py`
- Create: `backend/requirements.txt`

**Step 1: Implement app factory with injectable services and endpoints.**
**Step 2: Implement SSE stream endpoint emitting `kb_meta`, `reasoning_meta`, `answer_delta`, `done`.**
**Step 3: Run pytest and make tests pass.**

### Task 3: Streamlit admin uploader and indexing trigger

**Files:**
- Create: `backend/admin/app.py`

**Step 1: Add upload form posting PDF to PocketBase and trigger FastAPI indexing endpoint.**
**Step 2: Add status table for existing guides from PocketBase.**

### Task 4: Frontend API client and guide reader plumbing

**Files:**
- Create: `src/api.ts`
- Create: `src/components/HalfScreens/GuideReader.tsx`
- Modify: `src/App.tsx`
- Modify: `src/components/AgentMessageBubble.tsx`
- Modify: `src/components/HalfScreens/ExploreHub.tsx`

**Step 1: Add API types and streaming parser in frontend.**
**Step 2: Replace simulated agent response with SSE streaming update pipeline.**
**Step 3: Feed citation metadata into existing bubble and wire click -> guide reader half-screen.**
**Step 4: Replace hardcoded guide tab with backend guide list.**

### Task 5: Verification and docs

**Files:**
- Modify: `README.md`

**Step 1: Run frontend type check/build (or report blockers).**
**Step 2: Run backend tests and summarize command outputs.**
**Step 3: Document env vars and run commands for frontend/backend/admin.
