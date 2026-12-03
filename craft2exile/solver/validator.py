"""Unified Craft2Exile build legality and PoB2 round-trip verification gate."""

from __future__ import annotations

from typing import Any

from craft2exile.schemas import BuildSpec, PobEvalResult, ValidationViolation
from craft2exile.solver.gem_validator import validate_gems
from craft2exile.solver.item_validator import validate_items
from craft2exile.solver.poe1_guard import check_poe1_leakage
from craft2exile.solver.tree_solver import PassiveTreeSolver


def validate_build(
    spec: BuildSpec,
    db: Any,
    tree_solver: PassiveTreeSolver,
    eval_result: PobEvalResult | None = None,
    round_trip_drift_pct: float | None = None,
    extra_texts: list[str] | None = None,
) -> list[ValidationViolation]:
    """Run all symbolic legality checks and optional PoB2 round-trip drift gate."""
    violations: list[ValidationViolation] = []
    violations.extend(check_poe1_leakage(spec, extra_texts=extra_texts))
    violations.extend(
        tree_solver.validate_allocation(
            spec.passives, level=spec.level, atlas_profile=spec.atlas_profile
        )
    )
    violations.extend(validate_items(spec, db))
    violations.extend(validate_gems(spec, db, eval_result=eval_result))

    if round_trip_drift_pct is not None and round_trip_drift_pct > 1e-4:
        violations.append(
            ValidationViolation(
                category="stat_drift",
                severity="error",
                message=(
                    f"Round-trip PoB2 import stat drift {round_trip_drift_pct:.4f}% "
                    "exceeds strict 0.0% tolerance."
                ),
            )
        )
    return violations
