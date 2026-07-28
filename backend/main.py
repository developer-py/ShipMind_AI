# ================================================
# MAIN.PY — ShipMind AI FastAPI Backend
# ================================================

import os
import time
import tempfile
from fastapi import (
    FastAPI, UploadFile, File,
    HTTPException, Request
)
from fastapi.responses import StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from models import DocumentUpload, ChatRequest, DocumentInfo
from database import (
    setup_db, save_document, save_chunks,
    get_all_documents, delete_document,
    save_analytics, get_analytics
)
from rag import process_pdf, hybrid_search, generate_stream
from security import rate_limiter, validator

load_dotenv()

app = FastAPI(
    title="ShipMind AI API 🚢",
    description="Intelligent Maritime Document Intelligence",
    version="1.0.0"
)

# CORS — Frontend ko allow karo
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup():
    setup_db()
    print("🚢 ShipMind AI ready!")

@app.get("/")
def root():
    return {
        "name": "ShipMind AI",
        "version": "1.0.0",
        "status": "running",
        "message": "Maritime Document Intelligence Platform"
    }

@app.get("/health")
def health():
    return {"status": "healthy", "timestamp": time.time()}

@app.post("/api/upload")
async def upload_document(
    request: Request,
    file: UploadFile = File(...)
):
    # Rate limit check
    client_ip = request.client.host
    if not rate_limiter.is_allowed(client_ip):
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded!"
        )

    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=400,
            detail="Sirf PDF files allowed!"
        )

    print(f"📥 Upload: {file.filename}")
    tmp_path = None

    try:
        with tempfile.NamedTemporaryFile(
            delete=False, suffix=".pdf"
        ) as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = tmp.name

        print("⚙️ Processing...")
        chunks, vectors = process_pdf(tmp_path)

        doc_id = save_document(file.filename)
        save_chunks(doc_id, chunks, vectors)

        return {
            "success": True,
            "document_id": doc_id,
            "filename": file.filename,
            "chunks": len(chunks),
            "message": f"✅ {file.filename} processed!"
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)
        )
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.unlink(tmp_path)

@app.post("/api/chat")
async def chat(request_data: ChatRequest):
    # Input validation
    is_safe, message = validator.is_safe(
        request_data.message
    )
    if not is_safe:
        raise HTTPException(
            status_code=400,
            detail=message
        )

    start_time = time.time()

    # Relevant chunks dhundho
    chunks = hybrid_search(
        document_id=request_data.document_id,
        query=request_data.message,
        k=5
    )

    if not chunks:
        raise HTTPException(
            status_code=404,
            detail="Document not found or no relevant content!"
        )

    # Streaming response
    def generate():
        total_content = ""
        stream = generate_stream(
            query=request_data.message,
            context_chunks=chunks
        )
        for chunk in stream:
            content = chunk.choices[0].delta.content
            if content:
                total_content += content
                yield content

        # Analytics save karo
        elapsed = time.time() - start_time
        save_analytics(
            document_id=request_data.document_id,
            query=request_data.message,
            response_time=elapsed,
            tokens=len(total_content.split())
        )

    return StreamingResponse(
        generate(),
        media_type="text/plain"
    )

@app.get("/api/documents")
def list_documents():
    docs = get_all_documents()
    return {
        "total": len(docs),
        "documents": [
            {
                "document_id": d[0],
                "filename": d[1],
                "chunks": d[2],
                "created_at": str(d[3]),
                "file_type": d[4]
            }
            for d in docs
        ]
    }

@app.delete("/api/documents/{document_id}")
def delete_doc(document_id: str):
    deleted = delete_document(document_id)
    if not deleted:
        raise HTTPException(
            status_code=404,
            detail="Document not found!"
        )
    return {"success": True, "message": "Document deleted!"}

@app.get("/api/analytics")
def analytics():
    return get_analytics()