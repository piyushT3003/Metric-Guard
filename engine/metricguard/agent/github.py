"""Open a pull request with verified changes on the configured demo repository."""

import base64
import json
import os
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen


def target() -> str | None:
    repo = os.getenv("MG_PR_REPO", "").strip()
    return repo if repo and os.getenv("GITHUB_TOKEN") else None


def _call(method: str, path: str, body: dict | None = None) -> dict:
    request = Request(
        "https://api.github.com" + path,
        data=json.dumps(body).encode() if body is not None else None,
        method=method,
        headers={
            "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
            "Accept": "application/vnd.github+json",
            "User-Agent": "MetricGuard-Agent",
        },
    )
    with urlopen(request, timeout=15) as response:
        return json.loads(response.read() or b"{}")


def open_pull_request(title: str, body: str, changes: list[dict], branch: str) -> dict:
    repo = target()
    if repo is None:
        raise ValueError("Pull requests are not configured on this deployment")
    base = _call("GET", f"/repos/{repo}")["default_branch"]
    head = _call("GET", f"/repos/{repo}/git/ref/heads/{quote(base)}")["object"]["sha"]
    try:
        _call(
            "POST",
            f"/repos/{repo}/git/refs",
            {"ref": "refs/heads/" + branch, "sha": head},
        )
    except HTTPError as exc:
        if exc.code != 422:  # 422: the branch already exists from an identical run
            raise
    for change in changes:
        path = quote(change["path"])
        payload = {
            "message": f"Align {change['path']} with the certified metric dictionary",
            "content": base64.b64encode(change["content"].encode()).decode(),
            "branch": branch,
        }
        try:
            payload["sha"] = _call(
                "GET", f"/repos/{repo}/contents/{path}?ref={quote(branch)}"
            )["sha"]
        except HTTPError as exc:
            if exc.code != 404:
                raise
        _call("PUT", f"/repos/{repo}/contents/{path}", payload)
    try:
        pull = _call(
            "POST",
            f"/repos/{repo}/pulls",
            {"title": title, "body": body, "head": branch, "base": base},
        )
    except HTTPError as exc:
        if exc.code != 422:
            raise
        existing = _call(
            "GET", f"/repos/{repo}/pulls?head={repo.split('/')[0]}:{quote(branch)}"
        )
        if not existing:
            raise
        pull = existing[0]
    return {
        "opened": True,
        "url": pull["html_url"],
        "number": pull["number"],
        "repo": repo,
    }
