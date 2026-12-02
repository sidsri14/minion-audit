"""Deterministic repository release & security readiness tools for OpenMinion."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from openminion import tool

SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("github_pat", re.compile(r"\bghp_[A-Za-z0-9]{36}\b")),
    ("private_key_header", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
)

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build"}


@tool(min_scope="READ_ONLY", idempotent=True)
def scan_repo_hygiene(repo_path: str) -> str:
    """Check essential release hygiene files (LICENSE, README, .gitignore, manifest)."""
    root = Path(repo_path).resolve()
    if not root.is_dir():
        return json.dumps({"error": f"Directory not found: {repo_path}"})

    checks = {
        "has_readme": any((root / name).exists() for name in ("README.md", "README.rst", "README.txt")),
        "has_license": any((root / name).exists() for name in ("LICENSE", "LICENSE.md", "LICENSE.txt")),
        "has_gitignore": (root / ".gitignore").exists(),
        "has_manifest": any(
            (root / name).exists() for name in ("pyproject.toml", "package.json", "Cargo.toml", "go.mod")
        ),
        "committed_env_file": (root / ".env").exists(),
    }
    return json.dumps({"repo": str(root), "hygiene": checks}, indent=2)


@tool(min_scope="READ_ONLY", idempotent=True)
def scan_secret_leaks(repo_path: str) -> str:
    """Scan text files in the repository for accidental hardcoded secret patterns."""
    root = Path(repo_path).resolve()
    if not root.is_dir():
        return json.dumps({"error": f"Directory not found: {repo_path}"})

    findings: list[dict[str, Any]] = []
    scanned_files = 0
    for path in root.rglob("*"):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if not path.is_file() or path.stat().st_size > 256_000:
            continue
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        scanned_files += 1
        rel = str(path.relative_to(root))
        for label, pattern in SECRET_PATTERNS:
            if pattern.search(content):
                findings.append({"file": rel, "pattern": label})

    return json.dumps(
        {"scanned_files": scanned_files, "leak_count": len(findings), "findings": findings},
        indent=2,
    )


@tool(min_scope="READ_ONLY", idempotent=True)
def check_test_surface(repo_path: str) -> str:
    """Count test files and CI workflow definitions in the repository."""
    root = Path(repo_path).resolve()
    if not root.is_dir():
        return json.dumps({"error": f"Directory not found: {repo_path}"})

    test_files: list[str] = []
    for path in root.rglob("*"):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.is_file() and ("test" in path.name.lower() or "spec" in path.name.lower()):
            test_files.append(str(path.relative_to(root)))

    workflows_dir = root / ".github" / "workflows"
    ci_workflows = (
        [p.name for p in workflows_dir.glob("*.y*ml")] if workflows_dir.is_dir() else []
    )
    return json.dumps(
        {"test_file_count": len(test_files), "ci_workflows": ci_workflows, "sample_tests": test_files[:10]},
        indent=2,
    )


@tool(min_scope="READ_ONLY", idempotent=True)
def generate_readiness_report(repo_path: str) -> str:
    """Compute an overall 0-100 release readiness score from hygiene, secret, and test checks."""
    hygiene_data = json.loads(scan_repo_hygiene(repo_path))
    if "error" in hygiene_data:
        return json.dumps(hygiene_data)
    secrets_data = json.loads(scan_secret_leaks(repo_path))
    tests_data = json.loads(check_test_surface(repo_path))

    h = hygiene_data["hygiene"]
    score = 0
    if h["has_readme"]:
        score += 20
    if h["has_license"]:
        score += 20
    if h["has_gitignore"]:
        score += 15
    if h["has_manifest"]:
        score += 15
    if not h["committed_env_file"]:
        score += 10
    if secrets_data["leak_count"] == 0:
        score += 10
    if tests_data["test_file_count"] > 0:
        score += 10

    verdict = "READY" if score >= 85 and secrets_data["leak_count"] == 0 else "NEEDS_ATTENTION"
    return json.dumps(
        {
            "repo": hygiene_data["repo"],
            "score": score,
            "verdict": verdict,
            "hygiene": h,
            "leak_count": secrets_data["leak_count"],
            "test_file_count": tests_data["test_file_count"],
            "ci_workflows": tests_data["ci_workflows"],
        },
        indent=2,
    )
