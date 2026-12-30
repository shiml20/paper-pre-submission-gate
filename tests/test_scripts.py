"""Synthetic unit tests for pre-submission verification scripts."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_grim_feasible_and_infeasible():
    r_ok = subprocess.run(
        [sys.executable, str(ROOT / "scripts/check_fabrication.py"), "--grim-pct", "52.5", "--n", "40"],
        capture_output=True, text=True,
    )
    assert r_ok.returncode == 0
    assert "GRIM PASS" in r_ok.stdout

    r_bad = subprocess.run(
        [sys.executable, str(ROOT / "scripts/check_fabrication.py"), "--grim-pct", "51.2", "--n", "40"],
        capture_output=True, text=True,
    )
    assert r_bad.returncode == 1
    assert "GRIM FAIL" in r_bad.stdout


def test_fabrication_detects_duplicate_files(tmp_path: Path):
    rows = [
        json.dumps({"task_id": f"t{i}", "pred": i % 2, "gold": i % 2, "raw_text": f"answer {i}"})
        for i in range(25)
    ]
    (tmp_path / "model_a.jsonl").write_text("\n".join(rows) + "\n")
    (tmp_path / "model_b.jsonl").write_text("\n".join(rows) + "\n")

    res = subprocess.run(
        [sys.executable, str(ROOT / "scripts/check_fabrication.py"), "--pred-dir", str(tmp_path)],
        capture_output=True, text=True,
    )
    assert res.returncode == 1
    assert "IDENTICAL_FILE_HASH" in res.stdout


def test_scan_privacy_catches_pii_and_passes_clean(tmp_path: Path):
    clean = tmp_path / "clean.txt"
    clean.write_text("Accuracy: 82.4% on <REDACTED_EMAIL_001>.\n")
    r_clean = subprocess.run(
        [sys.executable, str(ROOT / "scripts/scan_privacy.py"), str(clean)],
        capture_output=True, text=True,
    )
    assert r_clean.returncode == 0

    dirty = tmp_path / "dirty.jsonl"
    dirty.write_text(json.dumps({"val": "alice.doe@corp.org", "pwd": "DemoPass@999"}) + "\n")
    r_dirty = subprocess.run(
        [sys.executable, str(ROOT / "scripts/scan_privacy.py"), str(dirty)],
        capture_output=True, text=True,
    )
    assert r_dirty.returncode == 1


def test_check_bibtex_flags_bugs_and_passes_clean(tmp_path: Path):
    bad_bib = tmp_path / "bad.bib"
    bad_bib.write_text(
        "@article{foo2025,\n"
        "  title={Foo: A Powerful Tool for Everything},\n"
        "  author={A. Smith and others},\n"
        "  journal={arXiv preprint arXiv:2501.00001},\n"
        "  volume={arXiv:2501.00001},\n"
        "  year={2025}\n"
        "}\n"
    )
    r_bad = subprocess.run(
        [sys.executable, str(ROOT / "scripts/check_bibtex.py"), str(bad_bib)],
        capture_output=True, text=True,
    )
    assert r_bad.returncode == 1
    assert "AND_OTHERS_TRUNCATION" in r_bad.stdout
    assert "DUPLICATE_ARXIV_FIELD" in r_bad.stdout

    good_bib = tmp_path / "good.bib"
    good_bib.write_text(
        "@inproceedings{bar2025,\n"
        "  title={Structured Verification for Machine Learning Papers},\n"
        "  author={Alice Smith and Bob Lee},\n"
        "  booktitle={Proceedings of ICML},\n"
        "  year={2025}\n"
        "}\n"
    )
    r_good = subprocess.run(
        [sys.executable, str(ROOT / "scripts/check_bibtex.py"), str(good_bib)],
        capture_output=True, text=True,
    )
    assert r_good.returncode == 0
