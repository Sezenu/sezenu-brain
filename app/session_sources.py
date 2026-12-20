"""Read explicit local history directories. Returned strings are untrusted data."""

from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import stat


MAX_RECORD = 1024 * 1024
MAX_SESSION_TEXT = 8 * MAX_RECORD
MAX_INPUT = 32 * 1024**3
MAX_ENTRIES = 100_000
MAX_ROWS = 1_000_000
MAX_JSONL_ROWS = 16_000_000
INTERACTIVE = ("cli", "desktop", "vscode", "appServer", "app-server")


def _safe(path, directory=False):
    info = path.lstat()
    if getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        return False
    if directory:
        return stat.S_ISDIR(info.st_mode)
    return stat.S_ISREG(info.st_mode) and info.st_nlink == 1


def _files(folder, depth, budget, counts):
    try:
        if not _safe(folder, True):
            counts["unsafe_path"] += 1
            return
        with os.scandir(folder) as entries:
            for entry in entries:
                if budget["entries"] <= 0:
                    counts["entry_limit"] += 1
                    return
                budget["entries"] -= 1
                path = Path(entry.path)
                if entry.name.casefold() == "subagents":
                    counts["subagents"] += 1
                elif depth and entry.is_dir(follow_symlinks=False):
                    yield from _files(path, depth - 1, budget, counts)
                elif path.suffix == ".jsonl" and _safe(path):
                    yield path
                elif path.suffix == ".jsonl" or entry.is_symlink():
                    counts["unsafe_path"] += 1
    except FileNotFoundError:
        counts["missing_path"] += 1
    except OSError:
        counts["read_errors"] += 1


def _string(value):
    if isinstance(value, str) and value.strip() and "\0" not in value:
        value.encode("utf-8")
        return value
    return ""


def _content(value, kind):
    if not isinstance(value, list):
        return ""
    parts = []
    for block in value:
        if not isinstance(block, dict) or block.get("type") != kind:
            return ""
        parts.append(_string(block.get("text")))
    return "\n".join(parts).strip()


def _claude(row):
    if (row.get("type") != "user" or row.get("isSidechain") or row.get("isMeta")
            or row.get("agentId") or row.get("isCompactSummary") or row.get("toolUseResult")
            or row.get("sourceToolAssistantUUID")):
        return
    message = row.get("message")
    if not isinstance(message, dict) or message.get("role") != "user":
        return
    value = message.get("content")
    body = _string(value) if isinstance(value, str) else _content(value, "text")
    if body and not body.lstrip().startswith("<"):
        return row.get("cwd"), row.get("sessionId"), row.get("timestamp"), body


def _jsonl(path, client, budget, counts, denied):
    # Buffer one bounded session so event messages can supersede their input echoes.
    cwd = session = ""
    events, inputs = [], []
    size = 0
    with path.open("rb") as stream:
        while True:
            if budget["bytes"] <= 0 or budget["rows"] <= 0:
                counts["input_limit"] += 1
                return
            raw = stream.readline(MAX_RECORD + 1)
            if not raw:
                break
            budget["bytes"] -= len(raw)
            budget["rows"] -= 1
            if len(raw) > MAX_RECORD:
                counts["oversized_records"] += 1
                # Large assistant images are common. Drain only this line in bounded chunks.
                while not raw.endswith(b"\n") and budget["bytes"] > 0:
                    raw = stream.readline(MAX_RECORD + 1)
                    if not raw:
                        break
                    budget["bytes"] -= len(raw)
                continue
            try:
                row = json.loads(raw.decode("utf-8"))
                if not isinstance(row, dict):
                    raise ValueError
                if client == "claude":
                    result = _claude(row)
                    if result:
                        yield result
                    else:
                        counts["ignored_records"] += 1
                    continue
                payload = row.get("payload")
                if not isinstance(payload, dict):
                    counts["ignored_records"] += 1
                    continue
                kind = row.get("type")
                if kind == "session_meta":
                    if session or payload.get("source", "cli") not in INTERACTIVE:
                        counts["excluded_sessions"] += 1
                        return
                    session, cwd = _string(payload.get("id")), _string(payload.get("cwd"))
                    if not session or not cwd:
                        raise ValueError
                    continue
                if kind == "turn_context" and payload.get("cwd", cwd) != cwd:
                    denied.add(session)
                    counts["ambiguous_directory"] += 1
                    return
                if not session:
                    counts["ignored_records"] += 1
                    continue
                if kind == "event_msg" and payload.get("type") == "user_message":
                    target, body = events, _string(payload.get("message"))
                elif (kind == "response_item" and payload.get("type") == "message"
                      and payload.get("role") == "user"):
                    target, body = inputs, _content(payload.get("content"), "input_text")
                    if body.startswith(("<", "# AGENTS.md instructions")):
                        body = ""
                else:
                    counts["ignored_records"] += 1
                    continue
                if body:
                    size += len(body)
                    if size > MAX_SESSION_TEXT:
                        counts["session_limit"] += 1
                        return
                    target.append((cwd, session, row.get("timestamp"), body))
            except (ValueError, RecursionError):
                counts["malformed_records"] += 1
    yield from events or inputs


def _sqlite(root, counts, denied):
    history = root / "thread_history_1.sqlite"
    state = root / "state_5.sqlite"
    try:
        available = history.exists()
        for path in ((state, history) if available else (state,)):
            if not _safe(path):
                counts["unsafe_path"] += 1
                return
            try:
                if Path(str(path) + "-wal").lstat().st_size:
                    counts["wal_pending"] += 1
            except FileNotFoundError:
                pass
        # immutable prevents SQLite from creating or updating journal and SHM files.
        suffix = "?mode=ro&immutable=1"
        with closing(sqlite3.connect(history.as_uri() + suffix if available else ":memory:", uri=True)) as db:
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA query_only=ON")
            db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 8 * MAX_RECORD)
            ticks = iter(range(20_000))
            db.set_progress_handler(lambda: next(ticks, None) is None, 10_000)
            db.execute("ATTACH DATABASE ? AS metadata", (state.as_uri() + suffix,))
            for schema, table in (("metadata", "threads"),
                                  ("metadata", "thread_spawn_edges")):
                if not db.execute(
                    f"SELECT 1 FROM {schema}.sqlite_schema WHERE name=? AND type='table' "
                    "AND rootpage > 0", (table,)
                ).fetchone():
                    counts["unsupported_schema"] += 1
                    return
            for (sid,) in db.execute("""SELECT id FROM metadata.threads
                     WHERE source IS NULL OR source NOT IN (?, ?, ?, ?, ?)
                     UNION SELECT child_thread_id FROM metadata.thread_spawn_edges LIMIT ?""",
                     (*INTERACTIVE, MAX_ROWS + 1)):
                if isinstance(sid, str):
                    denied.add(sid)
                if len(denied) > MAX_ROWS:
                    counts["input_limit"] += 1
                    return
            if not available:
                counts["missing_database"] += 1
                return
            if not db.execute("SELECT 1 FROM main.sqlite_schema WHERE name='thread_items' AND type='table' AND rootpage>0").fetchone():
                counts["unsupported_schema"] += 1
                return
            rows = db.execute("""
                SELECT t.cwd, t.id, i.created_at_ms,
                       CASE WHEN length(CAST(i.item_json AS BLOB)) <= ? THEN i.item_json END
                FROM main.thread_items i JOIN metadata.threads t ON t.id=i.thread_id
                WHERE i.item_type='userMessage'
                  AND t.source IN (?, ?, ?, ?, ?)
                  AND NOT EXISTS (SELECT 1 FROM metadata.thread_spawn_edges e
                                  WHERE e.child_thread_id=t.id)
                LIMIT ?
            """, (MAX_RECORD, *INTERACTIVE, MAX_ROWS + 1))
            total = 0
            for index, (cwd, session, millis, raw) in enumerate(rows):
                total += len(raw) if isinstance(raw, (bytes, str)) else 0
                if index >= MAX_ROWS or total > MAX_INPUT:
                    counts["input_limit"] += 1
                    return
                if raw is None:
                    counts["oversized_records"] += 1
                    continue
                try:
                    item = json.loads(raw)
                    if not isinstance(item, dict) or item.get("type", "userMessage") != "userMessage":
                        raise ValueError
                    stamp = datetime.fromtimestamp(millis / 1000, timezone.utc).isoformat()
                    body = _content(item.get("content"), "text")
                    if not body:
                        raise ValueError
                    yield cwd, session, stamp, body
                except (ValueError, TypeError, RecursionError, OverflowError, OSError):
                    counts["malformed_records"] += 1
    except FileNotFoundError:
        counts["missing_database"] += 1
    except (OSError, sqlite3.Error):
        counts["database_errors"] += 1


def scan(client, root, counts):
    """Yield cwd, session ID, timestamp and text. Prefer checkpointed SQLite sessions."""
    if client not in ("claude", "codex"):
        raise ValueError("Expected claude or codex")
    root = Path(root)
    if root.drive.startswith("\\\\") or str(root).startswith("//") or ".." in root.parts:
        counts["unsafe_path"] += 1
        return
    root = root.absolute()
    try:
        if not all(_safe(p, True) for p in (*reversed(root.parents), root)):
            counts["unsafe_path"] += 1
            return
    except OSError:
        counts["read_errors"] += 1
        return
    budget = dict(entries=MAX_ENTRIES, rows=MAX_JSONL_ROWS, bytes=MAX_INPUT)
    seen, denied = set(), set()

    def unique(records):
        current = set()
        for record in records:
            try:
                if not all(_string(field) for field in record):
                    raise ValueError
            except ValueError:
                counts["malformed_records"] += 1
                continue
            session = record[1]
            if session in denied:
                counts["excluded_sessions"] += 1
                continue
            if session in seen:
                counts["duplicate_records"] += 1
                continue
            current.add(session)
            yield record
        seen.update(current)

    # Codex can carry the same thread in two sources. Resolve exclusions before
    # yielding either copy. Keep only bounded user text, never assistant media.
    codex = client == "codex"
    locations = [(root / "sessions", 3), (root / "archived_sessions", 3)] if codex else [(root, 1)]
    pending, used = [], 0
    for folder, depth in locations:
        for path in _files(folder, depth, budget, counts):
            try:
                records = _jsonl(path, client, budget, counts, denied)
                if not codex:
                    yield from unique(records)
                else:
                    batch = list(records)
                    used += sum(sum(len(v) for v in row if isinstance(v, str)) + 256 for row in batch)
                    if used > 64 * MAX_RECORD:
                        counts["input_limit"] += 1
                        return
                    if batch:
                        pending.append(batch)
            except OSError:
                counts["read_errors"] += 1
            if min(budget.values()) <= 0:
                return
    if codex:
        before = sum(counts[key] for key in ("database_errors", "unsafe_path", "unsupported_schema", "input_limit"))
        yield from unique(_sqlite(root, counts, denied))
        if sum(counts[key] for key in ("database_errors", "unsafe_path", "unsupported_schema", "input_limit")) > before:
            return
        for batch in pending:
            yield from unique(batch)
