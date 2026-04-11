"""
Skeleton VectorRepo for storing/retrieving embeddings in Postgres.

This is intentionally minimal and synchronous. It expects a PostgreSQL database with either the pgvector
extension installed (preferred) or an array-of-floats column. The SQL snippets below show recommended
schema and queries.

SQL examples (pgvector recommended):

-- Enable extension
CREATE EXTENSION IF NOT EXISTS vector;

-- Table schema using pgvector (preferred)
CREATE TABLE IF NOT EXISTS vectors (
    id BIGSERIAL PRIMARY KEY,
    session_id TEXT NOT NULL,
    key TEXT NOT NULL,
    value TEXT,
    embedding VECTOR(1536),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    UNIQUE (session_id, key)
);

-- Upsert (pgvector)
INSERT INTO vectors (session_id, key, value, embedding)
VALUES ($1, $2, $3, $4)
ON CONFLICT (session_id, key) DO UPDATE
  SET value = EXCLUDED.value, embedding = EXCLUDED.embedding;

-- Similarity search (pgvector)
SELECT *, embedding <-> $1 AS distance
FROM vectors
ORDER BY distance
LIMIT $2;

Fallback schema using a double precision array (if pgvector not available):

CREATE TABLE IF NOT EXISTS vectors (
    id BIGSERIAL PRIMARY KEY,
    session_id TEXT NOT NULL,
    key TEXT NOT NULL,
    value TEXT,
    embedding double precision[],
    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
    UNIQUE (session_id, key)
);

-- In that case, you can compute approximate nearest neighbors by pulling candidates and computing
-- distances in Python, or create custom SQL functions.

"""
from typing import List, Optional, Sequence, Any
import os
import logging

try:
    import psycopg
except Exception:  # pragma: no cover - library availability
    psycopg = None

logger = logging.getLogger(__name__)


class VectorRepo:
    """
    Minimal synchronous repository for embedding storage + retrieval.

    Usage:
        repo = VectorRepo(dsn=os.environ.get("DATABASE_URL"))
        repo.upsert_fact("session1", "fact1", "some text", [0.1, 0.2, ...])
        rows = repo.search_similar([0.1, 0.2, ...], top_k=5)

    Notes:
    - This is a skeleton. It assumes either pgvector is installed (preferred) or the embedding is stored as
      a float8[] array. Adjust the SQL/data conversion to match your DB environment.
    """

    def __init__(self, dsn: Optional[str] = None):
        if psycopg is None:
            raise RuntimeError("psycopg library is required for VectorRepo. Install psycopg (psycopg3).")
        self.dsn = dsn or os.environ.get("DATABASE_URL")
        if not self.dsn:
            raise RuntimeError("DATABASE_URL not provided")

    def _connect(self):
        # Return a new connection. Caller is responsible for closing.
        return psycopg.connect(self.dsn)

    def upsert_fact(self, session_id: str, key: str, value: str, embedding: Sequence[float]) -> None:
        """
        Insert or update a vector row.

        SQL (pgvector):
        INSERT INTO vectors (session_id, key, value, embedding)
        VALUES ($1, $2, $3, $4)
        ON CONFLICT (session_id, key) DO UPDATE
          SET value = EXCLUDED.value, embedding = EXCLUDED.embedding;
        """
        insert_sql = (
            "INSERT INTO vectors (session_id, key, value, embedding) VALUES (%s, %s, %s, %s) "
            "ON CONFLICT (session_id, key) DO UPDATE SET value = EXCLUDED.value, embedding = EXCLUDED.embedding;"
        )

        # Depending on your adapter, you may need to convert embedding to a vector type. For psycopg3 + pgvector
        # you can pass a Python list and use `(%s)::vector` casting in SQL or register adapters.
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                # If using pgvector and psycopg, you can try passing the embedding as a list; adjust if necessary.
                cur.execute(insert_sql, (session_id, key, value, list(embedding)))
                conn.commit()
        finally:
            conn.close()

    def search_similar(self, embedding: Sequence[float], top_k: int = 5) -> List[Any]:
        """
        Return up to `top_k` rows most similar to the provided embedding.

        SQL (pgvector):
        SELECT *, embedding <-> $1 AS distance
        FROM vectors
        ORDER BY distance
        LIMIT $2;

        If pgvector is not available, this method will still attempt to run the query; if it fails you can
        implement a Python-side fallback that fetches candidates and computes distances.
        """
        search_sql = (
            "SELECT id, session_id, key, value, embedding, (embedding <-> %s) AS distance "
            "FROM vectors ORDER BY distance LIMIT %s"
        )
        conn = self._connect()
        try:
            with conn.cursor() as cur:
                cur.execute(search_sql, (list(embedding), top_k))
                rows = cur.fetchall()
                # rows are tuples (id, session_id, key, value, embedding, distance)
                return rows
        finally:
            conn.close()
