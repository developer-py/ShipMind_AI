# ================================================
# RAG.PY — Advanced RAG Pipeline
# Hybrid Search + Streaming
# ================================================

import os
import re
import fitz
import pytesseract
from pdf2image import convert_from_path
from PIL import Image
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from rank_bm25 import BM25Okapi
from groq import Groq
from dotenv import load_dotenv
from database import vector_search, get_all_chunks

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))

embeddings_model = HuggingFaceEmbeddings(
    model_name="all-MiniLM-L6-v2"
)

def extract_text(pdf_path: str) -> str:
    doc = fitz.open(pdf_path)
    text = ""
    for page in doc:
        text += page.get_text()
    doc.close()

    if len(text.strip()) > 100:
        return text

    print("⚠️ Scanned PDF — OCR shuru...")
    images = convert_from_path(pdf_path, dpi=300)
    ocr_text = ""
    for i, image in enumerate(images):
        print(f"   Page {i+1}/{len(images)}...")
        gray = image.convert("L")
        page_text = pytesseract.image_to_string(
            gray, config=r'--oem 3 --psm 6'
        )
        ocr_text += f"\n{page_text}"
    return ocr_text

def process_pdf(pdf_path: str) -> tuple:
    text = extract_text(pdf_path)
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=400,
        chunk_overlap=40
    )
    chunks = splitter.split_text(text)
    vectors = embeddings_model.embed_documents(chunks)
    return chunks, vectors

def hybrid_search(document_id: str,
                  query: str, k: int = 5) -> list:
    query_vector = embeddings_model.embed_query(query)
    semantic_results = vector_search(
        document_id, query_vector, k=k*2
    )
    semantic_contents = [r[0] for r in semantic_results]

    all_chunks = get_all_chunks(document_id)
    if all_chunks:
        tokenized = [c.lower().split() for c in all_chunks]
        from rank_bm25 import BM25Okapi
        bm25 = BM25Okapi(tokenized)
        bm25_scores = bm25.get_scores(query.lower().split())
        top_indices = sorted(
            range(len(bm25_scores)),
            key=lambda i: bm25_scores[i],
            reverse=True
        )[:k*2]
        bm25_contents = [all_chunks[i] for i in top_indices]
    else:
        bm25_contents = []

    combined = {}
    for rank, content in enumerate(semantic_contents):
        combined[content] = combined.get(
            content, 0) + 1/(rank+60)
    for rank, content in enumerate(bm25_contents):
        combined[content] = combined.get(
            content, 0) + 1/(rank+60)

    sorted_results = sorted(
        combined.items(),
        key=lambda x: x[1],
        reverse=True
    )[:k]

    return [content for content, _ in sorted_results]

def generate_stream(query: str, context_chunks: list):
    context = "\n\n---\n\n".join(context_chunks)
    stream = client.chat.completions.create(
        model="llama-3.3-70b-versatile",
        messages=[
            {
                "role": "system",
                "content": """Tum ShipMind AI ho — expert maritime document analyzer.
Diye gaye document ke basis par accurate jawab do.
Professional aur helpful tone rakho.
Agar information nahi hai toh clearly bolo."""
            },
            {
                "role": "user",
                "content": f"Document:\n{context}\n\nSawaal: {query}"
            }
        ],
        temperature=0,
        stream=True
    )
    return stream