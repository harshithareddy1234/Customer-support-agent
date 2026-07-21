"""PDF ingestion, chunking, Chroma persistence, and semantic retrieval."""

from __future__ import annotations

import re
from pathlib import Path

import chromadb
from chromadb.api.models.Collection import Collection
from chromadb.utils import embedding_functions
from pypdf import PdfReader

from app.config import CHROMA_COLLECTION, CHROMA_FOLDER, DOCUMENTS_FOLDER


def get_client() -> chromadb.PersistentClient:
    """Return a persistent local Chroma client."""

    CHROMA_FOLDER.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(CHROMA_FOLDER))


def get_embedding_function():
    """Use Chroma's default local embedding model."""

    return embedding_functions.DefaultEmbeddingFunction()


def read_pdf(pdf_path: Path) -> str:
    """Extract text from every page of one PDF."""

    reader = PdfReader(pdf_path)
    return "\n".join(page.extract_text() or "" for page in reader.pages).strip()


def chunk_text(text: str, chunk_size: int = 1_000, overlap: int = 150) -> list[str]:
    """Create simple overlapping character chunks."""

    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive.")
    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be between 0 and chunk_size - 1.")

    chunks: list[str] = []
    step = chunk_size - overlap
    for start in range(0, len(text), step):
        chunk = text[start : start + chunk_size].strip()
        if chunk:
            chunks.append(chunk)
    return chunks


def build_vector_database() -> dict[str, int]:
    """Rebuild the collection from every PDF in the documents folder."""

    client = get_client()
    try:
        client.delete_collection(CHROMA_COLLECTION)
    except Exception:
        # The collection may not exist on the first run.
        pass

    collection = client.create_collection(
        name=CHROMA_COLLECTION,
        embedding_function=get_embedding_function(),
    )

    documents: list[str] = []
    metadatas: list[dict[str, str]] = []
    ids: list[str] = []
    pdf_files = sorted(DOCUMENTS_FOLDER.glob("*.pdf"))

    for pdf_path in pdf_files:
        safe_name = re.sub(r"[^a-zA-Z0-9_-]", "_", pdf_path.stem)
        for index, chunk in enumerate(chunk_text(read_pdf(pdf_path))):
            documents.append(chunk)
            metadatas.append({"source": pdf_path.name})
            ids.append(f"{safe_name}_{index}")

    if documents:
        collection.add(documents=documents, metadatas=metadatas, ids=ids)

    return {"pdf_files": len(pdf_files), "chunks": len(documents)}


def get_collection() -> Collection:
    """Return the configured Chroma collection."""

    return get_client().get_or_create_collection(
        name=CHROMA_COLLECTION,
        embedding_function=get_embedding_function(),
    )


def search_documents(question: str, number_of_results: int = 4) -> list[dict[str, str]]:
    """Retrieve the most relevant policy chunks for a question."""

    if number_of_results <= 0:
        return []

    collection = get_collection()
    collection_size = collection.count()
    if collection_size == 0:
        return []

    results = collection.query(
        query_texts=[question],
        n_results=min(number_of_results, collection_size),
    )
    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]

    return [
        {
            "text": document,
            "source": str((metadata or {}).get("source", "unknown")),
        }
        for document, metadata in zip(documents, metadatas)
        if document
    ]
