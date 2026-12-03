"""Cross-OS configuration for Craft2Exile's OpenAI-compatible LLM tool-calling agent."""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

from craft2exile.ingest.manifest import WORKSPACE_ROOT

DEFAULT_LLM_BASE_URL = "https://api.openai.com/v1"
DEFAULT_LLM_MODEL = "gpt-4.1-mini"
DEFAULT_LLM_TIMEOUT = 60
DEFAULT_LLM_MAX_TURNS = 10


def get_os_user_config_path() -> Path:
    """Return the cross-OS persistent user config path for Craft2Exile.

    Honors `CRAFT2EXILE_USER_CONFIG_PATH` override if set (for isolated tests).
    """
    override = os.environ.get("CRAFT2EXILE_USER_CONFIG_PATH", "").strip()
    if override:
        return Path(override)

    if sys.platform == "win32" or os.name == "nt":
        appdata = os.environ.get("APPDATA", "").strip()
        base = Path(appdata) if appdata else (Path.home() / "AppData" / "Roaming")
        return base / "Craft2Exile" / "config.json"

    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Craft2Exile" / "config.json"

    xdg = os.environ.get("XDG_CONFIG_HOME", "").strip()
    base = Path(xdg) if xdg else (Path.home() / ".config")
    return base / "craft2exile" / "config.json"


def _mask_api_key(api_key: Optional[str]) -> str:
    """Return a safe masked representation of an API key, never exposing the full secret."""
    if not api_key or not api_key.strip():
        return ""
    raw = api_key.strip()
    if len(raw) >= 8:
        return f"{raw[:3]}...{raw[-4:]}"
    return "***"


def _load_user_config_json(config_path: Optional[Path] = None) -> dict[str, Any]:
    path = config_path or get_os_user_config_path()
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _parse_dotenv(dotenv_path: Path) -> dict[str, str]:
    """Parse key=value pairs from a .env file without exposing values to logs."""
    parsed: dict[str, str] = {}
    if not dotenv_path.is_file():
        return parsed
    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        if key:
            parsed[key] = val
    return parsed


@dataclass
class LLMConfig:
    """Runtime configuration for Craft2Exile's OpenAI-compatible LLM client."""

    base_url: str = DEFAULT_LLM_BASE_URL
    model: str = DEFAULT_LLM_MODEL
    api_key: Optional[str] = field(default=None, repr=False)
    timeout: int = DEFAULT_LLM_TIMEOUT
    max_turns: int = DEFAULT_LLM_MAX_TURNS

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key and self.api_key.strip())

    def to_public_dict(self) -> dict[str, Any]:
        """Return a UI-safe configuration dict that NEVER exposes the raw API key."""
        return {
            "base_url": self.base_url,
            "model": self.model,
            "has_api_key": self.is_configured,
            "api_key_masked": _mask_api_key(self.api_key),
            "config_path": str(get_os_user_config_path()),
        }

    @classmethod
    def save_to_user_config(
        cls,
        base_url: str,
        model: str,
        api_key: Optional[str] = None,
        config_path: Optional[Path | str] = None,
    ) -> Path:
        """Persist LLM settings to the OS user config.json with restrictive permissions.

        If `api_key` is None, empty, or `"***"`, any previously saved `api_key` is preserved
        so editing `model` or `base_url` in the UI does not erase a saved secret.
        """
        path = Path(config_path) if config_path is not None else get_os_user_config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        if os.name == "posix":
            try:
                os.chmod(path.parent, 0o700)
            except OSError:
                pass

        existing = _load_user_config_json(path)
        incoming_key = (api_key or "").strip()
        if not incoming_key or incoming_key == "***":
            resolved_key = str(existing.get("api_key") or "").strip()
        else:
            resolved_key = incoming_key

        payload: dict[str, Any] = {
            "base_url": base_url.strip().rstrip("/") or DEFAULT_LLM_BASE_URL,
            "model": model.strip() or DEFAULT_LLM_MODEL,
        }
        if resolved_key:
            payload["api_key"] = resolved_key

        path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        if os.name == "posix":
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass
        return path

    @classmethod
    def from_env(
        cls,
        env_file: Optional[Path | str] = None,
        user_config_path: Optional[Path | str] = None,
    ) -> "LLMConfig":
        """Load configuration with strict precedence:

        1. Explicit environment variables (`CRAFT2EXILE_LLM_*` / `OPENAI_API_KEY`)
        2. OS user `config.json` (`get_os_user_config_path()`)
        3. `.env` in cwd or workspace root (when present)
        4. Non-secret defaults (`https://api.openai.com/v1`, `gpt-4.1-mini`)
        """
        u_path = Path(user_config_path) if user_config_path is not None else get_os_user_config_path()
        user_cfg = _load_user_config_json(u_path)

        if env_file is not None:
            dotenv_vals = _parse_dotenv(Path(env_file))
        else:
            cwd_env = Path.cwd() / ".env"
            root_env = WORKSPACE_ROOT / ".env"
            dotenv_vals = _parse_dotenv(cwd_env if cwd_env.is_file() else root_env)

        def _resolve(env_key: str, user_key: str, default: Optional[str] = None) -> Optional[str]:
            ev = os.environ.get(env_key)
            if ev is not None and ev.strip() != "":
                return ev.strip()
            uv = user_cfg.get(user_key)
            if isinstance(uv, str) and uv.strip() != "":
                return uv.strip()
            dv = dotenv_vals.get(env_key)
            if dv is not None and dv.strip() != "":
                return dv.strip()
            return default

        base_url = (
            _resolve("CRAFT2EXILE_LLM_BASE_URL", "base_url", DEFAULT_LLM_BASE_URL)
            or DEFAULT_LLM_BASE_URL
        )
        model = (
            _resolve("CRAFT2EXILE_LLM_MODEL", "model", DEFAULT_LLM_MODEL)
            or DEFAULT_LLM_MODEL
        )

        # API key precedence: CRAFT2EXILE_LLM_API_KEY env -> OPENAI_API_KEY env -> user config -> .env
        api_key = (
            (os.environ.get("CRAFT2EXILE_LLM_API_KEY") or "").strip()
            or (os.environ.get("OPENAI_API_KEY") or "").strip()
            or (str(user_cfg.get("api_key") or "").strip())
            or (dotenv_vals.get("CRAFT2EXILE_LLM_API_KEY") or "").strip()
            or (dotenv_vals.get("OPENAI_API_KEY") or "").strip()
            or None
        )

        timeout_raw = _resolve("CRAFT2EXILE_LLM_TIMEOUT", "timeout")
        timeout = int(timeout_raw) if timeout_raw and str(timeout_raw).isdigit() else DEFAULT_LLM_TIMEOUT

        max_turns_raw = _resolve("CRAFT2EXILE_LLM_MAX_TURNS", "max_turns")
        max_turns = (
            int(max_turns_raw)
            if max_turns_raw and str(max_turns_raw).isdigit()
            else DEFAULT_LLM_MAX_TURNS
        )

        return cls(
            base_url=base_url.rstrip("/"),
            model=model,
            api_key=api_key,
            timeout=timeout,
            max_turns=max_turns,
        )
