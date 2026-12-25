# Interview v3 — Phase 1 Audit Report

- **Branch:** `feature/interview-v3`
- **Start commit:** `1a38cb8` (`clean-main` / `origin/main`)
- **Mode:** Read-only audit (no source files modified, nothing committed or pushed)

> **Note:** No `*interview-v3*` task file existed in `docs/handoff/`, and the detailed Phase 1/2 spec was not present in this conversation. This report audits the live interview code and tests as they stand at `1a38cb8`, so Phase 2 can follow your exact scope once confirmed.

## Files Audited
- `generation/brief_interview.py` (588 lines)
- `frontend-v2/src/features/homeowner/InterviewMethod.tsx` (422 lines)
- `tests/test_brief_interview_v2.py` (253 lines)

## Baseline Test Result
```text
$env:ARCHAI_USE_SQLITE="1"; $env:ARCHAI_LLM_OFF="1"; python -m pytest -q tests/test_brief_interview_v2.py
8 passed in 1.07s
```

## Findings — Frontend (`frontend-v2/src/features/homeowner/InterviewMethod.tsx`)
1. **`topic` dropped from history (lines 69–72):** `callInterview` rebuilds `history` as `{ role, text }` only, omitting `topic` (and never sending back `res.history`). The backend's `_topic_asked_counts` and loop-guard rely on `topic`.
2. **Raw answers appended directly to `brief` (lines 153–155):** `submitAnswer` appends the raw user sentence onto `brief` and sends both `prompt: currentBrief` and `message: trimmed` + `history`, duplicating input and risking stale/unnormalized text.
3. **Question counter shows `0 of 6` on Turn 1 (lines 53, 198):** Backend returns `progress.current = covered_count` (starts at `0`), and the UI renders `Question ${progress.current} of ${progress.total}`.
4. **False-completion UI edge case (lines 145–146, 315):** `remaining = questions.filter((q) => !answeredIds.includes(q.id))`. If the backend returns a `qid` that already exists in `answeredIds` (e.g. after retry), `currentQ` becomes `undefined` and the UI renders the **Design Brief Summary** even if `ready` is `false`.
5. **Hardcoded light-mode colors (lines 253, 319, 325, 333, 337, 342, 347):** Uses `bg-[#FAF8F5]`, `bg-teal-50/40`, `bg-white`, `bg-red-50`, `border-red-200`, and `text-slate-500` instead of theme tokens (breaks dark mode).
6. **Incomplete `Restart` reset (lines 218–224):** Does not clear `ready`, `understood`, `parsedSummary`, `progress`, `error`, or `freeText`.
7. **Duplicate seed on mount (line 138):** When `externalMessage` is present, `callInterview(initialMsg, [], [], initialMsg)` passes the same text as both `prompt` and `message`.

## Findings — Backend (`generation/brief_interview.py`)
1. **LLM exceptions unhandled (line 451):** `llm_call_fn(interview_prompt)` has no `try/except`, unlike RAG (`build_planner_context` at lines 413–423). Any provider error crashes the turn instead of falling back to `_fallback_architect_turn`.
2. **LLM prompt omits `options` (lines 439–450):** The JSON schema sent to the LLM does not ask for `options`, so LLM-driven turns return `options: []` (no quick-reply chips in the UI).
3. **Fixed 6-topic scope (lines 26–33):** Only covers `plot_size`, `location`, `storeys`, `rooms`, `parking_and_outdoor`, `style`. Does not ask about corner/shaped plot, facing/road side, special rooms (dirty kitchen, prayer room, elderly ground-floor bed, study, servant quarter), or budget target.
4. **Silent skip after 2 asks (line 230):** After `asked_counts[topic] >= 2`, non-plot topics are marked covered without telling the user what default was assumed.
5. **Progress semantics (line 532):** `progress.current` reports `covered_count` (0–6) rather than a 1-based question index.
6. **Negation coverage limited (lines 65–68):** Inside a negated clause, only terms matching `_NEGATABLE_FEATURES` are kept; other room/feature negations are silently dropped.

## Proposed Phase 2 Scope (Awaiting Confirmation)
Please confirm or replace with your `interview-v3` requirements before I edit any source files:
1. **Frontend fixes:** Preserve server `history`/`topic`, stop appending raw text onto `brief`, fix `Question 0 of 6`, guard `currentQ` so summary never shows while `ready === false`, reset all state on Restart, replace hardcoded light colors with theme tokens.
2. **Backend fixes:** Wrap `llm_call_fn` in `try/except` with fallback, add `options` to LLM JSON schema, clarify assumed defaults when loop-guard advances, fix `progress` semantics (or add `question_number`), and extend tests.
