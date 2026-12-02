# MinionAudit — OpenMinion 0.1 Repository Readiness Agent

Built for **Cortensor Hackathon #5** (`$1,150 USD` prize pool).

**MinionAudit** is a repeatable repository release & security readiness agent powered by the **OpenMinion 0.1 Python SDK** (`Agent`, `APIRuntime`, `@tool`, `OpenMinionConfig`, `list_runs`).

## OpenMinion Building Blocks Exercised

- **`@tool(min_scope="READ_ONLY", idempotent=True)`**: `scan_repo_hygiene`, `scan_secret_leaks`, `check_test_surface`, `generate_readiness_report`.
- **`OpenMinionConfig` + `APIRuntime.from_config_path(...)`**: Isolated SQLite state (`state.db`), `home_root`, and `data_root` configuration supporting `cortensor-portal`, `openai`, `ollama`, and `echo`.
- **`Agent` + `session_id` Continuity**: Multi-turn audit and follow-up summary within a shared session.
- **`list_runs(...)` Diagnostics**: Verifies persisted run records in SQLite after execution.

## Quickstart & Tests

```bash
pip install -e .
pytest
python -m minion_audit.agent_runner .
```

See [SDK_FINDINGS.md](SDK_FINDINGS.md) for what worked cleanly and rough edges observed in OpenMinion `0.1.24`.
