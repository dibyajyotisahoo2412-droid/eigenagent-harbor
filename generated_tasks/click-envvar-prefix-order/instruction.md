# Feature Request: Ordered Environment Variable Fallback Prefixes

## Context
During application migrations or multi-tenant deployments, organizations often transition from legacy environment variable prefixes (e.g., `LEGACY_APP_`) to modern prefixes (e.g., `NEW_APP_`). Currently, Click supports only a single automatic environment-variable prefix per context.

## Requirements
1. Extend `click.Context.__init__` to accept an optional `envvar_prefixes: cabc.Sequence[str] | None = None` parameter (default `None`).
2. When resolving an automatic environment variable for a parameter (when automatic environment lookup is enabled and no explicit `envvar` matched):
   - If `ctx.envvar_prefixes` is configured, check `<PREFIX>_<PARAM_NAME>` (uppercased, hyphens replaced by underscores) in the exact order given in `ctx.envvar_prefixes`, returning the first matching non-empty environment variable value.
   - If none of `ctx.envvar_prefixes` match (or `ctx.envvar_prefixes` is not set), fall back to the existing single-prefix automatic lookup behavior.
3. Preserve explicit `envvar=...` priority over automatic prefix lookups and do not alter existing automatic prefix behavior when `envvar_prefixes` is `None`.
