# RepoDoc CLI

Command-line interface for RepoDoc - an autonomous AI-powered code review and bug-fixing system.

## Installation

```bash
# From npm (when published)
npm install -g repodoc-cli

# Or from source
cd cli
npm install
npm link
```

## Quick Start

```bash
# Initialize in a git repository
cd your-project
repodoc init

# Manually check staged changes
repodoc check

# View configuration status
repodoc status
```

## Commands

### `repodoc init`

Initializes RepoDoc in the current repository:

1. Prompts for backend URL, organization ID, and Featherless API key
2. Saves configuration to `~/.repodoc/config.json`
3. Installs a `pre-push` git hook that blocks pushes with guardrail violations

```bash
repodoc init
```

### `repodoc check`

Runs guardrail validation on the current staged diff (or working directory if nothing staged).

Exits with code 0 if safe, 1 if critical violations found.

```bash
# Check staged changes
git add .
repodoc check

# Check specific diff (for CI/integration)
repodoc check --diff="$(git diff HEAD~1)"
```

### `repodoc status`

Shows current configuration and git hook status.

```bash
repodoc status
```

## Git Hook

The `pre-push` hook runs `repodoc check` on staged changes before every push.

If violations are found, the push is blocked:
```
❌ RepoDoc: Push blocked due to guardrail violations
   Run 'repodoc check' to see details
```

To bypass the hook (not recommended):
```bash
git push --no-verify
```

## Configuration

Configuration is stored in `~/.repodoc/config.json`:

```json
{
  "backendUrl": "https://your-repodoc-backend.com",
  "orgId": "uuid-organization-id",
  "featherlessApiKey": "sk-...",
  "cliToken": "jwt-token-for-api-auth",
  "rulesCount": 12
}
```

## Guardrail Rules

The CLI enforces the following rules locally (as a fast first pass):

### Critical (blocking)
- Hardcoded secrets (API keys, passwords, tokens)
- GitHub tokens (`ghp_`, `ghs_`)
- OpenAI keys (`sk-`)
- Slack tokens (`xoxb-`, `xoxp-`)
- JWT tokens
- Private keys

### Warning (non-blocking, shown but allowed)
- High-entropy strings (possible secrets)
- `eval()` / `exec()` usage
- Shell injection risks
- Pickle deserialization
- Unsafe YAML loading
- SQL injection patterns
- XSS risks (`innerHTML`, `dangerouslySetInnerHTML`)

### Info (informational)
- Weak hashes (MD5, SHA1)
- Weak random number generators

The backend provides additional validation via Enkrypt AI for deeper analysis.

## Integration with Backend

The CLI communicates with the RepoDoc backend API:

- `GET /api/v1/rules/{org_id}` - Fetch guardrail profile
- `POST /api/v1/validate` - Validate diff through Enkrypt AI
- `GET /api/v1/stats/{org_id}` - Get agent history stats
- `POST /api/v1/orgs` - Create organization
- `GET /api/v1/orgs/{org_id}/token` - Get CLI session token

## Development

```bash
cd cli
npm install
npm run lint
npm test
```

## License

MIT