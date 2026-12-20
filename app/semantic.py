"""Read-only discovery with optional local passage retrieval."""
import heapq
import json
import math
from pathlib import Path
import re

import brain

COMMANDS = ("semantic", "smart-links", "duplicates", "serendipity")


def register(commands):
    descriptions = ("Search words or blend with local vectors.", "Suggest missing wiki links.",
                    "Review possible duplicate notes.", "Find less obvious connections.")
    for name, help_text in zip(COMMANDS, descriptions):
        parser = commands.add_parser(name, help=help_text)
        if name != "duplicates":
            parser.add_argument("query", metavar="query" if name == "semantic" else "source",
                                type=brain.line)
        parser.add_argument("--project", type=brain.component)
        parser.add_argument("--limit", type=int, default=5)
        parser.add_argument("--model", type=Path, help="Trusted local Sentence Transformers directory.")
        parser.add_argument("--json", action="store_true")


def _encode(model, texts):
    folder = Path(model)
    if not str(model).strip() or str(model).startswith(("//", "\\")) or not folder.is_dir():
        raise ValueError("Use a trusted local model directory, or omit --model for lexical mode.")
    import os
    from vector_index import identity, onnx_vectors
    revision, profile, runtime = identity(folder)
    if runtime == "onnx":
        try:
            return onnx_vectors(folder, texts, revision)
        except Exception as exc:
            raise ValueError("Check onnxruntime, tokenizers and the local ONNX files.") from exc
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise ValueError("Install sentence-transformers separately or omit --model.") from exc
    try:
        encoder = SentenceTransformer(str(folder.resolve()), local_files_only=True,
                                      trust_remote_code=False, token=False,
                                      model_kwargs={"use_safetensors": True})
        return encoder.encode(texts, normalize_embeddings=True, convert_to_numpy=True,
                              show_progress_bar=False)
    except Exception as exc:
        raise ValueError("Could not encode locally. Check the model directory and dependencies.") from exc


def _links(note):
    return {target.strip().casefold().removesuffix(".md")
            for target in re.findall(r"\[\[([^|\]#\n]+)", note.body)}


def _linked(note, targets):
    return note.source[:-3].casefold() in targets or Path(note.source).stem.casefold() in targets


def _result(note, score, reason, query=()):
    return dict(source=note.source, title=note.title, score=round(score, 4), reason=reason,
                excerpt=brain.clipped(brain.excerpt(note, list(query)), 220))


def _similarity(vectors, i, j):
    if vectors is None:
        return 0.0
    return max(0., min(1., float(vectors[i] @ vectors[j])))


def _pairs(pool, bodies, vectors):
    words = [set(brain.normalize(body)) for body in bodies]
    for i, first in enumerate(pool):
        if not words[i]:
            continue
        for j in range(i + 1, len(pool)):
            if not words[j]:
                continue
            if bodies[i] == bodies[j]:
                score, reason = 1., "Identical body text"
            else:
                overlap = len(words[i] & words[j])
                lexical = overlap / (len(words[i]) + len(words[j]) - overlap)
                cosine = _similarity(vectors, i, j)
                if overlap >= 5 and lexical >= .8:
                    score, reason = lexical, f"Body vocabulary overlap {lexical:.0%}"
                elif cosine >= .93:
                    score, reason = cosine, f"Similar body vectors {cosine:.2f}"
                else:
                    continue
            yield dict(_result(first, score, reason), other=pool[j].source)


def discover(root, command, query="", *, project=None, limit=5, model=None):
    """Use an open vault root. Source paths are matched against admitted notes only."""
    if command not in COMMANDS or limit < 1:
        raise ValueError("Use a discovery command and a positive limit.")
    root = Path(root)
    folder = brain.project_folder(root, project) if project is not None else root
    pool = brain.current_notes(list(brain.notes(root, folder)))
    if command == "duplicates" and len(pool) > 500:
        raise ValueError("Compare up to 500 current notes at once. Narrow with --project.")
    anchor = None
    if command in ("smart-links", "serendipity"):
        anchor = next((i for i, n in enumerate(pool) if n.source == query), None)
        if anchor is None:
            raise ValueError("Choose a current vault-relative source within scope.")
    if command == "semantic" and not brain.normalize(query):
        raise ValueError("Use a query containing words.")
    bodies = [n.body.partition("\n## Related\n")[0].strip() for n in pool]
    texts = bodies if command == "duplicates" else [
        n.title + "\n" + body for n, body in zip(pool, bodies)]
    if command == "semantic":
        import retrieval
        matches = retrieval.search(pool, query, root=root, project=project, model=model, limit=limit)
        rows = [dict(source=note.source, title=note.title, score=round(score, 4), reason=why,
                     excerpt=brain.clipped(passage, 540)) for score, note, passage, why in matches]
        return {"mode": "hybrid" if model is not None else "lexical", "results": rows}
    prefix = ""
    if model is not None:
        from vector_index import identity
        if identity(model)[1] == "e5":
            prefix = "query: "
    vectors = _encode(model, [prefix + t[:4096] for t in texts]) if model is not None and texts else None
    if command == "duplicates":
        rows = _pairs(pool, bodies, vectors)
    else:
        rows = []
        seed = pool[anchor]
        linked = _links(seed)
        words = set(brain.terms(texts[anchor]))
        for i, note in enumerate(pool):
            if i == anchor or _linked(note, linked) or _linked(seed, _links(note)):
                continue
            other = set(brain.terms(texts[i]))
            common = words & other
            lexical = len(common) / math.sqrt(max(1, len(words) * len(other)))
            cosine = _similarity(vectors, anchor, i)
            if not common and cosine < (.84 if prefix else .45):
                continue
            score = lexical if vectors is None else .45 * lexical + .55 * cosine
            reason = "Shared terms " + ", ".join(sorted(common)[:5]) if common else ""
            if vectors is not None:
                reason = (reason + f" / vector similarity {cosine:.2f}").lstrip(" /")
            if command == "serendipity":
                if score >= .85 or not other - words:
                    continue
                score = 1 - abs(score - .4)
                if Path(seed.source).parent != Path(note.source).parent:
                    score += .15
                    reason += " / different folder"
                reason += " / new terms " + ", ".join(sorted(other - words)[:3])
            rows.append(_result(note, score, reason, sorted(common)))
    return {"mode": "hybrid" if model is not None else "lexical",
            "results": heapq.nlargest(limit, rows, key=lambda row: row["score"])}


def run(root, args):
    report = discover(root, args.command, getattr(args, "query", ""), project=args.project,
                      limit=args.limit, model=args.model)
    if args.json:
        print(json.dumps(report, ensure_ascii=False))
        return
    print(f"Local {report['mode']} results. Review suggestions before acting.")
    for row in report["results"]:
        print(f"{row['title']} [{row['source']}]  {row['reason']}")
        if "other" in row:
            print("  Compare with", row["other"])
        print(" ", row["excerpt"])
    if not report["results"]:
        print("No matches.")
