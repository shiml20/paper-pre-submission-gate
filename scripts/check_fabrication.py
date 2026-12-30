#!/usr/bin/env python3
"""Anti-fabrication & result-forensics checks for benchmark predictions and tables.

Checks:
  1. GRIM / granularity feasibility: verifies whether a reported percentage (to d
     decimals) is mathematically achievable as k / N * 100 for integer 0 <= k <= N.
  2. Prediction JSONL directory forensics:
     - Exact file SHA-256 duplicates across supposedly distinct runs
     - Duplicate or missing task_ids / mismatched task sets across models
     - High empty/null prediction rates or constant/degenerate outputs
     - Suspiciously high pairwise raw_text overlap across distinct models

Usage:
  python3 scripts/check_fabrication.py --grim-pct 51.2 --n 40 --decimals 1
  python3 scripts/check_fabrication.py --pred-dir /path/to/predictions/ --glob "*.jsonl"
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
from typing import Any


def check_grim_pct(pct: float, n: int, decimals: int = 1) -> tuple[bool, list[tuple[int, float]]]:
    """Return (is_feasible, matching_k_list) for pct = round(100 * k / n, decimals)."""
    matches: list[tuple[int, float]] = []
    center = int(round(pct * n / 100.0))
    for k in range(max(0, center - 3), min(n, center + 3) + 1):
        val = 100.0 * k / n
        if f"{val:.{decimals}f}" == f"{pct:.{decimals}f}":
            matches.append((k, val))
    return (len(matches) > 0), matches


def audit_pred_dir(pred_dir: Path, pattern: str, max_raw_overlap: float) -> int:
    files = sorted(pred_dir.glob(pattern))
    if not files:
        print(f"No files matched {pred_dir}/{pattern}")
        return 2

    issues: list[str] = []
    sha_to_files: dict[str, list[str]] = {}
    task_sets: dict[str, set[str]] = {}
    raw_maps: dict[str, dict[str, str]] = {}

    for f in files:
        h = hashlib.sha256(f.read_bytes()).hexdigest()
        sha_to_files.setdefault(h, []).append(f.name)

        tids: list[str] = []
        raws: dict[str, str] = {}
        preds: dict[str, str] = {}
        null_preds = 0

        for lineno, line in enumerate(f.open(encoding="utf-8", errors="ignore"), 1):
            line = line.strip()
            if not line:
                continue
            try:
                obj: dict[str, Any] = json.loads(line)
            except json.JSONDecodeError as e:
                issues.append(f"[BAD_JSON] {f.name}:{lineno}: {e}")
                continue
            tid = str(obj.get("task_id", obj.get("id", lineno)))
            tids.append(tid)
            pred = obj.get("pred", obj.get("prediction"))
            if pred is None or pred == "":
                null_preds += 1
            preds[tid] = json.dumps(pred, sort_keys=True, ensure_ascii=False)
            raw = obj.get("raw_text", obj.get("raw", obj.get("response", "")))
            if isinstance(raw, str) and raw.strip():
                raws[tid] = raw.strip()

        tid_counts = Counter(tids)
        dups = [t for t, c in tid_counts.items() if c > 1]
        if dups:
            issues.append(f"[DUPLICATE_TASK_ID] {f.name}: {len(dups)} duplicated task_ids (e.g. {dups[:3]})")
        if preds and len(set(preds.values())) == 1 and len(preds) >= 20:
            issues.append(f"[CONSTANT_PREDICTIONS] {f.name}: all {len(preds)} predictions identical")
        if len(tids) > 0 and null_preds / len(tids) > 0.05:
            issues.append(f"[HIGH_EMPTY_RATE] {f.name}: {null_preds}/{len(tids)} ({100*null_preds/len(tids):.1f}%) null/empty predictions")

        task_sets[f.name] = set(tids)
        raw_maps[f.name] = raws

    for h, fnames in sha_to_files.items():
        if len(fnames) > 1:
            issues.append(f"[IDENTICAL_FILE_HASH] {fnames} share SHA-256 {h[:12]}")

    ref_name = files[0].name
    ref_set = task_sets[ref_name]
    for name, tset in task_sets.items():
        if tset != ref_set:
            issues.append(f"[TASK_SET_MISMATCH] {name} (n={len(tset)}) differs from {ref_name} (n={len(ref_set)})")

    names = sorted(raw_maps.keys())
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            a, b = names[i], names[j]
            ra, rb = raw_maps[a], raw_maps[b]
            common = set(ra.keys()) & set(rb.keys())
            if len(common) < 20:
                continue
            exact_raw = sum(1 for k in common if ra[k] == rb[k])
            ratio = exact_raw / len(common)
            if ratio >= max_raw_overlap:
                issues.append(
                    f"[HIGH_RAW_TEXT_OVERLAP] {a} vs {b}: {exact_raw}/{len(common)} ({100*ratio:.1f}%) identical raw_text"
                )

    print(f"Audited {len(files)} JSONL files in {pred_dir}")
    if issues:
        print(f"Found {len(issues)} forensic flag(s):")
        for item in issues:
            print("  -", item)
        return 1
    print("OK: 0 fabrication/duplication forensic flags.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Anti-fabrication and result-forensics checker.")
    ap.add_argument("--grim-pct", type=float, default=None, help="Reported percentage to GRIM-test (e.g. 51.2)")
    ap.add_argument("--n", type=int, default=None, help="Sample size N for --grim-pct")
    ap.add_argument("--decimals", type=int, default=1, help="Decimal places of --grim-pct (default 1)")
    ap.add_argument("--pred-dir", type=Path, default=None, help="Directory of prediction JSONLs to audit")
    ap.add_argument("--glob", default="*.jsonl", help="Glob pattern inside --pred-dir (default *.jsonl)")
    ap.add_argument(
        "--max-raw-overlap",
        type=float,
        default=0.85,
        help="Flag pairwise distinct files sharing >= this fraction of verbatim raw_text (default 0.85)",
    )
    args = ap.parse_args()

    rc = 0
    if args.grim_pct is not None:
        if args.n is None or args.n <= 0:
            ap.error("--grim-pct requires positive --n")
        ok, matches = check_grim_pct(args.grim_pct, args.n, args.decimals)
        if ok:
            ex = ", ".join(f"{k}/{args.n}={v:.4f}%" for k, v in matches)
            print(f"GRIM PASS: {args.grim_pct:.{args.decimals}f}% is feasible for N={args.n} ({ex})")
        else:
            lo = int(args.grim_pct * args.n / 100.0)
            hi = min(args.n, lo + 1)
            print(
                f"GRIM FAIL: {args.grim_pct:.{args.decimals}f}% is MATHEMATICALLY IMPOSSIBLE for N={args.n}! "
                f"(Nearest: {lo}/{args.n}={100*lo/args.n:.4f}%, {hi}/{args.n}={100*hi/args.n:.4f}%)"
            )
            rc = 1

    if args.pred_dir is not None:
        rc = max(rc, audit_pred_dir(args.pred_dir, args.glob, args.max_raw_overlap))

    if args.grim_pct is None and args.pred_dir is None:
        ap.print_help()
        return 2
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
