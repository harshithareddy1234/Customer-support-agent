"""Rebuild the local Chroma collection from PDFs."""

from app.vector_db import build_vector_database


if __name__ == "__main__":
    result = build_vector_database()
    print(f"Indexed {result['pdf_files']} PDFs into {result['chunks']} chunks.")
