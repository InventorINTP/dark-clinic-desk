# 5-minute demo script (captions only, no silent stretch)

Rules for this video
- Every second has a caption on screen. No narration needed; optional music must be royalty-free with a license you can show. 
- The BAND room footage must be a **real run**. Never use the MOCK run in the video.
- Say on screen that all data is fictional (C3) and keep a "FICTIONAL DATA" badge in the corner of every cut.
- Numbers in C5 and C22 come from `runs/<id>/log.jsonl`, `status.json` and the BAND room export. Replace the `{…}` before export. If you did not measure it, write "not measured".
- If the real run passes in round 1, do NOT fake a failure. Show the planted-fault run from the fault-injection experiment and caption it "Fault planted by us" in C15–C18.
- Timelapse is allowed but show a running clock and "x8" on screen.

| # | Time | Screen | Caption (EN, burned in) | 자막 (KR, 보조) |
|---|---|---|---|---|
| **HOOK 0:00–0:30** |||||
| C1 | 0:00–0:07 | Four-item slide: Notices · Complaints · Rota · Supplies | Every week a solo clinic director writes notices, sorts complaints, rebuilds the rota and counts supplies — by hand. | 1인 원장은 매주 안내문, 컴플레인, 근무표, 재고를 손으로 처리한다. |
| C2 | 0:07–0:14 | `mandate.md` scrolling | One page decides everything: goal, forbidden things, output format, approval points. | 한 장짜리 위임장이 목표·금지·형식·승인 지점을 정한다. |
| C3 | 0:14–0:22 | Full-screen card + repo URL | All data in this demo is fictional. No real patient, staff member or clinic. | 이 데모의 모든 데이터는 가상이다. |
| C4 | 0:22–0:30 | BAND room, 4 seats; kickoff message pasted | One kickoff message. After this, no human message goes into the room. | 킥오프 메시지 한 번. 이후 사람은 방에 아무것도 보내지 않는다. |
| **THE ROOM 0:30–3:30** |||||
| C5 | 0:30–0:45 | Planner reads inputs; `plan.json` appears | Planner reads the inputs and writes a plan: {n_tasks} tasks, owners fixed by the mandate. | Planner가 입력을 읽고 태스크 {n_tasks}개를 배분한다. |
| C6 | 0:45–1:00 | `@worker_a @worker_b [ASSIGN]` message highlighted | Only the seats that must act are @mentioned. Everyone else stays asleep. | 일해야 하는 좌석만 @멘션한다. |
| C7 | 1:00–1:15 | Worker A drafting notices (x8, clock) | Worker A drafts notices with the required facts and placeholders only. | Worker A가 필수 문구와 자리표시자로 공지 초안을 쓴다. |
| C8 | 1:15–1:30 | Triage JSON | Complaints are sorted. Symptoms or refund threats are flagged for the director — never closed by an agent. | 증상·환불 분쟁은 원장 확인으로 올린다. |
| C9 | 1:30–1:45 | Worker B runs scheduling code | Worker B builds the rota with code, not by eye: coverage, leave, day limits. | Worker B는 코드로 근무표를 만든다. |
| C10 | 1:45–2:00 | `substitute_plan` output | One person is out on Dec 29. A replacement is chosen and the whole rota is re-checked after the swap. | 결원 대체 후 근무표 전체를 다시 검증한다. |
| C11 | 2:00–2:15 | Reorder calculation | Reorder quantities come from stock, reorder point, target and pack size. | 발주량은 재고·발주점·목표·묶음 단위로 계산한다. |
| C12 | 2:15–2:30 | `@reviewer [SUBMIT]` x2 | Both workers hand off to the Reviewer with file paths. | 두 작업자가 파일 경로와 함께 Reviewer에게 넘긴다. |
| C13 | 2:30–2:45 | Reviewer runs `tools/checks.py` | The Reviewer does not trust summaries. It recomputes everything from the inputs. | Reviewer는 요약을 믿지 않고 입력에서 다시 계산한다. |
| C14 | 2:45–3:00 | Check output scrolling | Coverage, leave conflicts, day limits, banned phrases, contact-info patterns, reorder math. | 커버리지·휴가·근무일·금지 표현·연락처·발주 계산. |
| C15 | 3:00–3:15 | `verdicts/round_1.json` zoom on a FAIL | Verdict: FAIL. Each finding has a task, a check id, evidence and a fix instruction. | 판정 FAIL. 작업·체크ID·근거·수정 지시가 붙는다. |
| C16 | 3:15–3:30 | `[REWORK]` message | Only the owners of failed tasks are sent back. Round 1 of a maximum of 3. | 실패한 작업의 담당자만 되돌려 보낸다. 최대 3라운드. |
| **VERIFY & REWORK 3:30–4:30** |||||
| C17 | 3:30–3:45 | Worker redoes failed tasks only | Workers redo only what failed and resubmit their complete set. | 실패분만 고쳐 전체 세트를 다시 제출. |
| C18 | 3:45–4:00 | `verdicts/round_2.json` PASS | Round 2: every task passes. | 2라운드: 전체 통과. |
| C19 | 4:00–4:15 | Planner closes; `band-watch` prints PASS | Planner confirms the reviewed files are unchanged. An independent audit re-runs the checks. | Planner가 검토 후 파일 변경 여부를 확인하고, 독립 감사가 재검증한다. |
| C20 | 4:15–4:30 | Recording of the false-PASS experiment | We also tested the opposite: a Reviewer PASS on failing work is caught and escalated to a human. | 반대 경우도 시험했다: 실패 작업에 PASS를 내면 감사가 잡아 사람에게 올린다. |
| **RESULT 4:30–5:00** |||||
| C21 | 4:30–4:42 | `approve` command; `out/` files | The director's only action: approve. Out come notices, triage table, rota, substitution and reorder list. | 원장의 유일한 행동은 승인. |
| C22 | 4:42–4:52 | Numbers card from the real log | This run: {rounds} rounds · {mm:ss} · {n_human} human messages after kickoff (measured from the log). | 이 실행: {rounds}라운드 · {mm:ss} · 킥오프 후 사람 메시지 {n_human}건 (로그 실측). |
| C23 | 4:52–5:00 | Repo + replay URL | Reuse it: edit `mandate.md` and the inputs. Repo and replay link below. | `mandate.md`와 입력만 바꿔 재사용. |

Export: MP4 (H.264, AAC), ≤ 5:00, ≤ 300 MB. See `demo/record_checklist.md`.
