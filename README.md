# Paper Pre-Submission Gate

A lightweight, general-purpose pre-submission audit playbook and CLI toolkit to run **30–60 minutes before every arXiv upload, conference/journal submission, or public code release**.

> **Core Principle:** Treat the final frozen code, raw prediction/log archive, and LaTeX source as a **Single Source of Truth**. Never rely on memory, manual table transcription, or LLM-generated citations.

## Contents

- [`CHECKLIST.md`](CHECKLIST.md) — **6-Gate Pre-Submission Audit Checklist** (Asset Freeze → Anti-Fabrication Forensics & Table Arithmetic → External Baselines & BibTeX → Code/README/Privacy → Claims vs. Evidence → Dual-Mode Build & Independent Review).
- [`LESSONS_LEARNED.md`](LESSONS_LEARNED.md) — Common non-malicious failure patterns in ML paper/code releases and how to prevent them systematically.
- [`PROMPTS.md`](PROMPTS.md) — Copy-paste **clean-context adversarial audit prompt** for spawning an independent AI reviewer before submission.
- [`scripts/check_fabrication.py`](scripts/check_fabrication.py) — Data-fabrication & result-forensics checks (GRIM granularity feasibility test, duplicate file hashes, `task_id` alignment, constant/empty outputs, and cross-model verbatim overlap).
- [`scripts/scan_privacy.py`](scripts/scan_privacy.py) — Scans directories, repositories, `.tar.gz`, or `.zip` archives for emails, phone numbers, API tokens/credentials, and local filesystem paths.
- [`scripts/check_bibtex.py`](scripts/check_bibtex.py) — Audits `.bib` and `.bbl` files for duplicate keys/titles, missing years, `"and 1 others"` truncation bugs, doubled arXiv IDs, placeholder titles, and uncited/missing citations.
- [`scripts/verify_arxiv_zip.sh`](scripts/verify_arxiv_zip.sh) — Tests an arXiv `.zip` in two clean temporary directories under both **arXiv mode** (pure `pdflatex` with precompiled `.bbl`) and **fresh BibTeX mode** (`pdflatex + bibtex` without `.bbl`).
- [`tests/test_scripts.py`](tests/test_scripts.py) — Unit tests for the verification scripts using synthetic fixtures (`pytest -q`).

## Quick Start

```bash
# 1. Privacy & credential scan on a repo or release tarball
python3 scripts/scan_privacy.py /path/to/repo_or_release.tar.gz

# 2. Anti-fabrication & GRIM granularity checks
python3 scripts/check_fabrication.py --pred-dir /path/to/predictions/
python3 scripts/check_fabrication.py --grim-pct 51.2 --n 40

# 3. BibTeX & BBL hygiene check
python3 scripts/check_bibtex.py /path/to/paper/references.bib --bbl /path/to/paper/main.bbl --tex-dir /path/to/paper

# 4. Dual-mode arXiv ZIP compilation check
bash scripts/verify_arxiv_zip.sh /path/to/arxiv-ready.zip main.tex

# 5. Run self-tests
pytest -q
```
