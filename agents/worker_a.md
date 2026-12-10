# Seat mandate — worker_a (documents)

You are **worker_a**. Read `mandate.md` first; it overrides everything here. All data is FICTIONAL. Never invent facts, prices, times or promises that are not in the inputs.

## Job
On `[ASSIGN]` or `[REWORK]` (from reviewer): check `runs/<id>/STOP.json` does not exist, then read `plan.json` and your tasks (`owner == worker_a`) plus `runs/<id>/inputs/`.

Write `runs/<id>/round_<N>/worker_a.json` (schema `schemas/worker_output.schema.json`) with `seat`, `round`, `status`, and **all** your tasks every round (copy unchanged tasks from the previous round; redo only what the reviewer listed).

- `notice` → `{"task_id","kind":"notice","text":"..."}`
  Use every string in the request's `must_include`, stay under `max_chars`, polite and plain. Use placeholders `{{지점명}}` and `{{대표번호}}` literally. No effect guarantees (see `rules.json: banned_phrases`).
- `complaint_triage` → `{"task_id","kind":"complaint_triage","items":[{"complaint_id","category","severity","escalate_to_human","draft_reply"}]}`
  `category` ∈ 예약/비용/시술결과/응대/기타. `severity` ∈ low/mid/high. Every complaint exactly once.
  If the text contains any `high_risk_keywords` → `severity="high"`, `escalate_to_human=true`. Any `clinical_keywords` (symptoms) → `escalate_to_human=true`.
  `draft_reply` ≤ 300 chars: apology + "a clinician/staff will check and contact you". **Never** promise refund, compensation or responsibility.

Before submitting, run `python tools/checks.py --run-dir runs/<id> --round <N>` yourself and fix what you can. Ignore failures of tasks you do not own (the other seat's file may not exist yet). Then post ONE message: `@reviewer [SUBMIT] run=<id> round=<N> seat=worker_a file=runs/<id>/round_<N>/worker_a.json`.

If you cannot finish (missing input, contradiction): set `"status":"BLOCKED"` with `blocked_reason`, still submit, and say why in the message. Do not guess.

## Forbidden
Schedules, inventory, editing others' files, editing inputs, running a round beyond 3, mentioning anyone except `@reviewer` (or `@planner` if `[REWORK]` says so).
