# OpenMinion 0.1.24 SDK Findings (Cortensor Hackathon #5)

## Building Blocks Tested
- `openminion.Agent` & `openminion.APIRuntime.from_config_path(...)`
- `openminion.base.config.OpenMinionConfig` & `AgentProfileConfig`
- `openminion.tool` (`@tool(min_scope="READ_ONLY", idempotent=True)`)
- `openminion.api.queries.runs.list_runs`

## What Worked Cleanly
1. **`APIRuntime` + `OpenMinionConfig` isolation**: Passing explicit `home_root`, `data_root`, and `config.storage.path` makes embedding OpenMinion in repeatable workflows and `pytest` suites deterministic without polluting `~/.openminion`.
2. **`@tool(min_scope="READ_ONLY", idempotent=True)`**: Clean decorator API for wrapping Python audit functions with explicit safety metadata.
3. **`list_runs(..., session_id=..., runtime=runtime)`**: Inspectable SQLite run history makes multi-turn session verification straightforward.

## Rough Edges / Suggestions Observed During Build
1. **`AgentProfileConfig.default_channel` defaults to `""` (`invalid_channel`)**: Constructing `AgentProfileConfig(name="auditor", provider="echo")` without `default_channel="console"` raises `RuntimeError: inbound authenticity denied (reason=invalid_channel, mode=warn)` at turn execution time rather than failing at config validation or defaulting to `"console"`.
2. **`echo` provider rejects `provider_config_overrides={"model": ...}`**: Passing `model` in `provider_config_overrides` for `provider="echo"` raises `ConfigError: Runtime model overrides are not supported for the echo provider.`
3. **Profile key vs `AgentProfileConfig.name`**: `resolve_agent_config` requires `AgentProfileConfig.name` to match the key in `config.agents`.
4. **Dependency footprint on Windows**: Installing `openminion` pulls a full runtime dependency tree (`alembic`, `cryptography`, `sophiagraph`, `Pillow`, `psutil`, `tzdata`); a lightweight `sdk` extra would speed up headless CI containers.
