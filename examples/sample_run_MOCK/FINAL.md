# FINAL — sample_run_MOCK

- status: **AWAITING_HUMAN_APPROVAL** (audit ok)
- rounds used: 2
- elapsed (first→last log event): 0 s
- log events: 13
- human messages in the room: count from the BAND room export (not visible to this script)
- all inputs are FICTIONAL; nothing here is real clinic or patient data

## Verdict history
- round 1: **FAIL**
  - T1 BANNED_PHRASE: 금지 표현 '100%' 포함
  - T4 S_LEAVE: S3는 2026-12-30 승인 휴가인데 배정됨
  - T5 SUB_S_LEAVE: S3는 2026-12-30 승인 휴가인데 배정됨
- round 2: **PASS**

## Human approval
Review outputs, then:

    python orchestrator.py approve --run-dir runs/sample_run_MOCK --by <name>
