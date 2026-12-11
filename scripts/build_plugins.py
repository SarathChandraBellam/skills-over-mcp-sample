"""Build both plugin zips for a release, into dist/.

    uv run python scripts/build_plugins.py

- dist/skills-over-mcp-claude-plugin-<version>.zip
    A Claude plugin: .claude-plugin/plugin.json (which points at the hosted MCP
    server) and the three skills, with the plugin root at the top of the zip.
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
DIST = ROOT / "dist"


def add_tree(z: zipfile.ZipFile, base: Path, rel: str) -> None:
    for path in sorted((base / rel).rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            z.write(path, arcname=path.relative_to(base).as_posix())


def main() -> int:
    version = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text())["version"]
    DIST.mkdir(exist_ok=True)

    claude_zip = DIST / f"skills-over-mcp-claude-plugin-{version}.zip"
    with zipfile.ZipFile(claude_zip, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(ROOT / ".claude-plugin" / "plugin.json", arcname=".claude-plugin/plugin.json")
        add_tree(z, ROOT, "skills")
        z.write(ROOT / "README.md", arcname="README.md")

    subprocess.run([sys.executable, str(ROOT / "copilot" / "build.py")], cwd=ROOT, check=True)
    m365_zip = DIST / f"skills-over-mcp-m365-copilot-{version}.zip"
    shutil.copyfile(ROOT / "copilot" / "build" / "skills-over-mcp-copilot.zip", m365_zip)

    for out in (claude_zip, m365_zip):
        with zipfile.ZipFile(out) as z:
            print(f"{out.relative_to(ROOT)}: {', '.join(z.namelist())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
