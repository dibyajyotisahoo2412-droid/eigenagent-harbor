# Feature Request: Mutually Exclusive Option Groups in `click.Option`

## Context
When building complex command-line interfaces, certain options cannot be used together in the same invocation (for example, `--json` and `--yaml` output format flags, or `--local` and `--remote` execution modes). Currently, Click developers must manually write mutual-exclusion checks inside every command body.

## Requirements
1. Extend `click.Option.__init__` (and support passing it through `@click.option(...)`) to accept an optional parameter `mutually_exclusive: cabc.Sequence[str] | None = None`.
2. Store the configured sequence of conflicting parameter names (matching Click's internal parameter names, e.g., `"json_output"` for `--json-output`) on the `Option` instance.
3. During option parsing/resolution on a `Context`:
   - Only treat an option as explicitly provided by the user if its value came from the command line, environment variable, or prompt (do **not** trigger false conflicts merely because another option has a static `default` value!).
   - If the current option was explicitly provided and at least one parameter named in `mutually_exclusive` was also explicitly provided in the same context, raise a `click.UsageError` clearly identifying both conflicting options.
4. Preserve all existing `Option` flags, defaults, `is_flag`, `multiple`, and `required` behaviors.
