# Feature Request: Command Hierarchy Breadcrumb Helper on `click.Context`

## Context
In nested multi-command CLI applications (such as `app db migrate up`), subcommands often need a clean string representation of the full invocation path from the root command down to the currently executing subcommand for structured logging, telemetry, or error banners.

## Requirements
1. Add a method `command_breadcrumb(self, sep: str = " > ") -> str` on `click.Context`.
2. Traverse the `Context.parent` chain from the current context up to the root context.
3. Collect each context's display name (falling back to `"<unknown>"` if a context has no name) in root-to-leaf order and join them using `sep`.
4. Ensure calling `ctx.command_breadcrumb()` on a standalone root command returns just that command's name without any separator, and calling it inside nested `click.Group` subcommands returns the full path joined by `sep`.
