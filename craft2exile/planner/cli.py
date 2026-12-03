"""Command-line interface for Craft2Exile theorycrafting, export, and Pareto branching."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from craft2exile.ingest.db import Craft2ExileDB
from craft2exile.llm.agent import Craft2ExileLLMAgent
from craft2exile.planner.exporter import export_verified_build
from craft2exile.planner.planner import Craft2ExilePlanner
from craft2exile.pob.client import Pob2Client
from craft2exile.schemas import RejectionCritique


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="craft2exile",
        description="Craft2Exile: Neuro-symbolic Path of Exile 2 theorycrafting engine",
    )
    parser.add_argument("prompt", help="Build idea prompt (e.g., 'Mercenary stat-stacking with Quarterstaff')")
    parser.add_argument("--export-dir", type=Path, default=None, help="Directory for Scenario 1 verified exports")
    parser.add_argument(
        "--reject",
        choices=[
            "too_squishy",
            "low_dps",
            "too_expensive_gear",
            "spirit_tight",
            "different_skill",
            "different_ascendancy",
            "different_scaling",
            "general_alternative",
        ],
        default=None,
        help="Simulate Scenario 2 rejection critique and generate a distinct Pareto alternative",
    )
    parser.add_argument(
        "--llm",
        action=argparse.BooleanOptionalAction,
        default=False,
        help="Use live OpenAI-compatible LLM tool-calling agent (--no-llm for deterministic planner)",
    )
    parser.add_argument("--json", action="store_true", help="Emit full JSON report to stdout")
    args = parser.parse_args()

    with Craft2ExileDB() as db, Pob2Client() as pob:
        run_meta = None
        if args.llm:
            agent = Craft2ExileLLMAgent(db, pob)
            run = agent.run_prompt(args.prompt)
            if args.reject:
                run = agent.run_critique(
                    args.prompt, run.report, RejectionCritique(reason_code=args.reject)
                )
            report = run.report
            run_meta = run
        else:
            planner = Craft2ExilePlanner(db, pob)
            report = planner.recommend(args.prompt)
            if args.reject:
                report = planner.branch_alternative(
                    args.prompt, report, RejectionCritique(reason_code=args.reject)
                )

        if args.export_dir:
            paths = export_verified_build(report, args.export_dir)
            if not args.json:
                print("Exported:", json.dumps(paths, indent=2))

        if args.json:
            print(json.dumps(report.model_dump(), indent=2))
        else:
            e = report.eval_result
            print(f"=== {report.spec.title} (Patch {report.spec.patch_version}) ===")
            if run_meta is not None:
                print(
                    f"LLM: {run_meta.model} | Live: {run_meta.used_live_llm} | "
                    f"Tool Calls: {len(run_meta.tool_trace)}"
                )
            print(
                f"Verified: {report.passed_verification} | Drift: {report.max_stat_drift_pct:.4f}% | "
                f"Violations: {len(report.violations)}"
            )
            print(
                f"Pinnacle DPS: {e.combined_dps:,.1f} | Total EHP: {e.total_ehp:,.0f} | "
                f"Life/ES: {e.life:,.0f}/{e.energy_shield:,.0f} | Spirit: {e.spirit_unreserved:.0f}/{e.spirit_total:.0f}"
            )
            print(
                f"Attributes: STR {e.str_total:.0f}/{e.str_req:.0f} | "
                f"DEX {e.dex_total:.0f}/{e.dex_req:.0f} | INT {e.int_total:.0f}/{e.int_req:.0f}"
            )
            print("Synergies:", report.conflict_audit.synergies[:2])
            print("Conflicts:", report.conflict_audit.conflicts[:2])


if __name__ == "__main__":
    main()
