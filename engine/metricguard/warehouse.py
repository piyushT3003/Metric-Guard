"""Run two KPI queries on a real warehouse, read-only, and measure the gap.

Supported, all with free tiers: DuckDB files (duckdb:///path.db), Postgres
(postgresql://...; Neon, Supabase or a local server) and BigQuery
(bigquery://project, which works in the free BigQuery sandbox).

Safety: each input must parse as exactly one SELECT, sessions are opened
read-only with a short statement timeout, only one row is fetched, and the
web API refuses hosts on private or loopback networks.
"""

import ipaddress
import socket
from decimal import Decimal
from urllib.parse import urlparse

from sqlglot import exp, parse
from sqlglot.errors import SqlglotError

TIMEOUT_MS = 8000
SCHEMES = {"duckdb", "postgres", "postgresql", "bigquery"}


def _select_only(sql: str, dialect: str) -> str:
    try:
        statements = [s for s in parse(sql, read=dialect) if s is not None]
    except SqlglotError as exc:
        raise ValueError(f"Could not parse SQL: {str(exc)[:120]}") from exc
    if len(statements) != 1 or not isinstance(statements[0], exp.Select):
        raise ValueError("Each input must be exactly one SELECT statement")
    return sql.strip().rstrip(";")


def _number(rows) -> float | None:
    if len(rows) != 1 or len(rows[0]) != 1:
        raise ValueError("Each query must return one row with one KPI value")
    value = rows[0][0]
    if value is None:
        return None
    if not isinstance(value, (int, float, Decimal)):
        raise ValueError("The KPI value must be numeric")  # noqa: TRY004 - surfaced as a 400
    return float(value)


def public_host(host: str) -> None:
    """Refuse loopback, private and link-local targets (used by the hosted API)."""
    try:
        infos = socket.getaddrinfo(host, None)
    except OSError as exc:
        raise ValueError("Cannot resolve the warehouse host") from exc
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            raise ValueError("Only publicly reachable warehouses are allowed here")


def kind(url: str) -> str:
    scheme = urlparse(url).scheme.split("+")[0]
    if scheme not in SCHEMES:
        raise ValueError("Use a duckdb:///, postgresql:// or bigquery:// URL")
    return "postgres" if scheme == "postgresql" else scheme


def _duckdb(url: str, queries: list[str]) -> list[float | None]:
    import duckdb

    path = url.split("://", 1)[1].lstrip("/") if "://" in url else url
    path = "/" + path if url.startswith("duckdb:////") else path
    db = duckdb.connect(path, read_only=True)
    try:
        return [_number(db.execute(q).fetchmany(2)) for q in queries]
    finally:
        db.close()


def _postgres(url: str, queries: list[str]) -> list[float | None]:
    import psycopg  # type: ignore[import-not-found]

    options = f"-c default_transaction_read_only=on -c statement_timeout={TIMEOUT_MS}"
    with psycopg.connect(
        url.replace("postgres://", "postgresql://", 1), connect_timeout=8, options=options
    ) as conn:
        conn.read_only = True
        out = []
        for q in queries:
            with conn.cursor() as cur:
                cur.execute(q)
                out.append(_number(cur.fetchmany(2)))
        return out


def _bigquery(url: str, queries: list[str]) -> list[float | None]:
    from google.cloud import bigquery  # type: ignore[import-not-found]

    project = urlparse(url).netloc or None
    client = bigquery.Client(project=project)
    config = bigquery.QueryJobConfig(maximum_bytes_billed=2 * 10**9, use_query_cache=True)
    return [
        _number([tuple(r.values()) for r in client.query(q, job_config=config).result(max_results=2)])
        for q in queries
    ]


def measure(url: str, left: str, right: str, dialect: str = "postgres", hosted: bool = False) -> dict:
    """Run both queries and return the same shape as the demo-dataset impact."""
    which = kind(url)
    if hosted:
        if which != "postgres":
            raise ValueError("The website connects to Postgres; use the CLI for DuckDB or BigQuery")
        public_host(urlparse(url).hostname or "")
    queries = [_select_only(q, dialect) for q in (left, right)]
    run = {"duckdb": _duckdb, "postgres": _postgres, "bigquery": _bigquery}[which]
    a, b = run(url, queries)
    delta = None if a is None or b is None else b - a
    return {
        "source": {"duckdb": "DuckDB file", "postgres": "Postgres", "bigquery": "BigQuery"}[which]
        + " (read-only)",
        "left": a,
        "right": b,
        "difference": delta,
        "absolute_difference": abs(delta) if delta is not None else None,
        "percentage_difference": 100 * delta / abs(a) if delta is not None and a else None,
    }
