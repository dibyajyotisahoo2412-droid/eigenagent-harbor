# Feature Request: Step Validation Support in `click.IntRange`

## Context
`click.IntRange` currently validates lower (`min`) and upper (`max`) bounds for integer CLI options and arguments, with optional open-bound semantics (`min_open`, `max_open`). Many CLI tools also require integers to align with a fixed increment step (e.g., batch sizes divisible by 8, or port offsets starting at 8000 in increments of 10).

## Requirements
1. Update `click.IntRange.__init__` so it accepts an optional keyword/positional parameter `step: int | None = None` (default `None`).
2. Validate `step` at initialization time: if `step is not None` and `step <= 0`, raise `ValueError("step must be a positive integer")`.
3. During value conversion/validation:
   - First preserve all existing `min`, `max`, `min_open`, `max_open`, and `clamp` behavior.
   - If `step is not None`, determine the anchor offset: use `self.min` if `self.min is not None`, otherwise `0`.
   - Check that `(value - anchor) % self.step == 0`.
   - If the value does not satisfy the step constraint, fail validation using Click's standard parameter error mechanism with a clear message mentioning the required step size (e.g., `is not a valid step of {step}`).
4. Do not break any existing `IntRange` or `FloatRange` behavior.
