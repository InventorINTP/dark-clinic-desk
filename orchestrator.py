#!/usr/bin/env python3
"""Dark Clinic Desk orchestrator. Python 3.9+, stdlib only.

Two ways to use it:

  band mode  (the product)   The loop lives in the BAND room: seats hand off with @mentions and
                             share files under runs/<run_id>/. This script only (1) prepares the run
                             and the single kickoff message, (2) WATCHES the files: logs events,
                             enforces max rounds / timeouts / no-progress, re-audits the Reviewer's PASS,
                             (3) records the human's final approval.
        python orchestrator.py band-init  --inputs examples/week_001/inputs --run-id wk001
        python orchestrator.py band-watch --run-dir runs/wk001
        python orchestrator.py approve    --run-dir runs/wk001 --by "원장(demo)"

  local mode (regression)    Runs the same contracts with built-in MOCK agents (or any CLI that reads a
                             JSON context on stdin and prints JSON on stdout). It exists to test the
                             contracts, rework loop and stop rules offline. It is NOT the demo.
        python orchestrator.py local --inputs examples/week_001/inputs --run-id mock001
"""
import argparse
import csv
import json
import math
import shutil
import subprocess
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "tools"))
import checks  # noqa: E402

RUNS = ROOT / "runs"
SCHEMAS = {n: checks.load(ROOT / "schemas" / f"{n}.schema.json")
           for n in ("plan", "worker_output", "review_verdict", "log_event")}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# ------------------------------------------------------------------ log
class RunLog:
    """Append-only JSONL. One line = one event (schemas/log_event.schema.json)."""

    def __init__(self, run_dir, run_id):
        self.path, self.run_id = Path(run_dir) / "log.jsonl", run_id

    def add(self, event, seat="orchestrator", rnd=0, task_id=None, note="", ref=None, ts=None):
        rec = {"ts": ts or now(), "run_id": self.run_id, "round": rnd, "seat": seat,
               "event": event, "task_id": task_id, "note": note, "ref": ref}
        errs = checks.validate(rec, SCHEMAS["log_event"])
        if errs:
            raise ValueError(errs)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def jdump(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


# ------------------------------------------------------------------ agents
class AgentError(Exception):
    pass


class CommandAgent:
    """Any CLI: JSON context on stdin -> JSON on stdout. Non-zero exit or timeout = failure."""

    def __init__(self, seat, cmd, timeout):
        self.seat, self.cmd, self.timeout = seat, cmd, timeout

    def run(self, ctx):
        p = subprocess.run(self.cmd, input=json.dumps(ctx, ensure_ascii=False), capture_output=True,
                           text=True, timeout=self.timeout)
        if p.returncode != 0:
            raise AgentError(f"{self.seat} exit {p.returncode}: {p.stderr[-300:]}")
        return json.loads(p.stdout)


def _consec(dates):
    run = best = 0
    prev = None
    for d in sorted(dates):
        dd = date.fromisoformat(d)
        run = run + 1 if prev and (dd - prev).days == 1 else 1
        best, prev = max(best, run), dd
    return best


def _ok(sid, d, sm, rules, by_staff):
    if d in sm[sid].get("leave_dates", []) or len(by_staff[sid]) >= rules["max_days_per_week"]:
        return False
    return _consec(by_staff[sid] + [d]) <= rules["max_consecutive_days"]


def build_schedule(inp, fault):
    rules, sm, days = inp["rules"], checks.staff_map(inp), checks.open_days(inp["rules"])
    by_staff, by_day = {s: [] for s in sm}, {d: [] for d in days}
    for p in inp["staff"].get("pinned_shifts", []):
        by_day[p["date"]].append(p["staff_id"])
        by_staff[p["staff_id"]].append(p["date"])
    for d in days:
        def pick(pred):
            c = [s for s in sorted(sm, key=lambda x: (len(by_staff[x]), x))
                 if s not in by_day[d] and _ok(s, d, sm, rules, by_staff) and pred(s)]
            return c[0] if c else None
        while True:
            need_role = not any(sm[s]["role"] == rules["required_role"] for s in by_day[d])
            if not need_role and len(by_day[d]) >= rules["min_staff"]:
                break
            s = pick(lambda x: (not need_role) or sm[x]["role"] == rules["required_role"])
            if s is None:
                break
            by_day[d].append(s)
            by_staff[s].append(d)
    out = [{"date": d, "staff_id": s} for d in days for s in by_day[d]]
    if fault:  # MOCK fault: schedule someone on approved leave
        for s in sm.values():
            for d in s.get("leave_dates", []):
                if d in days and {"date": d, "staff_id": s["staff_id"]} not in out:
                    return out + [{"date": d, "staff_id": s["staff_id"]}]
    return out


def build_substitutions(inp, base):
    rules, sm = inp["rules"], checks.staff_map(inp)
    by_staff, by_day = {s: [] for s in sm}, {}
    for a in base:
        by_staff[a["staff_id"]].append(a["date"])
        by_day.setdefault(a["date"], []).append(a["staff_id"])
    subs = []
    for ab in inp["staff"].get("absences", []):
        d, sid = ab["date"], ab["staff_id"]
        if sid in by_day.get(d, []):
            by_day[d].remove(sid)
            by_staff[sid].remove(d)
        need_role = not any(sm[s]["role"] == rules["required_role"] for s in by_day.get(d, []))
        c = [s for s in sorted(sm, key=lambda x: (sm[x]["role"] != sm[sid]["role"], len(by_staff[x]), x))
             if s != sid and s not in by_day.get(d, []) and _ok(s, d, sm, rules, by_staff)
             and (not need_role or sm[s]["role"] == rules["required_role"])]
        r = c[0]
        by_day.setdefault(d, []).append(r)
        by_staff[r].append(d)
        subs.append({"date": d, "absent_staff_id": sid, "replacement_staff_id": r})
    return subs


def build_reorder(inp):
    return [{"item_id": i["item_id"],
             "order_qty": math.ceil((i["target"] - i["stock"]) / i["pack_size"]) * i["pack_size"]}
            for i in inp["inventory"]["items"] if i["stock"] < i["reorder_point"]]


def build_triage(inp):
    cats = [("시술결과", inp["rules"]["clinical_keywords"] + ["부작용", "화상"]), ("비용", ["비용", "가격", "결제", "환불", "추가금"]),
            ("응대", ["기다", "불친절", "응대"]), ("예약", ["예약", "취소", "변경"])]
    items = []
    for c in inp["complaints"]["complaints"]:
        t = c["text"]
        cat = next((n for n, ks in cats if any(k in t for k in ks)), "기타")
        high = bool(checks.keyword_hit(t, inp["rules"]["high_risk_keywords"]))
        clin = bool(checks.keyword_hit(t, inp["rules"]["clinical_keywords"]))
        sev = "high" if high else ("mid" if clin else "low")
        reply = ("불편과 걱정을 드려 죄송합니다. 담당 의료진이 내용을 확인한 뒤 직접 안내드리겠습니다." if (high or clin)
                 else "소중한 의견 감사합니다. 말씀해 주신 내용을 확인한 뒤 안내드리겠습니다.")
        items.append({"complaint_id": c["complaint_id"], "category": cat, "severity": sev,
                      "escalate_to_human": high or clin, "draft_reply": reply})
    return items


def make_notice(req, faulty):
    text = ("안녕하세요, {{지점명}}입니다. " + ", ".join(req["facts"]) + ". 문의는 {{대표번호}}로 부탁드립니다. 감사합니다.")
    return text + (" 제모 효과 100% 보장!" if faulty else "")


class MockPlanner:
    seat = "planner"

    def run(self, ctx):
        tasks = []

        def add(owner, kind, ref):
            tasks.append({"task_id": f"T{len(tasks) + 1}", "owner": owner, "kind": kind, "input_ref": ref})
        for r in ctx["inputs"]["notices"]["requests"]:
            add("worker_a", "notice", r["request_id"])
        add("worker_a", "complaint_triage", "complaints.json")
        add("worker_b", "schedule", "staff.json")
        add("worker_b", "substitute_plan", "staff.json#absences")
        add("worker_b", "inventory_check", "inventory.json")
        return {"run_id": ctx["run_id"], "week_start": ctx["inputs"]["rules"]["week_start"], "tasks": tasks}


class MockWorker:
    """fault: 'once' = round 1 only (then fixes tasks it is told to redo), 'none', 'always' (never fixes)."""

    def __init__(self, seat, fault):
        self.seat, self.fault = seat, fault

    def _faulty(self, ctx, first):
        return first and (self.fault == "always" or (self.fault == "once" and ctx["round"] == 1))

    def run(self, ctx):
        inp, prev, outs = ctx["inputs"], {o["task_id"]: o for o in ctx["previous"]}, []
        first_a = next((t["task_id"] for t in ctx["tasks"] if t["kind"] == "notice"), None)
        base = None
        for t in ctx["tasks"]:
            tid, k = t["task_id"], t["kind"]
            if tid in prev and tid not in ctx["redo"] and not (self.fault == "always"):
                o = prev[tid]
            elif k == "notice":
                req = next(r for r in inp["notices"]["requests"] if r["request_id"] == t["input_ref"])
                o = {"task_id": tid, "kind": k, "text": make_notice(req, self._faulty(ctx, tid == first_a))}
            elif k == "complaint_triage":
                o = {"task_id": tid, "kind": k, "items": build_triage(inp)}
            elif k == "schedule":
                o = {"task_id": tid, "kind": k, "assignments": build_schedule(inp, self._faulty(ctx, True))}
            elif k == "substitute_plan":
                o = None
            else:
                o = {"task_id": tid, "kind": k, "reorder": build_reorder(inp)}
            if o is not None:
                outs.append(o)
                if k == "schedule":
                    base = o["assignments"]
        for t in ctx["tasks"]:
            if t["kind"] == "substitute_plan":
                tid = t["task_id"]
                if tid in prev and tid not in ctx["redo"] and base == next(
                        (x.get("assignments") for x in prev.values() if x["kind"] == "schedule"), None):
                    outs.append(prev[tid])
                else:
                    outs.append({"task_id": tid, "kind": "substitute_plan",
                                 "substitutions": build_substitutions(inp, base or [])})
        outs.sort(key=lambda o: int(o["task_id"][1:]))
        return {"seat": self.seat, "round": ctx["round"], "status": "DONE", "outputs": outs}


class ChecksReviewer:
    """Deterministic reviewer for local mode. In band mode the Reviewer seat runs tools/checks.py itself."""
    seat = "reviewer"

    def __init__(self, max_rounds):
        self.max_rounds = max_rounds

    def run(self, ctx):
        v = checks.run_checks(ctx["run_dir"], ctx["round"])
        if v["overall"] == "FAIL" and ctx["round"] >= self.max_rounds:
            v["overall"] = "ESCALATE"
        v["reviewer_notes"] = "local mode: deterministic checks only"
        return v


# ------------------------------------------------------------------ stop rules (single source of truth)
def verdicts_of(run_dir):
    out = []
    for p in sorted((Path(run_dir) / "verdicts").glob("round_*.json")):
        try:
            v = checks.load(p)
        except ValueError:
            continue
        if not checks.validate(v, SCHEMAS["review_verdict"]):
            out.append(v)
    return sorted(out, key=lambda v: v["round"])


def signature(v):
    return frozenset((r["task_id"], c["check_id"]) for r in v["results"] for c in r["failed_checks"])


def evaluate_run(run_dir, max_rounds):
    """-> (state, reason, last_verdict). state: WAIT | PASS | ESCALATE."""
    run_dir = Path(run_dir)
    for p in run_dir.glob("round_*"):
        if p.is_dir() and int(p.name.split("_")[1]) > max_rounds:
            return "ESCALATE", f"MAX_ROUNDS_EXCEEDED: {p.name}", None
    vs = verdicts_of(run_dir)
    if not vs:
        return "WAIT", "no verdict yet", None
    last = vs[-1]
    if last["overall"] == "ESCALATE":
        return "ESCALATE", "REVIEWER_ESCALATED", last
    if last["overall"] == "PASS":
        for rel, h in last["reviewed_files"].items():
            p = run_dir / rel
            if not p.exists() or checks.sha256(p) != h:
                return "ESCALATE", f"STALE_REVIEW: {rel} changed after review", last
        audit = checks.run_checks(run_dir, last["round"])
        if audit["overall"] != "PASS":
            n = sum(len(r["failed_checks"]) for r in audit["results"])
            return "ESCALATE", f"REVIEWER_PASSED_FAILING_WORK: audit found {n} failed checks", last
        return "PASS", "audit ok", last
    if last["round"] >= max_rounds:
        return "ESCALATE", f"MAX_ROUNDS: still FAIL at round {last['round']}", last
    if len(vs) >= 2 and signature(vs[-1]) == signature(vs[-2]):
        return "ESCALATE", "NO_PROGRESS: same failed checks two rounds in a row", last
    return "WAIT", "FAIL, rework requested", last


def finalize(run_dir, state, reason, last, log):
    run_dir = Path(run_dir)
    status = "AWAITING_HUMAN_APPROVAL" if state == "PASS" else "ESCALATED_TO_HUMAN"
    jdump(run_dir / "status.json", {"status": status, "reason": reason, "round": last["round"] if last else 0,
                                    "finished_at": now()})
    jdump(run_dir / "STOP.json", {"stop": True, "reason": reason, "at": now()})
    log.add("ready" if state == "PASS" else "escalate", rnd=last["round"] if last else 0, note=reason)
    ev = [json.loads(x) for x in (run_dir / "log.jsonl").read_text(encoding="utf-8").splitlines()]
    t0, t1 = datetime.fromisoformat(ev[0]["ts"]), datetime.fromisoformat(ev[-1]["ts"])
    lines = [f"# FINAL — {run_dir.name}", "", f"- status: **{status}** ({reason})",
             f"- rounds used: {last['round'] if last else 0}",
             f"- elapsed (first→last log event): {int((t1 - t0).total_seconds())} s",
             f"- log events: {len(ev)}",
             "- human messages in the room: count from the BAND room export (not visible to this script)",
             "- all inputs are FICTIONAL; nothing here is real clinic or patient data", "", "## Verdict history"]
    for v in verdicts_of(run_dir):
        lines.append(f"- round {v['round']}: **{v['overall']}**")
        for r in v["results"]:
            for c in r["failed_checks"]:
                lines.append(f"  - {r['task_id']} {c['check_id']}: {c['evidence']}")
    lines += ["", "## Human approval", "Review outputs, then:", "", f"    python orchestrator.py approve --run-dir runs/{run_dir.name} --by <name>"]
    (run_dir / "FINAL.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ run setup
def init_run(inputs, run_id, mode, max_rounds, round_timeout, total_timeout, force):
    run_dir = RUNS / run_id
    if run_dir.exists():
        if not force:
            sys.exit(f"{run_dir} exists (use --force)")
        shutil.rmtree(run_dir)
    shutil.copytree(inputs, run_dir / "inputs")
    (run_dir / "verdicts").mkdir()
    jdump(run_dir / "run_meta.json", {"run_id": run_id, "mode": mode, "max_rounds": max_rounds,
                                      "round_timeout_s": round_timeout, "total_timeout_s": total_timeout,
                                      "created": now(), "data": "FICTIONAL"})
    log = RunLog(run_dir, run_id)
    log.add("init", note=f"mode={mode} max_rounds={max_rounds}")
    return run_dir, log


def kickoff_text(run_id, max_rounds):
    return (f"@planner [KICKOFF] run={run_id}\n"
            f"Read mandate.md and agents/planner.md. Inputs: runs/{run_id}/inputs/ (fictional data). "
            f"Write runs/{run_id}/plan.json, then hand off to @worker_a and @worker_b. "
            f"Max rounds: {max_rounds}. Stop immediately if runs/{run_id}/STOP.json exists. "
            f"(Use the exact seat handles shown in this room.)\n")


def cmd_band_init(a):
    run_dir, _ = init_run(a.inputs, a.run_id, "band", a.max_rounds, a.round_timeout, a.total_timeout, a.force)
    (run_dir / "kickoff_message.txt").write_text(kickoff_text(a.run_id, a.max_rounds), encoding="utf-8")
    print(f"ready: {run_dir}\npost the text of {run_dir / 'kickoff_message.txt'} in the BAND room ONCE (this is the only human input).")


def scan_new(run_dir, seen, log):
    cands = [("plan", "planner", 0, run_dir / "plan.json")]
    for p in sorted(run_dir.glob("round_*/worker_*.json")):
        cands.append(("submit", p.stem, int(p.parent.name.split("_")[1]), p))
    for p in sorted((run_dir / "verdicts").glob("round_*.json")):
        cands.append(("verdict", "reviewer", int(p.stem.split("_")[1]), p))
    n = 0
    for ev, seat, rnd, p in cands:
        if p.exists() and p not in seen:
            seen.add(p)
            ts = datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")
            log.add(ev, seat=seat, rnd=rnd, note="file appeared", ref=str(p.relative_to(run_dir)), ts=ts)
            n += 1
    return n


def cmd_band_watch(a):
    run_dir = Path(a.run_dir)
    meta = checks.load(run_dir / "run_meta.json")
    max_r = a.max_rounds or meta["max_rounds"]
    rt, tt = a.round_timeout or meta["round_timeout_s"], a.total_timeout or meta["total_timeout_s"]
    log, seen = RunLog(run_dir, meta["run_id"]), set()
    start = last = time.time()
    while True:
        if scan_new(run_dir, seen, log):
            last = time.time()
        state, reason, v = evaluate_run(run_dir, max_r)
        if state in ("PASS", "ESCALATE"):
            finalize(run_dir, state, reason, v, log)
            print(state, reason)
            sys.exit(0 if state == "PASS" else 2)
        if time.time() - last > rt:
            log.add("timeout", note=f"no new file for {rt}s")
            finalize(run_dir, "ESCALATE", f"ROUND_TIMEOUT {rt}s", v, log)
            sys.exit(2)
        if time.time() - start > tt:
            log.add("timeout", note=f"total {tt}s")
            finalize(run_dir, "ESCALATE", f"TOTAL_TIMEOUT {tt}s", v, log)
            sys.exit(2)
        time.sleep(a.poll)


# ------------------------------------------------------------------ local mode
def load_agents(a):
    ag = {"planner": MockPlanner(), "worker_a": MockWorker("worker_a", a.fault),
          "worker_b": MockWorker("worker_b", a.fault), "reviewer": ChecksReviewer(a.max_rounds)}
    if a.agents_config:
        for seat, cmd in checks.load(a.agents_config).items():
            ag[seat] = CommandAgent(seat, cmd, a.agent_timeout)
    return ag


def cmd_local(a):
    run_dir, log = init_run(a.inputs, a.run_id, "mock", a.max_rounds, a.agent_timeout, a.total_timeout, a.force)
    inp, ag, t0, last = checks.load_inputs(run_dir / "inputs"), load_agents(a), time.time(), None

    def escalate(reason, rnd):
        finalize(run_dir, "ESCALATE", reason, last, log)
        print("ESCALATED:", reason)
        sys.exit(2)
    try:
        plan = ag["planner"].run({"run_id": a.run_id, "inputs": inp})
        errs = checks.validate(plan, SCHEMAS["plan"])
        if errs:
            log.add("schema_invalid", seat="planner", note=str(errs)[:300])
            escalate("PLAN_SCHEMA_INVALID", 0)
        jdump(run_dir / "plan.json", plan)
        log.add("plan", seat="planner", note=f"{len(plan['tasks'])} tasks", ref="plan.json")
        prev, redo, fb = {"worker_a": [], "worker_b": []}, {t["task_id"] for t in plan["tasks"]}, {}
        for rnd in range(1, a.max_rounds + 1):
            for seat in ("worker_a", "worker_b"):
                if time.time() - t0 > a.total_timeout:
                    escalate("TOTAL_TIMEOUT", rnd)
                tasks = [t for t in plan["tasks"] if t["owner"] == seat]
                out = ag[seat].run({"run_id": a.run_id, "round": rnd, "inputs": inp, "tasks": tasks,
                                    "redo": sorted(redo), "previous": prev[seat], "feedback": fb.get(seat, [])})
                errs = checks.validate(out, SCHEMAS["worker_output"])
                if errs:
                    log.add("schema_invalid", seat=seat, rnd=rnd, note=str(errs)[:300])
                    escalate(f"WORKER_SCHEMA_INVALID {seat}", rnd)
                rel = f"round_{rnd}/{seat}.json"
                jdump(run_dir / rel, out)
                log.add("submit", seat=seat, rnd=rnd, note=f"{len(out['outputs'])} outputs", ref=rel)
                prev[seat] = out["outputs"]
            v = ag["reviewer"].run({"run_dir": str(run_dir), "round": rnd})
            jdump(run_dir / "verdicts" / f"round_{rnd}.json", v)
            log.add("verdict", seat="reviewer", rnd=rnd, note=v["overall"], ref=f"verdicts/round_{rnd}.json")
            state, reason, last = evaluate_run(run_dir, a.max_rounds)
            if state == "PASS":
                log.add("audit_ok", rnd=rnd, note=reason)
                finalize(run_dir, state, reason, last, log)
                print(f"PASS in round {rnd}. See {run_dir / 'FINAL.md'}")
                return
            if state == "ESCALATE":
                if reason.startswith(("REVIEWER_PASSED", "STALE")):
                    log.add("audit_reject", rnd=rnd, note=reason)
                escalate(reason, rnd)
            redo, fb = set(), {}
            for r in last["results"]:
                if r["verdict"] != "PASS":
                    redo.add(r["task_id"])
                    fb.setdefault(r["owner"], []).extend(r["failed_checks"])
                    log.add("rework", seat="reviewer", rnd=rnd, task_id=r["task_id"],
                            note=", ".join(c["check_id"] for c in r["failed_checks"]))
    except subprocess.TimeoutExpired:
        log.add("timeout", note="agent call timed out")
        escalate("AGENT_TIMEOUT", 0)
    except AgentError as e:
        escalate(f"AGENT_ERROR {e}", 0)


# ------------------------------------------------------------------ approve / audit
def render_outputs(run_dir, rnd, out):
    out.mkdir(parents=True, exist_ok=True)
    outs = {}
    for seat in ("worker_a", "worker_b"):
        for o in checks.load(run_dir / f"round_{rnd}" / f"{seat}.json")["outputs"]:
            outs[o["task_id"]] = o
    md = ["# 공지·안내 초안 (가상 데이터)\n"]
    for o in outs.values():
        if o["kind"] == "notice":
            md.append(f"## {o['task_id']}\n{o['text']}\n")
    (out / "notices.md").write_text("\n".join(md), encoding="utf-8")
    md = ["# 컴플레인 1차 분류 (가상 데이터)\n", "| ID | 분류 | 위험도 | 원장 확인 | 답변 초안 |", "|---|---|---|---|---|"]
    for o in outs.values():
        for i in o.get("items", []):
            md.append(f"| {i['complaint_id']} | {i['category']} | {i['severity']} | {'예' if i['escalate_to_human'] else '아니오'} | {i['draft_reply']} |")
    (out / "complaints.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    for o in outs.values():
        key = {"schedule": ("schedule.csv", ["date", "staff_id"], "assignments"),
               "substitute_plan": ("substitution.csv", ["date", "absent_staff_id", "replacement_staff_id"], "substitutions"),
               "inventory_check": ("reorder.csv", ["item_id", "order_qty"], "reorder")}.get(o["kind"])
        if key:
            with open(out / key[0], "w", newline="", encoding="utf-8-sig") as f:
                w = csv.DictWriter(f, fieldnames=key[1])
                w.writeheader()
                w.writerows(o[key[2]])


def cmd_approve(a):
    run_dir = Path(a.run_dir)
    st = checks.load(run_dir / "status.json")
    if st["status"] != "AWAITING_HUMAN_APPROVAL":
        sys.exit(f"cannot approve: status={st['status']} ({st['reason']})")
    jdump(run_dir / "APPROVED.json", {"approved_by": a.by, "at": now(), "round": st["round"]})
    RunLog(run_dir, run_dir.name).add("approve", seat="human", rnd=st["round"], note=f"approved by {a.by}")
    render_outputs(run_dir, st["round"], ROOT / "out" / run_dir.name)
    print(f"approved. deliverables: out/{run_dir.name}/")


def cmd_audit(a):
    meta = checks.load(Path(a.run_dir) / "run_meta.json")
    print(*evaluate_run(a.run_dir, a.max_rounds or meta["max_rounds"])[:2])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p, init=False):
        p.add_argument("--max-rounds", type=int, default=3 if init else None)
        if init:
            p.add_argument("--inputs", required=True)
            p.add_argument("--run-id", required=True)
            p.add_argument("--force", action="store_true")
    p = sub.add_parser("band-init")
    common(p, True)
    p.add_argument("--round-timeout", type=int, default=900)
    p.add_argument("--total-timeout", type=int, default=3600)
    p.set_defaults(f=cmd_band_init)
    p = sub.add_parser("band-watch")
    common(p)
    p.add_argument("--run-dir", required=True)
    p.add_argument("--round-timeout", type=int, default=None)
    p.add_argument("--total-timeout", type=int, default=None)
    p.add_argument("--poll", type=float, default=5)
    p.set_defaults(f=cmd_band_watch)
    p = sub.add_parser("local")
    common(p, True)
    p.add_argument("--fault", choices=["once", "none", "always"], default="once")
    p.add_argument("--agents-config", help='JSON {"planner": ["cmd", ...], ...}')
    p.add_argument("--agent-timeout", type=int, default=300)
    p.add_argument("--total-timeout", type=int, default=1800)
    p.set_defaults(f=cmd_local)
    p = sub.add_parser("approve")
    p.add_argument("--run-dir", required=True)
    p.add_argument("--by", required=True)
    p.set_defaults(f=cmd_approve)
    p = sub.add_parser("audit")
    common(p)
    p.add_argument("--run-dir", required=True)
    p.set_defaults(f=cmd_audit)
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
