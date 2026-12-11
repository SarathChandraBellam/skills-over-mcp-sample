# Skills over MCP: a Python sample

A small MCP server that serves **five tools** and **three Agent Skills** that show
how to combine them. Skills travel over MCP using the Skills extension
(`io.modelcontextprotocol/skills`, SEP-2640): each skill file is an MCP resource
under `skill://`, and the server answers `skills/list` and `skills/get`.

Live endpoint: `https://skills-mcp.hanlak.com/mcp` (streamable HTTP, stateless).
Health check: `https://skills-mcp.hanlak.com/healthz` runs `initialize`,
`tools/list` and `skills/list` through the live MCP app and reports the result.

## Why skills over MCP

Tools tell a model *what it can do*. Skills tell it *how to do a job well*: which
tools to call, in what order, and what good output looks like. Serving both from
the same MCP server keeps the workflow next to the tools it depends on, and the
host loads a skill only when it needs it (progressive disclosure):

1. `skills/list` returns each skill's frontmatter (name, description) plus a
   SHA-256 digest and size for every file. A host builds its skill registry from
   this alone.
2. When the model picks a skill, the host reads `skill://<name>/SKILL.md` with
   `resources/read` and verifies it against the digest.
3. A skill can point at supporting files (for example
   `references/densities.md`), which are read only if the skill needs them.

Clients that don't know the extension still see the skills: they are ordinary
resources, and the server `instructions` list every `SKILL.md` URI.

## Tools

| Tool | What it does |
| --- | --- |
| `text_stats` | Words, characters, sentences, paragraphs, reading time |
| `slugify` | Turns a title into a URL slug |
| `convert_units` | Length, mass, volume (cooking units included), temperature |
| `calculate` | Safe arithmetic (AST-checked, no `eval`) |
| `world_time` | One instant across several IANA time zones, with a working-hours flag |

## Skills

| Skill | Uses | Supporting files |
| --- | --- | --- |
| `skill://blog-post-prep/SKILL.md` | `text_stats`, `slugify` | |
| `skill://recipe-scaling/SKILL.md` | `calculate`, `convert_units` | `references/densities.md` |
| `skill://meeting-planner/SKILL.md` | `world_time`, `calculate` | |

To add a skill, drop a directory with a `SKILL.md` into `skills/`. The directory
name must match the `name` in its frontmatter.

## Layout

```
app.py                  # ASGI entrypoint (Vercel loads `app`)
skills_mcp/
  tools.py              # the five tools
  skills.py             # Skills extension: skill:// resources, skills/list, skills/get
  server.py             # MCPServer wiring + instructions
skills/<name>/SKILL.md  # Agent Skills (agentskills.io format)
tests/test_server.py    # end-to-end tests over the HTTP app
```

## Run locally

```bash
uv sync
uv run python app.py            # serves http://127.0.0.1:8000/mcp
uv run pytest
```

Try it with the MCP Inspector:

```bash
npx @modelcontextprotocol/inspector
# Transport: Streamable HTTP, URL: http://127.0.0.1:8000/mcp
```

Or raw JSON-RPC:

```bash
curl -s https://skills-mcp.hanlak.com/mcp \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -H 'MCP-Protocol-Version: 2025-11-25' \
  -d '{"jsonrpc":"2.0","id":1,"method":"skills/list","params":{}}'
```

## Deploy

The repo deploys to Vercel as a Python function with no extra config: Vercel
reads `pyproject.toml`, installs dependencies and serves the `app` in `app.py`.
The server runs in stateless mode with JSON responses, which suits serverless.

## Notes

- Built on the official Python SDK, `mcp` 2.x (`MCPServer` and its `Extension` API).
- The capability declaration (`capabilities.extensions`) is part of the
  2026-07-28 protocol revision, so it shows up in `server/discover`. On older
  protocol versions the `skill://` resources, `skills/list` and the
  instructions pointer all still work.
- This is a public demo: DNS-rebinding protection is off and there is no auth.
  Add both before you put anything private behind it.
