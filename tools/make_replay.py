#!/usr/bin/env python3
"""Build a static replay page (docs/index.html) from a finished run. stdlib only.
   python tools/make_replay.py --run-dir runs/wk001 --out docs/index.html
Host docs/ with GitHub Pages for the 'live demo URL'. The page labels the run MOCK or BAND from run_meta.json."""
import argparse
import html
import json
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True)
    ap.add_argument("--out", default="docs/index.html")
    a = ap.parse_args()
    d = Path(a.run_dir)
    meta = json.loads((d / "run_meta.json").read_text(encoding="utf-8"))
    status = json.loads((d / "status.json").read_text(encoding="utf-8")) if (d / "status.json").exists() else {}
    ev = [json.loads(x) for x in (d / "log.jsonl").read_text(encoding="utf-8").splitlines()]
    mode = meta["mode"].upper()
    color = "#b45309" if mode == "MOCK" else "#166534"
    rows = "".join(
        f"<tr><td>{html.escape(e['ts'][11:19])}</td><td>{e['round']}</td><td>{html.escape(e['seat'])}</td>"
        f"<td>{html.escape(e['event'])}</td><td>{html.escape(e.get('task_id') or '')}</td><td>{html.escape(e['note'])}</td></tr>"
        for e in ev)
    ver = ""
    for p in sorted((d / "verdicts").glob("round_*.json")):
        v = json.loads(p.read_text(encoding="utf-8"))
        fails = "".join(f"<li><b>{html.escape(r['task_id'])}</b> {html.escape(c['check_id'])}: {html.escape(c['evidence'])}</li>"
                        for r in v["results"] for c in r["failed_checks"]) or "<li>no failed checks</li>"
        ver += f"<h3>Round {v['round']}: {html.escape(v['overall'])}</h3><ul>{fails}</ul>"
    page = f"""<!doctype html><meta charset="utf-8"><title>Dark Clinic Desk — run replay</title>
<style>body{{font:15px system-ui;max-width:900px;margin:2rem auto;padding:0 1rem}}table{{border-collapse:collapse;width:100%}}
td,th{{border-bottom:1px solid #ddd;padding:4px 8px;text-align:left;font-size:13px}}.b{{background:{color};color:#fff;padding:6px 10px;border-radius:6px}}</style>
<h1>Dark Clinic Desk — run replay</h1>
<p><span class="b">{html.escape(mode)} RUN</span> run_id={html.escape(meta['run_id'])} · status={html.escape(status.get('status', 'n/a'))} ({html.escape(status.get('reason', ''))})</p>
<p>All inputs are <b>fictional</b>. This page replays <code>log.jsonl</code> and the verdicts of one run; it does not run agents.
A MOCK run uses built-in scripted agents to test rules, not BAND.</p>
<h2>Verdicts</h2>{ver}<h2>Event log</h2>
<table><tr><th>time (UTC)</th><th>round</th><th>seat</th><th>event</th><th>task</th><th>note</th></tr>{rows}</table>"""
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(page, encoding="utf-8")
    print("wrote", a.out)


if __name__ == "__main__":
    main()
