"""Run Craft2Exile's full verification benchmark and write summary JSON."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from craft2exile.ingest.db import Craft2ExileDB
from craft2exile.planner.exporter import export_verified_build
from craft2exile.planner.planner import Craft2ExilePlanner
from craft2exile.pob.client import Pob2Client
from craft2exile.schemas import RejectionCritique

BENCHMARK_CASES = [
    ("mercenary_stat_stack_qstaff", "Mercenary stat-stacking with Quarterstaff", "too_squishy"),
    ("monk_weapon_swap_qstaff", "Monk dual weapon swap Quarterstaff lightning build", "different_ascendancy"),
    ("witch_spirit_meta_caster", "Witch Spirit-heavy persistent buff spellcaster", "different_skill"),
    ("mercenary_lineage_bossing", "Mercenary Quarterstaff Lineage Support bossing build", "too_expensive_gear"),
]


async def main() -> None:
    records: list[dict] = []
    row_ids: list[str] = []
    export_root = Path("exports/benchmark")

    with Craft2ExileDB() as db, Pob2Client() as pob:
        planner = Craft2ExilePlanner(db, pob)

        for case_id, prompt, reject_reason in BENCHMARK_CASES:
            primary = planner.recommend(prompt)
            export_verified_build(primary, export_root / f"{case_id}_primary")

            e = primary.eval_result
            records.append(
                {
                    "case_id": f"{case_id}_primary",
                    "scenario": "Scenario 1 (Primary)",
                    "title": primary.spec.title,
                    "class_ascendancy": f"{primary.spec.passives.class_name} / {primary.spec.passives.ascendancy_name}",
                    "primary_skill": primary.spec.gem_groups[0].active_gem.name,
                    "passed": bool(primary.passed_verification),
                    "violation_count": len(primary.violations),
                    "max_drift_pct": float(primary.max_stat_drift_pct),
                    "combined_dps": round(float(e.combined_dps), 1),
                    "total_ehp": round(float(e.total_ehp), 1),
                    "life": round(float(e.life), 1),
                    "energy_shield": round(float(e.energy_shield), 1),
                    "spirit_unreserved": round(float(e.spirit_unreserved), 1),
                    "ablation_count": len(primary.conflict_audit.ablations),
                    "patch_version": primary.spec.patch_version,
                }
            )
            row_ids.append(f"{case_id}_primary")

            alt = planner.branch_alternative(
                prompt, primary, RejectionCritique(reason_code=reject_reason)  # type: ignore[arg-type]
            )
            export_verified_build(alt, export_root / f"{case_id}_scenario2")
            ea = alt.eval_result
            records.append(
                {
                    "case_id": f"{case_id}_scenario2",
                    "scenario": f"Scenario 2 ({reject_reason})",
                    "title": alt.spec.title,
                    "class_ascendancy": f"{alt.spec.passives.class_name} / {alt.spec.passives.ascendancy_name}",
                    "primary_skill": alt.spec.gem_groups[0].active_gem.name,
                    "passed": bool(alt.passed_verification),
                    "violation_count": len(alt.violations),
                    "max_drift_pct": float(alt.max_stat_drift_pct),
                    "combined_dps": round(float(ea.combined_dps), 1),
                    "total_ehp": round(float(ea.total_ehp), 1),
                    "life": round(float(ea.life), 1),
                    "energy_shield": round(float(ea.energy_shield), 1),
                    "spirit_unreserved": round(float(ea.spirit_unreserved), 1),
                    "ablation_count": len(alt.conflict_audit.ablations),
                    "patch_version": alt.spec.patch_version,
                }
            )
            row_ids.append(f"{case_id}_scenario2")

    export_root.mkdir(parents=True, exist_ok=True)
    summary_path = export_root / "summary.json"
    summary_path.write_text(json.dumps({"records": records}, indent=2), encoding="utf-8")
    print(f"Wrote {len(records)} verified benchmark records to {summary_path}")
    for r in records:
        print(
            f"  {r['case_id']:36s} | pass={r['passed']} | drift={r['max_drift_pct']:.4f}% | "
            f"DPS={r['combined_dps']:9,.1f} | EHP={r['total_ehp']:8,.1f} | Spirit={r['spirit_unreserved']:5.0f}"
        )


if __name__ == "__main__":
    asyncio.run(main())
