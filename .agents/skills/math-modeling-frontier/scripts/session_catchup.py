#!/usr/bin/env python3
"""
Zero-token session recovery, goal-backward Gate verifier, handoff auto-repair,
and post-contest Compound digest generator for `math-modeling-frontier` (v2.4).

Combines disk-truth state recovery (inspired by planning-with-files & GSD) with
deterministic Step 1-6 gate checks so model switches, crashes, or context compactions
never silently lose state or pass incomplete gates.

Usage:
    python session_catchup.py <project_dir>
    python session_catchup.py <project_dir> --gate 2
    python session_catchup.py <project_dir> --gate 6 --paper 04_paper/main.tex --pdf 04_paper/main.pdf
    python session_catchup.py <project_dir> --json
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import audit_paper as ap  # noqa: E402


def _ensure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _parse_handoff_meta(handoff_path: Path) -> Dict[str, Any]:
    meta: Dict[str, Any] = {
        "exists": handoff_path.is_file(),
        "lines": 0,
        "current_step": None,
        "next_role": None,
        "deadline_guard": None,
        "next_trigger": None,
    }
    if not handoff_path.is_file():
        return meta

    text = handoff_path.read_text(encoding="utf-8-sig", errors="replace")
    lines = text.splitlines()
    meta["lines"] = len(lines)

    patterns = {
        "current_step": r"Current\s+Step\*{0,2}\s*[:：]\s*(.+?)\s*$",
        "next_role": r"Next\s+Role\*{0,2}\s*[:：]\s*(.+?)\s*$",
        "deadline_guard": r"Deadline\s+Guard[^\n:：]*[:：]\s*(.+?)\s*$",
    }
    for key, pat in patterns.items():
        m = re.search(pat, text, re.IGNORECASE | re.MULTILINE)
        if m:
            val = m.group(1).strip()
            if val.startswith("`") and val.endswith("`") and val.count("`") == 2:
                val = val[1:-1].strip()
            meta[key] = val

    m_trig = re.search(r"`([^`\n]*MM\s+(?:Step\s+[1-6]|Catchup|Compound)[^`\n]*)`", text)
    if m_trig:
        meta["next_trigger"] = m_trig.group(1).strip()
    return meta


def _parse_plan_summary(plan_path: Path, root: Path) -> Dict[str, Any]:
    summary: Dict[str, Any] = {
        "exists": plan_path.is_file(),
        "sec0_ok": False,
        "sec0_fails": [],
        "traceability_total": 0,
        "traceability_done": 0,
        "traceability_pending": 0,
        "traceability_placeholders": 0,
        "gates": {},
        "spine_placeholders": 0,
        "expected_metrics": [],
        "missing_expected_metrics": [],
    }
    if not plan_path.is_file():
        return summary

    sec0_fails, _ = ap.check_plan_live_rules(plan_path)
    summary["sec0_fails"] = sec0_fails
    summary["sec0_ok"] = len(sec0_fails) == 0

    lines = plan_path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    section = ""
    in_trace = False
    for line in lines:
        s = line.strip()
        if re.match(r"^##\s+\d+\.", s):
            section = s
            in_trace = False
            continue
        if re.match(r"^###\s+Prompt\s+Sub-Question", s, re.IGNORECASE):
            in_trace = True
            continue
        if s.startswith("### "):
            in_trace = False

        if in_trace and s.startswith("|") and not re.match(r"^\|\s*:?---", s):
            cols = [c.strip() for c in s.strip("|").split("|")]
            if len(cols) >= 4 and not cols[0].lower().startswith("prompt requirement"):
                summary["traceability_total"] += 1
                if re.search(r"\[EXTRACT FROM 00_problem/\]|\[待核验\]|\[TBD", cols[0], re.IGNORECASE):
                    summary["traceability_placeholders"] += 1
                status = cols[-1].strip("` ").upper()
                if status in {"DONE", "PASS", "VERIFIED", "YES", "OK"}:
                    summary["traceability_done"] += 1
                else:
                    summary["traceability_pending"] += 1

        if section.startswith("## 1.") and s.startswith("|") and not re.match(r"^\|\s*:?---", s):
            cols = [c.strip() for c in s.strip("|").split("|")]
            if len(cols) >= 4 and not cols[0].lower().startswith("step"):
                m_gate = re.search(r"(Step\s*\d|Gate\s*[A-Z0-9-]+|W-Draft|W-Audit)", cols[0], re.IGNORECASE)
                if m_gate:
                    key = re.sub(r"\s+", " ", cols[0].replace("*", "")).strip()
                    summary["gates"][key] = cols[3].strip("` ").upper()

        if section.startswith("## 2."):
            if re.search(
                r"\[(?:First-principles|Coupled / upgraded|Stochastic / sensitivity|"
                r"Shared occurrence|Item vs\.|Minimal end-to-end|TBD|TODO|EXTRACT FROM)",
                s,
                re.IGNORECASE,
            ):
                summary["spine_placeholders"] += 1

        if section.startswith("## 5.") and s.startswith("|") and not re.match(r"^\|\s*:?---", s):
            for m_json in re.finditer(r"`([A-Za-z0-9_./-]+\.(?:json|csv))`", s):
                rel = m_json.group(1)
                if "/" not in rel:
                    rel = f"03_outputs/metrics/{rel}"
                if rel not in summary["expected_metrics"]:
                    summary["expected_metrics"].append(rel)
                    if not (root / rel).is_file():
                        summary["missing_expected_metrics"].append(rel)

    return summary


def _inspect_git(root: Path) -> Dict[str, Any]:
    info: Dict[str, Any] = {
        "is_repo": False,
        "dirty_files": [],
        "recent_commits": [],
    }
    git_exe = shutil.which("git")
    if not git_exe:
        return info
    probe = subprocess.run(
        [git_exe, "rev-parse", "--is-inside-work-tree"],
        cwd=str(root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if probe.returncode != 0 or probe.stdout.strip().lower() != "true":
        return info
    info["is_repo"] = True

    st = subprocess.run(
        [git_exe, "status", "--short"],
        cwd=str(root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if st.returncode == 0:
        info["dirty_files"] = [ln for ln in st.stdout.splitlines() if ln.strip()]

    lg = subprocess.run(
        [git_exe, "log", "-n", "5", "--oneline"],
        cwd=str(root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if lg.returncode == 0:
        info["recent_commits"] = [ln for ln in lg.stdout.splitlines() if ln.strip()]
    return info


def _validate_finite_value(val: Any) -> bool:
    if isinstance(val, dict):
        return all(_validate_finite_value(v) for v in val.values())
    if isinstance(val, list):
        return all(_validate_finite_value(x) for x in val)
    if isinstance(val, float):
        return not (math.isnan(val) or math.isinf(val))
    return True


def _inspect_artifacts(
    root: Path,
    paper_override: Optional[Path] = None,
    pdf_override: Optional[Path] = None,
) -> Dict[str, Any]:
    clean_dir = root / "01_data" / "clean"
    src_dir = root / "02_src"
    metrics_dir = root / "03_outputs" / "metrics"
    figs_dir = root / "03_outputs" / "figs"
    paper_dir = root / "04_paper"
    log_path = root / "01_log.md"

    clean_files = sorted(
        p.name for p in clean_dir.rglob("*") if p.is_file() and not p.name.startswith(".")
    ) if clean_dir.is_dir() else []

    src_scripts = sorted(
        p.relative_to(src_dir).as_posix()
        for p in src_dir.rglob("*")
        if p.is_file() and p.suffix.lower() in {".py", ".m", ".r", ".jl", ".sh"} and p.name != "plot_style.py"
    ) if src_dir.is_dir() else []
    verifier_scripts = [s for s in src_scripts if re.search(r"(?:verify|audit|check|validate)", Path(s).stem, re.IGNORECASE)]

    metric_jsons = sorted(
        p for p in metrics_dir.glob("*.json") if p.is_file() and not p.name.startswith("_")
    ) if metrics_dir.is_dir() else []
    metric_csvs = sorted(
        p for p in metrics_dir.glob("*.csv") if p.is_file() and not p.name.startswith("_")
    ) if metrics_dir.is_dir() else []

    invalid_metric_jsons: List[str] = []
    for jf in metric_jsons:
        try:
            payload = json.loads(jf.read_text(encoding="utf-8-sig"))
            if not _validate_finite_value(payload):
                invalid_metric_jsons.append(f"{jf.name} (contains NaN/Inf)")
        except Exception as exc:
            invalid_metric_jsons.append(f"{jf.name} ({exc})")

    bad_csv_tok_rx = re.compile(
        r"^(?:[+-]?nan|[+-]?inf|[+-]?infinity|null|none|#n/a|#div/0!|#value!|#ref!|#name\?)$",
        re.IGNORECASE,
    )
    for cf in metric_csvs:
        try:
            c_rows = list(csv.reader(cf.read_text(encoding="utf-8-sig", errors="replace").splitlines()))
            for r_lineno, row in enumerate(c_rows, start=1):
                bad_tok = next((cell.strip() for cell in row if bad_csv_tok_rx.match(cell.strip())), None)
                if bad_tok is not None:
                    invalid_metric_jsons.append(f"{cf.name}:{r_lineno} (contains '{bad_tok}')")
                    break
        except Exception as exc:
            invalid_metric_jsons.append(f"{cf.name} ({exc})")

    fig_pdfs = {p.stem for p in figs_dir.glob("*.pdf")} if figs_dir.is_dir() else set()
    fig_pngs = {p.stem for p in figs_dir.glob("*.png")} if figs_dir.is_dir() else set()
    paired_figs = sorted(fig_pdfs & fig_pngs)
    unpaired_figs = sorted((fig_pdfs ^ fig_pngs))

    gen_metrics_tex = paper_dir / "generated_metrics.tex"
    sync_manifest = metrics_dir / "_sync_manifest.json"
    newest_metric_mtime = max(
        (p.stat().st_mtime for p in (metric_jsons + metric_csvs)),
        default=None,
    )
    metrics_sync_fresh = True
    if newest_metric_mtime is not None:
        if gen_metrics_tex.is_file():
            metrics_sync_fresh = gen_metrics_tex.stat().st_mtime + 5.0 >= newest_metric_mtime
        elif sync_manifest.is_file():
            metrics_sync_fresh = sync_manifest.stat().st_mtime + 5.0 >= newest_metric_mtime
        else:
            metrics_sync_fresh = False

    manuscript_files: List[Path] = []
    override_errors: List[str] = []
    if paper_override is not None:
        if paper_override.is_file():
            manuscript_files = [paper_override]
        elif paper_override.is_dir():
            manuscript_files = sorted(
                p for p in paper_override.rglob("*")
                if p.is_file() and p.suffix.lower() in {".tex", ".md"} and p.name != "generated_metrics.tex" and "generated_tables" not in p.parts
            )
        else:
            override_errors.append(f"[PAPER_OVERRIDE_MISSING] Explicit --paper path not found: {paper_override}")
    elif paper_dir.is_dir():
        manuscript_files = sorted(
            p for p in paper_dir.rglob("*")
            if p.is_file() and p.suffix.lower() in {".tex", ".md"} and p.name != "generated_metrics.tex" and "generated_tables" not in p.parts
        )

    preferred_pdf_stems = {"main": 0, "paper": 1, "report": 2, "manuscript": 3, "submission": 4}
    pdf_files: List[Path] = []
    if pdf_override is not None:
        if pdf_override.is_file():
            pdf_files = [pdf_override]
        else:
            override_errors.append(f"[PDF_OVERRIDE_MISSING] Explicit --pdf path not found: {pdf_override}")
    elif paper_dir.is_dir():
        pdf_files = sorted(
            (p for p in paper_dir.glob("*.pdf") if p.is_file()),
            key=lambda p: (preferred_pdf_stems.get(p.stem.lower(), 99), -p.stat().st_mtime, p.name),
        )

    pdf_fresh_vs_metrics = True
    if pdf_files:
        primary_pdf_mtime = pdf_files[0].stat().st_mtime
        if newest_metric_mtime is not None and primary_pdf_mtime + 5.0 < newest_metric_mtime:
            pdf_fresh_vs_metrics = False
        if gen_metrics_tex.is_file() and primary_pdf_mtime + 5.0 < gen_metrics_tex.stat().st_mtime:
            pdf_fresh_vs_metrics = False

    log_has_entries = False
    if log_path.is_file():
        log_lines = [
            ln.strip()
            for ln in log_path.read_text(encoding="utf-8-sig", errors="replace").splitlines()
            if ln.strip()
            and not ln.strip().startswith("#")
            and not ln.strip().startswith("<!--")
            and not ln.strip().startswith("- **Project**:")
            and not ln.strip().startswith("| Timestamp")
            and not ln.strip().startswith("| :---")
            and not re.match(r"^\|\s*-\s*\|", ln.strip())
        ]
        log_has_entries = len(log_lines) > 0

    raw_fails, raw_warns, _ = ap.verify_raw_data_integrity(root, require_seal=True)

    return {
        "raw_ok": len(raw_fails) == 0,
        "raw_fails": raw_fails,
        "raw_warns": raw_warns,
        "clean_files": clean_files,
        "src_scripts": src_scripts,
        "verifier_scripts": verifier_scripts,
        "metric_jsons": [p.name for p in metric_jsons],
        "metric_csvs": [p.name for p in metric_csvs],
        "invalid_metric_jsons": invalid_metric_jsons,
        "paired_figs": paired_figs,
        "unpaired_figs": unpaired_figs,
        "has_sync_output": gen_metrics_tex.is_file() or sync_manifest.is_file(),
        "metrics_sync_fresh": metrics_sync_fresh,
        "manuscript_files": [p.relative_to(root).as_posix() if p.is_relative_to(root) else str(p) for p in manuscript_files],
        "pdf_files": [p.relative_to(root).as_posix() if p.is_relative_to(root) else str(p) for p in pdf_files],
        "pdf_fresh_vs_metrics": pdf_fresh_vs_metrics,
        "log_has_entries": log_has_entries,
        "override_errors": override_errors,
        "paper_override": paper_override,
        "manuscript_paths": manuscript_files,
        "pdf_paths": pdf_files,
    }


def _evaluate_gate(
    gate_step: int,
    root: Path,
    handoff_meta: Dict[str, Any],
    plan_summary: Dict[str, Any],
    artifacts: Dict[str, Any],
    git_info: Dict[str, Any],
    strict_git: bool = False,
) -> Tuple[List[str], List[str]]:
    """
    Goal-backward verification for leaving Step N (1..6).
    Returns (blocking_fails, advisory_warnings).
    """
    fails: List[str] = []
    warns: List[str] = []

    handoff_path = root / "handoff.md"
    h_fails, _ = ap.validate_handoff(handoff_path, project_root=root, max_lines=80)
    fails.extend(h_fails)
    fails.extend(artifacts.get("override_errors", []))

    # Gate 1 (Gate M): Official rules, raw seal, traceability, derivation spine, EDA/provenance log
    if gate_step >= 1:
        if not plan_summary["exists"]:
            fails.append("[GATE_M] 00_plan.md is missing.")
        else:
            if not plan_summary["sec0_ok"]:
                fails.extend(plan_summary["sec0_fails"])
            if plan_summary["traceability_total"] == 0 or plan_summary["traceability_placeholders"] > 0:
                fails.append(
                    "[GATE_M] Prompt Sub-Question & Requirement Traceability Checklist in 00_plan.md still has "
                    "0 items or unresolved placeholders."
                )
            if plan_summary["spine_placeholders"] > 0:
                fails.append(
                    f"[GATE_M] 00_plan.md Sec. 2 Math Derivation Spine still contains "
                    f"{plan_summary['spine_placeholders']} unfilled template placeholder(s)."
                )
        if not artifacts["raw_ok"]:
            fails.extend(artifacts["raw_fails"])
        if not artifacts["log_has_entries"]:
            fails.append(
                "[GATE_M] 01_log.md has no EDA diagnostics or literature provenance entries yet."
            )

    # Gate 2 (Gate P1): Clean data, runnable src, verifier, finite baseline/metric JSON
    if gate_step >= 2:
        if not artifacts["clean_files"]:
            fails.append("[GATE_P1] 01_data/clean/ is empty; produce reproducible cleaned data first.")
        if not artifacts["src_scripts"]:
            fails.append("[GATE_P1] 02_src/ has no modeling scripts beyond plot_style.py.")
        if not artifacts["verifier_scripts"]:
            warns.append("[GATE_P1_WARN] No dedicated verifier script (e.g. 02_src/verify.py) detected.")
        if not artifacts["metric_jsons"]:
            fails.append("[GATE_P1] 03_outputs/metrics/ has no metric JSON output (expected baseline.json or task metrics).")
        for bad in artifacts["invalid_metric_jsons"]:
            fails.append(f"[GATE_P1] Invalid/non-finite metric JSON: {bad}")

    # Gate 3 (Gate P2): Paired PDF+PNG visuals + fresh zero-transcription sync
    if gate_step >= 3:
        if not artifacts["paired_figs"]:
            fails.append("[GATE_P2] 03_outputs/figs/ has no paired (.pdf + .png) journal figures.")
        if artifacts["unpaired_figs"]:
            warns.append(
                f"[GATE_P2_WARN] Unpaired figure stems missing .pdf or .png: {', '.join(artifacts['unpaired_figs'][:5])}"
            )
        if not artifacts["has_sync_output"]:
            fails.append(
                "[GATE_P2] Missing zero-transcription sync output (run sync_metrics.py to generate generated_metrics.tex / _sync_manifest.json)."
            )
        elif not artifacts["metrics_sync_fresh"]:
            fails.append(
                "[GATE_P2] Metric sync is stale relative to 03_outputs/metrics/; re-run sync_metrics.py."
            )

    # Gate 4 (Gate R): Pre-writing technical & math audit PASS recorded in 00_plan.md
    if gate_step >= 4:
        gate_r_status = next(
            (v for k, v in plan_summary["gates"].items() if "gate r" in k.lower() or "step 4" in k.lower()),
            "MISSING",
        )
        if gate_r_status not in {"PASS", "DONE", "VERIFIED"}:
            fails.append(
                f"[GATE_R] 00_plan.md Workflow Gate Tracker marks Step 4 / Gate R as '{gate_r_status}' (must be PASS before Step 5 drafting)."
            )

    # Gate 5 (Gate W-Draft): Manuscript + compiled fresh PDF exist
    if gate_step >= 5:
        if not artifacts["manuscript_paths"]:
            fails.append("[GATE_W_DRAFT] No manuscript .tex/.md found in 04_paper/.")
        if not artifacts["pdf_paths"]:
            fails.append("[GATE_W_DRAFT] No compiled .pdf found in 04_paper/.")
        elif not artifacts["pdf_fresh_vs_metrics"]:
            fails.append(
                "[GATE_W_DRAFT] Compiled PDF in 04_paper/ is older than latest metrics or generated_metrics.tex; rebuild PDF."
            )

    # Gate 6 (Gate W-Audit): Full Stage 1 deterministic audit pass + 0 PENDING traceability items
    if gate_step >= 6:
        if plan_summary["traceability_pending"] > 0:
            fails.append(
                f"[GATE_W_AUDIT] {plan_summary['traceability_pending']} Prompt Sub-Question Traceability row(s) in 00_plan.md are still not verified."
            )
        if artifacts["manuscript_paths"]:
            p_override = artifacts.get("paper_override")
            if p_override is not None and p_override.is_dir():
                paper_target = p_override
            elif len(artifacts["manuscript_paths"]) == 1:
                paper_target = artifacts["manuscript_paths"][0]
            else:
                paper_target = root / "04_paper"
            pdf_target = artifacts["pdf_paths"][0] if artifacts["pdf_paths"] else None
            cmd = [
                sys.executable,
                str(SCRIPT_DIR / "audit_paper.py"),
                str(paper_target),
                "--plan",
                str(root / "00_plan.md"),
                "--verify-raw",
                str(root),
                "--metrics-dir",
                str(root / "03_outputs" / "metrics"),
                "--figs-dir",
                str(root / "03_outputs" / "figs"),
                "--src-dir",
                str(root / "02_src"),
            ]
            if pdf_target is not None:
                cmd.extend(["--pdf", str(pdf_target)])
                cand_log = pdf_target.with_suffix(".log")
                if cand_log.is_file():
                    cmd.extend(["--log", str(cand_log)])
            out_root = root / "03_outputs"
            if out_root.is_dir():
                for sub_csv_dir in ("submission", "deliverables"):
                    d_csv = out_root / sub_csv_dir
                    if d_csv.is_dir() and any(d_csv.rglob("*.csv")):
                        cmd.extend(["--check-csv", str(d_csv), "--strict-csv"])
                for hp in sorted(out_root.glob("*.html")):
                    if not hp.name.startswith("_"):
                        cmd.extend(["--check-html", str(hp)])
                for zp in sorted(out_root.glob("*.zip")):
                    cmd.extend(["--check-zip", str(zp)])
            res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
            if res.returncode != 0:
                audit_lines = [ln.strip() for ln in res.stdout.splitlines() if "[HARD FAIL]" in ln][:5]
                detail = " ; ".join(audit_lines) if audit_lines else f"exit code {res.returncode}"
                fails.append(f"[GATE_W_AUDIT] Deterministic audit_paper.py Stage 1 failed: {detail}")

    if git_info["is_repo"] and git_info["dirty_files"]:
        msg = f"Uncommitted git changes ({len(git_info['dirty_files'])} path(s)); commit verified milestone before handoff."
        if strict_git:
            fails.append(f"[GIT_DIRTY] {msg}")
        else:
            warns.append(f"[GIT_DIRTY_WARN] {msg}")

    return list(dict.fromkeys(fails)), list(dict.fromkeys(warns))


def _is_gate1_ready(plan_summary: Dict[str, Any], artifacts: Dict[str, Any]) -> bool:
    return (
        plan_summary["exists"]
        and plan_summary["sec0_ok"]
        and plan_summary["traceability_total"] > 0
        and plan_summary["traceability_placeholders"] == 0
        and plan_summary["spine_placeholders"] == 0
        and artifacts["raw_ok"]
        and artifacts["log_has_entries"]
    )


def _infer_next_action(
    handoff_meta: Dict[str, Any],
    plan_summary: Dict[str, Any],
    artifacts: Dict[str, Any],
) -> str:
    if not plan_summary["exists"]:
        return "Run init_project.py <dir> --lock-raw, then start MM Step 1."
    if not _is_gate1_ready(plan_summary, artifacts):
        return "Finish MM Step 1 (verify 00_plan.md Sec. 0 rules, Traceability, Derivation Spine, raw seal & 01_log.md) -> Gate M."
    if not artifacts["clean_files"] or not artifacts["metric_jsons"] or artifacts["invalid_metric_jsons"]:
        return "Run MM Step 2 (reproducible cleaning + end-to-end Q1->Qn Baseline) -> Gate P1."
    if not artifacts["paired_figs"] or not artifacts["metrics_sync_fresh"]:
        return "Run MM Step 3 (upgrades, sweeps, sync_metrics.py & paired PDF/PNG visuals) -> Gate P2."
    gate_r = next(
        (v for k, v in plan_summary["gates"].items() if "gate r" in k.lower() or "step 4" in k.lower()),
        "PENDING",
    )
    if gate_r not in {"PASS", "DONE", "VERIFIED"}:
        return "Run MM Step 4 ([F] zero-reference Pre-Writing Technical & Math Audit) -> Gate R."
    if not artifacts["pdf_paths"] or not artifacts["pdf_fresh_vs_metrics"]:
        return "Run MM Step 5 (fresh session loading ONLY writing.md -> build fresh PDF) -> Gate W-Draft."
    if plan_summary["traceability_pending"] > 0:
        return "Run MM Step 6 (fresh read-only Flagship loading ONLY audit.md -> seal PDF & Support ZIP) -> Gate W-Audit."
    return handoff_meta.get("next_trigger") or "All deliverables present; verify final seal or run MM Compound."


def _infer_step_and_role(
    plan_summary: Dict[str, Any],
    artifacts: Dict[str, Any],
) -> Tuple[str, str, str, str]:
    """Return (current_step, next_role, active_task_1liner, next_trigger_1liner) from disk truth."""
    if not _is_gate1_ready(plan_summary, artifacts):
        return (
            "MM Step 1",
            "[F] Flagship (Track Choice, EDA & Formulation -> Gate M)",
            "Verify 00_plan.md Sec. 0 rules & Traceability, lock Math Derivation Spine & Raw Seal, log DOIs in 01_log.md.",
            "使用 math-modeling-frontier 执行 MM Step 1",
        )
    if not artifacts["clean_files"] or not artifacts["metric_jsons"] or artifacts["invalid_metric_jsons"]:
        return (
            "MM Step 2",
            "[W] Workhorse (Cleaning & End-to-End Baseline -> Gate P1)",
            "Build reproducible 01_data/clean/, full Q1->Qn baseline in 02_src/, and independent raw-input verify.py.",
            "使用 math-modeling-frontier 执行 MM Step 2",
        )
    if not artifacts["paired_figs"] or not artifacts["metrics_sync_fresh"]:
        return (
            "MM Step 3",
            "[W] Workhorse (Wave Upgrades, Validation & Visuals -> Gate P2)",
            "Run Wave 1/2 sweeps, sync_metrics.py, and export paired .pdf/.png figures via plot_style.py.",
            "使用 math-modeling-frontier 执行 MM Step 3",
        )
    gate_r = next(
        (v for k, v in plan_summary["gates"].items() if "gate r" in k.lower() or "step 4" in k.lower()),
        "PENDING",
    )
    if gate_r not in {"PASS", "DONE", "VERIFIED"}:
        return (
            "MM Step 4",
            "[F] Flagship (Pre-Writing 3-Lens Technical & Math Audit -> Gate R)",
            "Audit Prompt/Rules coverage, first-principles math & parameter provenance, and statistical/code fidelity.",
            "使用 math-modeling-frontier 执行 MM Step 4",
        )
    if not artifacts["pdf_paths"] or not artifacts["pdf_fresh_vs_metrics"]:
        return (
            "MM Step 5",
            "[W/F] Drafter (Isolated Paper Drafting -> Gate W-Draft)",
            "Load ONLY writing.md; write 4-beat Abstract last, derivation-rich body, lean appendix, and fresh PDF.",
            "使用 math-modeling-frontier 执行 MM Step 5",
        )
    if plan_summary["traceability_pending"] > 0:
        return (
            "MM Step 6",
            "[F] Flagship (Independent Read-Only Red-Team Audit -> Gate W-Audit)",
            "Load ONLY audit.md; run audit_paper.py + --gate 6, inspect rendered PNG pages, and seal PDF + Support ZIP.",
            "使用 math-modeling-frontier 执行 MM Step 6",
        )
    return (
        "MM Step 6 (Sealed)",
        "[F] Flagship (Submission Sealed / Optional Compound)",
        "Verify final submission upload package or run MM Compound to distill reusable contest lessons.",
        "使用 math-modeling-frontier 执行 MM Compound",
    )


def _extract_markdown_bullets(text: str, heading_prefix: str, max_items: int = 5) -> List[str]:
    bullets: List[str] = []
    in_sec = False
    for ln in text.splitlines():
        s = ln.strip()
        if s.lower().startswith(heading_prefix.lower()):
            in_sec = True
            continue
        if in_sec and s.startswith("## "):
            break
        if in_sec and s.startswith(("- ", "* ")):
            bullets.append(s)
            if len(bullets) >= max_items:
                break
    return bullets


def refresh_handoff_file(
    root: Path,
    handoff_meta: Dict[str, Any],
    plan_summary: Dict[str, Any],
    artifacts: Dict[str, Any],
) -> Tuple[Path, List[str]]:
    """Deterministically rebuild handoff.md (<=80 lines, pointer-only) from disk truth while preserving notes."""
    handoff_path = root / "handoff.md"
    old_text = handoff_path.read_text(encoding="utf-8-sig", errors="replace") if handoff_path.is_file() else ""
    ptr_rx = re.compile(
        r"`((?:00_problem|01_data|02_src|03_outputs|04_paper)/[^`\s*<>]+|"
        r"(?:00_plan|01_log|README)\.md|requirements\.txt|(?:作品说明单|AI协作记录)[^`\s*<>]*\.md)`"
    )

    def _sanitize_dead_ptrs(line_str: str) -> str:
        return ptr_rx.sub(
            lambda m: m.group(0) if (root / m.group(1).strip()).exists() else m.group(1).strip(),
            line_str,
        )

    old_facts = [_sanitize_dead_ptrs(b) for b in _extract_markdown_bullets(old_text, "## Verified Headline Facts", max_items=6)]
    old_blockers = [_sanitize_dead_ptrs(b) for b in _extract_markdown_bullets(old_text, "## Open Blockers", max_items=3)]

    step_str, role_str, task_str, trig_str = _infer_step_and_role(plan_summary, artifacts)
    deadline_str = handoff_meta.get("deadline_guard") or "NO"
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    ptrs: List[str] = ["- Canonical plan & rules: `00_plan.md`"]
    if (root / "01_log.md").exists():
        ptrs.append("- Cold archival log: `01_log.md`")
    for jf in artifacts["metric_jsons"][:4]:
        ptrs.append(f"- Metric JSON: `03_outputs/metrics/{jf}`")
    for pf in artifacts["paired_figs"][:4]:
        ptrs.append(f"- Paired figure: `03_outputs/figs/{pf}.png`")
    for pdf_rel in artifacts["pdf_files"][:2]:
        ptrs.append(f"- Compiled PDF: `{pdf_rel}`")

    auto_fact = (
        f"- Disk truth ({now_str}): Sec.0={'PASS' if plan_summary['sec0_ok'] else 'PENDING'}, "
        f"Traceability={plan_summary['traceability_done']}/{plan_summary['traceability_total']} done, "
        f"metrics={len(artifacts['metric_jsons'])} json, figs={len(artifacts['paired_figs'])} paired."
    )
    facts = [auto_fact] + [b for b in old_facts if not b.startswith("- Disk truth (")][:4]
    blockers = old_blockers or ["- None recorded."]

    lines = [
        "# handoff.md — HOT Relay Packet (OVERWRITE every switch | HARD CAP <= 80 lines)",
        "",
        f"- **Updated**: {now_str}",
        f"- **Current Step**: `{step_str}`",
        f"- **Next Role**: `{role_str}`",
        f"- **Deadline Guard (<8h)?**: `{deadline_str}`",
        "",
        "## Active Task (Next Turn Only)",
        f"1. {task_str}",
        "",
        "## File Pointers (Read On Demand — Never Paste Raw Data Here)",
        *ptrs,
        "",
        "## Verified Headline Facts",
        *facts,
        "",
        "## Open Blockers / Do-Not-Repeat (Max 3 Items)",
        *blockers,
        "",
        "## Next Session Trigger (Copy 1 Line Into Next Model)",
        f"`{trig_str}`",
        "",
    ]
    handoff_path.write_text("\n".join(lines), encoding="utf-8")
    h_fails, _ = ap.validate_handoff(handoff_path, project_root=root, max_lines=80)
    return handoff_path, h_fails


def build_compound_digest(
    root: Path,
    handoff_meta: Dict[str, Any],
    plan_summary: Dict[str, Any],
    artifacts: Dict[str, Any],
) -> str:
    """Extract pivots, reusable lessons, and gate stats into a structured post-contest Compound note."""
    log_path = root / "01_log.md"
    handoff_path = root / "handoff.md"
    pivots: List[str] = []
    lessons: List[str] = []

    if log_path.is_file():
        sec = ""
        for raw_ln in log_path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            s = raw_ln.strip()
            if s.startswith("## "):
                sec = s
                continue
            if not s.startswith("|") or re.match(r"^\|\s*:?---", s) or re.match(r"^\|\s*-\s*\|", s):
                continue
            if s.lower().startswith("| timestamp"):
                continue
            if "3." in sec or "pivot" in sec.lower():
                pivots.append(s)
            elif "4." in sec or "lesson" in sec.lower() or "compound" in sec.lower():
                lessons.append(s)

    do_not_repeat = (
        _extract_markdown_bullets(handoff_path.read_text(encoding="utf-8-sig", errors="replace"), "## Open Blockers", 5)
        if handoff_path.is_file()
        else []
    )
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    out_lines = [
        "# Post-Contest Compound Retrospective (`MM Compound`)",
        "",
        f"- **Generated**: {now_str}",
        f"- **Traceability Completion**: {plan_summary['traceability_done']}/{plan_summary['traceability_total']} verified",
        f"- **Final Artifacts**: {len(artifacts['metric_jsons'])} metric JSON(s), {len(artifacts['paired_figs'])} paired figure(s), {len(artifacts['pdf_files'])} PDF(s)",
        "",
        "## 1. Recorded 3-Strike Pivots & Approximations (`01_log.md` Sec. 3)",
    ]
    if pivots:
        out_lines.extend([
            "| Timestamp | Sub-Problem | Root Cause | Attempts (#1-#3) | Pivot (`L2`/`L3`) | Positive Paper Framing |",
            "| :--- | :--- | :--- | :--- | :--- | :--- |",
            *pivots,
        ])
    else:
        out_lines.append("- No 3-strike circuit-breaker pivots recorded.")

    out_lines.extend(["", "## 2. Reusable Engineering & Modeling Lessons (`01_log.md` Sec. 4)"])
    if lessons:
        out_lines.extend([
            "| Timestamp | Failure Mode / Trigger | Root Cause | Preventive Rule (`Do-Not-Repeat`) |",
            "| :--- | :--- | :--- | :--- |",
            *lessons,
        ])
    else:
        out_lines.append("- No reusable lesson rows recorded yet.")

    out_lines.extend(["", "## 3. Active Do-Not-Repeat Guardrails (`handoff.md`)"])
    out_lines.extend(do_not_repeat or ["- None."])
    out_lines.append("")
    return "\n".join(out_lines)


def _resolve_override_path(root: Path, raw_arg: Optional[str]) -> Optional[Path]:
    if not raw_arg:
        return None
    p = Path(raw_arg)
    if p.is_absolute() or p.exists():
        return p.resolve()
    return (root / p).resolve()


def main() -> int:
    _ensure_utf8_stdio()
    parser = argparse.ArgumentParser(
        description="Zero-token O(1) session recovery dashboard and goal-backward Gate 1-6 verifier."
    )
    parser.add_argument("project_dir", nargs="?", default=".", help="Project root directory (default: .)")
    parser.add_argument(
        "--gate",
        type=int,
        choices=[1, 2, 3, 4, 5, 6],
        default=None,
        help="Run deterministic goal-backward gate verification for exiting MM Step N (1..6)",
    )
    parser.add_argument("--paper", type=str, default=None, help="Optional explicit manuscript .tex/.md path")
    parser.add_argument("--pdf", type=str, default=None, help="Optional explicit compiled .pdf path")
    parser.add_argument(
        "--strict-git",
        action="store_true",
        help="Treat uncommitted working-tree changes as a blocking gate failure",
    )
    parser.add_argument(
        "--refresh-handoff",
        action="store_true",
        help="Deterministically repair/refresh handoff.md (<=80 lines, verified pointers) from disk truth",
    )
    parser.add_argument(
        "--compound",
        action="store_true",
        help="Generate a structured MM Compound post-contest retrospective digest from 01_log.md & 00_plan.md",
    )
    parser.add_argument(
        "--compound-out",
        type=str,
        default=None,
        help="Optional output markdown path for --compound (e.g. 03_outputs/_compound_retrospective.md)",
    )
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON status report")
    args = parser.parse_args()

    root = Path(args.project_dir).resolve()
    if not root.is_dir():
        print(f"[ERROR] Project directory not found: {root}")
        return 2

    handoff_meta = _parse_handoff_meta(root / "handoff.md")
    plan_summary = _parse_plan_summary(root / "00_plan.md", root)
    git_info = _inspect_git(root)
    artifacts = _inspect_artifacts(
        root,
        paper_override=_resolve_override_path(root, args.paper),
        pdf_override=_resolve_override_path(root, args.pdf),
    )

    if args.refresh_handoff:
        refreshed_path, refresh_fails = refresh_handoff_file(root, handoff_meta, plan_summary, artifacts)
        handoff_meta = _parse_handoff_meta(refreshed_path)
        if not args.json:
            print(f"[HANDOFF REFRESHED] {refreshed_path} ({handoff_meta['lines']}/80 lines)")
        if refresh_fails:
            for rf in refresh_fails:
                print(f"[ERROR] {rf}")
            return 2

    compound_digest: Optional[str] = None
    if args.compound:
        compound_digest = build_compound_digest(root, handoff_meta, plan_summary, artifacts)
        if args.compound_out:
            out_p = Path(args.compound_out)
            if not out_p.is_absolute():
                out_p = (root / out_p).resolve()
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(compound_digest, encoding="utf-8")
            if not args.json:
                print(f"[COMPOUND SAVED] {out_p}")
        elif not args.json:
            print(compound_digest)
            if args.gate is None:
                return 0

    next_action = _infer_next_action(handoff_meta, plan_summary, artifacts)

    gate_fails: List[str] = []
    gate_warns: List[str] = []
    if args.gate is not None:
        gate_fails, gate_warns = _evaluate_gate(
            args.gate,
            root,
            handoff_meta,
            plan_summary,
            artifacts,
            git_info,
            strict_git=args.strict_git,
        )

    serializable_artifacts = {
        k: v for k, v in artifacts.items() if k not in {"manuscript_paths", "pdf_paths", "paper_override"}
    }
    payload: Dict[str, Any] = {
        "project_root": str(root),
        "handoff": handoff_meta,
        "plan": plan_summary,
        "git": git_info,
        "artifacts": serializable_artifacts,
        "recommended_next_action": next_action,
        "gate_checked": args.gate,
        "gate_pass": (len(gate_fails) == 0) if args.gate is not None else None,
        "gate_fails": gate_fails,
        "gate_warnings": gate_warns,
        "compound_digest": compound_digest,
    }

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print("=" * 72)
        print("MATH MODELING FRONTIER — O(1) SESSION CATCHUP & GATE STATUS (v2.4)")
        print("=" * 72)
        print(
            f"Relay   : handoff.md={'OK' if handoff_meta['exists'] else 'MISSING'} "
            f"({handoff_meta['lines']}/80 lines) | Step={handoff_meta['current_step'] or 'N/A'} "
            f"| Next={handoff_meta['next_role'] or 'N/A'} | Deadline<8h={handoff_meta['deadline_guard'] or 'N/A'}"
        )
        print(
            f"Rules   : 00_plan.md Sec.0={'PASS' if plan_summary['sec0_ok'] else 'FAIL'} "
            f"| Traceability={plan_summary['traceability_done']}/{plan_summary['traceability_total']} done "
            f"({plan_summary['traceability_pending']} pending) | RawSeal={'PASS' if artifacts['raw_ok'] else 'FAIL'}"
        )
        sync_label = "NONE" if not artifacts["has_sync_output"] else ("FRESH" if artifacts["metrics_sync_fresh"] else "STALE")
        print(
            f"Outputs : clean={len(artifacts['clean_files'])} | src={len(artifacts['src_scripts'])} "
            f"(verifiers={len(artifacts['verifier_scripts'])}) | metrics={len(artifacts['metric_jsons'])} json, "
            f"{len(artifacts['metric_csvs'])} csv (sync={sync_label}) "
            f"| figs={len(artifacts['paired_figs'])} paired"
        )
        print(
            f"Paper   : src={len(artifacts['manuscript_files'])} | pdf={len(artifacts['pdf_files'])} "
            f"(vs_metrics={'FRESH' if artifacts['pdf_fresh_vs_metrics'] else 'STALE'})"
        )
        if git_info["is_repo"]:
            head = git_info["recent_commits"][0] if git_info["recent_commits"] else "no commits yet"
            print(f"Git     : dirty={len(git_info['dirty_files'])} | HEAD={head}")
            for df in git_info["dirty_files"][:6]:
                print(f"          {df}")
        if plan_summary["missing_expected_metrics"]:
            print(f"Missing : {', '.join(plan_summary['missing_expected_metrics'][:6])}")
        print(f"Next    : {next_action}")

        if args.gate is not None:
            print("-" * 72)
            print(f"[GOAL-BACKWARD GATE CHECK: MM Step {args.gate}]")
            for w in gate_warns:
                print(f"  [WARN] {w}")
            if not gate_fails:
                print(f"  -> GATE {args.gate} PASS (disk artifacts verified)")
            else:
                for f in gate_fails:
                    print(f"  [BLOCK] {f}")
                print(f"  -> GATE {args.gate} FAIL ({len(gate_fails)} blocking item(s))")
        print("=" * 72)

    if args.gate is not None and gate_fails:
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
