# EinsteinML MCP server

Use your EinsteinML game from any AI assistant: skill tree, gaps, side quests and quizzes.
It runs the same code on the same `data/` as the web app, so what the assistant does shows up in the game.

Tools: `skill_tree`, `explore_concept`, `design_side_quest`, `list_side_quests`, `quiz_due`, `quiz_answer`, `set_study_level`.

## Claude Code

`.mcp.json` in the repo root registers it. Open Claude Code in the repo and approve "einsteinml" when asked (or check `/mcp`).

## Claude Desktop / Cursor

Add to `claude_desktop_config.json` (Claude Desktop) or `~/.cursor/mcp.json` (Cursor), with your checkout's absolute path:

```json
{
  "mcpServers": {
    "einsteinml": {
      "command": "uv",
      "args": ["run", "--quiet", "--directory", "/ABSOLUTE/PATH/TO/EinsteinML/backend", "python", "-m", "app.mcp_server"]
    }
  }
}
```

## Try

- "What are my gaps, and what should I learn next?"
- "Explore backpropagation: what do I need first?"
- "Design me a side quest from explainable AI toward AI safety."
- "Quiz me on what's due."

Keys come from the repo's `.env` (`ANTHROPIC_API_KEY` or `XAI_API_KEY`). Without one, side quests use the example quest.
