/** repodoc check - Manually run guardrail check on current staged diff */
import { program } from 'commander';
import chalk from 'chalk';
import { execSync } from 'child_process';

export async function checkCommand(options) {
  let diff = '';
  
  if (options.diff) {
    diff = options.diff;
  } else {
    try {
      // Get staged diff
      diff = execSync('git diff --staged', { encoding: 'utf-8', stdio: 'pipe' });
      
      if (!diff.trim()) {
        // No staged changes, check working directory
        diff = execSync('git diff HEAD', { encoding: 'utf-8', stdio: 'pipe' });
      }
    } catch (error) {
      console.error(chalk.red('Error getting git diff:'), error.message);
      process.exit(1);
    }
  }

  if (!diff.trim()) {
    console.log(chalk.green('✅ No changes to check'));
    process.exit(0);
  }

  console.log(chalk.blue('\n🔍 RepoDoc: Running guardrail validation...\n'));

  // TODO: Call backend /api/v1/validate endpoint
  // For now, run local validation
  const result = await localValidate(diff);

  if (result.safe) {
    console.log(chalk.green('✅ RepoDoc: All checks passed'));
    if (result.violations.length > 0) {
      console.log(chalk.yellow('\n⚠️  Warnings (non-blocking):'));
      result.violations.forEach(v => {
        console.log(chalk.yellow(`   - [${v.severity}] ${v.message}`));
      });
    }
    process.exit(0);
  } else {
    console.log(chalk.red('❌ RepoDoc: Guardrail violations found:\n'));
    result.violations.forEach((v, i) => {
      const color = v.severity === 'critical' ? chalk.red : chalk.yellow;
      console.log(color(`   ${i + 1}. [${v.severity.toUpperCase()}] ${v.message}`));
      if (v.location) {
        console.log(chalk.gray(`      ${v.location.substring(0, 100)}`));
      }
    });
    console.log('');
    process.exit(1);
  }
}

async function localValidate(diff) {
  const violations = [];
  const lines = diff.split('\n');
  
  for (const line of lines) {
    if (!line.startsWith('+') || line.startsWith('+++')) continue;
    
    const content = line.substring(1);
    
    // Secret patterns
    const secretPatterns = [
      { pattern: /(api[_-]?key|secret[_-]?key|password|passwd|access[_-]?token|auth[_-]?token|private[_-]?key)\s*[=:]\s*['"][^'"]{8,}['"]/i, rule: 'hardcoded_secret', severity: 'critical' },
      { pattern: /gh[ps]_[A-Za-z0-9]{36,}/, rule: 'github_token', severity: 'critical' },
      { pattern: /sk-[A-Za-z0-9]{48,}/, rule: 'openai_key', severity: 'critical' },
      { pattern: /xox[baprs]-[A-Za-z0-9-]{10,}/, rule: 'slack_token', severity: 'critical' },
      { pattern: /[A-Za-z0-9]{20,}\.[A-Za-z0-9]{6,}\.[A-Za-z0-9_-]{27,}/, rule: 'jwt_token', severity: 'critical' },
      { pattern: /-----BEGIN (RSA|EC|DSA|OPENSSH) PRIVATE KEY-----/, rule: 'private_key', severity: 'critical' },
    ];
    
    for (const { pattern, rule, severity } of secretPatterns) {
      if (pattern.test(content)) {
        violations.push({
          rule,
          severity,
          message: `Potential ${rule.replace('_', ' ')} detected`,
          location: content.trim().substring(0, 80),
        });
      }
    }
    
    // High entropy strings
    if (/['"][A-Za-z0-9+/=]{32,}['"]/.test(content)) {
      violations.push({
        rule: 'high_entropy_string',
        severity: 'warning',
        message: 'High-entropy string detected (possible secret)',
        location: content.trim().substring(0, 80),
      });
    }
    
    // Unsafe patterns
    const unsafePatterns = [
      { pattern: /\beval\s*\(/, rule: 'eval_usage', severity: 'warning' },
      { pattern: /\bexec\s*\(/, rule: 'exec_usage', severity: 'warning' },
      { pattern: /subprocess\.(run|call|Popen)\s*\([^)]*shell\s*=\s*True/, rule: 'shell_injection', severity: 'warning' },
      { pattern: /pickle\.loads?\s*\(/, rule: 'pickle_deserialization', severity: 'warning' },
      { pattern: /yaml\.load\s*\([^)]*Loader\s*=\s*yaml\.Loader/, rule: 'yaml_unsafe_load', severity: 'warning' },
      { pattern: /md5|sha1/, rule: 'weak_hash', severity: 'info' },
      { pattern: /random\.random\(\)|Math\.random\(\)/, rule: 'weak_random', severity: 'info' },
      { pattern: /SELECT.*FROM.*WHERE.*['\"].*\+.*['\"]/, rule: 'sql_injection_pattern', severity: 'warning' },
      { pattern: /innerHTML\s*=|dangerouslySetInnerHTML/, rule: 'xss_risk', severity: 'warning' },
    ];
    
    for (const { pattern, rule, severity } of unsafePatterns) {
      if (pattern.test(content)) {
        violations.push({
          rule,
          severity,
          message: `Unsafe pattern: ${rule.replace('_', ' ')}`,
          location: content.trim().substring(0, 80),
        });
      }
    }
  }
  
  const critical = violations.filter(v => v.severity === 'critical');
  return {
    safe: critical.length === 0,
    violations,
    reason: critical.length > 0 ? `${critical.length} critical violation(s)` : 'Local validation only',
  };
}