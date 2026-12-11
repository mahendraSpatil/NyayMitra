"""Scores the chatbot on evals/chat_cases.py through the app's real
generation path (generate_draft: prompt, law summaries, model, clean-up).

Usage (llama-server running, from backend/):
    .venv\\Scripts\\python.exe -m evals.chat_eval --variant baseline --split dev
Results: ../demo/.state/eval/chat-<variant>-<split>.json and summary.log
"""

import argparse
import asyncio
import json
import os
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

from app.config import settings
from app.llm.factory import get_llm
from app.services.v2 import chat_generation

from . import variants
from .chat_cases import CASES

# NM_EVAL_OUT lets a copy of the code (e.g. the last commit, for a before/after
# comparison) write its results next to the working tree's.
OUT = Path(os.environ.get("NM_EVAL_OUT") or Path(__file__).resolve().parents[2] / "demo" / ".state" / "eval")


def check(answer: str, case: dict) -> tuple[list, list]:
    low = answer.lower()
    missing = []
    for item in case["must"]:
        alts = item if isinstance(item, list) else [item]
        if not any(a.lower() in low for a in alts):
            missing.append(alts[0] if len(alts) == 1 else "/".join(alts[:3]) + "...")
    bad = []
    for item in case["must_not"]:
        if item.startswith("re:"):
            if re.search(item[3:], answer, re.IGNORECASE):
                bad.append(item[:40])
        elif item.lower() in low:
            bad.append(item)
    return missing, bad


ONLY: tuple[str, ...] = ()  # --only pc-,con-: run just these id prefixes


async def run(variant: str, split: str) -> dict:
    variants.apply(variant)
    settings.llm_temperature = 0.0  # repeatable runs
    llm = get_llm()
    rows = []
    for case in CASES:
        if split != "all" and case["split"] != split:
            continue
        if ONLY and not case["id"].startswith(ONLY):
            continue
        t0 = time.time()
        try:
            draft = await chat_generation.generate_draft(
                case["scenario"]["details"], case["scenario"]["docs"], case["question"], llm)
            answer = draft.text
        except Exception as exc:  # a crash is a fail, not a stop
            answer = f"<error: {exc}>"
        missing, bad = check(answer, case)
        ok = not missing and not bad
        rows.append({"id": case["id"], "category": case["category"], "split": case["split"], "ok": ok,
                     "missing": missing, "bad": bad, "seconds": round(time.time() - t0, 1),
                     "question": case["question"], "answer": answer})
        print(("PASS " if ok else "FAIL ") + case["id"] + ("" if ok else f"  missing={missing} bad={bad}"), flush=True)
    by_cat = defaultdict(lambda: [0, 0])
    for r in rows:
        by_cat[r["category"]][0] += r["ok"]
        by_cat[r["category"]][1] += 1
    passed = sum(r["ok"] for r in rows)
    summary = {"variant": variant, "split": split, "passed": passed, "total": len(rows),
               "score": round(100 * passed / max(1, len(rows)), 1),
               "by_category": {k: f"{v[0]}/{v[1]}" for k, v in sorted(by_cat.items())},
               "avg_seconds": round(sum(r["seconds"] for r in rows) / max(1, len(rows)), 1)}
    return {"summary": summary, "rows": rows}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--variant", default="baseline")
    ap.add_argument("--split", default="dev", choices=["dev", "test", "all"])
    ap.add_argument("--label", default=None, help="name for the result file (default: the variant)")
    ap.add_argument("--only", default="", help="comma-separated id prefixes to run, e.g. pc-,con-")
    args = ap.parse_args()
    global ONLY
    ONLY = tuple(p for p in args.only.split(",") if p)
    label = args.label or args.variant
    OUT.mkdir(parents=True, exist_ok=True)
    result = asyncio.run(run(args.variant, args.split))
    (OUT / f"chat-{label}-{args.split}.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    result["summary"]["label"] = label
    line = json.dumps(result["summary"], ensure_ascii=False)
    print(line)
    with open(OUT / "summary.log", "a", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M ") + line + "\n")


if __name__ == "__main__":
    main()
