import re
import chromadb
from chromadb.utils import embedding_functions
from pypdf import PdfReader
from app.config import CHROMA_COLLECTION, CHROMA_FOLDER, DOCUMENTS_FOLDER


def get_client():
    CHROMA_FOLDER.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(CHROMA_FOLDER))


def get_embedding_function():
    return embedding_functions.DefaultEmbeddingFunction()


def read_pdf(pdf_path):
    reader = PdfReader(pdf_path)
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def chunk_text(text, chunk_size=1000, overlap=150):
    chunks = []
    start = 0
    while start < len(text):
        chunk = text[start:start + chunk_size].strip()
        if chunk:
            chunks.append(chunk)
        start += chunk_size - overlap
    return chunks


def build_vector_database():
    client = get_client()
    try:
        client.delete_collection(CHROMA_COLLECTION)
    except Exception:
        pass

    collection = client.create_collection(
        name=CHROMA_COLLECTION,
        embedding_function=get_embedding_function(),
    )

    documents, metadatas, ids = [], [], []
    pdf_files = sorted(DOCUMENTS_FOLDER.glob("*.pdf"))

    for pdf_path in pdf_files:
        chunks = chunk_text(read_pdf(pdf_path))
        safe_name = re.sub(r"[^a-zA-Z0-9_-]", "_", pdf_path.stem)
        for index, chunk in enumerate(chunks):
            documents.append(chunk)
            metadatas.append({"source": pdf_path.name})
            ids.append(f"{safe_name}_{index}")

    if documents:
        collection.add(documents=documents, metadatas=metadatas, ids=ids)

    return {"pdf_files": len(pdf_files), "chunks": len(documents)}


def get_collection():
    return get_client().get_or_create_collection(
        name=CHROMA_COLLECTION,
        embedding_function=get_embedding_function(),
    )


def search_documents(question, number_of_results=4):
    results = get_collection().query(
        query_texts=[question],
        n_results=number_of_results,
    )
    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]
    return [
        {"text": document, "source": metadata["source"]}
        for document, metadata in zip(documents, metadatas)
    ]
