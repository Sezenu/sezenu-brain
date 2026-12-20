"""Synthetic sources only."""

from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import session_sources as sources


class SessionSources(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.counts = Counter()

    def write(self, name, *rows):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        return path

    def scan(self, client="codex"):
        return list(sources.scan(client, self.root, self.counts))

    def test_claude(self):
        row = dict(type="user", cwd="/p", sessionId="s", timestamp="t",
                   message=dict(role="user", content="hello"))
        def content(value):
            return dict(row, message=dict(role="user", content=value))
        self.write("p/s.jsonl", row, dict(row, isSidechain=True), dict(row, isMeta=True),
                   dict(row, agentId="worker"), content("<command-name>"),
                   content([dict(type="tool_result"), dict(type="text", text="tool")]),
                   content([dict(type="text", text="one"), dict(type="text", text="two")]))
        self.write("p/subagents/child.jsonl", dict(row, sessionId="other"))
        self.assertEqual(self.scan("claude"), [("/p", "s", "t", "hello"), ("/p", "s", "t", "one\ntwo")])

    def test_codex(self):
        meta = dict(type="session_meta", payload=dict(id="s", cwd="/p"))
        event = dict(type="event_msg", timestamp="t", payload=dict(type="user_message", message="hello"))
        echo = dict(type="response_item", timestamp="t", payload=dict(type="message", role="user",
                    content=[dict(type="input_text", text="hello")]))
        self.write("sessions/y/m/d/s.jsonl", meta, echo, event, event)
        self.write("archived_sessions/s.jsonl", meta, echo)
        self.write("archived_sessions/legacy.jsonl", dict(meta, payload=dict(id="l", cwd="/p")), echo)
        for source in ("exec", {"subagent": "worker"}):
            self.write(f"sessions/{type(source).__name__}.jsonl",
                       dict(meta, payload=dict(id="bad", cwd="/p", source=source)), event)
        self.assertEqual(self.scan(), [("/p", "s", "t", "hello")] * 2 + [("/p", "l", "t", "hello")])
        self.assertEqual(self.counts["duplicate_records"], 1)
        self.assertEqual(self.counts["excluded_sessions"], 2)

    def test_databases(self):
        with closing(sqlite3.connect(self.root / "state_5.sqlite")) as db:
            db.executescript("""
                CREATE TABLE threads(id, cwd, source);
                CREATE TABLE thread_spawn_edges(child_thread_id);
                INSERT INTO threads VALUES ('s','/p','cli'),('worker','/p','cli'),('bot','/p','exec');
                INSERT INTO thread_spawn_edges VALUES ('worker');
            """)
        with closing(sqlite3.connect(self.root / "thread_history_1.sqlite")) as db:
            db.execute("CREATE TABLE thread_items(thread_id,item_type,item_json,created_at_ms)")
            for session in ("s", "worker", "bot"):
                db.execute("INSERT INTO thread_items VALUES (?, 'userMessage', ?, 1000)",
                           (session, json.dumps(dict(content=[dict(type="text", text="hello")]))))
            db.execute("INSERT INTO thread_items VALUES ('s','userMessage','bad',0)")
            db.commit()
        for sid in ("worker", "bot"):
            self.write("sessions/" + sid + ".jsonl", dict(type="session_meta", payload=dict(id=sid, cwd="/p")),
                       dict(type="event_msg", timestamp="t", payload=dict(type="user_message", message="excluded")))
        self.write("sessions/s.jsonl", dict(type="session_meta", payload=dict(id="s", cwd="/p")),
                   dict(type="event_msg", timestamp="t", payload=dict(type="user_message", message="hello")))
        (self.root / "state_5.sqlite-wal").write_bytes(b"pending")
        def snapshot():
            return {p.name: p.read_bytes() for p in self.root.iterdir() if p.is_file()}
        before = snapshot()
        self.assertEqual(self.scan(), [("/p", "s", "1970-01-01T00:00:01+00:00", "hello")])
        self.assertEqual(snapshot(), before)
        self.assertEqual(self.counts["wal_pending"], 1)
        self.assertEqual(self.counts["malformed_records"], 1)
        self.assertEqual(self.counts["duplicate_records"], 1)

        self.write("sessions/switched.jsonl", dict(type="session_meta", payload=dict(id="s", cwd="/p")),
                   dict(type="turn_context", payload=dict(cwd="/other")))
        self.assertFalse(self.scan())
        (self.root / "thread_history_1.sqlite").unlink()
        self.assertFalse(self.scan())

    def test_switched_directory(self):
        self.write("sessions/switched.jsonl", dict(type="session_meta", payload=dict(id="moving", cwd="/a")),
                   dict(type="turn_context", payload=dict(cwd="/b")),
                   dict(type="event_msg", timestamp="t", payload=dict(type="user_message", message="excluded")))
        self.assertFalse(self.scan())
        self.assertEqual(self.counts["ambiguous_directory"], 1)

    def test_limits_and_links(self):
        file = self.write("s.jsonl", "x" * 512,
                          dict(type="user", cwd="/p", sessionId="s", timestamp="t",
                               message=dict(role="user", content="after")))
        with patch.object(sources, "MAX_RECORD", 256):
            self.assertEqual(self.scan("claude"), [("/p", "s", "t", "after")])
        self.assertEqual(self.counts["oversized_records"], 1)
        (self.root / "duplicate.jsonl").hardlink_to(file)
        self.assertFalse(self.scan("claude"))
        self.assertEqual(self.counts["unsafe_path"], 2)
        with self.assertRaises(ValueError):
            self.scan("unknown")
