"""Explicit local passage index. Cached vectors never establish eligibility."""
from contextlib import closing
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile

import brain

APP_ID = 1396856369
FORMAT = "passages-2"


def identity(model):
    folder = Path(model)
    if str(model).startswith(("//", "\\")) or not folder.is_dir():
        raise ValueError("Choose a trusted, complete local model directory.")
    profile = folder / "sezenu-encoder.json"
    settings = json.loads(profile.read_text(encoding="utf8")) if profile.is_file() else {}
    if not isinstance(settings, dict) or settings.get("profile", "plain") not in ("plain", "e5"):
        raise ValueError("Unknown encoder profile.")
    runtime = settings.get("runtime", "sentence-transformers")
    if runtime not in ("onnx", "sentence-transformers"):
        raise ValueError("Unknown encoder runtime.")
    digest = hashlib.sha256((FORMAT + str(folder.resolve())).encode())
    for file in sorted(folder.rglob("*")):
        if not file.is_file() or file.suffix not in (".json", ".onnx", ".safetensors", ".model", ".txt", ".data"):
            continue
        info = file.stat()
        digest.update(repr((file.relative_to(folder).as_posix(), info.st_size, info.st_mtime_ns,
                            info.st_ctime_ns, info.st_ino)).encode())
    return digest.hexdigest(), settings.get("profile", "plain"), runtime


@lru_cache(maxsize=1)
def _onnx(directory, revision):
    from tokenizers import Tokenizer
    import onnxruntime as ort
    folder = Path(directory)
    tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
    tokenizer.enable_truncation(256)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 4
    opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_BASIC
    session = ort.InferenceSession(str(folder / "model_quantized.onnx"), sess_options=opts,
                                   providers=["CPUExecutionProvider"])
    return tokenizer, session


def onnx_vectors(model, texts, revision):
    import numpy as np
    tokenizer, session = _onnx(str(model), revision)
    result = []
    for text in texts:
        encoded = tokenizer.encode(text)
        fields = {"input_ids": encoded.ids, "attention_mask": encoded.attention_mask,
                  "token_type_ids": encoded.type_ids}
        feed = {key.name: np.asarray([fields[key.name]], dtype=np.int64) for key in session.get_inputs()}
        hidden = session.run(None, feed)[0][0]
        if hidden.ndim != 2:
            raise ValueError("Expected token embeddings.")
        mask = feed["attention_mask"][0, :, None]
        vector = (hidden * mask).sum(axis=0)
        length = np.linalg.norm(vector)
        if not np.isfinite(length) or length == 0:
            raise ValueError("Invalid embedding.")
        result.append((vector / length).astype("<f4"))
    return np.asarray(result)


def pieces(note):
    import re
    # One vector always corresponds to one complete hook excerpt. Respect paragraphs
    # and prefer sentence ends so the supporting clause survives the hook budget.
    text = note.body.strip() or note.title
    for paragraph in re.split(r"\n\s*\n", text):
        text = " ".join(paragraph.split())
        start = 0
        while start < len(text):
            end = min(start + 205, len(text))
            if end < len(text):
                breaks = list(re.finditer(r"[.?!。！？](?:\s+|(?=[^\x00-\x7f]))", text[start:end]))
                boundary = start + breaks[-1].end() if breaks else 0
                if boundary > start + 100:
                    end = boundary
                else:
                    split = text.rfind(" ", start + 140, end)
                    if split > start:
                        end = split
            yield text[start:end].strip()
            if end >= len(text):
                break
            start = end - 38
            space = text.find(" ", start, start + 18)
            if space >= 0:
                start = space + 1


def windows(note):
    for piece in pieces(note):
        text = note.title[:200] + " " + piece
        yield hashlib.sha256(text.encode()).hexdigest(), piece, text


def index_file(root, project):
    name = hashlib.sha256(brain.component(project).casefold().encode()).hexdigest()[:24]
    path = brain.check(root / (".vectors-" + name + ".sqlite3"))
    if path.exists() and (not path.is_file() or path.stat().st_nlink != 1):
        raise ValueError("Unsafe vector index path.")
    return path


def reader(path):
    db = sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)
    db.execute("pragma trusted_schema=off")
    if db.execute("pragma application_id").fetchone()[0] != APP_ID:
        db.close()
        raise ValueError("Not a Sezenu vector index.")
    return db


def eligible(root, project):
    from recall import _safe
    folder = brain.project_folder(root, project)
    if not folder.is_dir():
        raise ValueError("Choose an existing project.")
    pool = brain.current_notes(list(brain.notes(root, folder)))
    open_tasks = {n.source for n in brain.tasks(pool) if n.status == "open"}
    return [n for n in pool if _safe(n) and n.kind != "completion" and
            (n.kind != "task" or n.source in open_tasks)]


def build(root, project, model, *, refresh=False):
    """Commit each completed note to a resumable cache, then remove obsolete rows."""
    import semantic
    path = index_file(root, project)
    revision, profile, _ = identity(model)
    pool = eligible(root, project)
    if path.exists():
        with closing(reader(path)):
            pass
    else:
        # A sibling takes the folder's Windows permissions. A private temporary folder would not.
        handle, name = tempfile.mkstemp(dir=root, prefix=".vector-", suffix=".tmp")
        os.close(handle)
        staged = Path(name)
        try:
            with closing(sqlite3.connect(staged)) as db:
                db.executescript(f"""PRAGMA application_id={APP_ID};
                CREATE TABLE vectors (source TEXT, hash TEXT, revision TEXT, data BLOB,
                    PRIMARY KEY(source,hash)) WITHOUT ROWID;""")
            os.link(staged, path)
        finally:
            staged.unlink(missing_ok=True)
    stats = dict(notes=len(pool), encoded=0, reused=0, removed=0)
    with closing(sqlite3.connect(path)) as db:
        db.execute("pragma trusted_schema=off")
        db.execute("pragma secure_delete=ON")
        db.execute("CREATE TEMP TABLE live (source TEXT PRIMARY KEY)")
        for note in pool:
            source = note.source
            db.execute("INSERT INTO live VALUES (?)", (source,))
            old = set() if refresh else {row[0] for row in db.execute(
                "SELECT hash FROM vectors WHERE source=? AND revision=?", (source, revision))}
            parts = {key: text for key, _, text in windows(note)}
            pending = [key for key in parts if key not in old]
            stats["reused"] += len(parts) - len(pending)
            for start in range(0, len(pending), 32):
                keys = pending[start:start+32]
                vectors = semantic._encode(model, [("passage: " if profile == "e5" else "") + parts[k] for k in keys])
                with db:
                    for key, vector in zip(keys, vectors, strict=True):
                        blob = vector.astype("<f4").tobytes()
                        db.execute("INSERT OR REPLACE INTO vectors VALUES (?,?,?,?)", (source, key, revision, blob))
                        stats["encoded"] += 1
            with db:
                stale = [k for k, in db.execute("SELECT hash FROM vectors WHERE source=?", (source,)) if k not in parts]
                db.executemany("DELETE FROM vectors WHERE source=? AND hash=?", [(source, k) for k in stale])
                stats["removed"] += len(stale)
        with db:
            stats["removed"] += db.execute("DELETE FROM vectors WHERE source NOT IN (SELECT source FROM live)").rowcount
    return stats


def lookup(root, project, model, pool, queries, *, hook=False):
    """Read only current, content-matched vectors. Store neither query nor passage text."""
    import semantic
    revision, profile, _ = identity(model)
    path = index_file(root, project) if project else None
    if not path or not path.is_file():
        return None
    import numpy as np
    prefix = "query: " if profile == "e5" else ""
    encoded = None
    if hook:
        from warm_encoder import request
        encoded = request(root, project, revision, queries)
    if encoded is None:
        encoded = semantic._encode(model, [prefix + q for q in queries])
    queries_matrix = np.asarray(encoded, dtype="<f4")
    result = []
    with closing(reader(path)) as db:
        for note in pool:
            available = {key: (piece, text) for key, piece, text in windows(note)}
            best = None
            for key, data in db.execute("SELECT hash,data FROM vectors WHERE source=? AND revision=?",
                                        (note.source, revision)):
                if key not in available or len(data) != queries_matrix.shape[1] * 4:
                    continue
                score = float(np.max(queries_matrix @ np.frombuffer(data, dtype="<f4")))
                if not -1.001 <= score <= 1.001:
                    continue
                if not best or score > best[0]:
                    best = score, note, available[key][0]
                del available[key]
            # Never silently treat a partial or mismatched index as complete.
            # Re-encode only the current missing windows, without writing during recall.
            if available:
                pending = list(available.values())
                for offset in range(0, len(pending), 32):
                    batch = pending[offset:offset + 32]
                    rows = semantic._encode(model, [("passage: " if profile == "e5" else "") + text
                                                    for _, text in batch])
                    for (piece, _), vector in zip(batch, rows, strict=True):
                        score = float(np.max(queries_matrix @ vector))
                        if -1.001 <= score <= 1.001 and (not best or score > best[0]):
                            best = score, note, piece
            if best:
                result.append(best)
    return sorted(result, key=lambda item: -item[0])
