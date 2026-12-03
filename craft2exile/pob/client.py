"""Persistent Python JSON-RPC client for the PathOfBuilding-PoE2 LuaJIT daemon."""

from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any, Optional

from craft2exile.ingest.manifest import resolve_runtime_root
from craft2exile.pob.xml_builder import (
    POB2_TREE_VERSION,
    build_spec_to_xml,
    decode_pob_code,
    encode_pob_code,
)
from craft2exile.schemas import AblationDelta, BuildSpec, PobEvalResult

DEFAULT_REPO_ROOT = resolve_runtime_root()
DEFAULT_POB_SRC_DIR = Path(
    os.environ.get("CRAFT2EXILE_POB_SRC_DIR")
    or (DEFAULT_REPO_ROOT / "vendor" / "PathOfBuilding-PoE2" / "src")
)
DEFAULT_BRIDGE_PATH = Path(__file__).resolve().parent / "bridge.lua"
DEFAULT_BOOTSTRAP_PATH = Path(__file__).resolve().parent / "bootstrap.lua"


def resolve_luajit_bin(runtime_root: Path = DEFAULT_REPO_ROOT) -> str:
    """Locate bundled LuaJIT executable (Windows/macOS/Linux) before falling back to system PATH."""
    env_bin = os.environ.get("CRAFT2EXILE_LUAJIT_BIN")
    if env_bin:
        return env_bin
    exe_names = ["luajit.exe", "luajit"] if os.name == "nt" else ["luajit"]
    search_dirs = [
        runtime_root / "bin",
        runtime_root,
        Path(sys.executable).resolve().parent / "bin",
        Path(sys.executable).resolve().parent,
    ]
    for d in search_dirs:
        for name in exe_names:
            cand = d / name
            if cand.is_file():
                return str(cand)
    return "luajit.exe" if os.name == "nt" else "luajit"

# Key numeric fields checked during round-trip verification.
ROUND_TRIP_STAT_FIELDS = (
    "combined_dps",
    "full_dps",
    "total_dps",
    "average_damage",
    "speed",
    "crit_chance",
    "crit_multiplier",
    "life",
    "energy_shield",
    "mana",
    "armour",
    "evasion",
    "total_ehp",
    "phys_max_hit",
    "fire_max_hit",
    "cold_max_hit",
    "lightning_max_hit",
    "chaos_max_hit",
    "fire_res",
    "cold_res",
    "lightning_res",
    "chaos_res",
    "str_total",
    "dex_total",
    "int_total",
    "str_req",
    "dex_req",
    "int_req",
    "spirit_total",
    "spirit_unreserved",
    "life_regen",
    "mana_regen",
)


class Pob2DaemonError(RuntimeError):
    """Raised when the PoB2 LuaJIT daemon returns an error or exits unexpectedly."""


class Pob2Client:
    """Context-managed client for the persistent headless PoB2 LuaJIT daemon."""

    def __init__(
        self,
        pob_src_dir: Path | str = DEFAULT_POB_SRC_DIR,
        bridge_lua_path: Path | str = DEFAULT_BRIDGE_PATH,
        luajit_bin: Optional[str] = None,
        bootstrap_lua_path: Path | str = DEFAULT_BOOTSTRAP_PATH,
    ) -> None:
        self.pob_src_dir = Path(pob_src_dir).resolve()
        self.bridge_lua_path = Path(bridge_lua_path).resolve()
        self.bootstrap_lua_path = Path(bootstrap_lua_path).resolve()
        self.luajit_bin = luajit_bin or resolve_luajit_bin()
        self._proc: Optional[subprocess.Popen[str]] = None
        self._next_id = 1

    def start(self) -> dict[str, Any]:
        """Spawn the persistent LuaJIT daemon if not already running and ping it."""
        if self._proc is not None and self._proc.poll() is None:
            return self.ping()

        env = os.environ.copy()
        env["LUA_PATH"] = (
            "../runtime/lua/?.lua;../runtime/lua/?/init.lua;./?.lua;./?/init.lua;;"
        )
        env["CRAFT2EXILE_BOOTSTRAP_LUA"] = str(self.bootstrap_lua_path)

        # Ensure bundled shared libraries (libluajit-5.1.so.2 / .dylib / lua51.dll) are found
        luajit_path = Path(self.luajit_bin)
        if luajit_path.is_Absolute() if hasattr(luajit_path, "is_Absolute") else luajit_path.is_absolute():
            cand_lib_dirs = [
                luajit_path.parent,
                luajit_path.parent.parent / "lib",
                DEFAULT_REPO_ROOT / "lib",
            ]
            existing_libs = [str(d) for d in cand_lib_dirs if d.is_dir()]
            if existing_libs:
                if sys.platform == "win32":
                    env["PATH"] = os.pathsep.join(existing_libs + [env.get("PATH", "")])
                elif sys.platform == "darwin":
                    env["DYLD_LIBRARY_PATH"] = os.pathsep.join(
                        existing_libs + ([env["DYLD_LIBRARY_PATH"]] if env.get("DYLD_LIBRARY_PATH") else [])
                    )
                else:
                    env["LD_LIBRARY_PATH"] = os.pathsep.join(
                        existing_libs + ([env["LD_LIBRARY_PATH"]] if env.get("LD_LIBRARY_PATH") else [])
                    )

        creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        self._proc = subprocess.Popen(
            [self.luajit_bin, str(self.bridge_lua_path)],
            cwd=str(self.pob_src_dir),
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            creationflags=creationflags,
        )
        return self.ping()

    def close(self) -> None:
        """Terminate the persistent LuaJIT daemon cleanly."""
        if self._proc is None:
            return
        try:
            if self._proc.stdin and not self._proc.stdin.closed:
                self._proc.stdin.close()
            self._proc.wait(timeout=5)
        except Exception:
            self._proc.kill()
            self._proc.wait(timeout=5)
        finally:
            self._proc = None

    def __enter__(self) -> "Pob2Client":
        self.start()
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.close()

    def _call(self, method: str, params: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        if self._proc is None or self._proc.poll() is not None:
            self.start()
        assert self._proc is not None and self._proc.stdin is not None and self._proc.stdout is not None

        req_id = self._next_id
        self._next_id += 1
        payload = {
            "jsonrpc": "2.0",
            "id": req_id,
            "method": method,
            "params": params or {},
        }
        self._proc.stdin.write(json.dumps(payload) + "\n")
        self._proc.stdin.flush()

        line = self._proc.stdout.readline()
        if not line:
            stderr_tail = ""
            if self._proc.stderr is not None:
                try:
                    stderr_tail = self._proc.stderr.read()
                except Exception:
                    stderr_tail = ""
            raise Pob2DaemonError(
                f"PoB2 LuaJIT daemon exited unexpectedly (code={self._proc.poll()}). "
                f"Stderr:\n{stderr_tail[-2000:]}"
            )

        resp = json.loads(line)
        if "error" in resp and resp["error"] is not None:
            err = resp["error"]
            raise Pob2DaemonError(f"JSON-RPC error ({err.get('code')}): {err.get('message')}")
        return resp["result"]

    def ping(self) -> dict[str, Any]:
        """Verify daemon health and return PoB2 version metadata."""
        return self._call("ping")

    @staticmethod
    def _result_to_eval(
        raw_res: dict[str, Any],
        *,
        patch_version: str = POB2_TREE_VERSION,
        config_profile: str = "pinnacle_boss_clean",
    ) -> PobEvalResult:
        s = raw_res["stats"]
        exported_xml = raw_res.get("exported_xml") or ""
        pob_code = encode_pob_code(exported_xml) if exported_xml else ""
        return PobEvalResult(
            patch_version=patch_version,
            tree_version=raw_res.get("tree_version", POB2_TREE_VERSION),
            config_profile=config_profile,
            combined_dps=float(s.get("CombinedDPS", 0.0)),
            full_dps=float(s.get("FullDPS", 0.0)),
            total_dps=float(s.get("TotalDPS", 0.0)),
            average_damage=float(s.get("AverageDamage", 0.0)),
            speed=float(s.get("Speed", 0.0)),
            crit_chance=float(s.get("CritChance", 0.0)),
            crit_multiplier=float(s.get("CritMultiplier", 0.0)),
            life=float(s.get("Life", 0.0)),
            energy_shield=float(s.get("EnergyShield", 0.0)),
            mana=float(s.get("Mana", 0.0)),
            armour=float(s.get("Armour", 0.0)),
            evasion=float(s.get("Evasion", 0.0)),
            total_ehp=float(s.get("TotalEHP", 0.0)),
            phys_max_hit=float(s.get("PhysicalMaximumHitTaken", 0.0)),
            fire_max_hit=float(s.get("FireMaximumHitTaken", 0.0)),
            cold_max_hit=float(s.get("ColdMaximumHitTaken", 0.0)),
            lightning_max_hit=float(s.get("LightningMaximumHitTaken", 0.0)),
            chaos_max_hit=float(s.get("ChaosMaximumHitTaken", 0.0)),
            fire_res=float(s.get("FireResist", 0.0)),
            cold_res=float(s.get("ColdResist", 0.0)),
            lightning_res=float(s.get("LightningResist", 0.0)),
            chaos_res=float(s.get("ChaosResist", 0.0)),
            str_total=float(s.get("Str", 0.0)),
            dex_total=float(s.get("Dex", 0.0)),
            int_total=float(s.get("Int", 0.0)),
            str_req=float(s.get("ReqStr", 0.0)),
            dex_req=float(s.get("ReqDex", 0.0)),
            int_req=float(s.get("ReqInt", 0.0)),
            spirit_total=float(s.get("Spirit", 0.0)),
            spirit_unreserved=float(s.get("SpiritUnreserved", 0.0)),
            life_regen=float(s.get("LifeRegenRecovery", 0.0)),
            mana_regen=float(s.get("ManaRegenRecovery", 0.0)),
            pob_code=pob_code,
            raw_stats={k: float(v) for k, v in (raw_res.get("raw_stats") or {}).items()},
        )

    def evaluate_xml_raw(
        self,
        xml: str,
        *,
        name: str = "Craft2Exile",
        include_exported_xml: bool = True,
    ) -> dict[str, Any]:
        """Low-level eval_xml RPC returning stats, warnings, allocated_nodes, exported_xml."""
        return self._call(
            "eval_xml",
            {
                "xml": xml,
                "name": name,
                "include_exported_xml": include_exported_xml,
            },
        )

    def evaluate_xml(
        self,
        xml: str,
        *,
        name: str = "Craft2Exile",
        patch_version: str = POB2_TREE_VERSION,
        config_profile: str = "pinnacle_boss_clean",
    ) -> PobEvalResult:
        """Evaluate raw PoB2 XML and return a structured PobEvalResult."""
        raw_res = self.evaluate_xml_raw(xml, name=name, include_exported_xml=True)
        return self._result_to_eval(
            raw_res, patch_version=patch_version, config_profile=config_profile
        )

    def evaluate_build(self, spec: BuildSpec) -> PobEvalResult:
        """Serialize a BuildSpec to PoB2 XML, evaluate it, and return PobEvalResult."""
        xml = build_spec_to_xml(spec)
        return self.evaluate_xml(
            xml,
            name=spec.title,
            patch_version=spec.patch_version,
            config_profile=spec.config_profile,
        )

    @staticmethod
    def compute_max_stat_drift_pct(a: PobEvalResult, b: PobEvalResult) -> float:
        """Compute maximum percentage drift across all canonical PobEvalResult stats."""
        max_drift = 0.0
        for field in ROUND_TRIP_STAT_FIELDS:
            va = float(getattr(a, field))
            vb = float(getattr(b, field))
            denom = max(abs(va), abs(vb))
            if denom < 1e-9:
                drift = 0.0
            else:
                drift = abs(va - vb) / denom * 100.0
            if drift > max_drift:
                max_drift = drift
        return max_drift

    def round_trip_verify(
        self, spec: BuildSpec
    ) -> tuple[PobEvalResult, PobEvalResult, float]:
        """Evaluate spec, export PoB2 code, decode, re-import, and measure max stat drift."""
        first_eval = self.evaluate_build(spec)
        if not first_eval.pob_code:
            raise Pob2DaemonError("PoB2 export produced an empty build code")

        decoded_xml = decode_pob_code(first_eval.pob_code)
        second_eval = self.evaluate_xml(
            decoded_xml,
            name=f"{spec.title} (Round-Trip)",
            patch_version=spec.patch_version,
            config_profile=spec.config_profile,
        )
        drift = self.compute_max_stat_drift_pct(first_eval, second_eval)
        return first_eval, second_eval, drift

    def run_ablations(
        self,
        spec: BuildSpec,
        *,
        passive_node_names: Optional[dict[int, str]] = None,
        max_passive_ablations: int = 8,
        include_ascendancy: bool = True,
        include_supports: bool = True,
        include_items: bool = True,
    ) -> list[AblationDelta]:
        """Drop individual supports, item slots, ascendancy nodes, and passive nodes in one warm RPC."""
        base_xml = build_spec_to_xml(spec)
        variants: list[dict[str, Any]] = []
        passive_names = passive_node_names or {}

        # 1. Support gems in main skill group (and any other enabled skill groups)
        if include_supports:
            for g_idx, group in enumerate(spec.gem_groups):
                if not group.enabled:
                    continue
                for s_idx, sup in enumerate(group.supports):
                    if not sup.enabled:
                        continue
                    mod_spec = copy.deepcopy(spec)
                    mod_spec.gem_groups[g_idx].supports.pop(s_idx)
                    variants.append(
                        {
                            "id": f"support:{g_idx}:{sup.gem_id}",
                            "target_type": "support_gem",
                            "target_name": f"{sup.name} ({group.label})",
                            "xml": build_spec_to_xml(mod_spec),
                        }
                    )

        # 2. Item slots
        if include_items:
            for i_idx, item in enumerate(spec.items):
                mod_spec = copy.deepcopy(spec)
                mod_spec.items.pop(i_idx)
                variants.append(
                    {
                        "id": f"slot:{item.slot}",
                        "target_type": "item_slot",
                        "target_name": f"{item.slot}: {item.name or item.base_name}",
                        "xml": build_spec_to_xml(mod_spec),
                    }
                )

        # 3. Ascendancy nodes
        if include_ascendancy:
            for nid in spec.passives.ascendancy_node_ids:
                mod_spec = copy.deepcopy(spec)
                mod_spec.passives.ascendancy_node_ids = [
                    x for x in mod_spec.passives.ascendancy_node_ids if x != nid
                ]
                mod_spec.passives.node_ids = [
                    x for x in mod_spec.passives.node_ids if x != nid
                ]
                variants.append(
                    {
                        "id": f"asc:{nid}",
                        "target_type": "ascendancy_node",
                        "target_name": passive_names.get(nid, f"Ascendancy Node {nid}"),
                        "xml": build_spec_to_xml(mod_spec),
                    }
                )

        # 4. Passive nodes (prioritize named notables/keystones if provided, else tail nodes)
        candidate_nodes = [
            nid for nid in spec.passives.node_ids if nid in passive_names
        ]
        if not candidate_nodes and spec.passives.node_ids:
            candidate_nodes = list(spec.passives.node_ids[-max_passive_ablations:])
        for nid in candidate_nodes[:max_passive_ablations]:
            mod_spec = copy.deepcopy(spec)
            mod_spec.passives.node_ids = [
                x for x in mod_spec.passives.node_ids if x != nid
            ]
            variants.append(
                {
                    "id": f"node:{nid}",
                    "target_type": "passive_node",
                    "target_name": passive_names.get(nid, f"Passive Node {nid}"),
                    "xml": build_spec_to_xml(mod_spec),
                }
            )

        if not variants:
            return []

        resp = self._call(
            "ablate_xml",
            {"base_xml": base_xml, "name": spec.title, "variants": variants},
        )

        deltas: list[AblationDelta] = []
        for item in resp.get("variants", []):
            dps_d = float(item.get("dps_delta_pct", 0.0))
            ehp_d = float(item.get("ehp_delta_pct", 0.0))
            life_d = float(item.get("life_delta", 0.0))
            es_d = float(item.get("es_delta", 0.0))
            spirit_d = float(item.get("spirit_delta", 0.0))

            if dps_d > 0.5 or ehp_d > 0.5:
                interp = (
                    f"Potential conflict: removing {item['target_name']} increased "
                    f"DPS by {dps_d:+.2f}% and EHP by {ehp_d:+.2f}%."
                )
            elif abs(dps_d) < 0.1 and abs(ehp_d) < 0.1 and abs(life_d) < 1.0 and abs(es_d) < 1.0:
                interp = (
                    f"Negligible impact: removing {item['target_name']} changed "
                    f"DPS by {dps_d:+.2f}% and EHP by {ehp_d:+.2f}%."
                )
            else:
                interp = (
                    f"Removing {item['target_name']} changes DPS by {dps_d:+.2f}%, "
                    f"EHP by {ehp_d:+.2f}%, Life by {life_d:+.1f}, ES by {es_d:+.1f}."
                )

            deltas.append(
                AblationDelta(
                    target_type=item["target_type"],
                    target_id=str(item["id"]),
                    target_name=str(item["target_name"]),
                    dps_delta_pct=dps_d,
                    ehp_delta_pct=ehp_d,
                    life_delta=life_d,
                    es_delta=es_d,
                    spirit_delta=spirit_d,
                    interpretation=interp,
                )
            )
        return deltas
