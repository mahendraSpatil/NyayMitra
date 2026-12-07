"""Scores OCR + fact extraction against known correct facts.

    python -m evals.ocr_eval <folder with PDFs and truth.json> [--variant name] [--jobs 4]

For every true fact (FIR number, each section, each dated role) the
outcome is one of:
  correct     the right value, with the right role
  wrong-role  the right value, but labelled as another kind of date / no role
  misread     a value for that fact was found, but it is wrong
  missing     nothing found for it
A misread is "silent" when the app shows it with no warning at all: the
worst case, because nothing tells the advocate to look twice.
Extra = facts the app found that are not in the document.
Document "usable" = clear enough to be given to the AI.
"""

import argparse
import json
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from app.config import settings
from app.services.field_extraction import WordSpan, extract_fields
from app.services.pdf_extraction import extract_document

from . import ocr_variants


def run_one(args) -> dict:
    path, doc_type, variant = args
    ocr_variants.apply(variant)
    data = Path(path).read_bytes()
    ex = extract_document(data)
    words = [WordSpan(w.start, w.end, w.confidence, w.page) for w in ex.words]
    result = extract_fields(
        ex.text or "", text_source=ex.text_source, words=words, document_status=ex.status,
        doc_type=doc_type, auto_accept_confidence=settings.ocr_field_auto_accept,
        uncertain_word_confidence=settings.ocr_uncertain_word_confidence,
        mask_all_numbers=settings.ocr_mask_all_numbers,
    ) if ex.text else None
    fields = [] if result is None else [
        {"kind": f.kind, "role": f.role, "value": f.value, "raw": f.raw_text, "conf": round(f.confidence, 1),
         "status": f.status, "issues": [i["code"] for i in (f.issues or [])]}
        for f in result.fields
    ]
    return {"file": Path(path).name, "status": ex.status, "source": ex.text_source,
            "confidence": ex.confidence, "fields": fields}


def score_doc(doc: dict, truth: dict) -> dict:
    fields = doc["fields"]
    used = set()
    outcomes = []

    def take(pred):
        for i, f in enumerate(fields):
            if i not in used and pred(f):
                used.add(i)
                return f
        return None

    def judge(name, exact, same_slot):
        f = take(exact)
        if f:
            outcomes.append((name, "correct", f))
            return
        f = take(same_slot)
        if f:
            outcomes.append((name, "misread", f))
            return
        outcomes.append((name, "missing", None))

    if truth.get("fir_number"):
        v = truth["fir_number"]
        judge("fir_number", lambda f: f["kind"] == "fir_number" and f["value"] == v,
              lambda f: f["kind"] == "fir_number")
    for sec in truth.get("sections", []):
        judge(f"section {sec}", lambda f, s=sec: f["kind"] == "section" and f["value"] == s,
              lambda f: f["kind"] == "section" and f["value"] not in truth.get("sections", []))
    for role, value in truth.get("dates", {}).items():
        f = take(lambda f: f["kind"] == "date" and f["role"] == role and f["value"] == value)
        if f:
            outcomes.append((f"{role} date", "correct", f))
            continue
        f = take(lambda f: f["kind"] == "date" and f["value"] == value)
        if f:
            outcomes.append((f"{role} date", "wrong-role", f))
            continue
        f = take(lambda f: f["kind"] == "date" and f["role"] == role)
        if f:
            outcomes.append((f"{role} date", "misread", f))
            continue
        outcomes.append((f"{role} date", "missing", None))

    silent = [o for o in outcomes if o[1] == "misread" and not o[2]["issues"]]
    true_values = {truth.get("fir_number"), *truth.get("sections", []), *truth.get("dates", {}).values()}
    # Repeats of a true value (a form printing the same date twice) aren't errors.
    extra = [fields[i] for i in range(len(fields)) if i not in used and fields[i]["value"] not in true_values]
    return {"outcomes": [(n, r, (f or {}).get("raw"), (f or {}).get("value")) for n, r, f in outcomes],
            "silent_misreads": len(silent), "extra": [(f["kind"], f["role"], f["value"]) for f in extra]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--variant", default="baseline")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    folder = Path(args.folder)
    truth = json.loads((folder / "truth.json").read_text(encoding="utf-8"))
    jobs = [(str(folder / name), t.get("doc_type", "fir"), args.variant) for name, t in truth.items()]
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        docs = list(pool.map(run_one, jobs))
    counts = Counter()
    by_group = defaultdict(Counter)
    usable = 0
    silent = 0
    extra = 0
    rows = []
    for doc in docs:
        t = truth[doc["file"]]
        s = score_doc(doc, t)
        usable += doc["status"] in ("extracted", "ocr_extracted")
        silent += s["silent_misreads"]
        extra += len(s["extra"])
        for name, result, raw, value in s["outcomes"]:
            counts[result] += 1
            for g in (t.get("degradation"), t.get("template")):
                if g:
                    by_group[g][result] += 1
        rows.append({**doc, **s, "truth": t})
        bad = [o for o in s["outcomes"] if o[1] != "correct"]
        print(f"{doc['file']:<34} {doc['status']:<19} conf={doc['confidence']} "
              + ("all correct" if not bad else "; ".join(f"{n}: {r} {raw!r}" for n, r, raw, v in bad))
              + (f"  EXTRA {s['extra']}" if s["extra"] else ""), flush=True)
    total = sum(counts.values())
    summary = {
        "variant": args.variant, "docs": len(docs), "facts": total,
        "correct_pct": round(100 * counts["correct"] / total, 1),
        "outcomes": dict(counts), "silent_misreads": silent, "extra_facts": extra,
        "usable_docs": f"{usable}/{len(docs)}",
        "by_group": {g: round(100 * c["correct"] / sum(c.values()), 1) for g, c in sorted(by_group.items())},
        "seconds": round(time.time() - t0),
    }
    print(json.dumps(summary, ensure_ascii=False))
    if args.out:
        Path(args.out).write_text(json.dumps({"summary": summary, "docs": rows}, ensure_ascii=False, indent=1),
                                  encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
