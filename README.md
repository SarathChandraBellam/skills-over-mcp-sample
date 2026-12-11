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

Following the extension spec ([SEP-2640](https://modelcontextprotocol.io/seps/2640-skills-extension),
Final), the server declares `io.modelcontextprotocol/skills` in its capabilities,
returns `resultType`, `ttlMs` and `cacheScope` on every `skills/list` and
`skills/get` result, publishes a full manifest (URI, SHA-256 digest and size of
every file) per skill, and answers an unknown skill URI with `-32602`. Turning
skills into something the model can call is the host's job: the spec's
guidelines sketch host-side `read_skill` and `read_resource` tools, so the server
exposes no skill tools of its own.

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

## Plugins

The same server ships as a plugin for two hosts. Both point at the live endpoint
`https://skills-mcp.hanlak.com/mcp`, so there is nothing to run locally. Ready-made
zips are on two separate releases, tagged `claude-plugin-v<version>` and `m365-plugin-v<version>`, on the [releases page](https://github.com/SarathChandraBellam/skills-over-mcp-sample/releases).

### Claude (Claude Code plugin)

`claude-plugin/` is the whole plugin: `.claude-plugin/plugin.json`, which declares
the remote MCP server, and a README. It bundles no skills, and that is the point of
the sample: the five tools and the three skills both come from the server, the
skills as `skill://` resources. Change a skill on the server and every user has it,
with no new plugin release. `.claude-plugin/marketplace.json` at the repo root makes
this repo its own marketplace and points at `./claude-plugin`. The plugin lives in its
own folder so that the server's `skills/` folder at the repo root is never picked up
as plugin skills.

Install from the repo in Claude Code:

```
/plugin install skills-over-mcp-sample --marketplace SarathChandraBellam/skills-over-mcp-sample
```

Or in two steps (any recent Claude Code):

```
/plugin marketplace add SarathChandraBellam/skills-over-mcp-sample
/plugin install skills-over-mcp-sample@skills-over-mcp-sample
```

Or unzip `skills-over-mcp-claude-plugin-<version>.zip` from the release and run
`claude --plugin-dir <folder>`. Check the package with `claude plugin validate claude-plugin`
(and `claude plugin validate .` for the marketplace).

### Microsoft 365 Copilot (declarative agent with an MCP action)

`copilot/appPackage/` is a Microsoft 365 app package:

| File | Spec | What it holds |
| --- | --- | --- |
| `manifest.json` | App manifest v1.24 | App identity, icons, `copilotAgents.declarativeAgents` |
| `declarativeAgent.json` | Declarative agent v1.6 | Short instructions (tools only, no skills), conversation starters, one action |
| `ai-plugin.json` | Plugin manifest v2.4 | `RemoteMCPServer` runtime at the live URL, no auth, dynamic tool discovery (`run_for_functions: ["*"]`) |

The MCP action uses dynamic tool discovery: Copilot reads the server's `tools/list`
at the start of each session, so no tool is pinned in the package and a new or
changed tool reaches Copilot without a new upload.

Copilot reads tools only. It doesn't read MCP resources or the Skills extension, so
it doesn't load the three skills. The Skills extension leaves the tool surface for
skills to the host (its guidelines sketch host-side `read_skill` and `read_resource`
tools), so the server adds no skill tools of its own and the package copies no
skills into the agent's instructions. Copilot gets the five tools.

`copilot/build.py` writes the package; a test fails if `copilot/appPackage/` is out
of date.

To try it, upload `skills-over-mcp-m365-copilot-<version>.zip` in Teams (Apps,
Manage your apps, Upload an app, Upload a custom app), or sideload it with the
Microsoft 365 Agents Toolkit. You need a Microsoft 365 Copilot licence, and your
tenant has to allow custom app uploads. The agent then shows up in Copilot Chat.

If you meant GitHub Copilot rather than Microsoft 365 Copilot: it takes a remote
MCP server directly, with `{"servers": {"skills-over-mcp": {"type": "http", "url":
"https://skills-mcp.hanlak.com/mcp"}}}` in `.vscode/mcp.json`.

### Build both zips

```bash
uv run python scripts/build_plugins.py   # writes dist/*.zip
```

The **Release plugins** workflow (`.github/workflows/release.yml`) publishes two
separate releases, each with its own tag, notes and zip:

| Release | Tag | Zip | Version from |
| --- | --- | --- | --- |
| Claude plugin | `claude-plugin-v<version>` | `skills-over-mcp-claude-plugin-<version>.zip` | `claude-plugin/.claude-plugin/plugin.json` |
| Microsoft 365 Copilot plugin | `m365-plugin-v<version>` | `skills-over-mcp-m365-copilot-<version>.zip` | `copilot/appPackage/manifest.json` |

Run it from the Actions tab (Run workflow on main) and pick `both`, `claude` or
`m365`. Pushing one of the tags publishes only that release. Each run tests and
builds first; running it again for the same version replaces that release's zip.
Notes come from `release-notes/claude-plugin.md` and `release-notes/m365-plugin.md`.

## Layout

```
app.py                  # ASGI entrypoint (Vercel loads `app`)
skills_mcp/
  tools.py              # the five tools
  skills.py             # Skills extension: skill:// resources, skills/list, skills/get
  server.py             # MCPServer wiring + instructions
skills/<name>/SKILL.md  # Agent Skills (agentskills.io format)
tests/test_server.py    # end-to-end tests over the HTTP app
tests/test_plugins.py   # checks for both plugin packages
.claude-plugin/         # marketplace.json (this repo as a Claude plugin marketplace)
claude-plugin/          # the Claude plugin: plugin.json pointing at the MCP server, no skills
copilot/appPackage/     # Microsoft 365 Copilot app package
copilot/build.py        # regenerates the Copilot package from the server
scripts/build_plugins.py # builds both release zips into dist/
.github/workflows/release.yml # publishes the two plugin releases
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

## Privacy

The server keeps nothing you send it: every request is handled and forgotten.
Vercel and Cloudflare, which host and front it, keep their usual request logs.

## Terms

This is sample code, offered as is, with no warranty and no uptime promise.
