import { program } from 'commander';
import inquirer from 'inquirer';
import fs from 'fs';
import path from 'path';
import os from 'os';

const CONFIG_DIR = path.join(os.homedir(), '.repodoc');
const CONFIG_FILE = path.join(CONFIG_DIR, 'config.json');

export async function initCommand() {
  console.log('\n🚀 RepoDoc CLI Initialization\n');
  
  // Check if already configured
  if (fs.existsSync(CONFIG_FILE)) {
    const { overwrite } = await inquirer.prompt([
      {
        type: 'confirm',
        name: 'overwrite',
        message: 'Configuration already exists. Overwrite?',
        default: false,
      },
    ]);
    if (!overwrite) {
      console.log('❌ Initialization cancelled.');
      return;
    }
  }

  const answers = await inquirer.prompt([
    {
      type: 'input',
      name: 'backendUrl',
      message: 'Backend API URL:',
      default: 'http://localhost:8000',
      validate: (input) => input.startsWith('http') || 'Must be a valid URL starting with http(s)://',
    },
    {
      type: 'input',
      name: 'orgId',
      message: 'Organization ID:',
      validate: (input) => input.length > 0 || 'Organization ID is required',
    },
    {
      type: 'password',
      name: 'featherlessApiKey',
      message: 'Featherless API Key (for local model calls):',
      mask: '*',
    },
  ]);

  // Create config directory
  fs.mkdirSync(CONFIG_DIR, { recursive: true });

  // Save config
  const config = {
    backendUrl: answers.backendUrl.replace(/\/$/, ''),
    orgId: answers.orgId,
    featherlessApiKey: answers.featherlessApiKey,
    createdAt: new Date().toISOString(),
  };
  fs.writeFileSync(CONFIG_FILE, JSON.stringify(config, null, 2));

  console.log('\n✅ Configuration saved to', CONFIG_FILE);

  // Install git pre-push hook
  await installPrePushHook();

  console.log('\n🎉 RepoDoc CLI initialized successfully!');
  console.log('\nNext steps:');
  console.log('  1. Run `repodoc check` to manually validate staged changes');
  console.log('  2. Push to trigger pre-push validation automatically');
  console.log('  3. Run `repodoc status` to see configuration');
}

async function installPrePushHook() {
  const gitDir = path.join(process.cwd(), '.git');
  if (!fs.existsSync(gitDir)) {
    console.log('\n⚠️  Not a git repository. Skipping hook installation.');
    console.log('   Run `repodoc init` from within a git repo to install the hook.');
    return;
  }

  const hooksDir = path.join(gitDir, 'hooks');
  const hookFile = path.join(hooksDir, 'pre-push');
  
  const hookContent = `#!/bin/sh
# RepoDoc pre-push hook
# Validates staged changes against guardrails before push

echo "🔍 RepoDoc: Validating changes..."

# Get staged diff
DIFF=$(git diff --staged)

if [ -z "$DIFF" ]; then
  echo "✅ RepoDoc: No staged changes to validate"
  exit 0
fi

# Run repodoc check
npx repodoc check --diff="$DIFF"
EXIT_CODE=$?

if [ $EXIT_CODE -ne 0 ]; then
  echo "❌ RepoDoc: Push blocked due to guardrail violations"
  echo "   Fix the issues above or run 'git push --no-verify' to bypass"
  exit 1
fi

echo "✅ RepoDoc: All checks passed"
exit 0
`;

  fs.writeFileSync(hookFile, hookContent);
  fs.chmodSync(hookFile, 0o755);

  console.log('\n🔧 Installed pre-push hook to', hookFile);
}

export async function checkConfig() {
  if (!fs.existsSync(CONFIG_FILE)) {
    console.log('❌ Not initialized. Run `repodoc init` first.');
    process.exit(1);
  }
  
  const config = JSON.parse(fs.readFileSync(CONFIG_FILE, 'utf-8'));
  return config;
}