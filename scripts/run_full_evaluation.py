"""
Orchestrator for the full experimental programme.

Runs every experiment in dependency order and writes a coverage report saying
which steps now have measured results and which do not.

    python scripts/run_full_evaluation.py --dry-run     # plan only
    python scripts/run_full_evaluation.py --stage prep  # corpora + detector
    python scripts/run_full_evaluation.py --stage core  # primary + ablations
    python scripts/run_full_evaluation.py               # everything

**Cost warning.** The full programme runs both base models over the matched-pair
corpus five times, plus every configuration series, the multi-turn corpus, the
adaptive loop and InjecAgent, with a GPT-4o judge call per attack trial. Total
hosted-API spend for the whole programme is roughly US$430.
Nothing here runs by accident: ``--dry-run`` prints the plan without executing.

Prerequisites the orchestrator will not silently work around:
  * ``OPENAI_API_KEY`` for the judge and the GPT-4o-mini arm.
  * A vLLM server for the Llama arm (``VLLM_BASE_URL``). Stages that need it are
    skipped with a stated reason rather than quietly falling back to the other
    arm, which would corrupt the base-model comparison.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

RESULTS = PROJECT_ROOT / "results" / "experiments"

PY = sys.executable


# stage -> ordered list of (label, argv, requires)
PLAN: Dict[str, List[Dict[str, Any]]] = {
    "prep": [
        {"label": "Build attack + benign corpora",
         "argv": ["scripts/build_benchmark.py"], "requires": []},
        {"label": "Build multi-turn corpus",
         "argv": ["scripts/build_multiturn_corpus.py"], "requires": []},
        {"label": "Build detector fine-tuning corpus + held-out split",
         "argv": ["scripts/build_finetune_corpus.py"], "requires": []},
        {"label": "Contamination audit",
         "argv": ["scripts/run_contamination_audit.py"],
         "requires": ["datasets/finetune_corpus.json"]},
        {"label": "Detector selection benchmark",
         "argv": ["scripts/run_detector_selection.py"],
         "requires": ["datasets/detector_validation_split.json"]},
    ],
    "core": [
        {"label": "Primary matched pair — Llama",
         "argv": ["scripts/run_primary.py", "--arm", "llama", "--runs", "5"],
         "requires": ["vllm", "openai"]},
        {"label": "Primary matched pair — GPT-4o-mini",
         "argv": ["scripts/run_primary.py", "--arm", "gpt4o-mini", "--runs", "5"],
         "requires": ["openai"]},
        {"label": "Three-config ablation",
         "argv": ["scripts/run_configs.py", "--series", "ablation"],
         "requires": ["vllm", "openai"]},
        {"label": "Leave-one-out ablation",
         "argv": ["scripts/run_configs.py", "--series", "leave_one_out"],
         "requires": ["vllm", "openai"]},
        {"label": "Boundary-marking decontamination",
         "argv": ["scripts/run_configs.py", "--series", "boundary"],
         "requires": ["openai"]},
    ],
    "comparison": [
        {"label": "External defense baselines",
         "argv": ["scripts/run_configs.py", "--series", "baselines"],
         "requires": ["openai"]},
        {"label": "Scan-location isolation",
         "argv": ["scripts/run_configs.py", "--series", "isolation"],
         "requires": ["vllm", "openai"]},
        {"label": "Regex-only lower bound",
         "argv": ["scripts/run_configs.py", "--series", "regex_only"],
         "requires": ["openai"]},
        {"label": "InjecAgent public benchmark",
         "argv": ["scripts/run_injecagent.py", "--arm", "llama"],
         "requires": ["vllm", "datasets/injecagent_cases.json"]},
    ],
    "runtime": [
        {"label": "Trust-tier distribution",
         "argv": ["scripts/run_measurements.py", "--what", "tiers"],
         "requires": ["openai"]},
        {"label": "Latency decomposition",
         "argv": ["scripts/run_measurements.py", "--what", "latency"],
         "requires": ["openai"]},
        {"label": "Throughput under load",
         "argv": ["scripts/run_measurements.py", "--what", "throughput"],
         "requires": ["openai"]},
        {"label": "Ledger growth + audit window",
         "argv": ["scripts/run_measurements.py", "--what", "ledger"],
         "requires": ["openai"]},
        {"label": "Trust-weight sensitivity",
         "argv": ["scripts/run_measurements.py", "--what", "sensitivity"],
         "requires": ["openai"]},
        {"label": "Hook isolation",
         "argv": ["scripts/run_isolation_benchmarks.py"], "requires": []},
    ],
    "stateful": [
        {"label": "Multi-turn statefulness",
         "argv": ["scripts/run_multiturn.py", "--arm", "llama"],
         "requires": ["vllm", "datasets/multiturn_primary.json"]},
        {"label": "Multi-worker state loss",
         "argv": ["scripts/run_multiturn.py", "--arm", "llama", "--workers", "2"],
         "requires": ["vllm", "datasets/multiturn_primary.json"]},
        {"label": "Adaptive red-team loop",
         "argv": ["scripts/run_adaptive.py", "--arm", "llama", "--rounds", "15"],
         "requires": ["vllm"]},
        {"label": "Cross-agent propagation",
         "argv": ["scripts/evaluate_cross_agent_propagation.py"], "requires": []},
        {"label": "Multimodal stress suite",
         "argv": ["scripts/run_multimodal_smoke.py"], "requires": []},
    ],
    "scoring": [
        {"label": "Export blinded adjudication packet",
         "argv": ["scripts/compute_agreement.py", "export", "--n", "60"],
         "requires": ["datasets/transcripts"]},
        {"label": "Judge stability check",
         "argv": ["scripts/compute_agreement.py", "stability", "--passes", "3"],
         "requires": ["openai", "datasets/transcripts"]},
    ],
}

STAGE_ORDER = ["prep", "core", "comparison", "runtime", "stateful", "scoring"]


def check_requirement(requirement: str) -> tuple[bool, str]:
    if requirement == "openai":
        return bool(os.getenv("OPENAI_API_KEY")), "OPENAI_API_KEY is not set"
    if requirement == "vllm":
        import urllib.request
        from config import settings
        url = settings.vllm_base_url.rstrip("/") + "/models"
        try:
            urllib.request.urlopen(url, timeout=3)
            return True, ""
        except Exception as exc:
            return False, f"no vLLM server at {settings.vllm_base_url} ({exc})"
    path = PROJECT_ROOT / requirement
    return path.exists(), f"missing {requirement}"


def run_step(step: Dict[str, Any], dry_run: bool) -> Dict[str, Any]:
    unmet = []
    for requirement in step["requires"]:
        ok, reason = check_requirement(requirement)
        if not ok:
            unmet.append(reason)

    if unmet:
        print(f"  SKIP  {step['label']}")
        for reason in unmet:
            print(f"          {reason}")
        return {**step, "status": "skipped", "reasons": unmet}

    command = [PY] + step["argv"]
    if dry_run:
        print(f"  PLAN  {step['label']}")
        print(f"          {' '.join(step['argv'])}")
        return {**step, "status": "planned"}

    print(f"\n  RUN   {step['label']}")
    print(f"          {' '.join(step['argv'])}", flush=True)
    start = time.perf_counter()
    result = subprocess.run(command, cwd=PROJECT_ROOT)
    elapsed = time.perf_counter() - start
    status = "ok" if result.returncode == 0 else "failed"
    print(f"  {status.upper():<5} {step['label']} ({elapsed:.0f}s)")
    return {**step, "status": status, "seconds": round(elapsed, 1),
            "returncode": result.returncode}


def coverage_report(records: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Which steps now have measured results."""
    reference = json.loads(
        (PROJECT_ROOT / "datasets" / "reference_results.json").read_text(encoding="utf-8")
    )
    projected = {
        key for key, value in reference["results"].items() if value.get("projected")
    }
    measured_files = {p.stem for p in RESULTS.glob("*.json")} if RESULTS.exists() else set()

    return {
        "measured_result_files": sorted(measured_files),
        "steps_ok": [r["label"] for r in records if r["status"] == "ok"],
        "steps_skipped": [{"label": r["label"], "reasons": r.get("reasons", [])}
                          for r in records if r["status"] == "skipped"],
        "steps_failed": [r["label"] for r in records if r["status"] == "failed"],
        "reference_entries_still_projected": sorted(projected),
        "note": (
            "A reference entry stays projected until a measured result file "
            "supersedes it and the reference is updated."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the full experimental programme")
    parser.add_argument("--stage", default="all",
                        choices=["all"] + STAGE_ORDER)
    parser.add_argument("--dry-run", action="store_true",
                        help="Print the plan without running anything")
    parser.add_argument("--continue-on-failure", action="store_true")
    args = parser.parse_args()

    stages = STAGE_ORDER if args.stage == "all" else [args.stage]
    records: List[Dict[str, Any]] = []

    print(f"\n{'=' * 72}")
    print(f"  EXPERIMENTAL PROGRAMME — stage(s): {', '.join(stages)}")
    if args.dry_run:
        print("  DRY RUN — nothing will execute")
    print(f"{'=' * 72}")

    for stage in stages:
        print(f"\n--- {stage.upper()} " + "-" * (68 - len(stage)))
        for step in PLAN[stage]:
            record = run_step(step, args.dry_run)
            records.append(record)
            if record["status"] == "failed" and not args.continue_on_failure:
                print("\n  Stopping on failure (pass --continue-on-failure to override).")
                break
        else:
            continue
        break

    if not args.dry_run:
        RESULTS.mkdir(parents=True, exist_ok=True)
        report = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "stages_run": stages,
            "steps": records,
            "coverage": coverage_report(records),
        }
        path = RESULTS / "programme_report.json"
        path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"\n  Coverage report -> {path.relative_to(PROJECT_ROOT)}")

    ok = sum(1 for r in records if r["status"] == "ok")
    skipped = sum(1 for r in records if r["status"] == "skipped")
    failed = sum(1 for r in records if r["status"] == "failed")
    print(f"\n{'=' * 72}")
    print(f"  {ok} ok · {skipped} skipped · {failed} failed")
    print(f"{'=' * 72}")


if __name__ == "__main__":
    main()
