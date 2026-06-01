from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from dataclasses import asdict, dataclass
from pathlib import Path


SCHEMA_VERSION = "diff-to-eval.v1"


@dataclass(frozen=True)
class ChangedFile:
    path: str
    status: str
    additions: int
    deletions: int


@dataclass(frozen=True)
class EvalCase:
    schema_version: str
    case_id: str
    title: str
    objective: str
    changed_files: list[ChangedFile]
    risk_tags: list[str]
    suggested_checks: list[str]
    expected_outcome: str
    notes: str


def read_diff(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    return Path(path).read_text(encoding="utf-8")


def status_from_paths(old_path: str, new_path: str) -> tuple[str, str]:
    if old_path == "/dev/null":
        return "added", clean_diff_path(new_path)
    if new_path == "/dev/null":
        return "deleted", clean_diff_path(old_path)
    return "modified", clean_diff_path(new_path)


def clean_diff_path(path: str) -> str:
    if path.startswith("a/") or path.startswith("b/"):
        return path[2:]
    return path


def parse_changed_files(diff_text: str) -> list[ChangedFile]:
    files: list[ChangedFile] = []
    current_path: str | None = None
    current_status = "modified"
    additions = 0
    deletions = 0
    old_path = ""

    def flush() -> None:
        nonlocal current_path, current_status, additions, deletions
        if current_path is not None:
            files.append(ChangedFile(current_path, current_status, additions, deletions))
        current_path = None
        current_status = "modified"
        additions = 0
        deletions = 0

    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            flush()
            match = re.match(r"diff --git\s+(.+?)\s+(.+)$", line)
            if match:
                old_path = match.group(1)
                current_path = clean_diff_path(match.group(2))
            continue
        if line.startswith("--- "):
            old_path = line[4:].strip()
            continue
        if line.startswith("+++ "):
            new_path = line[4:].strip()
            current_status, current_path = status_from_paths(old_path, new_path)
            continue
        if line.startswith("+") and not line.startswith("+++"):
            additions += 1
            continue
        if line.startswith("-") and not line.startswith("---"):
            deletions += 1

    flush()
    return files


def infer_risk_tags(files: list[ChangedFile]) -> list[str]:
    tags: set[str] = set()
    for changed in files:
        path = changed.path.lower()
        suffix = Path(path).suffix
        parts = set(Path(path).parts)

        if suffix in {".sh", ".bash", ".zsh"}:
            tags.add("shell")
        if suffix == ".py":
            tags.add("python")
        if suffix in {".js", ".jsx", ".ts", ".tsx"}:
            tags.add("javascript")
        if suffix in {".md", ".mdx", ".rst"}:
            tags.add("documentation")
        if suffix in {".yml", ".yaml", ".toml", ".json", ".ini", ".cfg"}:
            tags.add("configuration")
        if ".github" in parts or "workflows" in parts:
            tags.add("github-actions")
        if "test" in path or "tests" in parts:
            tags.add("tests")
        if any(word in path for word in ["auth", "secret", "token", "permission", "security", "deploy"]):
            tags.add("security")
        if any(word in path for word in ["script", "automation", "workflow", "ci"]):
            tags.add("automation")
        if any(word in path for word in ["ui", "view", "component", "screen", "css"]):
            tags.add("ui")

    return sorted(tags)


def suggested_checks(files: list[ChangedFile], tags: list[str]) -> list[str]:
    checks: list[str] = []
    paths = [changed.path for changed in files]

    if "shell" in tags:
        shell_files = " ".join(path for path in paths if Path(path).suffix in {".sh", ".bash", ".zsh"})
        if shell_files:
            checks.append(f"bash -n {shell_files}")
    if "python" in tags:
        checks.append("python -m unittest discover -s tests")
    if "javascript" in tags:
        checks.append("npm test")
    if "github-actions" in tags:
        checks.append("Review changed workflow permissions and trigger scope.")
    if "documentation" in tags and len(tags) == 1:
        checks.append("Review rendered Markdown links and examples.")
    if "security" in tags:
        checks.append("Review auth, secret, and permission boundaries manually.")
    if not checks:
        checks.append("Run the smallest test or manual check that proves this diff works.")

    return checks


def stable_case_id(title: str, diff_text: str) -> str:
    digest = hashlib.sha256((title + "\n" + diff_text).encode("utf-8")).hexdigest()[:12]
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-") or "diff-case"
    return f"{slug}-{digest}"


def build_case(
    diff_text: str,
    title: str,
    objective: str,
    expected_outcome: str,
    notes: str,
) -> EvalCase:
    files = parse_changed_files(diff_text)
    tags = infer_risk_tags(files)
    return EvalCase(
        schema_version=SCHEMA_VERSION,
        case_id=stable_case_id(title, diff_text),
        title=title,
        objective=objective,
        changed_files=files,
        risk_tags=tags,
        suggested_checks=suggested_checks(files, tags),
        expected_outcome=expected_outcome,
        notes=notes,
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="diff-to-eval")
    parser.add_argument("diff", help="Path to unified diff, or '-' to read from stdin.")
    parser.add_argument("--title", required=True, help="Human-readable eval case title.")
    parser.add_argument("--objective", default="", help="What the agent should accomplish.")
    parser.add_argument("--expect", default="", help="Expected correct outcome.")
    parser.add_argument("--notes", default="", help="Extra context for future evaluators.")
    parser.add_argument("--output", help="Write JSON to this path instead of stdout.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    diff_text = read_diff(args.diff)
    if not diff_text.strip():
        print("No diff content provided.", file=sys.stderr)
        return 2

    case = build_case(
        diff_text=diff_text,
        title=args.title,
        objective=args.objective,
        expected_outcome=args.expect,
        notes=args.notes,
    )

    payload = json.dumps(asdict(case), indent=2)
    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(payload + "\n", encoding="utf-8")
        print(output_path)
    else:
        print(payload)

    return 0

