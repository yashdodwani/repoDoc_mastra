#!/bin/sh
# RepoDoc pre-push hook
# Validates staged changes against guardrails before push
# Installed by `repodoc init`

echo "🔍 RepoDoc: Validating changes..."

# Get staged diff
DIFF=$(git diff --staged)

if [ -z "$DIFF" ]; then
  echo "✅ RepoDoc: No staged changes to validate"
  exit 0
fi

# Run repodoc check with the diff
# Use npx to run from local node_modules or global install
npx repodoc check --diff="$DIFF"
EXIT_CODE=$?

if [ $EXIT_CODE -ne 0 ]; then
  echo "❌ RepoDoc: Push blocked due to guardrail violations"
  echo "   Fix the issues above or run 'git push --no-verify' to bypass"
  exit 1
fi

echo "✅ RepoDoc: All checks passed"
exit 0