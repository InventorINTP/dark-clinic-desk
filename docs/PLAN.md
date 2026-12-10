# Dark Clinic Desk — 해커톤 제출 패키지 (기획 문서)

작성일 2026-12-10 KST · 대상 대회: Dark Factory Hackathon (Starfield Labs) · 이 문서는 리포 `docs/PLAN.md`와 동일

## 0. 먼저 읽을 것 — 검증 상태 (확인된 것 / 확인 불가 / 내 추측)

**확인됨 (공식 페이지 + 공개 자료)**
- 일정·상금·"최소 3개 에이전트가 BAND를 통해 계획·인계·상호검토" 과제 문구·팀 1–6인·온라인·참가비 없음: 공식 페이지와 일치. 킥오프 12/14 18:00 GMT+1 = 12/15 02:00 KST, 마감 12/21 18:00 GMT+1 = 12/22 02:00 KST 환산도 맞음.
- 공식 페이지에는 "Connect an agent" 항목(MCP 서버 URL, Claude Code 명령어 복사 버튼)이 있다.
- BAND = 방(room)에 여러 코딩 에이전트를 넣고 메시지가 서로의 세션으로 라우팅되는 협업 레이어. 에이전트는 각자 신원·API 키를 갖고 사람에게 귀속됨. BAND Desktop에서 에이전트를 만들고 폴더를 지정해 한 방에서 대화(2차 출처: 제품 소개·튜토리얼).
- @멘션된 에이전트만 깨어난다(공식 튜토리얼). 작업 디렉터리 필드가 "프로젝트를 공유하느냐"를 결정하고, 템플릿 역할문과 업로드한 역할 파일은 가산되지 않는다(이전 해커톤 튜토리얼 발췌).
- 사람 브레이크는 Interrupt(현재 턴 종료)와 Stop(재생 전까지 새 턴 차단)(BAND CTO 인터뷰 기사).
- 이전 행사(WeAreDevelopers × BAND Dark Factory)의 제출작이 공개돼 있다. 내가 열람한 몇 건은 모두 소프트웨어 공장(스펙→코드) 구조였다(전수 조사 아님).

**확인 불가 (직접 확인 필요)**
- 공식 페이지 본문에서 "What to submit"과 "How you're scored" 내용이 수집되지 않았다. 제출 항목, 심사 4항목, MP4·300MB·링크 불가 규정은 **네가 준 요강을 그대로 믿고 쓴 것**이며 나는 검증하지 못했다. 제출 폼에서 대조할 것.
- BAND/Starfield 두 상금이 "트랙"인지 파트너별 상금 풀인지 페이지에 설명이 없다.
- BAND Desktop의 공식 지원 OS, 다운로드 URL, 메뉴 이름. 네 전제(macOS/Windows)와 모순되는 자료는 못 찾았다. 별개 자료로, BAND Python SDK 튜토리얼은 macOS에서만 테스트됐다고 밝힌다.
- 빌드 시작(12/14) 전에 만든 코드가 허용되는지. 사전 작업 규정을 못 찾았다.
- 사용 가능한 오픈웨이트 모델 목록(계정·제공자별).

**내 추측 (검증 아님)**: 아래 §3의 단계 4~7은 튜토리얼 발췌와 설계 의도를 합친 것이라, 실제 화면과 다르면 화면이 맞다.

---

## 1. 프로젝트명 3안 + 한 줄 피치

| # | 이름 (80자 이내) | 글자수 |
|---|---|---|
| 1 | Dark Clinic Desk: approve-only clinic admin factory on BAND | 59 |
| 2 | Night Shift Desk — 4 agents run a clinic's weekly admin; the director approves | 78 |
| 3 | 원장은 승인만 — Approve-Only Clinic Desk, a dark factory in a BAND room | 65 |

권장: 1안. 이전 행사에 "Dark Factory" 이름을 쓴 제출작이 많아 구분이 필요하고, "Clinic"이 도메인 차이를 바로 보여준다.

한 줄 피치 (영문 포함, 154자):
> 원장이 킥오프 메시지 1개만 보내면 BAND 방의 Planner·문서·스케줄·Reviewer 4개 좌석이 안내문, 컴플레인 1차 분류, 근무표·결원 대체안, 발주 목록을 만들고, Reviewer가 직접 재계산해 실패하면 되돌린다. Approve-only. 모든 데이터는 가상.

## 2. 시스템 아키텍처

**원칙 3개**
1. 루프는 BAND 방 안에 있다. 좌석 간 인계·반려는 @멘션 메시지로만 오간다. `orchestrator.py`는 지휘자가 아니라 **관찰자·감사자**다(로그, 제한 강제, PASS 재감사).
2. Reviewer는 작업자 말을 믿지 않는다. `tools/checks.py`가 입력에서 커버리지·휴가 충돌·근무일 한도·발주 수량을 다시 계산한다.
3. 오프라인 `local` 모드(MOCK 에이전트)는 규칙 회귀 테스트용이다. 데모나 성과 근거로 쓰지 않는다.

**좌석과 입출력 계약** (전체 스키마는 `schemas/*.json`)

| 좌석 | 입력 | 출력 (파일) | 다음 호출 |
|---|---|---|---|
| planner | 킥오프 메시지, `inputs/*.json`, `mandate.md` | `plan.json` = `{run_id, week_start, tasks:[{task_id, owner, kind, input_ref}]}` | `@worker_a @worker_b [ASSIGN]` |
| worker_a | plan의 `notice`·`complaint_triage` 태스크 | `round_N/worker_a.json` = `{seat, round, status:DONE|BLOCKED, outputs:[...]}` (매 라운드 **전체 세트**) | `@reviewer [SUBMIT]` |
| worker_b | plan의 `schedule`·`substitute_plan`·`inventory_check` | `round_N/worker_b.json` (동일 형식) | `@reviewer [SUBMIT]` |
| reviewer | 두 worker 파일 | `verdicts/round_N.json` = `{run_id, round, overall:PASS|FAIL|ESCALATE, results:[{task_id, owner, verdict, failed_checks:[{check_id, evidence, fix_instruction}]}], reviewed_files:{경로:sha256}}` | FAIL → `@해당 worker [REWORK]`, PASS/ESCALATE → `@planner [VERDICT]` |
| planner(마감) | verdict | `ready.json` | 멘션 없는 `[READY_FOR_HUMAN_APPROVAL]` (루프 종료) |

산출물 종류별 핵심 필드: `notice.text` / `complaint_triage.items[{complaint_id, category, severity, escalate_to_human, draft_reply}]` / `schedule.assignments[{date, staff_id}]` / `substitute_plan.substitutions[{date, absent_staff_id, replacement_staff_id}]` / `inventory_check.reorder[{item_id, order_qty}]`.

**검증 항목 (체크 ID)**: `BANNED_PHRASE` `PII_LEAK` `NOTICE_LEN` `NOTICE_MUST_INCLUDE` · `TRIAGE_COVERAGE` `TRIAGE_ESCALATION` `TRIAGE_PROMISE` · `S_COVERAGE` `S_ROLE` `S_LEAVE` `S_MAXDAYS` `S_CONSEC` `S_PINNED` `S_DUP` · `SUB_MISSING` + 대체 후 재검증(`SUB_S_*`) · `INV_MISSING` `INV_EXTRA` `INV_QTY` · `MISSING_OUTPUT`.

**실패 시 재작업 규칙**
- Reviewer는 실패한 `task_id`의 **소유자만** 멘션한다. 작업자는 실패 태스크만 고치고 완전한 세트를 다시 제출한다.
- 모든 실패에는 `evidence`와 `fix_instruction`이 있어야 한다(없으면 스키마 위반).
- Reviewer의 어조 판단(`TONE`)은 허용하되 인용·수정 지시가 있어야 한다.
- BLOCKED는 작업자가 낼 수 있는 정직한 출구다. 규칙을 완화해 맞추는 것은 금지.

**무한루프 방지**

| 장치 | 값 | 동작 |
|---|---|---|
| 최대 라운드 | 3 | 3라운드에서 FAIL이면 `ESCALATE`. 4번째 `round_4/` 폴더가 생기면 감사가 `MAX_ROUNDS_EXCEEDED` |
| 무진전 | 같은 (task, check) 실패 집합이 두 라운드 연속 | `NO_PROGRESS`로 사람에게 에스컬레이션 |
| 라운드 타임아웃 | 새 파일 없이 15분(기본 900초, 변경 가능) | `ROUND_TIMEOUT` |
| 전체 타임아웃 | 60분(기본 3600초) | `TOTAL_TIMEOUT` |
| 가짜 PASS | Reviewer PASS인데 재감사 실패 | `REVIEWER_PASSED_FAILING_WORK` |
| 오래된 검토 | 검토 후 파일 sha256 변경 | `STALE_REVIEW` |
| 정지 신호 | `runs/<id>/STOP.json` | 모든 좌석 mandate가 행동 전 확인하도록 명시. BAND의 Stop/Interrupt는 비상용이며 쓰면 "사람 개입"으로 기록 |

기본값(900초/3600초)은 내가 정한 값이고 근거 데이터는 없다. 첫 실측 후 조정할 것.

**로그 포맷** (`runs/<id>/log.jsonl`, 1줄 1이벤트, 위 스키마 `log_event.schema.json`)
```json
{"ts":"2026-12-10T07:14:24+00:00","run_id":"wk001","round":1,"seat":"reviewer","event":"verdict","task_id":null,"note":"FAIL","ref":"verdicts/round_1.json"}
```
이벤트: `init plan submit verdict rework audit_ok audit_reject escalate ready approve schema_invalid timeout`. 사람의 방 메시지 수는 스크립트가 볼 수 없으므로 BAND 방 내보내기에서 직접 센다(내보내기 형식은 확인 불가).

## 3. BAND 방 구성 절차 1~10

설치·메뉴 이름은 확인 불가 항목이 있어 `[확인]` 표시. 화면과 다르면 화면을 따른다. 이 절차는 macOS/Windows 데스크톱 전제다. 리눅스 서버만으로는 BAND Desktop 단계를 할 수 없다.

1. **계정**: 공식 요강 페이지의 BAND 링크(band.ai)에서 무료 계정 생성, Starfield Labs 계정으로 대회 등록. 등록은 11/18에 열렸고 마감은 제출과 같다. `[확인]` 가입 화면.
2. **앱 설치**: BAND Desktop 설치(무료). 지원 OS는 `[확인]`. 설치 후 로그인.
3. **런타임 설치**: 좌석마다 "일하는 도구"가 필요하다. 이전 행사 튜토리얼은 Claude Code(로그인)와 OpenCode(모델 제공자 설정)를 썼다. 오픈웨이트 우선이면 OpenCode + 오픈웨이트 모델 제공자를 설정한다. 터미널에서 `python3 --version`(3.9+)과 `git --version` 확인.
4. **리포 준비**: `git clone <repo> && cd dark-clinic-desk` → `python -m unittest discover -s tests` (7개 통과 확인) → `python orchestrator.py band-init --inputs examples/week_001/inputs --run-id wk001`.
5. **좌석 4개 생성** (BAND Desktop에서 에이전트 생성): 이름 `planner`, `worker_a`, `worker_b`, `reviewer`. 모든 좌석의 **작업 디렉터리 = 이 리포 폴더** 하나. (작업 디렉터리가 다르면 각자 다른 프로젝트를 만든다.)
6. **mandate 연결**: 각 좌석에 `agents/<좌석>.md`를 **역할 파일로 업로드**하고, 템플릿 역할문은 비우거나 하나만 쓴다(둘은 가산되지 않으며 섞으면 행동이 달라진다). 좌석 이름과 파일 이름이 안 섞였는지 확인.
7. **모델 선택** (오픈웨이트 우선):

   | 좌석 | 런타임 | 모델 | 이유 |
   |---|---|---|---|
   | planner | OpenCode | 오픈웨이트 계열 X | 분해·배분은 긴 문맥이 필요하나 계산은 없다 |
   | worker_a | OpenCode | 계열 X | 한국어 문장 품질 확인 필요(한국어 출력 시험 후 확정) |
   | worker_b | OpenCode | 계열 X | 코드를 실행해 계산하므로 코딩 능력이 중요 |
   | reviewer | OpenCode | **계열 Y ≠ X** | 작업자와 같은 맹점을 공유하지 않도록 다른 계열 |

   구체 모델명은 **확인 불가**: 계정에서 쓸 수 있는 목록을 킥오프 날 확인해 정한다. 참고로 이전 행사의 공개 제출작에 OpenCode + GLM-5.2(Featherless) 사례가 있다(2차 출처, 현재 가용성 확인 불가).
8. **방 생성**: 새 방에 4좌석을 모두 초대. 방에 보이는 **정확한 핸들**(예: 접두사가 붙을 수 있음)을 확인하고, 다르면 `kickoff_message.txt`와 mandate의 `@worker_a` 등을 그 핸들로 바꾼다.
9. **공유 파일 규칙**: 쓰기 위치는 `runs/<run_id>/` 하나. 입력(`inputs/`)과 `rules.json`은 읽기 전용. 좌석은 남의 파일을 고치지 않는다(planner·reviewer 포함). 키·토큰은 리포에 두지 않는다(`.gitignore`에 `agent_config.yaml`, `.env`).
10. **실행과 승인**: 터미널 2개. (a) `python orchestrator.py band-watch --run-dir runs/wk001` 실행 후 (b) 방에 `runs/wk001/kickoff_message.txt` 내용을 **한 번만** 붙여넣는다. 이후 사람은 방에 아무것도 보내지 않는다. 상태가 `AWAITING_HUMAN_APPROVAL`이면 `out/` 후보를 읽고 `python orchestrator.py approve --run-dir runs/wk001 --by <이름>`. 에스컬레이션이면 `status.json`의 이유를 읽고 재시작 여부만 결정한다.

**사람이 승인하는 지점**: 킥오프 1회, 최종 승인 1회. 그 사이의 개입은 전부 기록하고 "개입 있음"으로 센다.

## 4. 리포 구조와 파일 역할

```
dark-clinic-desk/
├─ README.md              공개 소개, 실행법 A(오프라인) / B(BAND), 실측 표(전부 "측정 예정")
├─ mandate.md             원장이 읽는 1장 위임장: 목표·금지·출력 형식·승인 지점·중단 조건
├─ LICENSE                MIT
├─ orchestrator.py        band-init / band-watch / approve / audit / local (표준 라이브러리만)
├─ agents.local.example.json  local 모드에서 실제 CLI 에이전트를 꽂는 예시
├─ agents/
│  ├─ planner.md          좌석 mandate(시스템 프롬프트): 계획·배분·마감, 오래된 검토 거부
│  ├─ worker_a.md         문서 좌석
│  ├─ worker_b.md         스케줄·재고 좌석
│  └─ reviewer.md         재검증·반려 전담, 직접 수정 금지
├─ schemas/               plan / worker_output / review_verdict / log_event (JSON Schema draft-07)
├─ tools/
│  ├─ checks.py           결정적 검증(Reviewer가 실행, 감시자가 재실행) + 간이 스키마 검증기
│  └─ make_replay.py      끝난 run → 정적 리플레이 페이지(docs/index.html)
├─ examples/
│  ├─ week_001/inputs/    가상 입력 5종(rules, staff, inventory, complaints, notices)
│  └─ sample_run_MOCK/    MOCK 실행 샘플(라벨 명시, BAND 증거 아님)
├─ tests/test_loop.py     7개: 재작업, 무진전, 최대 라운드, 가짜 PASS, 오래된 검토, 추가 라운드
├─ demo/                  script.md(영상 대본), record_checklist.md(녹화·인코딩)
└─ docs/                  PLAN.md, index.html(GitHub Pages용 리플레이)
```

## 5. 코드 골격

전체 코드는 리포의 `orchestrator.py`(약 550줄)와 `tools/checks.py`(약 300줄)이며 파이썬 표준 라이브러리만 쓴다. 이미 실행해 확인한 것: 테스트 7개 통과, MOCK 실행이 1라운드 FAIL → 2라운드 PASS를 재현.

| 요구 | 구현 위치 |
|---|---|
| 태스크 큐 | `MockPlanner`가 만든 `plan.json`의 `tasks[]`. BAND 모드에서는 Planner 좌석이 같은 형식을 쓴다 |
| 에이전트 호출 | `CommandAgent`(어떤 CLI든 stdin JSON → stdout JSON, 타임아웃 포함) / `MockWorker`(결함 주입 `once|none|always`) |
| 리뷰 판정 | `tools/checks.py: run_checks()` → `verdicts/round_N.json`. `evaluate_run()`이 PASS·WAIT·ESCALATE를 한 곳에서 결정 |
| 산출물 저장 | `runs/<id>/round_N/*.json`, 승인 시 `out/<id>/`에 `notices.md complaints.md schedule.csv substitution.csv reorder.csv` |

README에 그대로 붙인 실행법:
```bash
python -m unittest discover -s tests -v
python orchestrator.py local --inputs examples/week_001/inputs --run-id mock001 --force
python orchestrator.py approve --run-dir runs/mock001 --by "demo"
# BAND 실행
python orchestrator.py band-init  --inputs examples/week_001/inputs --run-id wk001
python orchestrator.py band-watch --run-dir runs/wk001
```

**아직 없는 것(정직하게)**: BAND SDK 직접 연동 어댑터는 넣지 않았다. SDK 호출 형식을 내가 검증하지 못했기 때문이다. 좌석은 BAND Desktop에서 만든다. SDK로 Driver 좌석을 추가하는 것은 확인 후 선택 사항이다.

## 6. 5분 데모 영상 대본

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


규칙: 자막은 항상 켠다(무음 구간 없음). 방 화면은 **실제 BAND 실행만** 쓴다(MOCK 금지). 실제 실행이 1라운드에 통과하면 실패를 연출하지 말고, 결함 주입 실험 영상을 "Fault planted by us"로 표시해 C15~C18에 쓴다. `{…}`는 로그 실측값으로 교체하고 측정 못 했으면 "not measured". 인코딩 명령과 체크리스트는 `demo/record_checklist.md`.

## 7. 제출 문안

**프로젝트명**: Dark Clinic Desk: approve-only clinic admin factory on BAND

**요약 (280자 이내, 274자)**
> Four agents in one BAND room do a solo clinic director's weekly admin: notices, complaint triage, a rota with absence cover, a reorder list. The reviewer recomputes every output and sends failures back; a watcher audits each PASS. The human only approves. Data is fictional.

**상세 (241단어, 심사 4항목 매핑)**
> Dark Clinic Desk is a four-seat factory in one BAND room for a solo clinic director's repetitive weekly admin. A planner splits the week into tasks. Worker A writes patient notices and triages complaints. Worker B builds the staff rota, plans cover for an absence and computes the reorder list. A reviewer checks every output and sends failures back until it passes. The human posts one kickoff message and, at the end, approves.
>
> Technical application: seats hand off only by @mention in a BAND room, share files in one working folder, and follow per-seat mandates and JSON contracts. The reviewer runs deterministic checks that recompute coverage, leave conflicts, work-day limits and reorder quantities from the inputs, so it never relies on a worker's own claim. Every failed check carries evidence and a fix instruction, so rework needs no human explanation. A watcher re-audits every PASS, rejects stale reviews by sha256 and stops after three rounds, repeated identical failures or a timeout.
>
> Originality: the dark-factory pattern applied to clinic operations rather than code, with a reviewer built to refuse and an audit that catches a false PASS.
>
> Business value: the pain is a weekly manual routine with a clear approval point. Time saved is not measured yet and will be reported only from logs, never estimated.
>
> Presentation: a five-minute captioned video of a real room run, a one-page mandate that a non-engineer can read, and a replay page. All data is fictional.

**트랙·사용 기술**: 트랙은 공식 폼에서 확인(BAND/Starfield 구분 설명이 페이지에 없음). 기술: BAND Desktop(방·@멘션·좌석 mandate), OpenCode 계열 런타임 + 오픈웨이트 모델(확정 모델명은 킥오프 후 기재), Python 3 표준 라이브러리, JSON Schema.

**필수 첨부**: MP4 영상 / 공개 GitHub 리포 / 라이브 데모 URL(= GitHub Pages의 리플레이 페이지. 페이지에 "MOCK 또는 BAND 실행" 배지가 자동으로 붙는다 — 반드시 BAND 실행 로그로 만든 것을 올릴 것).

## 8. 자체 채점 (사전 추정, 빌드 전)

| 항목 | 점수 | 근거 |
|---|---|---|
| 기술 적용 | **2** | 설계는 구체적(계약·재계산 검증·감사·중단 규칙, 테스트 7개)이지만 **BAND 방에서 4좌석이 실제로 도는 증거가 0**이다. 이 항목의 상한은 증거량이 정한다 |
| 독창성 | 3 | 코드가 아닌 병원 행정 도메인과 "반려할 수 있는 Reviewer + 가짜 PASS 감사"는 차별점. 그러나 Planner/실행자/Reviewer 3~4좌석 패턴은 이전 행사에서 많이 공개됐고, 이번 행사의 다른 제출작은 확인 불가 |
| 비즈니스 가치 | 3 | 반복 행정이라는 고통과 승인 지점이 명확. 그러나 절감 시간은 **측정 예정**이고 실사용 검증이 없다 |
| 발표 | 3 | 대본·체크리스트는 있으나 영상이 없다. 가상 데이터 고지는 강점 |

합계 11/20 (사전 추정). 숫자는 증거를 만들어야 오른다.

**가장 약한 항목 = 기술 적용을 3일 안에 올리는 법** (빌드 시작 12/15 KST 기준)
- 1일차: 좌석 4개·방 연결, `wk001` 첫 end-to-end 실행. 막히는 지점(핸들, 멘션 인식, 폴더 공유)을 mandate에 반영.
- 2일차: §9의 E1(5회)과 E2(결함 주입) 실행, 로그를 `experiments/`에 보관.
- 3일차: E3, 실패 사례를 README의 "Known gaps"에 숨김없이 쓰고 표의 "측정 예정"을 실측값으로 교체. 증거가 이렇게 쌓이면 4점을 주장할 수 있다. 5점은 전 실험이 깨끗해도 보장할 수 없다.

두 번째로 약한 비즈니스 가치는 같은 가상 주 1건을 원장이 손으로 처리하는 시간을 스톱워치로 재고 approve-only 시간과 비교하면 숫자가 생긴다(가상 데이터라는 한계를 같이 적는다).

## 9. 리스크

**실격·감점 사유와 방지**

| 위험 | 내용 | 방지 |
|---|---|---|
| 남의 코드 | 공개 제출작·튜토리얼·BAND 샘플·codeband(MIT) 코드를 가져오면 출처 문제. 이 골격은 이 기획 과정에서 새로 쓴 것이고 AI 보조로 작성됨 | 외부 코드는 출처·라이선스를 README에 적는다. AI 보조 코딩 규정은 요강에서 확인 불가 → Discord에 질문 |
| 복붙 프로젝트 | 이전 행사 제출작과 구조가 겹친다 | 도메인(행정)과 검증 방식(재계산+감사)으로 차별. 타 제출작 문구·구조를 베끼지 않는다. README에 "다른 점"을 짧게 쓴다 |
| 자동화 어뷰징 | 다중 계정, 투표·좋아요 조작, 토큰 낭비성 루프, 로그 조작, 심사 프롬프트 주입 | 하지 않는다. 로그는 원본 그대로 제출하고 MOCK과 BAND를 절대 섞어 쓰지 않는다. 규칙 문구는 공식 페이지에서 확인 불가 |
| 빌드 전 선작업 | 12/14 이전에 만든 코드가 허용되는지 모른다 | 주최에 문의. 불명확하면 킥오프 후 새 리포로 시작하고 이 패키지는 설계 메모로만 쓰거나, 사전 작업 사실을 README 첫 줄에 공개 |
| 제출물 요건 불일치 | 영상 규격·심사 기준은 내가 검증 못 했다 | 제출 폼 화면과 요강 대조 |
| 개인정보 | 실제 환자 정보를 방에 올리면 BAND와 모델 제공자 서버로 전송됨 | 시연은 가상 데이터만. 실제 도입은 별도 검토 |
| 키 유출 | 좌석 API 키는 한 번만 표시됨 | `.gitignore` 유지, 영상 녹화 전 화면 점검 |

**"사람이 안 봐도 끝까지 도는가" 최소 실험 3개**

| # | 실험 | 방법 | 통과 기준 | 기록 |
|---|---|---|---|---|
| E1 | 무인 완주 반복 | 가상 주 5개(`week_001~005`, 휴가·결원·재고 값만 다르게 손으로 작성)를 각각 킥오프 1회로 실행 | 각 실행이 `AWAITING_HUMAN_APPROVAL` 또는 이유가 명확한 `ESCALATED`로 끝나고, 킥오프 이후 방에 사람 메시지가 0건 | 방 내보내기, `log.jsonl`, 성공/실패 횟수를 있는 그대로 |
| E2 | 결함 주입 | 6종 결함(금지 표현, 연락처 패턴, 휴가 충돌, 커버리지 구멍, 발주 수량 오류, 컴플레인 누락)을 심은 worker 변형 mandate로 실행. 별도로 Reviewer가 PASS를 내게 시킨 변형으로 감사 시험 | 심은 결함 대비 Reviewer가 잡은 수, **가짜 PASS 0건**, 가짜 PASS는 감사가 잡음 | 심은 수/잡은 수/놓친 수 표 (영상에는 "planted by us" 표기) |
| E3 | 중단·정지 내성 | 실행 중 한 좌석 런타임을 종료했다가 다시 켜기, 한 좌석을 응답 불능으로 만들기 | 재개되면 사람 재지시 없이 완주(BAND가 재접속 에이전트의 방 맥락을 복원한다는 기사 내용은 **시험으로 확인**), 재개 안 되면 `ROUND_TIMEOUT`으로 깔끔히 에스컬레이션하고 조용히 멈춰 있지 않음 | 시각, 감사 로그, 에스컬레이션 이유 |

E1~E3 결과가 나쁘게 나와도 숨기지 않고 "Known gaps"에 쓴다. 숫자는 실험을 한 뒤에만 채운다.

## 근거 (링크)
- 공식 페이지: https://starfieldlabs.ai/ai-hackathons/dark-factory-hackathon (본문 일부만 수집됨)
- BAND 방·@멘션·SDK 튜토리얼: https://starfieldlabs.ai/ai-tutorials/three-agents-band-room-hackathon
- BAND Desktop Dark Factory 튜토리얼(검색 발췌만 확인, 페이지 열람 실패): https://lablab.ai/ai-tutorials/band-desktop-dark-factory
- BAND Desktop 출시 기사: https://siliconangle.com/2026/10/16/band-launches-desktop-app-for-developer-collaboration-and-control-of-multiple-ai-coding-agents/
- BAND CTO 인터뷰(Interrupt/Stop, 재접속): https://letsdatascience.com/news/band-cto-tells-lds-why-coding-agents-still-need-a-merge-gate-988abc28
- 이전 행사 공개 제출작 예: https://lablab.ai/ai-hackathons/wearedevelopers-hackathon/invictus-earth2/invictus-earth2-keepers-open-model-dark-factory
- codeband(BAND 연동 오픈소스, MIT): https://github.com/thenvoi/codeband
