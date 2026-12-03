# -*- mode: python ; coding: utf-8 -*-
"""Cross-OS PyInstaller spec for Craft2Exile's standalone backend sidecar (`craft2exile-server`).

Bundles:
- Python interpreter + craft2exile + pydantic + networkx + requests + sqlite3
- Prebuilt SQLite + FTS5 database (`data/craft2exile.db`) + `data/Atlas.json`
- Seed verified build reports (`exports/benchmark`)
- Unmodified `vendor/PathOfBuilding-PoE2/src` & `runtime/lua` Lua modules
- Native `luajit` / `luajit.exe` interpreter + shared library (`libluajit-5.1*` / `lua51.dll`)
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent

datas: list[tuple[str, str]] = [
    (str(ROOT / "data" / "craft2exile.db"), "data"),
    (str(ROOT / "craft2exile" / "pob" / "bootstrap.lua"), "craft2exile/pob"),
    (str(ROOT / "craft2exile" / "pob" / "bridge.lua"), "craft2exile/pob"),
]

atlas_json = ROOT / "data" / "Atlas.json"
if atlas_json.is_file():
    datas.append((str(atlas_json), "data"))

# Bundle seed benchmark reports so the standalone workbench opens populated out of the box
bench_dir = ROOT / "exports" / "benchmark"
if bench_dir.is_dir():
    datas.append((str(bench_dir), "exports/benchmark"))

# Bundle PathOfBuilding-PoE2 Lua source & runtime (excluding .git / tests / images bloat)
pob_root = ROOT / "vendor" / "PathOfBuilding-PoE2"
pob_runtime_lua = pob_root / "runtime" / "lua"
if pob_runtime_lua.is_dir():
    datas.append((str(pob_runtime_lua), "vendor/PathOfBuilding-PoE2/runtime/lua"))

pob_src = pob_root / "src"
for entry in sorted(pob_src.iterdir()):
    if entry.name.startswith(".") or entry.name in {"TreeData"}:
        continue
    if entry.is_file() and entry.suffix in {".lua", ".txt", ".json"}:
        datas.append((str(entry), "vendor/PathOfBuilding-PoE2/src"))
    elif entry.is_dir() and entry.name in {"Classes", "Data", "Modules"}:
        datas.append((str(entry), f"vendor/PathOfBuilding-PoE2/src/{entry.name}"))

# Only include the active 0_5 tree lua/json data (skipping legacy 0_1..0_4 & huge DDS sprite sheets!)
tree_05 = pob_src / "TreeData" / "0_5"
if tree_05.is_dir():
    for f in sorted(tree_05.iterdir()):
        if f.is_file() and f.suffix in {".lua", ".json", ".txt"}:
            datas.append((str(f), "vendor/PathOfBuilding-PoE2/src/TreeData/0_5"))
tree_root_files = pob_src / "TreeData"
if tree_root_files.is_dir():
    for f in sorted(tree_root_files.iterdir()):
        if f.is_file() and f.suffix in {".lua", ".json"}:
            datas.append((str(f), "vendor/PathOfBuilding-PoE2/src/TreeData"))

# Locate native LuaJIT binary + shared libraries for Windows, macOS, or Linux
binaries: list[tuple[str, str]] = []
luajit_Override = os.environ.get("CRAFT2EXILE_PACKAGE_LUAJIT")
luajit_path = Path(luajit_Override) if luajit_Override else None
if luajit_path is None or not luajit_path.is_file():
    found = shutil.which("luajit.exe" if os.name == "nt" else "luajit")
    if found:
        luajit_path = Path(found).resolve()

if luajit_path and luajit_path.is_file():
    binaries.append((str(luajit_path), "bin"))
    if sys.platform.startswith("linux"):
        try:
            ldd_out = subprocess.check_output(["ldd", str(luajit_path)], text=True)
            for line in ldd_out.splitlines():
                if "libluajit" in line and "=>" in line:
                    rhs = line.split("=>", 1)[1].strip().split()[0]
                    if Path(rhs).is_file():
                        binaries.append((str(Path(rhs).resolve()), "lib"))
        except Exception:
            pass
    elif sys.platform == "darwin":
        try:
            otool_out = subprocess.check_output(["otool", "-L", str(luajit_path)], text=True)
            for line in otool_out.splitlines()[1:]:
                dep = line.strip().split()[0]
                if "luajit" in dep and Path(dep).is_file():
                    binaries.append((str(Path(dep).resolve()), "lib"))
        except Exception:
            pass
    elif os.name == "nt":
        for dll in luajit_path.parent.glob("lua*.dll"):
            binaries.append((str(dll.resolve()), "bin"))

hiddenimports = [
    "craft2exile",
    "craft2exile.schemas",
    "craft2exile.server",
    "craft2exile.ingest.db",
    "craft2exile.ingest.manifest",
    "craft2exile.pob.client",
    "craft2exile.pob.xml_builder",
    "craft2exile.solver.tree_solver",
    "craft2exile.solver.item_validator",
    "craft2exile.solver.gem_validator",
    "craft2exile.solver.poe1_guard",
    "craft2exile.solver.validator",
    "craft2exile.crafting.solver",
    "craft2exile.crafting.monte_carlo",
    "craft2exile.planner.planner",
    "craft2exile.planner.conflict_audit",
    "craft2exile.planner.exporter",
    "craft2exile.llm.config",
    "craft2exile.llm.tools",
    "craft2exile.llm.agent",
]

a = Analysis(
    [str(ROOT / "packaging" / "server_entry.py")],
    pathex=[str(ROOT)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["matplotlib", "scipy", "pandas", "numpy", "tkinter", "IPython", "jupyter", "pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="craft2exile-server",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="craft2exile-server",
)
