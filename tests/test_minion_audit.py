"""Tests for MinionAudit and OpenMinion 0.1 SDK integration."""

from __future__ import annotations

import json
from pathlib import Path

from minion_audit.agent_runner import run_audit_workflow
from minion_audit.tools import (
    check_test_surface,
    generate_readiness_report,
    scan_repo_hygiene,
    scan_secret_leaks,
)


def _create_sample_repo(root: Path, *, with_secret: bool = False) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "README.md").write_text("# Sample Repo\n", encoding="utf-8")
    (root / "LICENSE").write_text("MIT\n", encoding="utf-8")
    (root / ".gitignore").write_text(".env\n", encoding="utf-8")
    (root / "pyproject.toml").write_text("[project]\nname='sample'\n", encoding="utf-8")
    (root / "tests").mkdir()
    (root / "tests" / "test_basic.py").write_text("def test_ok(): assert True\n", encoding="utf-8")
    if with_secret:
        (root / "config.py").write_text("AWS_KEY = 'AKIA1234567890ABCDEF'\n", encoding="utf-8")
    return root


def test_clean_repo_scores_100_and_ready(tmp_path: Path) -> None:
    repo = _create_sample_repo(tmp_path / "clean_repo")
    report = json.loads(generate_readiness_report(str(repo)))
    assert report["score"] == 100
    assert report["verdict"] == "READY"
    assert report["leak_count"] == 0
    assert report["test_file_count"] == 1


def test_secret_leak_drops_verdict_to_needs_attention(tmp_path: Path) -> None:
    repo = _create_sample_repo(tmp_path / "leaky_repo", with_secret=True)
    leaks = json.loads(scan_secret_leaks(str(repo)))
    assert leaks["leak_count"] == 1
    assert leaks["findings"][0]["pattern"] == "aws_access_key"

    report = json.loads(generate_readiness_report(str(repo)))
    assert report["verdict"] == "NEEDS_ATTENTION"


def test_hygiene_and_test_surface_tools(tmp_path: Path) -> None:
    repo = _create_sample_repo(tmp_path / "hygiene_repo")
    hygiene = json.loads(scan_repo_hygiene(str(repo)))
    assert hygiene["hygiene"]["has_readme"] is True
    assert hygiene["hygiene"]["committed_env_file"] is False

    tests_info = json.loads(check_test_surface(str(repo)))
    assert tests_info["test_file_count"] == 1


def test_openminion_agent_session_and_persisted_runs(tmp_path: Path) -> None:
    repo = _create_sample_repo(tmp_path / "audited_repo")
    state_dir = tmp_path / "state"
    outcome = run_audit_workflow(
        str(repo),
        state_dir=state_dir,
        session_id="audit-e2e-session",
    )

    assert outcome["report"]["score"] == 100
    assert outcome["persisted_run_count"] == 2
    assert len(outcome["turns"]) == 2
    assert all(t["state"] == "completed" for t in outcome["turns"])
    assert "score=100" in outcome["turns"][0]["text"]
