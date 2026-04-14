from __future__ import annotations

import asyncio
import os
import sys
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from app.config import settings
from app.services.embeddings.embedding_service import EmbeddingService
from app.services.rag.chunker import TextChunker
from app.services.rag.document_service import DocumentService
from app.services.rag.parser import FileParser
from app.services.vector.qdrant_store import QdrantStore


class StubChunker:
    def __init__(self, chunks: list[str]) -> None:
        self._chunks = chunks

    def split(self, text: str) -> list[str]:
        return list(self._chunks)


class FakeRepo:
    def __init__(self) -> None:
        self.last_created_doc = None
        self.deleted = False

    async def create_document(self, session, *, user_id: str, filename: str, content_type: str, size_bytes: int):
        doc = SimpleNamespace(
            id=uuid.uuid4(),
            user_id=user_id,
            filename=filename,
            content_type=content_type,
            size_bytes=size_bytes,
            created_at=datetime.now(timezone.utc),
        )
        self.last_created_doc = doc
        return doc

    async def add_chunks(self, session, *, document_id: uuid.UUID, user_id: str, texts: list[str]):
        return [
            SimpleNamespace(id=uuid.uuid4(), document_id=document_id, user_id=user_id, chunk_index=i, text=t)
            for i, t in enumerate(texts)
        ]

    async def soft_delete_document(self, session, document_id: uuid.UUID, user_id: str) -> bool:
        self.deleted = True
        return True

    async def list_user_documents(self, session, user_id: str):
        return [
            SimpleNamespace(
                id=uuid.uuid4(),
                filename="a.txt",
                content_type="text/plain",
                size_bytes=10,
                created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
            )
        ]


class FakeVectors:
    def __init__(self, fail_on_chunk_index: int | None = None) -> None:
        self.fail_on_chunk_index = fail_on_chunk_index
        self.ensure_sizes: list[int] = []
        self.upserts: list[dict] = []
        self.search_result = []
        self.deleted_document_ids: list[str] = []

    async def ensure_collections(self, vector_size: int) -> None:
        self.ensure_sizes.append(vector_size)

    async def upsert_chunk(self, **kwargs) -> None:
        if self.fail_on_chunk_index is not None and kwargs["chunk_index"] == self.fail_on_chunk_index:
            raise RuntimeError("forced qdrant upsert failure")
        self.upserts.append(kwargs)

    async def search_chunks(self, **kwargs):
        return self.search_result

    async def delete_document_chunks(self, *, document_id: str) -> None:
        self.deleted_document_ids.append(document_id)


class FakeEmbedder:
    def __init__(self, vectors: list[list[float]] | None = None, single_vector: list[float] | None = None) -> None:
        self.vectors = vectors or []
        self.single_vector = single_vector or [0.1, 0.2, 0.3]
        self.batch_calls: list[list[str]] = []
        self.single_calls: list[str] = []

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        self.batch_calls.append(list(texts))
        return list(self.vectors)

    async def embed(self, text: str) -> list[float]:
        self.single_calls.append(text)
        return list(self.single_vector)


class FakeCache:
    def __init__(self, initial: dict[str, list[float]] | None = None) -> None:
        self.store = dict(initial or {})
        self.set_calls: list[tuple[str, list[float], int]] = []

    async def get_json(self, key: str):
        return self.store.get(key)

    async def set_json(self, key: str, value, ttl_seconds: int) -> None:
        self.store[key] = value
        self.set_calls.append((key, value, ttl_seconds))


class FakeMWSForBatch:
    def __init__(self, *, batch_vectors: list[list[float]] | None = None, fail_batch: bool = False) -> None:
        self.batch_vectors = batch_vectors or []
        self.fail_batch = fail_batch
        self.batch_calls: list[list[str]] = []
        self.single_calls: list[str] = []

    async def get_embeddings(self, texts: list[str], model: str):
        self.batch_calls.append(list(texts))
        if self.fail_batch:
            raise RuntimeError("batch not supported")
        return [list(v) for v in self.batch_vectors]

    async def get_embedding(self, text: str, model: str):
        self.single_calls.append(text)
        return [float(len(text)), 1.0, 2.0]


class TestRag:
    def test_chunker_splits_text_with_table_and_overlap(self):
        chunker = TextChunker(max_sentences=2, overlap_sentences=1)
        text = (
            "Первое предложение. Второе предложение. Третье предложение.\n\n"
            "[Таблица: demo]\n"
            "a: 1, b: 2\n"
            "a: 3, b: 4"
        )
        chunks = chunker.split(text)
        assert len(chunks) >= 2
        assert any("[Таблица: demo]" in c for c in chunks)
        assert any("Первое предложение." in c for c in chunks)

    def test_parser_rejects_unsupported_file_type(self):
        parser = FileParser()

        async def _run():
            with pytest.raises(ValueError, match="Unsupported file type"):
                await parser.parse("archive.bin", "application/octet-stream", b"\x00\x01")

        asyncio.run(_run())

    def test_parser_excel_row_limit_truncates(self, monkeypatch):
        parser = FileParser()
        parser.MAX_EXCEL_ROWS = 2

        class FakeSheet:
            def iter_rows(self, values_only=True):
                yield ("h1", "h2")
                yield ("r1", "v1")
                yield ("r2", "v2")
                yield ("r3", "v3")

        class FakeWorkbook:
            sheetnames = ["Sheet1"]

            def __getitem__(self, item):
                return FakeSheet()

            def close(self):
                return None

        fake_openpyxl = SimpleNamespace(load_workbook=lambda *args, **kwargs: FakeWorkbook())
        monkeypatch.setitem(sys.modules, "openpyxl", fake_openpyxl)

        async def _run():
            text = await parser.parse(
                "sample.xlsx",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                b"fake",
            )
            assert "достигнут лимит 2 строк" in text
            assert "r1" in text and "r2" in text
            assert "r3" not in text

        asyncio.run(_run())

    def test_embed_batch_uses_cache_and_batch_order(self):
        cache = FakeCache()
        service = EmbeddingService(cache=cache)

        t1 = "alpha"
        t2 = "beta"
        key1 = service._key(t1)
        cache.store[key1] = [9.0, 9.0]

        mws = FakeMWSForBatch(batch_vectors=[[1.0, 1.1]])
        service.mws_client = mws

        async def _run():
            vectors = await service.embed_batch([t1, t2])
            assert vectors == [[9.0, 9.0], [1.0, 1.1]]
            assert mws.batch_calls == [[t2]]
            assert len(cache.set_calls) == 1
            saved_key, saved_vec, saved_ttl = cache.set_calls[0]
            assert saved_key == service._key(t2)
            assert saved_vec == [1.0, 1.1]
            assert saved_ttl == 3600

        asyncio.run(_run())

    def test_embed_batch_fallbacks_to_single_when_batch_fails(self):
        service = EmbeddingService(cache=None)
        mws = FakeMWSForBatch(fail_batch=True)
        service.mws_client = mws

        async def _run():
            vectors = await service.embed_batch(["one", "two"])
            assert len(vectors) == 2
            assert mws.batch_calls == [["one", "two"]]
            assert mws.single_calls == ["one", "two"]
            assert vectors[0][0] == float(len("one"))
            assert vectors[1][0] == float(len("two"))

        asyncio.run(_run())

    def test_embed_batch_rejects_empty_items(self):
        service = EmbeddingService(cache=None)

        async def _run():
            with pytest.raises(ValueError, match="empty text for embedding at index 1"):
                await service.embed_batch(["ok", "   "])

        asyncio.run(_run())

    def test_live_mws_single_embedding(self):
        # prefer settings (reads .env inside container) but still informative if missing
        if not settings.MWS_SETTINGS.MWS_API_KEY:
            pytest.skip("MWS_API_KEY is not set (set in container env or .env)")

        service = EmbeddingService(cache=None)

        async def _run():
            single = await service.embed("Привет, это live single embedding test.")
            assert isinstance(single, list)
            assert len(single) > 0
            assert all(isinstance(x, (float, int)) for x in single)

        asyncio.run(_run())

    def test_live_mws_batch_embedding(self):
        if not settings.MWS_SETTINGS.MWS_API_KEY:
            pytest.skip("MWS_API_KEY is not set (set in container env or .env)")

        service = EmbeddingService(cache=None)

        async def _run():
            batch = await service.embed_batch(
                [
                    "Привет, это первый live batch текст.",
                    "Привет, это второй live batch текст.",
                ]
            )
            assert isinstance(batch, list)
            assert len(batch) == 2
            assert all(isinstance(v, list) and len(v) > 0 for v in batch)
            assert len(batch[0]) == len(batch[1])

        asyncio.run(_run())

    def test_live_mws_batch_with_cache(self):
        if not settings.MWS_SETTINGS.MWS_API_KEY:
            pytest.skip("MWS_API_KEY is not set (set in container env or .env)")

        cache = FakeCache()
        service = EmbeddingService(cache=cache)

        t1 = "cached one"
        t2 = "live two"

        # pre-seed cache for t1
        key1 = service._key(t1)
        cache.store[key1] = [7.7, 7.8, 7.9]

        async def _run():
            results = await service.embed_batch([t1, t2])
            assert len(results) == 2
            assert results[0] == [7.7, 7.8, 7.9]
            assert isinstance(results[1], list) and len(results[1]) > 0

        asyncio.run(_run())

    def test_document_service_index_document_happy_path(self):
        repo = FakeRepo()
        vectors = FakeVectors()
        embedder = FakeEmbedder(vectors=[[0.1, 0.2], [0.3, 0.4]])
        chunker = StubChunker(["chunk one", "chunk two"])
        service = DocumentService(repo=repo, vectors=vectors, embedder=embedder, chunker=chunker)

        async def _run():
            doc_id = await service.index_document(
                session=object(),
                user_id="u1",
                filename="doc.txt",
                content_type="text/plain",
                text="raw text",
            )
            assert isinstance(doc_id, uuid.UUID)
            assert embedder.batch_calls == [["chunk one", "chunk two"]]
            assert vectors.ensure_sizes == [2]
            assert len(vectors.upserts) == 2
            assert vectors.upserts[0]["chunk_index"] == 0
            assert vectors.upserts[1]["chunk_index"] == 1
            assert vectors.deleted_document_ids == []

        asyncio.run(_run())

    def test_document_service_index_document_rolls_back_qdrant_on_partial_failure(self):
        repo = FakeRepo()
        vectors = FakeVectors(fail_on_chunk_index=1)
        embedder = FakeEmbedder(vectors=[[0.1, 0.2], [0.3, 0.4]])
        chunker = StubChunker(["chunk one", "chunk two"])
        service = DocumentService(repo=repo, vectors=vectors, embedder=embedder, chunker=chunker)

        async def _run():
            with pytest.raises(RuntimeError, match="Document indexing failed"):
                await service.index_document(
                    session=object(),
                    user_id="u1",
                    filename="doc.txt",
                    content_type="text/plain",
                    text="raw text",
                )
            assert len(vectors.upserts) == 1
            assert len(vectors.deleted_document_ids) == 1
            assert vectors.deleted_document_ids[0] == str(repo.last_created_doc.id)

        asyncio.run(_run())

    def test_document_service_retrieve_relevant_chunks_applies_threshold(self):
        repo = FakeRepo()
        vectors = FakeVectors()
        vectors.search_result = [
            SimpleNamespace(
                score=0.95,
                payload={"text": "A", "filename": "a.txt", "chunk_index": 0, "document_id": "d1"},
            ),
            SimpleNamespace(
                score=0.30,
                payload={"text": "B", "filename": "b.txt", "chunk_index": 1, "document_id": "d2"},
            ),
            SimpleNamespace(
                score=0.75,
                payload={"text": "C", "filename": "c.txt", "chunk_index": 2, "document_id": "d3"},
            ),
        ]
        embedder = FakeEmbedder(single_vector=[0.9, 0.8, 0.7])
        service = DocumentService(repo=repo, vectors=vectors, embedder=embedder, chunker=StubChunker([]))

        async def _run():
            rows = await service.retrieve_relevant_chunks(
                user_id="u1",
                query="find me",
                limit=5,
                threshold=0.65,
            )
            assert len(rows) == 2
            assert [r.text for r in rows] == ["A", "C"]
            assert vectors.ensure_sizes[-1] == 3

        asyncio.run(_run())

    def test_document_service_list_documents_serializes_created_at(self):
        repo = FakeRepo()
        service = DocumentService(
            repo=repo,
            vectors=FakeVectors(),
            embedder=FakeEmbedder(single_vector=[0.1, 0.2]),
            chunker=StubChunker([]),
        )

        async def _run():
            rows = await service.list_documents(session=object(), user_id="u1")
            assert len(rows) == 1
            assert rows[0]["filename"] == "a.txt"
            assert rows[0]["created_at"] == "2026-01-01T00:00:00+00:00"

        asyncio.run(_run())

    def test_qdrant_store_uses_query_points_fallback(self, monkeypatch):
        class FakeQueryResult:
            def __init__(self, points):
                self.points = points

        class FakeClient:
            def __init__(self, *args, **kwargs):
                self.calls = []

            async def get_collection(self, name):
                return {"name": name}

            async def query_points(self, **kwargs):
                self.calls.append(kwargs)
                return FakeQueryResult(points=[SimpleNamespace(score=0.9, payload={"x": 1})])

            async def close(self):
                return None

        monkeypatch.setattr("app.services.vector.qdrant_store.AsyncQdrantClient", FakeClient)

        async def _run():
            store = QdrantStore(url="http://qdrant:6333", collection="mem")
            assert store.docs_collection == "mem_docs"
            hits = await store.search_chunks(user_id="u1", query_vector=[0.1, 0.2], limit=3)
            assert len(hits) == 1
            assert hits[0].score == 0.9
            await store.close()

        asyncio.run(_run())
