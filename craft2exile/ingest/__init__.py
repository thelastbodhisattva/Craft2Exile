"""Patch-driven PoE 2 ground-truth ingestion and query layer for Craft2Exile."""

from __future__ import annotations

from typing import Any

__all__ = ["Craft2ExileDB", "ManifestStatus", "check_manifest"]


def __getattr__(name: str) -> Any:
    if name == "Craft2ExileDB":
        from craft2exile.ingest.db import Craft2ExileDB

        return Craft2ExileDB
    if name in ("ManifestStatus", "check_manifest"):
        from craft2exile.ingest import manifest

        return getattr(manifest, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
