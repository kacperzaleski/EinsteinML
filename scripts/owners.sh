# Sourced by other scripts. Path prefixes each role may stage.
JOINT_PATHS=(backend/app/shared/ frontend/src/shared/ frontend/src/App.tsx frontend/src/main.tsx frontend/src/styles.css
  backend/app/main.py backend/app/__init__.py backend/pyproject.toml backend/uv.lock backend/tests/conftest.py
  frontend/package.json frontend/pnpm-lock.yaml frontend/vite.config.ts frontend/tsconfig.json frontend/index.html
  fixtures/ scripts/ docs/ AGENTS.md CLAUDE.md README.md .claude/ .github/ .gitignore .env.example
  backend/app/mcp_server.py backend/tests/test_mcp_server.py .mcp.json)
A_PATHS=(backend/app/knowledge/ backend/tests/knowledge/ frontend/src/knowledge/ status/A.md)
B_PATHS=(backend/app/learning/ backend/tests/learning/ frontend/src/learning/ frontend/public/sprites/ status/B.md)

role() {
  local r
  r=$(tr -d '[:space:]' < "$(git rev-parse --show-toplevel)/.agent-role" 2>/dev/null || true)
  case "$r" in A|B) echo "$r" ;; *) echo "" ;; esac
}

# is_allowed <role> <path>
is_allowed() {
  local role="$1" path="$2" p
  local -n own="${role}_PATHS"
  for p in "${JOINT_PATHS[@]}" "${own[@]}"; do
    [[ "$path" == "$p"* ]] && return 0
  done
  return 1
}
