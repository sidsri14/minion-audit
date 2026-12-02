"""OpenMinion 0.1 SDK runner for MinionAudit."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from openminion import Agent, APIRuntime
from openminion.api.queries.runs import list_runs
from openminion.base.config import AgentProfileConfig, OpenMinionConfig, save_config

from .tools import (
    check_test_surface,
    generate_readiness_report,
    scan_repo_hygiene,
    scan_secret_leaks,
)


def build_runtime(
    state_dir: Path,
    *,
    provider: str = "echo",
    model: str = "echo",
) -> APIRuntime:
    """Create an isolated APIRuntime backed by SQLite in state_dir."""
    state_dir.mkdir(parents=True, exist_ok=True)
    config = OpenMinionConfig()
    config.runtime.log_level = "ERROR"
    config.storage.path = str(state_dir / "state.db")

    overrides = {"model": model} if provider != "echo" and model else {}
    profile = AgentProfileConfig(
        name="auditor",
        provider=provider,
        default_channel="console",
        provider_config_overrides=overrides,
    )
    config.agents["auditor"] = profile
    config.default_agent = "auditor"

    config_path = state_dir / "agents.json"
    save_config(config, str(config_path))
    return APIRuntime.from_config_path(
        str(config_path),
        home_root=state_dir,
        data_root=state_dir / "data",
    )


def run_audit_workflow(
    repo_path: str,
    *,
    state_dir: Path,
    session_id: str = "minion-audit-session",
    provider: str = "echo",
    model: str = "echo",
) -> dict[str, Any]:
    """Execute a repeatable multi-turn repository readiness audit via OpenMinion."""
    runtime = build_runtime(state_dir, provider=provider, model=model)
    try:
        report_json = json.loads(generate_readiness_report(repo_path))
        with Agent(
            runtime=runtime,
            agent_id="auditor",
            instructions=(
                "You are MinionAudit, a repository release and security readiness auditor. "
                "Use the repository audit tools and summarize findings concisely."
            ),
            tools=[
                scan_repo_hygiene,
                scan_secret_leaks,
                check_test_surface,
                generate_readiness_report,
            ],
            session_id=session_id,
        ) as agent:
            first = agent.run(
                f"Audit repository {repo_path}. Readiness score={report_json.get('score')}, "
                f"verdict={report_json.get('verdict')}."
            )
            followup = agent.run(
                "List the top release blockers or confirm readiness in one sentence."
            )

        runs = list_runs(None, session_id=session_id, runtime=runtime)["runs"]
        return {
            "session_id": session_id,
            "report": report_json,
            "turns": [
                {"run_id": first.run_id, "state": first.run_state, "text": first.text},
                {"run_id": followup.run_id, "state": followup.run_state, "text": followup.text},
            ],
            "persisted_run_count": len(runs),
        }
    finally:
        runtime.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Run MinionAudit using OpenMinion 0.1 SDK.")
    parser.add_argument("repo_path", nargs="?", default=".")
    parser.add_argument("--state-dir", default=".minion-audit-state")
    parser.add_argument("--provider", default="echo")
    parser.add_argument("--model", default="echo")
    args = parser.parse_args()

    result = run_audit_workflow(
        args.repo_path,
        state_dir=Path(args.state_dir),
        provider=args.provider,
        model=args.model,
    )
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
