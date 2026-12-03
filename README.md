# Craft2Exile (`v0.3.0`)

Neuro-symbolic Path of Exile 2 theorycrafting and crafting engine backed by primary game data (`PathOfBuildingCommunity/PathOfBuilding-PoE2`, `repoe-fork/poe2`, `poe-tool-dev/dat-schema`), a persistent headless `PathOfBuilding-PoE2` LuaJIT calculation daemon, a deterministic Patch `0.5.5` Rare crafting probability solver, a structural zero-hallucination LLM tool-calling firewall, and a native Rust Zed `gpui` (`0.2.2`) GPU-accelerated desktop workbench.

See [`WORKFLOW.md`](WORKFLOW.md) for the full 7-stage runtime specification and [`CHANGELOG.md`](CHANGELOG.md) for Semantic Versioning release history.

## Standalone Zero-Prerequisite Desktop Builds (Windows, Linux, macOS)

Non-technical players do not need Python, Rust, Git, or LuaJIT installed. Prebuilt standalone bundles contain the native Zed `gpui` binary, a frozen `PyInstaller` backend sidecar, `luajit`, `PathOfBuilding-PoE2/src`, and `data/craft2exile.db`:

- **Linux (`x86_64`):** Download and run the single-file self-extracting executable directly:
  ```bash
  ./dist/Craft2Exile-0.3.0-linux-x86_64.bin
  ```
  (Or extract `dist/Craft2Exile-0.3.0-linux-x86_64.tar.gz` and launch `./Craft2Exile`.)
- **Windows (`x86_64`):** Extract `Craft2Exile-0.3.0-windows-x86_64.zip` and double-click `Craft2Exile.exe` (built via `pwsh packaging/build_windows.ps1` or `.github/workflows/release.yml`).
- **macOS (`arm64` & `x86_64`):** Open `Craft2Exile-0.3.0-macos-<arch>.dmg`, drag `Craft2Exile.app` to `/Applications`, and launch it (built via `bash packaging/build_macos.sh` or `.github/workflows/release.yml`).
- **In-App API Key Configuration:** Click **`API Settings`** in the top GPUI header bar to configure `Base URL`, `Model`, and `API Key` without editing `.env` files. Settings save to your OS user config path (`%APPDATA%\Craft2Exile\config.json` on Windows, `~/Library/Application Support/Craft2Exile/config.json` on macOS, `~/.config/craft2exile/config.json` on Linux).

To verify a standalone executable in a clean-room environment with zero GUI required:

```bash
./dist/Craft2Exile-0.3.0-linux-x86_64.bin --self-test
```

## Architecture Summary

- **`craft2exile/ingest/`**: Patch-manifest watcher (`manifest.py`), LuaJIT PoB2 data exporter (`export_pob_data.lua`), relational SQLite + FTS5 builder (`build_db.py`), and read-only query API (`db.py`) covering bases, Uniques, 9,710 modifiers with `ModGroup` locks and spawn weights, gems + Lineage Supports, 4,914 passive nodes, 537 isolated Atlas nodes, Essences, Ritual Omens, Runes/Soul Cores, Verisium Runeforging, Liquid Emotions, and Abyssal Desecration pools.
- **`craft2exile/crafting/`**: Deterministic PoE 2 Patch `0.5.5` Rare crafting solver (`solver.py`) and 50,000-trial Monte Carlo cross-checker (`monte_carlo.py`) computing exact conditional pool-weight probabilities `p`, expected attempts `1/p`, and 90%-confidence currency bills while enforcing the Patch `0.5` single-crafted-modifier slot cap, Greater/Perfect Exalted level floors, and *Omen of Whittling* `min(req_level)` targeting checks.
- **`craft2exile/pob/`**: Unmodified `PathOfBuilding-PoE2` LuaJIT bootstrap (`bootstrap.lua`), persistent stdio JSON-RPC daemon (`bridge.lua`), XML + deflate/base64 build-code codec (`xml_builder.py`), and cross-OS Python client (`client.py`) with `0.0%` round-trip verification and single-slot ablations.
- **`craft2exile/solver/` & `craft2exile/llm/`**: `networkx` graph solver (`tree_solver.py`), legality validators (`item_validator.py`, `gem_validator.py`), structural zero-hallucination guard (`poe1_guard.py`, `tools.py`, `agent.py`) blocking PoE 1 carryovers, removed pre-0.5 Omens, non-SQLite IDs, and LLM-authored numbers.
- **`crates/craft2exile-gpui/` (`bin/craft2exile-gpui`)**: Native Rust Zed `gpui` (`0.2.2`) desktop workbench with four interactive views (`Passive Tree`, `Gear & 0.5.5 Crafting`, `Ablations`, `Atlas`), in-app OS Settings bar, Scenario 1 `Copy PoB2 Code` export, and Scenario 2 Pareto branching.

## Developer Commands

Launch from a developer checkout:

```bash
./bin/craft2exile-gpui
```

Build standalone packages locally:

```bash
bash packaging/build_linux.sh      # Linux (.bin + .tar.gz)
bash packaging/build_macos.sh      # macOS (.app + .dmg)
pwsh packaging/build_windows.ps1   # Windows (.exe + .zip)
```

Run verification test suites:

```bash
python3 -m pytest -v tests/test_docs_and_semver.py tests/test_anti_hallucination.py tests/test_crafting_probabilities.py tests/test_verification_benchmark.py
```
