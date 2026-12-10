# Dark Clinic Desk

A four-seat **BAND** room that does a solo clinic director's weekly admin and only stops for one human click: **approve**.

`planner → worker_a (documents) / worker_b (schedule & inventory) → reviewer → rework until PASS → human approval`

> **All demo data is fictional.** No real patient, staff member, clinic or medical record is used anywhere in this repository, in the demo video, or in the live replay. Staff are IDs (`S1`…), complaints are written for this demo, contact details are placeholders (`{{지점명}}`, `{{대표번호}}`).
> **Nothing here is a measured result yet.** Time saved: *to be measured* (see "What is measured").
> The forbidden-phrase list is our own checklist, not legal advice.

## Why it is a dark factory

The director writes one page (`mandate.md`): goal, forbidden things, output format, approval points. After one kickoff message in the BAND room, the seats plan, hand off and check each other without a human relaying anything. The reviewer **does not trust the workers**: it re-runs `tools/checks.py`, which recomputes coverage, leave conflicts, work-day limits and reorder quantities from the inputs. A watcher (`orchestrator.py band-watch`) re-audits every PASS, so a reviewer that passes failing work is caught instead of believed.

If you remove BAND the factory loses its channel: the rejection (`[REWORK]` with evidence) and the hand-offs travel as @mentions between seats in one room.

## Two modes — do not confuse them

| | `band-*` commands | `local` command |
|---|---|---|
| Who does the work | 4 coding-agent seats in BAND Desktop | built-in **MOCK** scripted agents (or any CLI you plug in) |
| Purpose | the product / the demo | offline regression of contracts, rework loop and stop rules |
| Evidence for the hackathon | the room + `runs/<id>/log.jsonl` | `python -m unittest` only. Not a demo. |

## Requirements

- Python 3.9+ (standard library only; no `pip install` needed for this repo)
- For the real run: **BAND Desktop** (macOS or Windows desktop app) and a free BAND account, plus a coding-agent runtime with a model for each seat. Exact install steps are in `docs/PLAN.md` §3.
- A Linux server alone is not enough for the BAND run. The `local` mode and the tests do run on Linux.

## Quickstart A — offline regression (no BAND, no keys)

```bash
git clone <this repo> && cd dark-clinic-desk
python -m unittest discover -s tests -v                 # 7 tests: rework, no-progress, max rounds, false PASS, stale review...
python orchestrator.py local --inputs examples/week_001/inputs --run-id mock001 --force
cat runs/mock001/FINAL.md                               # round 1 FAIL (planted faults) -> round 2 PASS
python orchestrator.py approve --run-dir runs/mock001 --by "demo"
ls out/mock001                                          # notices.md complaints.md schedule.csv substitution.csv reorder.csv
```

`--fault none` passes in round 1, `--fault always` never fixes the fault and escalates with `NO_PROGRESS`.

## Quickstart B — the real run in a BAND room

```bash
python orchestrator.py band-init --inputs examples/week_001/inputs --run-id wk001   # writes runs/wk001/kickoff_message.txt
# 1) In BAND Desktop: 4 seats (planner, worker_a, worker_b, reviewer), each with its agents/<seat>.md as mandate,
#    all with THIS repo folder as working directory. Invite them to one room. (details: docs/PLAN.md §3)
# 2) Post the text of runs/wk001/kickoff_message.txt in the room ONCE. That is the only human input.
python orchestrator.py band-watch --run-dir runs/wk001      # second terminal: logs, enforces limits, audits the PASS
python orchestrator.py approve --run-dir runs/wk001 --by "<director>"   # only after status = AWAITING_HUMAN_APPROVAL
python tools/make_replay.py --run-dir runs/wk001 --out docs/index.html  # static replay for GitHub Pages
```

`band-watch` exit codes: `0` = PASS and audited, `2` = escalated to a human (reason in `runs/wk001/status.json`).

## Contracts, rework and stop rules

- Contracts: `schemas/*.json` (JSON Schema draft-07; `tools/checks.py` ships a small validator for the subset used).
- Workers submit their **complete** task set every round; the reviewer names the failing `task_id`, `check_id`, `evidence` and `fix_instruction`.
- Max **3** rounds. Stops with `ESCALATED_TO_HUMAN` on: max rounds · same failed checks twice in a row (`NO_PROGRESS`) · no new file for 15 min · 60 min total · reviewer PASS that the audit disproves · files changed after review (`STALE_REVIEW`, sha256) · a 4th round directory appearing.
- Log: `runs/<id>/log.jsonl`, one JSON event per line (`schemas/log_event.schema.json`).

## What is measured

Nothing yet. Fill this table from `runs/<id>/log.jsonl`, `FINAL.md` and the BAND room export after the build window; until then every cell stays *to be measured*.

| Metric | Source | Value |
|---|---|---|
| Runs completed without a human message after kickoff | room export | to be measured |
| Rounds to PASS (per run) | `verdicts/` | to be measured |
| Faults injected / caught by the reviewer | `experiments/` logs | to be measured |
| Director time: manual baseline vs approve-only | stopwatch on the same fictional week | to be measured |

## Repository layout

```
mandate.md            one-page delegation (goal, forbidden, output, approval points)
agents/               seat mandates (system prompts) for the four BAND seats
orchestrator.py       band-init / band-watch / approve / audit / local
tools/checks.py       deterministic checks the reviewer runs (and the watcher re-runs)
tools/make_replay.py  static replay page from a finished run
schemas/              plan, worker output, review verdict, log event
examples/week_001/    fictional inputs (+ a sample MOCK run, clearly labelled)
tests/                regression tests for the rules
demo/                 5-minute video script and recording checklist
docs/                 planning notes (PLAN.md) and the GitHub Pages replay
```

## Known gaps

- The seat-to-seat hand-offs rely on @mentions in the BAND room. Whether every runtime reliably follows the mandate text is exactly what the experiments in `docs/PLAN.md` §9 test.
- `band-watch` observes files; it cannot post to the room, so on a false PASS it escalates to the human instead of bouncing the work back.
- Medical-advertising and privacy rules are simplified demo checks.

License: MIT.
