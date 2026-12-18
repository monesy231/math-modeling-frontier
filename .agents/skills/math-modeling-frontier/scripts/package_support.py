#!/usr/bin/env python3
"""
Deterministic, blind-review-safe Support ZIP packager for `math-modeling-frontier` (v2.4).

Packages runnable code, cleaned data, verified metrics/figures, and deliverable CSV/HTMLs
into a submission-ready Support ZIP while strictly excluding:
  - Official raw files (`00_problem/`, `01_data/raw/`, and any file matching `.raw_checksums.json`
    SHA-256 hashes unless `--include-raw` is explicitly passed per Rule #0)
  - Internal relay/workflow files (`handoff.md`, `00_plan.md`, `01_log.md`, `_sync_manifest.json`,
    `.raw_checksums.json`, `_audit_pages/`, `_pdf_previews/`, `.git/`, `__pycache__/`)

Usage:
    python package_support.py <project_dir> --out 03_outputs/support_materials.zip
    python package_support.py <project_dir> --out 03_outputs/support_materials.zip --max-mb 20
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import zipfile
from pathlib import Path
from typing import Dict, List, Set, Tuple

BANNED_INTERNAL_NAMES: Set[str] = {
    "handoff.md",
    "00_plan.md",
    "01_log.md",
    "01_findings.md",
    "02_progress.md",
    "compound_retrospective.md",
    "_compound_retrospective.md",
    "_sync_manifest.json",
    ".raw_checksums.json",
    ".ds_store",
    "thumbs.db",
}
BANNED_DIR_NAMES: Set[str] = {
    ".git",
    ".agents",
    ".claude",
    ".cursor",
    ".venv",
    "venv",
    "__pycache__",
    ".ipynb_checkpoints",
    "_audit_pages",
    "_pdf_previews",
    "_page_previews",
    ".pdf_previews",
}
LATEX_TEMP_SUFFIXES: Set[str] = {
    ".aux",
    ".bbl",
    ".blg",
    ".fdb_latexmk",
    ".fls",
    ".log",
    ".out",
    ".synctex",
    ".toc",
    ".lof",
    ".lot",
    ".nav",
    ".snm",
}
ROOT_REPRO_ALLOWLIST: Set[str] = {
    "requirements.txt",
    "pyproject.toml",
    "environment.yml",
    "makefile",
    "run_all.py",
    "run_all.sh",
    "readme_repro.md",
}


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_sealed_raw_hashes(root: Path) -> Dict[str, str]:
    """Return {sha256: rel_path} (both exact and CRLF->LF normalized) from 01_data/.raw_checksums.json."""
    seal_path = root / "01_data" / ".raw_checksums.json"
    hashes: Dict[str, str] = {}
    if not seal_path.is_file():
        return hashes
    try:
        payload = json.loads(seal_path.read_text(encoding="utf-8-sig"))
        for rel_key, meta in payload.get("files", {}).items():
            digest = str(meta.get("sha256", "")).strip()
            if digest:
                hashes[digest] = rel_key
            raw_file = root / rel_key
            if raw_file.is_file() and raw_file.stat().st_size <= 32 * 1024 * 1024:
                raw_bytes = raw_file.read_bytes()
                lf_digest = hashlib.sha256(raw_bytes.replace(b"\r\n", b"\n")).hexdigest()
                hashes.setdefault(lf_digest, rel_key)
    except Exception:
        pass
    return hashes


def _is_excluded_common(rel_parts: Tuple[str, ...], fname: str) -> bool:
    lower_name = fname.lower()
    if lower_name in BANNED_INTERNAL_NAMES or lower_name.startswith("."):
        return True
    if lower_name.endswith((".pyc", ".pyo", ".pyd", ".tmp")):
        return True
    for part in rel_parts[:-1]:
        p_low = part.lower()
        if p_low in BANNED_DIR_NAMES or p_low.endswith("_page_previews"):
            return True
    return False


def collect_support_files(
    root: Path,
    out_zip_resolved: Path,
    include_raw: bool = False,
    include_paper: bool = False,
) -> Tuple[List[Tuple[Path, str]], List[str]]:
    """
    Collect eligible files for the Support ZIP.
    Returns ([(abs_path, arcname), ...], skipped_notes).
    """
    raw_hashes = {} if include_raw else _load_sealed_raw_hashes(root)
    collected: List[Tuple[Path, str]] = []
    skipped: List[str] = []
    seen_arc: Set[str] = set()

    candidate_dirs = ["01_data/clean", "02_src", "03_outputs"]
    if include_raw:
        candidate_dirs = ["00_problem", "01_data/raw"] + candidate_dirs
    if include_paper:
        candidate_dirs.append("04_paper")

    # Root-level reproducibility descriptors
    for p in sorted(root.iterdir()):
        if not p.is_file() or p.resolve() == out_zip_resolved:
            continue
        if p.name.lower() in ROOT_REPRO_ALLOWLIST:
            arc = p.name
            collected.append((p, arc))
            seen_arc.add(arc)

    for rel_dir in candidate_dirs:
        base = root / rel_dir
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file() or p.resolve() == out_zip_resolved:
                continue
            rel = p.relative_to(root)
            arc = rel.as_posix()
            if arc in seen_arc:
                continue
            if _is_excluded_common(rel.parts, p.name):
                continue
            if rel.parts[0] == "03_outputs" and p.name.startswith("_"):
                continue
            if p.suffix.lower() == ".zip":
                continue
            if rel.parts[0] == "04_paper" and (
                p.suffix.lower() in LATEX_TEMP_SUFFIXES or p.name.endswith(".synctex.gz")
            ):
                continue
            if not include_raw and raw_hashes:
                raw_bytes = p.read_bytes()
                digest = hashlib.sha256(raw_bytes).hexdigest()
                lf_digest = hashlib.sha256(raw_bytes.replace(b"\r\n", b"\n")).hexdigest()
                matched_key = raw_hashes.get(digest) or raw_hashes.get(lf_digest)
                if matched_key:
                    skipped.append(
                        f"Excluded raw-hash match '{arc}' (identical content to official '{matched_key}')"
                    )
                    continue
            collected.append((p, arc))
            seen_arc.add(arc)

    collected.sort(key=lambda item: item[1])
    return collected, skipped


def _build_repro_manifest_md(entries: List[Tuple[Path, str]]) -> str:
    scripts = [arc for _, arc in entries if arc.startswith("02_src/") and arc.endswith((".py", ".m", ".r", ".jl", ".sh"))]
    lines = [
        "# Reproducibility & Support Material Manifest",
        "",
        "## 1. Directory Structure",
        "- `01_data/clean/`: Cleaned, derived intermediate datasets (official raw inputs excluded unless required).",
        "- `02_src/`: Core modeling, solver, verification, and figure generation scripts.",
        "- `03_outputs/`: Verified JSON/CSV metrics, publication figures, and deliverable tables.",
        "",
        "## 2. Entrypoint Scripts",
    ]
    if scripts:
        for sc in scripts:
            lines.append(f"- `{sc}`")
    else:
        lines.append("- *(Place modeling scripts under `02_src/`)*")
    lines.extend([
        "",
        "## 3. File Checksums (SHA-256)",
        "| Path | Bytes | SHA-256 (prefix) |",
        "| :--- | ---: | :--- |",
    ])
    for abs_p, arc in entries:
        digest = _sha256_file(abs_p)[:16]
        lines.append(f"| `{arc}` | {abs_p.stat().st_size} | `{digest}` |")
    lines.append("")
    return "\n".join(lines)


def main() -> int:
    _ensure_utf8_stdio()
    parser = argparse.ArgumentParser(
        description="Build a deterministic, leak-free Support ZIP package for mathematical modeling submissions."
    )
    parser.add_argument("project_dir", nargs="?", default=".", help="Project root directory (default: .)")
    parser.add_argument(
        "--out",
        "-o",
        default="03_outputs/support_materials.zip",
        help="Output ZIP path (relative to project_dir if not absolute; default: 03_outputs/support_materials.zip)",
    )
    parser.add_argument(
        "--include-raw",
        action="store_true",
        help="Include 00_problem/ and 01_data/raw/ ONLY when official contest rules explicitly permit/require it",
    )
    parser.add_argument(
        "--include-paper",
        action="store_true",
        help="Also bundle 04_paper/ clean source/PDF into Support ZIP (LaTeX temp files stripped)",
    )
    parser.add_argument(
        "--max-mb",
        type=float,
        default=None,
        help="Optional hard upper size limit in MiB (e.g. 20 for contest upload caps); exits 2 if exceeded",
    )
    parser.add_argument(
        "--ban-terms",
        type=str,
        default="",
        help="Optional comma-separated school/author terms to reject before writing Support ZIP",
    )
    parser.add_argument(
        "--no-preflight",
        action="store_true",
        help="Skip pre-packaging text scan for local user paths and internal workflow tokens",
    )
    args = parser.parse_args()

    root = Path(args.project_dir).resolve()
    if not root.is_dir():
        print(f"[ERROR] Project directory not found: {root}")
        return 2

    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = (root / out_path).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    entries, skipped = collect_support_files(
        root,
        out_zip_resolved=out_path,
        include_raw=args.include_raw,
        include_paper=args.include_paper,
    )
    if not entries:
        print(f"[ERROR] No eligible support files found under {root}")
        return 2

    if not args.no_preflight:
        text_exts = {".py", ".m", ".r", ".jl", ".sh", ".md", ".txt", ".tex", ".json", ".csv", ".html", ".htm", ".yaml", ".yml", ".toml"}
        preflight_rxs = [
            ("PATH_LEAK", re.compile(r"(?:[A-Za-z]:\\Users\\|/Users/[A-Za-z0-9._-]+/|/home/[A-Za-z0-9._-]+/|file:///)", re.IGNORECASE)),
            ("INTERNAL_LEAK", re.compile(r"\b(?:Gate\s*(?:P1|P2|W-Draft|W-Audit)|SKILL\.md|handoff\.md|00_plan(?:\.md)?|01_log(?:\.md)?|01_findings(?:\.md)?|02_progress(?:\.md)?|_sync_manifest\.json|session_catchup\.py|W-Draft|W-Audit|3-Attempt|Anti-Defensive|MM\s+(?:Step\s+[1-6]|Catchup|Compound))\b", re.IGNORECASE)),
            ("INTERNAL_LEAK", re.compile(r"(?<!airport )(?<!terminal )(?<!boarding )(?-i:\bGate\s+(?:M|R|W)\b)", re.IGNORECASE)),
            ("INTERNAL_LEAK", re.compile(r"(?:(?-i:\bSubagents?\b)|(?:read-only|parallel|fresh-context)\s+subagents?\b|\b3-Attempt\s+Circuit[- ]Breaker\b|\bCircuit[- ]Breaker\s+(?:Archive|Escalation|Pivot)\b|L[123]\s*降级|\[F\]\s*/\s*\[W\]|\[[FW]\]\s*(?:Flagship|Workhorse|旗舰|主力))", re.IGNORECASE)),
        ]
        for term in [t.strip() for t in args.ban_terms.split(",") if t.strip()]:
            preflight_rxs.append(("ANONYMITY_BAN", re.compile(re.escape(term), re.IGNORECASE)))
        preflight_hits: List[str] = []
        for abs_p, arc in entries:
            if abs_p.suffix.lower() in text_exts and abs_p.stat().st_size <= 2 * 1024 * 1024:
                txt = abs_p.read_text(encoding="utf-8-sig", errors="replace")
                for lineno, line in enumerate(txt.splitlines(), start=1):
                    for code, rx in preflight_rxs:
                        m = rx.search(line)
                        if m:
                            preflight_hits.append(f"  [PREFLIGHT FAIL][{code}] {arc}:{lineno} matched '{m.group(0)}'")
                            break
        if preflight_hits:
            print("[ERROR] Support ZIP preflight blocked packaging due to leak(s) in candidate files:")
            for hit in preflight_hits[:15]:
                print(hit)
            return 2

    has_repro_md = any(arc.lower() == "readme_repro.md" for _, arc in entries)
    fixed_dt = (2026, 1, 1, 0, 0, 0)
    tmp_out_path = out_path.with_name(f".{out_path.name}.tmp")

    try:
        with zipfile.ZipFile(tmp_out_path, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
            for abs_p, arc in entries:
                zinfo = zipfile.ZipInfo(filename=arc, date_time=fixed_dt)
                zinfo.compress_type = zipfile.ZIP_DEFLATED
                zinfo.external_attr = 0o644 << 16
                zf.writestr(zinfo, abs_p.read_bytes())

            if not has_repro_md:
                manifest_md = _build_repro_manifest_md(entries)
                zinfo = zipfile.ZipInfo(filename="README_REPRO.md", date_time=fixed_dt)
                zinfo.compress_type = zipfile.ZIP_DEFLATED
                zinfo.external_attr = 0o644 << 16
                zf.writestr(zinfo, manifest_md.encode("utf-8"))

        size_bytes = tmp_out_path.stat().st_size
        size_mb = size_bytes / (1024.0 * 1024.0)
        if args.max_mb is not None and size_mb > args.max_mb:
            tmp_out_path.unlink(missing_ok=True)
            out_path.unlink(missing_ok=True)
            print(
                f"[ERROR] Support ZIP size {size_mb:.2f} MiB exceeds --max-mb limit of {args.max_mb:.2f} MiB!"
            )
            return 2

        os.replace(tmp_out_path, out_path)
    finally:
        if tmp_out_path.exists():
            tmp_out_path.unlink(missing_ok=True)

    total_files = len(entries) + (0 if has_repro_md else 1)

    for note in skipped:
        print(f"[SKIP] {note}")
    print(f"[ZIP]  {out_path} ({total_files} file(s), {size_mb:.2f} MiB)")

    return 0


if __name__ == "__main__":
    sys.exit(main())
