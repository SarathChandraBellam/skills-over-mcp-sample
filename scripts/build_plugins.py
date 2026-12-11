"""Build both plugin zips for a release, into dist/.

    uv run python scripts/build_plugins.py

- dist/skills-over-mcp-claude-plugin-<version>.zip
    The Claude plugin folder (claude-plugin/): .claude-plugin/plugin.json, which
    points at the hosted MCP server, and a README, with the plugin root at the top
    of the zip. No skills: the server serves them over MCP.
- dist/skills-over-mcp-m365-copilot-<version>.zip
    A Microsoft 365 app package: manifest.json, declarativeAgent.json,
    ai-plugin.json (RemoteMCPServer action) and the two icons, at the top of the zip.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLAUDE_PLUGIN = ROOT / "claude-plugin"
DIST = ROOT / "dist"


def claude_version() -> str:
    return json.loads((CLAUDE_PLUGIN / ".claude-plugin" / "plugin.json").read_text())["version"]


def build_claude_zip(dist: Path) -> Path:
    out = dist / f"skills-over-mcp-claude-plugin-{claude_version()}.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(CLAUDE_PLUGIN.rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts:
                z.write(path, arcname=path.relative_to(CLAUDE_PLUGIN).as_posix())
    return out


def build_m365_zip(dist: Path) -> Path:
    subprocess.run([sys.executable, str(ROOT / "copilot" / "build.py")], cwd=ROOT, check=True)
    version = json.loads((ROOT / "copilot" / "appPackage" / "manifest.json").read_text())["version"]
    out = dist / f"skills-over-mcp-m365-copilot-{version}.zip"
    shutil.copyfile(ROOT / "copilot" / "build" / "skills-over-mcp-copilot.zip", out)
    return out


def main() -> int:
    DIST.mkdir(exist_ok=True)
    for out in (build_claude_zip(DIST), build_m365_zip(DIST)):
        with zipfile.ZipFile(out) as z:
            print(f"{out.relative_to(ROOT)}: {', '.join(z.namelist())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
