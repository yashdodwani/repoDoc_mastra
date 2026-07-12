/** repodoc status - Show org config and hook status */
import { program } from 'commander';
import chalk from 'chalk';
import fs from 'fs';
import path from 'path';
import os from 'os';
import { checkConfig } from './init.js';

export async function statusCommand() {
  const config = await checkConfig();
  
  console.log(chalk.blue('\n📋 RepoDoc CLI Status\n'));
  
  // Config
  console.log(chalk.bold('Configuration:'));
  console.log(`  Backend URL:  ${chalk.cyan(config.backendUrl)}`);
  console.log(`  Organization: ${chalk.cyan(config.orgId)}`);
  console.log(`  Config file:  ${chalk.gray(path.join(os.homedir(), '.repodoc', 'config.json'))}`);
  console.log('');
  
  // Git hook status
  const gitDir = path.join(process.cwd(), '.git');
  const hookFile = path.join(gitDir, 'hooks', 'pre-push');
  
  console.log(chalk.bold('Git Hook:'));
  if (fs.existsSync(gitDir)) {
    if (fs.existsSync(hookFile)) {
      const hookContent = fs.readFileSync(hookFile, 'utf-8');
      if (hookContent.includes('RepoDoc')) {
        console.log(`  Status:       ${chalk.green('✅ Installed')}`);
        console.log(`  Location:     ${chalk.gray(hookFile)}`);
      } else {
        console.log(`  Status:       ${chalk.yellow('⚠️  Exists (not RepoDoc)')}`);
      }
    } else {
      console.log(`  Status:       ${chalk.red('❌ Not installed')}`);
      console.log(`  Run ${chalk.cyan('repodoc init')} to install`);
    }
  } else {
    console.log(`  Status:       ${chalk.gray('Not a git repository')}`);
  }
  
  console.log('');
}