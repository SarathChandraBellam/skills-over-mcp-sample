Claude Code plugin for the skills-over-MCP sample. It connects Claude Code to the live MCP server, `https://skills-mcp.hanlak.com/mcp`, so there is nothing to run locally.

**`skills-over-mcp-claude-plugin-<version>.zip`**
- `.claude-plugin/plugin.json` with the remote MCP server (`type: http`) and a short README. Nothing else.
- No skills are bundled. The server serves the five tools and the three skills (blog-post-prep, recipe-scaling, meeting-planner) as `skill://` resources, and Claude Code reads them from there.
- Unzip and run `claude --plugin-dir <folder>`, or install straight from the repo: `/plugin install skills-over-mcp-sample --marketplace SarathChandraBellam/skills-over-mcp-sample`.
- Passes `claude plugin validate`.
