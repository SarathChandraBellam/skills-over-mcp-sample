# Skills over MCP sample: Claude plugin

This plugin holds one thing: the connection to the hosted MCP server at
`https://skills-mcp.hanlak.com/mcp`. It bundles no skills on purpose.

The server serves the five tools and the three skills (blog-post-prep,
recipe-scaling, meeting-planner). The skills travel as `skill://` resources
under the Skills extension (`io.modelcontextprotocol/skills`), so Claude Code
reads them from the server, and a skill changed on the server reaches every
user without a new plugin release.

Install in Claude Code:

```
/plugin install skills-over-mcp-sample --marketplace SarathChandraBellam/skills-over-mcp-sample
```

Source and docs: https://github.com/SarathChandraBellam/skills-over-mcp-sample
