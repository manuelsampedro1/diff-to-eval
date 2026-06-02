# AGENTS.md

## Goal

Maintain `diff-to-eval` as a small, dependency-free Python CLI that turns real unified diffs into reusable JSON evaluation cases for coding-agent workflows.

## Constraints

- Keep the package local-first and standard-library only.
- Preserve the `diff-to-eval.v1` JSON schema unless a migration note is added.
- Do not add network calls, telemetry, hosted eval services, or model-specific scoring.
- Treat inferred risk tags and suggested checks as review seeds, not final truth.

## Verification

Run these before closing meaningful changes:

```sh
make test
make lint
make build
PYTHONPATH=src python3 -m diff_to_eval examples/sample.diff --title "Sample"
```

If package metadata or install behavior changes, also run:

```sh
python3 -m pip install -e .
diff-to-eval examples/sample.diff --title "Sample"
```

## Commit Expectations

- Commit only real behavior, verification, documentation, or packaging improvements.
- Keep the working tree clean after generated caches are removed.
- Do not commit secrets, virtualenvs, build artifacts, generated cases, or egg-info metadata.
