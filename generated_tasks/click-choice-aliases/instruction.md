# Feature Request: Canonical Option Aliases in `click.Choice`

## Context
CLI users frequently type shorthand aliases for verbose choice values (e.g., `"pg"` for `"postgres"`, or `"prod"` for `"production"`). Right now, `click.Choice` requires listing aliases as separate choices—which forces command functions to handle every alias manually and clutters `--help` output.

## Requirements
1. Extend `click.Choice.__init__` to accept an optional `aliases: cabc.Mapping[str, str] | None = None` parameter mapping alias strings to canonical choice strings.
2. Validate at initialization time that every canonical target value in `aliases.values()` exists in `self.choices` (respecting `case_sensitive`); if any target is not a valid choice, raise `ValueError`.
3. During conversion:
   - If the input matches a canonical choice directly, return the canonical choice as usual.
   - If the input matches a key in `aliases` (respecting `case_sensitive` when `case_sensitive=False`), resolve and return the corresponding canonical choice string.
   - Otherwise, fail with Click's standard invalid-choice message.
4. Keep `Choice.choices` and `--help` choice display clean (showing only the canonical choices, not duplicating every alias).
