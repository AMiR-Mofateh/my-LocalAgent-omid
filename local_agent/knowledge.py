"""Knowledge base: hybrid (vector + BM25 keyword) search over local documents, stored in SQLite."""
from __future__ import annotations

import hashlib
import re
import sqlite3
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from .config import DATA_DIR
from .documents import DOCUMENT_EXTENSIONS, chunk_pages, extract_pages
from .llm import embed_sync

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    path TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    collection TEXT NOT NULL DEFAULT 'General',
    sha TEXT,
    size INTEGER,
    pages INTEGER DEFAULT 0,
    chunks INTEGER DEFAULT 0,
    indexed_at REAL
);
CREATE TABLE IF NOT EXISTS pages (
    doc_id INTEGER NOT NULL,
    page INTEGER NOT NULL,
    text TEXT NOT NULL,
    PRIMARY KEY (doc_id, page)
);
CREATE TABLE IF NOT EXISTS chunks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    doc_id INTEGER NOT NULL,
    page INTEGER NOT NULL,
    text TEXT NOT NULL,
    embedding BLOB NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chunks_doc ON chunks(doc_id);
CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(text, chunk_id UNINDEXED, tokenize = 'unicode61 remove_diacritics 2');
"""

STOPWORDS = set(
    "the a an and or of to in on for with is are was were be been it this that these those what which who how why "
    "when where me my you your i we our can could would should will do does did from at by as about into than then "
    "so if not no yes tell give show explain please there their they them he she his her its also just".split()
) | set("و در به از که را با این آن برای یک هم تا یا چه چی رو هست است بود می‌شه میشه کن کنم بگو".split())

SKIP_DIRS = {"node_modules", ".git", "venv", ".venv", "__pycache__", "site-packages", "dist", "build", ".idea", ".vscode"}
MAX_FILE_BYTES = 150 * 1024 * 1024
EMBED_BATCH = 24


def file_sha(path: Path) -> str:
    digest = hashlib.sha1()
    with path.open("rb") as handle:
        while block := handle.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


class KnowledgeBase:
    def __init__(self, path: Path = DATA_DIR / "knowledge.db"):
        self._lock = threading.RLock()
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.executescript(SCHEMA)
        self._db.commit()
        self._matrix: np.ndarray | None = None
        self._matrix_ids: np.ndarray | None = None
        self._matrix_docs: np.ndarray | None = None
        self.jobs: dict[str, dict] = {}
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="indexer")

    # ---------------------------------------------------------------- queries
    def documents(self) -> list[dict]:
        with self._lock:
            rows = self._db.execute("SELECT * FROM documents ORDER BY collection, name").fetchall()
        return [dict(row) for row in rows]

    def find_document(self, name_or_path: str) -> dict | None:
        needle = name_or_path.strip().lower()
        docs = self.documents()
        for doc in docs:
            if doc["path"].lower() == needle or doc["name"].lower() == needle:
                return doc
        for doc in docs:
            if needle in doc["name"].lower() or needle in doc["path"].lower():
                return doc
        stem = Path(needle).stem
        for doc in docs:
            if stem and stem in Path(doc["name"].lower()).stem:
                return doc
        return None

    def read_pages(self, doc_id: int, start: int, end: int) -> list[tuple[int, str]]:
        with self._lock:
            rows = self._db.execute(
                "SELECT page, text FROM pages WHERE doc_id = ? AND page BETWEEN ? AND ? ORDER BY page",
                (doc_id, start, end),
            ).fetchall()
        return [(row["page"], row["text"]) for row in rows]

    def stats(self) -> dict:
        with self._lock:
            documents = self._db.execute("SELECT COUNT(*), COALESCE(SUM(chunks), 0) FROM documents").fetchone()
        return {"documents": documents[0], "chunks": documents[1]}

    # ----------------------------------------------------------------- search
    def _load_matrix(self) -> None:
        with self._lock:
            rows = self._db.execute("SELECT id, doc_id, embedding FROM chunks ORDER BY id").fetchall()
        if not rows:
            self._matrix = np.zeros((0, 1), dtype=np.float32)
            self._matrix_ids = np.zeros(0, dtype=np.int64)
            self._matrix_docs = np.zeros(0, dtype=np.int64)
            return
        matrix = np.vstack([np.frombuffer(row["embedding"], dtype=np.float32) for row in rows])
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        self._matrix = matrix / np.maximum(norms, 1e-8)
        self._matrix_ids = np.array([row["id"] for row in rows], dtype=np.int64)
        self._matrix_docs = np.array([row["doc_id"] for row in rows], dtype=np.int64)

    def _invalidate(self) -> None:
        self._matrix = None

    @staticmethod
    def _fts_query(query: str) -> str:
        words = re.findall(r"\w+", query.lower())
        words = list(dict.fromkeys(w for w in words if len(w) > 1 and w not in STOPWORDS))[:24]
        return " OR ".join(f'"{w}"' for w in words)

    def search(self, query: str, top_k: int = 5, doc_ids: list[int] | None = None, collection: str | None = None) -> list[dict]:
        if collection:
            allowed = [d["id"] for d in self.documents() if d["collection"].lower() == collection.lower()]
            doc_ids = list(set(doc_ids or allowed) & set(allowed)) if doc_ids else allowed
            if not doc_ids:
                return []
        if self._matrix is None:
            self._load_matrix()
        candidates = 40
        ranked_lists: list[list[int]] = []

        if len(self._matrix_ids):
            query_vector = np.asarray(embed_sync([query])[0], dtype=np.float32)
            query_vector /= max(float(np.linalg.norm(query_vector)), 1e-8)
            scores = self._matrix @ query_vector
            if doc_ids:
                scores = np.where(np.isin(self._matrix_docs, doc_ids), scores, -1.0)
            order = np.argsort(-scores)[:candidates]
            ranked_lists.append([int(self._matrix_ids[i]) for i in order if scores[i] > 0])
            vector_scores = {int(self._matrix_ids[i]): float(scores[i]) for i in order}
        else:
            vector_scores = {}

        fts = self._fts_query(query)
        if fts:
            sql = "SELECT f.chunk_id FROM chunks_fts f"
            params: list = [fts]
            if doc_ids:
                sql += " JOIN chunks c ON c.id = f.chunk_id WHERE chunks_fts MATCH ? AND c.doc_id IN (%s)" % ",".join("?" * len(doc_ids))
                params += list(doc_ids)
            else:
                sql += " WHERE chunks_fts MATCH ?"
            sql += " ORDER BY bm25(chunks_fts) LIMIT ?"
            params.append(candidates)
            try:
                with self._lock:
                    ranked_lists.append([int(row[0]) for row in self._db.execute(sql, params).fetchall()])
            except sqlite3.OperationalError:
                pass

        fused: dict[int, float] = {}
        for ranked in ranked_lists:
            for rank, chunk_id in enumerate(ranked):
                fused[chunk_id] = fused.get(chunk_id, 0.0) + 1.0 / (60 + rank)
        best = sorted(fused, key=fused.get, reverse=True)[:top_k]
        if not best:
            return []
        with self._lock:
            rows = self._db.execute(
                f"""SELECT c.id, c.page, c.text, d.name, d.path, d.collection, d.id AS doc_id FROM chunks c
                    JOIN documents d ON d.id = c.doc_id WHERE c.id IN ({','.join('?' * len(best))})""",
                best,
            ).fetchall()
        by_id = {row["id"]: dict(row) for row in rows}
        results = []
        for chunk_id in best:
            if chunk_id in by_id:
                hit = by_id[chunk_id]
                hit["score"] = round(fused[chunk_id], 4)
                hit["similarity"] = round(vector_scores.get(chunk_id, 0.0), 3)
                results.append(hit)
        return results

    # --------------------------------------------------------------- indexing
    def delete_document(self, doc_id: int) -> None:
        with self._lock:
            chunk_ids = [row[0] for row in self._db.execute("SELECT id FROM chunks WHERE doc_id = ?", (doc_id,))]
            self._db.executemany("DELETE FROM chunks_fts WHERE chunk_id = ?", [(cid,) for cid in chunk_ids])
            self._db.execute("DELETE FROM chunks WHERE doc_id = ?", (doc_id,))
            self._db.execute("DELETE FROM pages WHERE doc_id = ?", (doc_id,))
            self._db.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
            self._db.commit()
        self._invalidate()

    def index_file(self, path: Path, collection: str = "General", progress=None, force: bool = False) -> dict:
        path = path.resolve()
        stat = path.stat()
        if stat.st_size > MAX_FILE_BYTES:
            return {"name": path.name, "status": "skipped", "reason": "file too large"}
        sha = file_sha(path)
        with self._lock:
            existing = self._db.execute("SELECT * FROM documents WHERE path = ?", (str(path),)).fetchone()
        if existing and existing["sha"] == sha and not force:
            if existing["collection"] != collection:
                with self._lock:
                    self._db.execute("UPDATE documents SET collection = ? WHERE id = ?", (collection, existing["id"]))
                    self._db.commit()
            return {"name": path.name, "status": "unchanged", "chunks": existing["chunks"]}

        pages = extract_pages(path, progress)
        chunks = chunk_pages(pages)
        if not chunks:
            return {"name": path.name, "status": "skipped", "reason": "no extractable text"}

        vectors: list[list[float]] = []
        for start in range(0, len(chunks), EMBED_BATCH):
            batch = chunks[start:start + EMBED_BATCH]
            # A short header gives each chunk context (document + page) for better retrieval.
            vectors.extend(embed_sync([f"{path.stem} (page {page}): {text}" for page, text in batch]))
            if progress:
                progress(f"Embedding {min(start + EMBED_BATCH, len(chunks))}/{len(chunks)} chunks")

        with self._lock:
            if existing:
                self.delete_document(existing["id"])
            cursor = self._db.execute(
                "INSERT INTO documents (path, name, collection, sha, size, pages, chunks, indexed_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (str(path), path.name, collection, sha, stat.st_size, len(pages), len(chunks), time.time()),
            )
            doc_id = cursor.lastrowid
            self._db.executemany(
                "INSERT INTO pages (doc_id, page, text) VALUES (?, ?, ?)",
                [(doc_id, number, text) for number, text in enumerate(pages, start=1)],
            )
            for (page, text), vector in zip(chunks, vectors):
                blob = np.asarray(vector, dtype=np.float32).tobytes()
                chunk_cursor = self._db.execute(
                    "INSERT INTO chunks (doc_id, page, text, embedding) VALUES (?, ?, ?, ?)", (doc_id, page, text, blob)
                )
                self._db.execute(
                    "INSERT INTO chunks_fts (text, chunk_id) VALUES (?, ?)", (text, chunk_cursor.lastrowid)
                )
            self._db.commit()
        self._invalidate()
        return {"name": path.name, "status": "indexed", "pages": len(pages), "chunks": len(chunks)}

    @staticmethod
    def collect_files(target: Path) -> list[Path]:
        if target.is_file():
            return [target] if target.suffix.lower() in DOCUMENT_EXTENSIONS else []
        files = []
        for path in target.rglob("*"):
            if any(part in SKIP_DIRS or part.startswith(".") for part in path.relative_to(target).parts[:-1]):
                continue
            if path.is_file() and path.suffix.lower() in DOCUMENT_EXTENSIONS:
                files.append(path)
        return sorted(files)

    def start_job(self, target: str, collection: str | None = None, force: bool = False) -> dict:
        path = Path(target).expanduser()
        if not path.exists():
            raise FileNotFoundError(f"Path not found: {target}")
        job_id = uuid.uuid4().hex[:8]
        job = {
            "id": job_id,
            "target": str(path),
            "collection": collection or (path.name if path.is_dir() else "General"),
            "status": "queued",
            "message": "Waiting…",
            "done": 0,
            "total": 0,
            "results": [],
            "started_at": time.time(),
        }
        self.jobs[job_id] = job
        self._executor.submit(self._run_job, job, path, force)
        return job

    def _run_job(self, job: dict, path: Path, force: bool) -> None:
        try:
            files = self.collect_files(path)
            job.update(status="running", total=len(files))
            for number, file in enumerate(files, start=1):
                job["message"] = f"{file.name}"

                def report(message: str, file=file) -> None:
                    job["message"] = f"{file.name}: {message}"

                try:
                    result = self.index_file(file, job["collection"], report, force)
                except Exception as error:  # keep going with the other files
                    result = {"name": file.name, "status": "error", "reason": str(error)[:200]}
                job["results"].append(result)
                job["done"] = number
            indexed = sum(1 for r in job["results"] if r["status"] == "indexed")
            job.update(status="finished", message=f"{indexed} indexed, {len(files) - indexed} unchanged/skipped")
        except Exception as error:
            job.update(status="error", message=str(error)[:300])
        job["finished_at"] = time.time()


knowledge = KnowledgeBase()
