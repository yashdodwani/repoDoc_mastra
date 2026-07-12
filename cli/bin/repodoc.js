#!/usr/bin/env node
/** RepoDoc CLI - Autonomous AI Code Review & Bug Fixing */

import { program } from 'commander';
import chalk from 'chalk';
import { initCommand } from '../src/commands/init.js';
import { checkCommand } from '../src/commands/check.js';
import { statusCommand } from '../src/commands/status.js';

program
  .name('repodoc')
  .description('RepoDoc CLI - Autonomous AI Code Review & Bug Fixing')
  .version('1.0.0')
  .option('-v, --verbose', 'Enable verbose output')
  .hook('preAction', (thisCommand) => {
    if (thisCommand.opts().verbose) {
      console.log(chalk.gray(`[DEBUG] Running: ${thisCommand.name()}`));
    }
  });

program
  .command('init')
  .description('Initialize RepoDoc CLI with org config and install git hooks')
  .action(initCommand);

program
  .command('check')
  .description('Run guardrail validation on current staged diff')
  .option('--diff <diff>', 'Validate a specific diff string instead of git diff')
  .action(checkCommand);

program
  .command('status')
  .description('Show CLI configuration and hook status')
  .action(statusCommand);

program.parseAsync(process.argv).catch(err => {
  console.error(chalk.red('Error:'), err.message);
  process.exit(1);
});