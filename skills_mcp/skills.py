"""Skills over MCP (SEP-2640, ``io.modelcontextprotocol/skills``).

Each skill is a directory holding a ``SKILL.md`` (Agent Skills format) and any
supporting files. This extension:

* exposes every file as a resource at ``skill://<skill-name>/<file-path>``,
* serves ``skills/list`` (the catalog: frontmatter plus a digest and size for
  every file, so a host can register skills without reading them), and
* serves ``skills/get`` (one catalog entry, looked up by its ``SKILL.md`` URI).

Hosts read ``SKILL.md`` only when the model decides to use a skill, and read
supporting files only when the skill points at them: progressive disclosure.
"""

from __future__ import annotations

import hashlib
import mimetypes
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from mcp.server.context import ServerRequestContext
from mcp.server.extension import Extension, MethodBinding, ResourceBinding
from mcp.server.mcpserver.resources import TextResource
from mcp.shared.exceptions import MCPError
from mcp_types import PaginatedRequestParams, RequestParams
from mcp_types.jsonrpc import INVALID_PARAMS

EXTENSION_ID = "io.modelcontextprotocol/skills"
SCHEME = "skill://"

# List and get results must carry the base protocol's cache fields (SEP-2549).
# The skills are the same for every caller, so a cached listing can be shared.
CACHE_FIELDS = {"ttlMs": 300_000, "cacheScope": "public"}


@dataclass(frozen=True)
class SkillFile:
    uri: str
    text: str
    mime_type: str
    digest: str
    size: int


@dataclass(frozen=True)
class Skill:
    name: str
    frontmatter: dict[str, Any]
    files: tuple[SkillFile, ...]

    @property
    def uri(self) -> str:
        return f"{SCHEME}{self.name}/SKILL.md"

    def entry(self) -> dict[str, Any]:
        """The wire shape used by both ``skills/list`` and ``skills/get``."""
        return {
            "uri": self.uri,
            "frontmatter": self.frontmatter,
            "resources": [{"uri": f.uri, "digest": f.digest, "size": f.size} for f in self.files],
        }


def _frontmatter(text: str, path: Path) -> dict[str, Any]:
    if not text.startswith("---\n"):
        raise ValueError(f"{path} has no YAML frontmatter")
    _, raw, _ = text.split("---\n", 2)
    data = yaml.safe_load(raw)
    if not isinstance(data, dict) or not data.get("name") or not data.get("description"):
        raise ValueError(f"{path} frontmatter needs 'name' and 'description'")
    return data


def load_skills(root: Path) -> list[Skill]:
    """Load every ``<root>/<name>/SKILL.md`` directory as a skill."""
    skills = []
    for skill_md in sorted(root.glob("*/SKILL.md")):
        directory = skill_md.parent
        frontmatter = _frontmatter(skill_md.read_text("utf-8"), skill_md)
        if frontmatter["name"] != directory.name:
            raise ValueError(f"Skill name {frontmatter['name']!r} must match its directory {directory.name!r}")
        files = []
        for path in sorted(p for p in directory.rglob("*") if p.is_file()):
            raw = path.read_bytes()
            rel = path.relative_to(directory).as_posix()
            mime = "text/markdown" if path.suffix == ".md" else (mimetypes.guess_type(path.name)[0] or "text/plain")
            files.append(
                SkillFile(
                    uri=f"{SCHEME}{directory.name}/{rel}",
                    text=raw.decode("utf-8"),
                    mime_type=mime,
                    digest="sha256:" + hashlib.sha256(raw).hexdigest(),
                    size=len(raw),
                )
            )
        skills.append(Skill(name=directory.name, frontmatter=frontmatter, files=tuple(files)))
    return skills


class SkillsGetParams(RequestParams):
    uri: str


class Skills(Extension):
    """Serve a directory of Agent Skills over MCP."""

    identifier = EXTENSION_ID

    def __init__(self, root: Path) -> None:
        self._skills = load_skills(root)
        self._by_uri = {s.uri: s for s in self._skills}

    @property
    def skills(self) -> Sequence[Skill]:
        return self._skills

    def resources(self) -> Sequence[ResourceBinding]:
        bindings = []
        for skill in self._skills:
            for f in skill.files:
                is_skill_md = f.uri == skill.uri
                bindings.append(
                    ResourceBinding(
                        TextResource(
                            uri=f.uri,
                            name=skill.name if is_skill_md else f.uri.removeprefix(SCHEME),
                            description=skill.frontmatter["description"] if is_skill_md else None,
                            mime_type=f.mime_type,
                            text=f.text,
                        )
                    )
                )
        return bindings

    def methods(self) -> Sequence[MethodBinding]:
        return (
            MethodBinding("skills/list", PaginatedRequestParams, self._list),
            MethodBinding("skills/get", SkillsGetParams, self._get),
        )

    async def _list(self, ctx: ServerRequestContext[Any, Any], params: PaginatedRequestParams) -> dict[str, Any]:
        # The catalog is small, so it fits on one page and never sets nextCursor.
        return {"resultType": "complete", "skills": [s.entry() for s in self._skills], **CACHE_FIELDS}

    async def _get(self, ctx: ServerRequestContext[Any, Any], params: SkillsGetParams) -> dict[str, Any]:
        skill = self._by_uri.get(params.uri)
        if skill is None:
            # The spec's error for an unknown skill URI: -32602 Invalid params.
            raise MCPError(INVALID_PARAMS, f"No skill is served at {params.uri!r}", {"uri": params.uri})
        return {"resultType": "complete", "skill": skill.entry(), **CACHE_FIELDS}
