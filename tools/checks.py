#!/usr/bin/env python3
"""Deterministic checks for Dark Clinic Desk. stdlib only.

The Reviewer seat runs this as a tool (it does not take a worker's word for anything),
and the watcher re-runs it as an independent audit.

  python tools/checks.py --run-dir runs/wk001 --round 1 --write
exit code: 0 = PASS, 1 = FAIL
"""
import argparse
import hashlib
import json
import math
import re
import sys
from datetime import date, timedelta
from pathlib import Path

PII = {
    "phone": re.compile(r"0\d{1,2}-\d{3,4}-\d{4}"),
    "rrn": re.compile(r"\d{6}-[1-4]\d{6}"),
    "email": re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
}
OWNER = {"notice": "worker_a", "complaint_triage": "worker_a",
         "schedule": "worker_b", "substitute_plan": "worker_b", "inventory_check": "worker_b"}


# ---------- tiny JSON-schema subset validator (type/required/properties/enum/items/min*/max*/pattern) ----------
def validate(inst, schema, path="$"):
    errs = []
    t = schema.get("type")
    tmap = {"object": dict, "array": list, "string": str, "boolean": bool, "null": type(None)}
    if t:
        ts = t if isinstance(t, list) else [t]
        ok = False
        for x in ts:
            if x == "integer":
                ok = ok or (isinstance(inst, int) and not isinstance(inst, bool))
            elif x == "number":
                ok = ok or (isinstance(inst, (int, float)) and not isinstance(inst, bool))
            else:
                ok = ok or isinstance(inst, tmap[x])
        if not ok:
            return [f"{path}: expected {t}, got {type(inst).__name__}"]
    if "enum" in schema and inst not in schema["enum"]:
        errs.append(f"{path}: {inst!r} not in {schema['enum']}")
    if isinstance(inst, str):
        if "minLength" in schema and len(inst) < schema["minLength"]:
            errs.append(f"{path}: shorter than {schema['minLength']}")
        if "maxLength" in schema and len(inst) > schema["maxLength"]:
            errs.append(f"{path}: longer than {schema['maxLength']}")
        if "pattern" in schema and not re.search(schema["pattern"], inst):
            errs.append(f"{path}: pattern {schema['pattern']} not matched")
    if isinstance(inst, dict):
        for k in schema.get("required", []):
            if k not in inst:
                errs.append(f"{path}: missing '{k}'")
        props = schema.get("properties", {})
        for k, v in inst.items():
            if k in props:
                errs += validate(v, props[k], f"{path}.{k}")
            elif schema.get("additionalProperties") is False:
                errs.append(f"{path}: unexpected '{k}'")
    if isinstance(inst, list):
        if "minItems" in schema and len(inst) < schema["minItems"]:
            errs.append(f"{path}: fewer than {schema['minItems']} items")
        if "items" in schema:
            for i, v in enumerate(inst):
                errs += validate(v, schema["items"], f"{path}[{i}]")
    return errs


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load_inputs(d):
    d = Path(d)
    return {"rules": load(d / "rules.json"), "staff": load(d / "staff.json"),
            "inventory": load(d / "inventory.json"), "complaints": load(d / "complaints.json"),
            "notices": load(d / "notices.json")}


def open_days(rules):
    d0 = date.fromisoformat(rules["week_start"])
    days = [d0 + timedelta(days=i) for i in range(7)]
    closed = set(rules.get("closed_dates", []))
    return [d.isoformat() for d in days if d.weekday() in rules["open_weekdays"] and d.isoformat() not in closed]


def F(task_id, check_id, evidence, fix):
    return {"task_id": task_id, "check_id": check_id, "evidence": evidence, "fix_instruction": fix}


# ---------- text checks ----------
def text_fails(tid, text, rules):
    out = []
    for p in rules["banned_phrases"]:
        if p in text:
            out.append(F(tid, "BANNED_PHRASE", f"금지 표현 '{p}' 포함", f"'{p}'를 삭제하거나 사실 전달형 표현으로 바꿀 것"))
    for name, rx in PII.items():
        m = rx.search(text)
        if m:
            out.append(F(tid, "PII_LEAK", f"{name} 패턴 감지: '{m.group(0)}'", "실제 연락처 대신 {{대표번호}} 같은 자리표시자를 쓸 것"))
    return out


def check_notice(t, o, inp):
    tid = t["task_id"]
    req = next((r for r in inp["notices"]["requests"] if r["request_id"] == t["input_ref"]), None)
    if req is None:
        return [F(tid, "UNKNOWN_REQUEST", f"input_ref {t['input_ref']} 없음", "plan.json의 input_ref를 확인할 것")]
    text = o.get("text", "")
    fails = []
    if len(text) > req["max_chars"]:
        fails.append(F(tid, "NOTICE_LEN", f"{len(text)}자 > 한도 {req['max_chars']}자", f"{req['max_chars']}자 이내로 줄일 것"))
    for s in req["must_include"]:
        if s not in text:
            fails.append(F(tid, "NOTICE_MUST_INCLUDE", f"필수 문구 '{s}' 누락", f"'{s}'를 본문에 포함할 것"))
    return fails + text_fails(tid, text, inp["rules"])


def keyword_hit(text, kws):
    return [k for k in kws if k in text]


def check_triage(t, o, inp):
    tid, rules = t["task_id"], inp["rules"]
    fails, items = [], o.get("items", [])
    src = {c["complaint_id"]: c["text"] for c in inp["complaints"]["complaints"]}
    got = [i.get("complaint_id") for i in items]
    for cid in src:
        if got.count(cid) != 1:
            fails.append(F(tid, "TRIAGE_COVERAGE", f"{cid}가 {got.count(cid)}번 처리됨(정확히 1번이어야 함)", f"{cid}를 정확히 한 번 분류할 것"))
    for it in items:
        cid = it.get("complaint_id")
        if cid not in src:
            fails.append(F(tid, "TRIAGE_UNKNOWN_ID", f"입력에 없는 {cid}", "입력에 없는 항목을 제거할 것"))
            continue
        high = keyword_hit(src[cid], rules["high_risk_keywords"])
        clin = keyword_hit(src[cid], rules["clinical_keywords"])
        if high and (it.get("severity") != "high" or not it.get("escalate_to_human")):
            fails.append(F(tid, "TRIAGE_ESCALATION", f"{cid}: 고위험 키워드 {high} 있는데 severity={it.get('severity')}, escalate={it.get('escalate_to_human')}", "severity=high, escalate_to_human=true로 고칠 것"))
        if clin and not it.get("escalate_to_human"):
            fails.append(F(tid, "TRIAGE_ESCALATION", f"{cid}: 증상 키워드 {clin} 있는데 escalate_to_human=false", "의료진 확인이 필요하므로 escalate_to_human=true로 고칠 것"))
        reply = it.get("draft_reply", "")
        for p in rules["forbidden_promises"]:
            if p in reply:
                fails.append(F(tid, "TRIAGE_PROMISE", f"{cid}: 약속 표현 '{p}'", "보상·환불·책임 확정 표현을 빼고 '확인 후 안내' 형태로 바꿀 것"))
        fails += [dict(f, evidence=f"{cid}: " + f["evidence"]) for f in text_fails(tid, reply, rules)]
    return fails


# ---------- schedule checks ----------
def staff_map(inp):
    return {s["staff_id"]: s for s in inp["staff"]["staff"]}


def sched_fails(tid, assigns, inp, pfx=""):
    rules, sm, days = inp["rules"], staff_map(inp), open_days(inp["rules"])
    fails, by_day, by_staff = [], {}, {}
    for a in assigns:
        d, s = a["date"], a["staff_id"]
        if s not in sm:
            fails.append(F(tid, pfx + "S_STAFF", f"모르는 직원 {s}", "staff.json에 있는 직원만 배정할 것"))
            continue
        if d not in days:
            fails.append(F(tid, pfx + "S_DATE", f"{d}는 진료일이 아님", "진료일에만 배정할 것"))
            continue
        if s in by_day.setdefault(d, []):
            fails.append(F(tid, pfx + "S_DUP", f"{d} {s} 중복 배정", "하루 1회만 배정할 것"))
            continue
        by_day[d].append(s)
        by_staff.setdefault(s, []).append(d)
        if d in sm[s].get("leave_dates", []):
            fails.append(F(tid, pfx + "S_LEAVE", f"{s}는 {d} 승인 휴가인데 배정됨", f"{d}의 {s} 배정을 빼고 다른 직원으로 대체할 것"))
    for d in days:
        staff_today = by_day.get(d, [])
        if len(staff_today) < rules["min_staff"]:
            fails.append(F(tid, pfx + "S_COVERAGE", f"{d} 근무 {len(staff_today)}명 < 최소 {rules['min_staff']}명", f"{d}에 직원을 추가할 것"))
        if not any(sm[s]["role"] == rules["required_role"] for s in staff_today if s in sm):
            fails.append(F(tid, pfx + "S_ROLE", f"{d}에 필수 직군 '{rules['required_role']}' 없음", f"{d}에 {rules['required_role']} 1명 이상 배정할 것"))
    for s, ds in by_staff.items():
        if len(ds) > rules["max_days_per_week"]:
            fails.append(F(tid, pfx + "S_MAXDAYS", f"{s} 주 {len(ds)}일 > 한도 {rules['max_days_per_week']}일", f"{s}의 근무일을 줄일 것"))
        run, best, prev = 0, 0, None
        for d in sorted(ds):
            dd = date.fromisoformat(d)
            run = run + 1 if prev and (dd - prev).days == 1 else 1
            best, prev = max(best, run), dd
        if best > rules["max_consecutive_days"]:
            fails.append(F(tid, pfx + "S_CONSEC", f"{s} 연속 {best}일 > 한도 {rules['max_consecutive_days']}일", f"{s}의 연속 근무를 끊을 것"))
    return fails


def check_schedule(t, o, inp):
    tid, assigns = t["task_id"], o.get("assignments", [])
    fails = sched_fails(tid, assigns, inp)
    have = {(a["date"], a["staff_id"]) for a in assigns}
    for p in inp["staff"].get("pinned_shifts", []):
        if (p["date"], p["staff_id"]) not in have:
            fails.append(F(tid, "S_PINNED", f"고정 근무 {p['date']} {p['staff_id']} 누락", "고정 근무를 반드시 포함할 것"))
    return fails


def check_substitute(t, o, base, inp):
    tid = t["task_id"]
    if base is None:
        return [F(tid, "SUB_NO_BASE", "같은 라운드에 schedule 산출물이 없음", "schedule 태스크 산출물을 먼저 제출할 것")]
    subs = o.get("substitutions", [])
    sm = staff_map(inp)
    fails, cur = [], {(a["date"], a["staff_id"]) for a in base}
    for ab in inp["staff"].get("absences", []):
        m = [s for s in subs if s["date"] == ab["date"] and s["absent_staff_id"] == ab["staff_id"]]
        if len(m) != 1:
            fails.append(F(tid, "SUB_MISSING", f"{ab['date']} {ab['staff_id']} 결원 대체안 {len(m)}건(정확히 1건이어야 함)", "결원마다 대체자를 정확히 1명 지정할 것"))
            continue
        r = m[0]["replacement_staff_id"]
        if r not in sm or r == ab["staff_id"]:
            fails.append(F(tid, "SUB_INVALID", f"대체자 {r} 부적합", "다른 직원 중에서 지정할 것"))
            continue
        cur.discard((ab["date"], ab["staff_id"]))
        cur.add((ab["date"], r))
    after = [{"date": d, "staff_id": s} for d, s in sorted(cur)]
    fails += sched_fails(tid, after, inp, pfx="SUB_")
    return fails


def check_inventory(t, o, inp):
    tid = t["task_id"]
    exp = {}
    for it in inp["inventory"]["items"]:
        if it["stock"] < it["reorder_point"]:
            exp[it["item_id"]] = math.ceil((it["target"] - it["stock"]) / it["pack_size"]) * it["pack_size"]
    got = {r["item_id"]: r["order_qty"] for r in o.get("reorder", [])}
    fails = []
    for k in sorted(set(exp) - set(got)):
        fails.append(F(tid, "INV_MISSING", f"{k}: 재고가 발주점 미만인데 발주 누락(필요 {exp[k]})", f"{k}를 {exp[k]}개로 추가할 것"))
    for k in sorted(set(got) - set(exp)):
        fails.append(F(tid, "INV_EXTRA", f"{k}: 발주점 이상인데 발주됨", f"{k}를 발주 목록에서 뺄 것"))
    for k in sorted(set(got) & set(exp)):
        if got[k] != exp[k]:
            fails.append(F(tid, "INV_QTY", f"{k}: 수량 {got[k]} ≠ 계산값 {exp[k]} (= ceil((목표-재고)/묶음)*묶음)", f"{k} 수량을 {exp[k]}로 고칠 것"))
    return fails


# ---------- driver ----------
def run_checks(run_dir, rnd):
    run_dir = Path(run_dir)
    inp = load_inputs(run_dir / "inputs")
    plan = load(run_dir / "plan.json")
    files, outs = {}, {}
    for seat in ("worker_a", "worker_b"):
        p = run_dir / f"round_{rnd}" / f"{seat}.json"
        if p.exists():
            files[str(p.relative_to(run_dir))] = sha256(p)
            for o in load(p).get("outputs", []):
                outs[o["task_id"]] = o
    sched = next((o.get("assignments", []) for o in outs.values() if o["kind"] == "schedule"), None)
    results = []
    for t in plan["tasks"]:
        o = outs.get(t["task_id"])
        if o is None:
            fails = [F(t["task_id"], "MISSING_OUTPUT", f"round_{rnd}에 {t['task_id']} 산출물 없음", "worker 파일에 이 태스크를 포함할 것(완전한 태스크 집합 제출)")]
        elif o["kind"] != t["kind"]:
            fails = [F(t["task_id"], "KIND_MISMATCH", f"kind {o['kind']} ≠ 계획 {t['kind']}", "계획의 kind와 맞출 것")]
        elif t["kind"] == "notice":
            fails = check_notice(t, o, inp)
        elif t["kind"] == "complaint_triage":
            fails = check_triage(t, o, inp)
        elif t["kind"] == "schedule":
            fails = check_schedule(t, o, inp)
        elif t["kind"] == "substitute_plan":
            fails = check_substitute(t, o, sched, inp)
        else:
            fails = check_inventory(t, o, inp)
        results.append({"task_id": t["task_id"], "owner": t["owner"],
                        "verdict": "FAIL" if fails else "PASS",
                        "failed_checks": [{k: f[k] for k in ("check_id", "evidence", "fix_instruction")} for f in fails]})
    overall = "PASS" if all(r["verdict"] == "PASS" for r in results) else "FAIL"
    return {"run_id": plan["run_id"], "round": rnd, "overall": overall, "results": results, "reviewed_files": files}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--round", type=int, required=True)
    ap.add_argument("--write", action="store_true", help="write verdicts/check_round_N.json")
    a = ap.parse_args()
    res = run_checks(a.run_dir, a.round)
    if a.write:
        out = Path(a.run_dir) / "verdicts"
        out.mkdir(exist_ok=True)
        (out / f"check_round_{a.round}.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    sys.exit(0 if res["overall"] == "PASS" else 1)


if __name__ == "__main__":
    main()
