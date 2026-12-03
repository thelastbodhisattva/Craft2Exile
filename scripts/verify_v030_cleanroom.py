"""End-to-end clean-room standalone executable and pytest verification runner for Craft2Exile v0.3.0.

Executes:
1. Clean-room standalone executable check: copies ONLY `dist/Craft2Exile-0.3.0-linux-x86_64.bin`
   into an isolated `/tmp` directory, builds a sanitized `PATH` directory where `python`, `python3`,
   `luajit`, `cargo`, and `git` do NOT exist, runs `./Craft2Exile.bin --self-test` with `env -i`,
   and verifies 0.0% PoB2 round-trip stat drift + active 0.5.5 Rare crafting plans.
2. Full pytest verification across crafting Monte Carlo (`<= 0.5%` error), structural
   anti-hallucination (`100%` block rate), and `WORKFLOW.md` / SemVer `0.3.0` parity.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

ESSENTIAL_POSIX_TOOLS = (
    "sh",
    "bash",
    "awk",
    "tail",
    "tar",
    "gzip",
    "mkdir",
    "rm",
    "mv",
    "cat",
    "uname",
    "dirname",
    "tr",
    "sed",
    "head",
)


def run_cleanroom_standalone_check(sfx_source: Path) -> dict:
    if not sfx_source.is_file():
        raise FileNotFoundError(f"Standalone binary missing: {sfx_source}")

    with tempfile.TemporaryDirectory(prefix="c2e_cleanroom_") as tmp_str:
        tmp = Path(tmp_str)
        clean_bin_dir = tmp / "restricted_bin"
        clean_home = tmp / "home"
        work_dir = tmp / "player_downloads"
        clean_bin_dir.mkdir()
        clean_home.mkdir()
        work_dir.mkdir()

        for tool in ESSENTIAL_POSIX_TOOLS:
            real = shutil.which(tool)
            if real:
                (clean_bin_dir / tool).symlink_to(real)

        # Prove python, python3, luajit, cargo, and git are completely absent from cleanroom PATH
        for forbidden in ("python", "python3", "luajit", "cargo", "git"):
            assert not (clean_bin_dir / forbidden).exists(), f"{forbidden} leaked into cleanroom PATH"

        target_exe = work_dir / sfx_source.name
        shutil.copy2(sfx_source, target_exe)
        target_exe.chmod(0o755)

        clean_env = {
            "HOME": str(clean_home),
            "PATH": str(clean_bin_dir),
            "LANG": "C.UTF-8",
        }

        t0 = time.perf_counter()
        proc = subprocess.run(
            [str(target_exe), "--self-test"],
            cwd=str(work_dir),
            env=clean_env,
            capture_output=True,
            text=True,
            timeout=120,
            check=True,
        )
        elapsed_s = round(time.perf_counter() - t0, 3)
        payload = json.loads(proc.stdout.strip())
        payload["cleanroom_elapsed_s"] = elapsed_s
        payload["artifact_size_mb"] = round(sfx_source.stat().st_size / (1024 * 1024), 2)
        assert payload["self_test_ok"] is True
        assert payload["passive_nodes"] >= 4900
        assert payload["atlas_nodes"] >= 500
        assert payload["max_stat_drift_pct"] == 0.0
        assert payload["rare_items_with_crafting_plan"] >= 1
        return payload


def run_pytest_suite(test_file: str) -> tuple[bool, float, str]:
    t0 = time.perf_counter()
    res = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", test_file],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=300,
    )
    dt = round(time.perf_counter() - t0, 3)
    summary = (res.stdout.strip().splitlines() or ["no output"])[-1]
    if res.returncode != 0:
        raise RuntimeError(f"pytest failed on {test_file}:\n{res.stdout}\n{res.stderr}")
    return True, dt, summary


def main() -> None:
    sfx = ROOT / "dist" / "Craft2Exile-0.3.0-linux-x86_64.bin"
    print(f"[1/4] Running clean-room isolated /tmp test on {sfx.name}...")
    clean_res = run_cleanroom_standalone_check(sfx)
    print("Clean-room result:", json.dumps(clean_res, indent=2))

    print("[2/4] Verifying 50,000-trial Monte Carlo crafting suite...")
    ok_mc, dt_mc, sum_mc = run_pytest_suite("tests/test_crafting_probabilities.py")
    print(f"  -> {sum_mc} ({dt_mc}s)")

    print("[3/4] Verifying structural anti-hallucination firewall suite...")
    ok_ah, dt_ah, sum_ah = run_pytest_suite("tests/test_anti_hallucination.py")
    print(f"  -> {sum_ah} ({dt_ah}s)")

    print("[4/4] Verifying WORKFLOW.md & SemVer 0.3.0 parity suite...")
    ok_doc, dt_doc, sum_doc = run_pytest_suite("tests/test_docs_and_semver.py")
    print(f"  -> {sum_doc} ({dt_doc}s)")
    assert ok_mc and ok_ah and ok_doc
    print("ALL v0.3.0 CLEAN-ROOM & VERIFICATION CHECKS PASSED.")


if __name__ == "__main__":
    main()
