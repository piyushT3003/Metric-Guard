"""Load SQL models from the bundled sample project or a public GitHub repository."""

import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen

SAMPLE = "sample"
SAMPLE_DIR = Path(__file__).with_name("sample_dbt")
GITHUB_URL = re.compile(
    r"^https://github\.com/([A-Za-z0-9_.-]{1,100})/([A-Za-z0-9_.-]{1,100}?)(?:\.git)?"
    r"(?:/tree/([A-Za-z0-9_./-]{1,200}))?/?$"
)
MAX_FILES = 80
MAX_FILE_BYTES = 64_000
SKIP_DIRS = {"target", "dbt_packages", "dbt_modules", "node_modules", "logs"}


@dataclass(frozen=True)
class Project:
    name: str
    source: str
    files: dict[str, str]
    truncated: bool = False
    repo: str | None = None
    ref: str | None = None
    notes: list[str] = field(default_factory=list)


def parse_source(source: str) -> tuple[str, str, str | None] | None:
    """Return (owner, repo, ref) for a GitHub URL, None for the sample, or raise."""
    source = source.strip()
    if source == SAMPLE:
        return None
    match = GITHUB_URL.match(source)
    if not match:
        raise ValueError(
            "Use the sample project or a https://github.com/owner/repo URL"
        )
    return match.group(1), match.group(2), match.group(3)


def render_dbt(sql: str) -> str:
    """Compile the common dbt Jinja forms to plain SQL table names."""
    sql = re.sub(r"\{#.*?#\}", "", sql, flags=re.DOTALL)
    sql = re.sub(r"\{%-?.*?-?%\}", "", sql, flags=re.DOTALL)

    def call(match: re.Match) -> str:
        args = re.findall(r"['\"]([^'\"]+)['\"]", match.group(2))
        if match.group(1) in {"ref", "source"} and args:
            return args[-1]
        return ""

    sql = re.sub(r"\{\{-?\s*(\w+)\s*\((.*?)\)\s*-?\}\}", call, sql, flags=re.DOTALL)
    sql = re.sub(r"\{\{.*?\}\}", "NULL", sql, flags=re.DOTALL)
    return sql.strip().rstrip(";").strip()


def _get(url: str, raw: bool = False) -> bytes:
    headers = {
        "User-Agent": "MetricGuard-Agent",
        "Accept": "application/vnd.github+json",
    }
    token = os.getenv("GITHUB_TOKEN")
    if token and not raw:
        headers["Authorization"] = "Bearer " + token
    with urlopen(Request(url, headers=headers), timeout=10) as response:
        return response.read(MAX_FILE_BYTES + 1)


def _wanted(path: str) -> bool:
    folders = path.split("/")[:-1]
    return path.endswith(".sql") and not any(
        part in SKIP_DIRS or part.startswith(".") for part in folders
    )


@lru_cache(maxsize=8)
def load(source: str) -> Project:
    location = parse_source(source)
    if location is None:
        files = {
            p.relative_to(SAMPLE_DIR).as_posix(): p.read_text(encoding="utf-8")
            for p in sorted(SAMPLE_DIR.rglob("*.sql"))
        }
        return Project("shop_analytics (sample dbt project)", SAMPLE, files)
    owner, repo, ref = location
    api = f"https://api.github.com/repos/{owner}/{repo}"
    if not ref:
        ref = json.loads(_get(api))["default_branch"]
    tree = json.loads(_get(f"{api}/git/trees/{quote(ref, safe='')}?recursive=1"))
    blobs = [
        item["path"]
        for item in tree.get("tree", [])
        if item.get("type") == "blob"
        and _wanted(item["path"])
        and item.get("size", 0) <= MAX_FILE_BYTES
    ]
    blobs.sort(key=lambda p: (not p.startswith("models/"), p))
    chosen = blobs[:MAX_FILES]

    def fetch(path: str) -> tuple[str, str]:
        url = f"https://raw.githubusercontent.com/{owner}/{repo}/{quote(ref)}/{quote(path)}"
        return path, _get(url, raw=True)[:MAX_FILE_BYTES].decode("utf-8", "replace")

    with ThreadPoolExecutor(8) as pool:
        files = dict(pool.map(fetch, chosen))
    notes = [] if blobs else ["No .sql files found in the repository tree"]
    return Project(
        f"{owner}/{repo}@{ref}",
        source,
        files,
        truncated=len(blobs) > len(chosen) or bool(tree.get("truncated")),
        repo=f"{owner}/{repo}",
        ref=ref,
        notes=notes,
    )
