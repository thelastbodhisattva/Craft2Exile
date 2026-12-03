"""Standalone PyInstaller entrypoint for the Craft2Exile JSON-RPC 2.0 server sidecar."""

from __future__ import annotations

from craft2exile.server import main

if __name__ == "__main__":
    main()
