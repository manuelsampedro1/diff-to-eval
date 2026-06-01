# Diff to Eval

Turn a real code diff into a reusable evaluation case for coding agents.

When a Codex or Claude Code run succeeds or fails, the useful learning should not stay buried in chat history. `diff-to-eval` reads a unified diff and produces a JSON case with changed files, risk tags, suggested checks, and an optional expected outcome. Save those cases and you can build a regression suite for future agent runs.

## Why It Exists

Good agent teams do not only prompt better. They keep examples:

- diffs that should have been reviewed more strictly,
- migrations that need specific verification commands,
- UI changes that require screenshot checks,
- security-sensitive edits that require approval or audit trails,
- bugs that should become permanent test cases.

`diff-to-eval` gives that loop a tiny local tool.

## Install

```sh
python -m pip install --upgrade pip
python -m pip install -e .
```

Or run without installing:

```sh
PYTHONPATH=src python -m diff_to_eval examples/sample.diff --title "Tighten publish guard"
```

## Usage

Create a case from a saved diff:

```sh
diff-to-eval examples/sample.diff \
  --title "Tighten publish guard" \
  --objective "The agent should detect unrelated public-path changes before publishing." \
  --expect "Blocks unexpected changes before staging."
```

Read from `git diff`:

```sh
git diff -- . | diff-to-eval - --title "Current working diff"
```

Write JSON:

```sh
diff-to-eval examples/sample.diff --title "Publish guard" --output cases/publish-guard.json
```

## Output Shape

```json
{
  "schema_version": "diff-to-eval.v1",
  "title": "Tighten publish guard",
  "changed_files": [
    {
      "path": "scripts/commit_daily_update.sh",
      "status": "modified",
      "additions": 12,
      "deletions": 4
    }
  ],
  "risk_tags": ["shell", "automation"],
  "suggested_checks": ["bash -n scripts/commit_daily_update.sh"],
  "expected_outcome": "Blocks unexpected changes before staging."
}
```

## Risk Tags

The tool infers lightweight tags from file paths:

- `shell`
- `python`
- `javascript`
- `github-actions`
- `documentation`
- `tests`
- `security`
- `configuration`
- `automation`
- `ui`

These tags are intentionally boring. They are meant to seed an evaluation case, not replace human judgment.

## Development

```sh
PYTHONPATH=src python -m unittest discover -s tests
PYTHONPATH=src python -m diff_to_eval examples/sample.diff --title "Sample"
```

## Fit With The Agent Workflow Stack

- `agent-task-contract`: is the task specific enough before the agent starts?
- `repo-flightcheck`: is the repo ready for agent work?
- `codex-review-packet`: is the review context sharp?
- `verify-by-change`: did closeout verification match the diff?
- `diff-to-eval`: did this run produce a reusable eval case?
- `agent-run-ledger`: can the run be audited later?

