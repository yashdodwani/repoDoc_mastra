"""Enkrypt AI Safety Gate Service for RepoDoc.

Provides a safety validation layer for code diffs before they are committed or merged.
Scans for secrets, high-entropy strings, unsafe patterns, and guardrail violations.
"""
import os
import re
import logging
from typing import Dict, Any, List
import httpx

logger = logging.getLogger(__name__)

ENKRYPT_API_KEY = os.environ.get("ENKRYPT_API_KEY")
ENKRYPT_API_URL = os.environ.get("ENKRYPT_API_URL", "https://api.enkryptai.com/v1")

# Built-in patterns for local-first validation (before calling Enkrypt API)
SECRET_PATTERNS = [
    (r"(?i)(api[_-]?key|secret[_-]?key|password|passwd|access[_-]?token|auth[_-]?token|private[_-]?key)\s*[=:]\s*['\"][^'\"]{8,}['\"]", "hardcoded_secret"),
    (r"(?i)(aws_access_key_id|aws_secret_access_key)\s*[=:]\s*['\"][A-Z0-9]{16,}['\"]", "aws_credential"),
    (r"gh[ps]_[A-Za-z0-9]{36,}", "github_token"),
    (r"sk-[A-Za-z0-9]{48,}", "openai_key"),
    (r"xox[baprs]-[A-Za-z0-9-]{10,}", "slack_token"),
    (r"[A-Za-z0-9]{20,}\.[A-Za-z0-9]{6,}\.[A-Za-z0-9_-]{27,}", "jwt_token"),
    (r"-----BEGIN (RSA|EC|DSA|OPENSSH) PRIVATE KEY-----", "private_key"),
]

HIGH_ENTROPY_PATTERN = re.compile(r"['\"][A-Za-z0-9+/=]{32,}['\"]")

UNSAFE_PATTERNS = [
    (r"\beval\s*\(", "eval_usage"),
    (r"\bexec\s*\(", "exec_usage"),
    (r"subprocess\.(run|call|Popen)\s*\([^)]*shell\s*=\s*True", "shell_injection"),
    (r"pickle\.loads?\s*\(", "pickle_deserialization"),
    (r"yaml\.load\s*\([^)]*Loader\s*=\s*yaml\.Loader", "yaml_unsafe_load"),
    (r"md5|sha1", "weak_hash"),
    (r"random\.random\(\)|Math\.random\(\)", "weak_random"),
    (r"SELECT.*FROM.*WHERE.*['\"].*\+.*['\"]", "sql_injection_pattern"),
    (r"innerHTML\s*=|dangerouslySetInnerHTML", "xss_risk"),
]


async def validate(code_diff: str, org_id: str) -> Dict[str, Any]:
    """Validate a code diff through Enkrypt AI safety gate.
    
    First runs local pattern checks, then calls Enkrypt API for deep analysis.
    
    Args:
        code_diff: Git diff text to validate
        org_id: Organization ID for policy context
    
    Returns:
        Dict with keys: safe (bool), violations (list), reason (str)
    """
    violations = []
    
    # Local fast checks (always run)
    local_violations = _run_local_checks(code_diff)
    violations.extend(local_violations)
    
    # Call Enkrypt AI API for deep analysis
    if ENKRYPT_API_KEY:
        api_violations = await _call_enkrypt_api(code_diff, org_id)
        violations.extend(api_violations)
    else:
        logger.warning("ENKRYPT_API_KEY not configured, skipping remote validation")
    
    # Determine safety
    critical_violations = [v for v in violations if v.get("severity") == "critical"]
    safe = len(critical_violations) == 0
    
    reason = "All checks passed" if safe else f"Found {len(critical_violations)} critical violation(s)"
    
    return {
        "safe": safe,
        "violations": violations,
        "reason": reason,
    }


def _run_local_checks(code_diff: str) -> List[Dict[str, Any]]:
    """Run fast local pattern-based checks on the diff."""
    violations = []
    
    # Only check added lines
    added_lines = []
    for line in code_diff.split('\n'):
        if line.startswith('+') and not line.startswith('+++'):
            added_lines.append(line[1:])
    
    added_text = '\n'.join(added_lines)
    if not added_text.strip():
        return violations
    
    # Check for secrets
    for pattern, rule_name in SECRET_PATTERNS:
        matches = re.finditer(pattern, added_text, re.MULTILINE)
        for match in matches:
            violations.append({
                "rule": rule_name,
                "severity": "critical",
                "message": f"Potential secret detected: {match.group()[:50]}...",
                "location": match.group()[:80],
            })
    
    # Check for high-entropy strings
    for match in HIGH_ENTROPY_PATTERN.finditer(added_text):
        # Skip if already caught by secret patterns
        if not any(v["location"] in match.group() for v in violations):
            violations.append({
                "rule": "high_entropy_string",
                "severity": "warning",
                "message": "High-entropy string detected (possible secret)",
                "location": match.group()[:80],
            })
    
    # Check for unsafe patterns
    for pattern, rule_name in UNSAFE_PATTERNS:
        matches = re.finditer(pattern, added_text, re.MULTILINE | re.IGNORECASE)
        for match in matches:
            violations.append({
                "rule": rule_name,
                "severity": "warning",
                "message": f"Unsafe pattern detected: {rule_name}",
                "location": match.group()[:80],
            })
    
    return violations


async def _call_enkrypt_api(code_diff: str, org_id: str) -> List[Dict[str, Any]]:
    """Call Enkrypt AI API for deep code analysis."""
    if not ENKRYPT_API_KEY:
        return []
    
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f"{ENKRYPT_API_URL}/scan",
                headers={
                    "Authorization": f"Bearer {ENKRYPT_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={
                    "code": code_diff,
                    "org_id": org_id,
                    "context": "git_diff",
                },
            )
            
            if response.status_code != 200:
                logger.warning(f"Enkrypt API error: {response.status_code} - {response.text}")
                return []
            
            data = response.json()
            violations = []
            
            for finding in data.get("findings", []):
                violations.append({
                    "rule": finding.get("rule_id", "enkrypt_finding"),
                    "severity": finding.get("severity", "warning"),
                    "message": finding.get("message", ""),
                    "location": finding.get("location", ""),
                    "source": "enkrypt_ai",
                })
            
            return violations
            
    except httpx.TimeoutException:
        logger.warning("Enkrypt API timeout")
        return []
    except Exception as e:
        logger.warning(f"Enkrypt API call failed: {e}")
        return []


def validate_sync(code_diff: str, org_id: str) -> Dict[str, Any]:
    """Synchronous version for CLI usage (local checks only)."""
    violations = _run_local_checks(code_diff)
    critical = [v for v in violations if v.get("severity") == "critical"]
    return {
        "safe": len(critical) == 0,
        "violations": violations,
        "reason": "Local checks only" if violations else "Local checks passed",
    }