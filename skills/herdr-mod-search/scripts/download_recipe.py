#!/usr/bin/env python3

"""Find and download the unique RECIPE.md matching supplied mod terms."""

from __future__ import annotations

import argparse
import base64
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path, PurePosixPath
from urllib.parse import quote

DEFAULT_OUTPUT_DIR = Path(tempfile.gettempdir()) / "gh-herdr-mod-triage"


def tokenize(value: str) -> set[str]:
    return set(re.findall(r"\w+", value.casefold()))


def matching_recipe_paths(recipes: dict[str, str], mod_terms: str) -> list[str]:
    terms = tokenize(mod_terms)
    if not terms:
        raise ValueError("Provide at least one alphanumeric mod term.")

    return sorted(path for path, content in recipes.items() if terms.issubset(tokenize(f"{path}\n{content}")))


def gh_api(endpoint: str) -> bytes:
    try:
        result = subprocess.run(
            ["gh", "api", endpoint],
            check=False,
            capture_output=True,
        )
    except FileNotFoundError as error:
        raise RuntimeError("GitHub CLI 'gh' is not installed or not on PATH.") from error

    if result.returncode:
        detail = (result.stderr or result.stdout).decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"gh api {endpoint} failed: {detail}")
    return result.stdout


def gh_api_json(endpoint: str) -> dict:
    try:
        value = json.loads(gh_api(endpoint))
    except json.JSONDecodeError as error:
        raise RuntimeError(f"gh api {endpoint} returned invalid JSON.") from error
    if not isinstance(value, dict):
        raise TypeError(f"gh api {endpoint} did not return a JSON object.")
    return value


def validate_repo(repo: str) -> tuple[str, str]:
    parts = repo.split("/")
    if len(parts) != 2 or not all(re.fullmatch(r"[A-Za-z0-9_.-]+", part) for part in parts):
        raise ValueError("Repository must be written as OWNER/REPO.")
    return parts[0], parts[1]


def get_recipe_blob_shas(repo: str) -> dict[str, str]:
    repository = gh_api_json(f"repos/{repo}")
    default_branch = repository.get("default_branch")
    if not isinstance(default_branch, str) or not default_branch:
        raise RuntimeError(f"Could not determine the default branch for {repo}.")

    tree = gh_api_json(f"repos/{repo}/git/trees/{quote(default_branch, safe='')}?recursive=1")
    if tree.get("truncated"):
        raise RuntimeError(f"The Git tree for {repo} was truncated; cannot safely find every RECIPE.md.")

    entries = tree.get("tree")
    if not isinstance(entries, list):
        raise TypeError(f"GitHub returned no file tree for {repo}.")

    recipes: dict[str, str] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise TypeError(f"GitHub returned an invalid file-tree entry for {repo}.")
        path = entry.get("path")
        if entry.get("type") != "blob" or not isinstance(path, str) or PurePosixPath(path).name != "RECIPE.md":
            continue

        blob_sha = entry.get("sha")
        if not isinstance(blob_sha, str):
            raise TypeError(f"GitHub did not return a blob SHA for {path}.")
        recipes[path] = blob_sha

    return recipes


def get_recipe_content(repo: str, path: str, blob_sha: str) -> bytes:
    blob = gh_api_json(f"repos/{repo}/git/blobs/{blob_sha}")
    if blob.get("encoding") != "base64" or not isinstance(blob.get("content"), str):
        raise RuntimeError(f"GitHub returned an unsupported blob for {path}.")
    try:
        encoded_content = "".join(blob["content"].split())
        return base64.b64decode(encoded_content, validate=True)
    except ValueError as error:
        raise RuntimeError(f"GitHub returned invalid base64 for {path}.") from error


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Find a matching RECIPE.md or download one by its exact repository path."
    )
    parser.add_argument("repo", help="GitHub repository in OWNER/REPO form")
    selection = parser.add_mutually_exclusive_group(required=True)
    selection.add_argument(
        "--mod-terms",
        help="Mod name or identifying terms from the preceding repository search",
    )
    selection.add_argument(
        "--recipe-path",
        help="Exact RECIPE.md path from the repository file tree (for example, mods/weather/RECIPE.md)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help=f"Directory for the selected recipe (default: {DEFAULT_OUTPUT_DIR})",
    )
    args = parser.parse_args()

    try:
        owner, repository_name = validate_repo(args.repo)
        recipe_blob_shas = get_recipe_blob_shas(args.repo)
        if not recipe_blob_shas:
            raise RuntimeError(f"No RECIPE.md files found in {args.repo}.")

        if args.recipe_path:
            if args.recipe_path not in recipe_blob_shas:
                candidates = "\n".join(f"  - {path}" for path in sorted(recipe_blob_shas))
                raise RuntimeError(
                    f"No RECIPE.md found at {args.recipe_path!r} in {args.repo}.\nAvailable recipes:\n{candidates}"
                )
            matches = [args.recipe_path]
            raw_recipes = {
                args.recipe_path: get_recipe_content(args.repo, args.recipe_path, recipe_blob_shas[args.recipe_path])
            }
        else:
            raw_recipes = {
                path: get_recipe_content(args.repo, path, blob_sha) for path, blob_sha in recipe_blob_shas.items()
            }
            decoded_recipes: dict[str, str] = {}
            for path, content in raw_recipes.items():
                try:
                    decoded_recipes[path] = content.decode("utf-8-sig")
                except UnicodeDecodeError as error:
                    raise RuntimeError(f"{path} is not valid UTF-8.") from error

            matches = matching_recipe_paths(decoded_recipes, args.mod_terms)
            if not matches:
                candidates = "\n".join(f"  - {path}" for path in sorted(raw_recipes))
                raise RuntimeError(
                    f"No RECIPE.md matched all terms in {args.mod_terms!r}.\nAvailable recipes:\n{candidates}"
                )
            if len(matches) > 1:
                candidates = "\n".join(f"  - {path}" for path in matches)
                identical_contents = len({raw_recipes[path] for path in matches}) == 1
                duplicate_note = " The matching recipes have identical contents." if identical_contents else ""
                raise RuntimeError(
                    f"Mod terms matched multiple RECIPE.md files in {args.repo}:"
                    f"{duplicate_note}\n{candidates}\n"
                    "Select the intended file with --recipe-path."
                )

        selected = PurePosixPath(matches[0])
        if selected.is_absolute() or ".." in selected.parts:
            raise RuntimeError(f"GitHub returned an unsafe recipe path: {matches[0]}")

        destination = args.output_dir / owner / repository_name
        for part in selected.parts:
            destination /= part
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(raw_recipes[matches[0]])
        print(f"Downloaded {args.repo}:{matches[0]} to {destination}")  # noqa: T201
        return 0
    except (RuntimeError, ValueError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)  # noqa: T201
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
