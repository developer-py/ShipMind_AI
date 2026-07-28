# ================================================
# DATABASE.PY — pgvector Integration
# ================================================

import os
import uuid
import numpy as np
import psycopg2
import psycopg2.extras
from pgvector.psycopg2 import register_vector
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://localhost/shipmind_ai"
)

def get_conn():
    conn = psycopg2.connect(DATABASE_URL)
    register_vector(conn)
    return conn

def setup_db():
    # Pehle raw connection se vector extension enable karo taaki register_vector fail na ho
    raw_conn = psycopg2.connect(DATABASE_URL)
    with raw_conn.cursor() as cur:
        cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
    raw_conn.commit()
    raw_conn.close()

    conn = get_conn()
    cur = conn.cursor()

    # Documents table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id TEXT PRIMARY KEY,
            filename TEXT NOT NULL,
            file_type TEXT DEFAULT 'pdf',
            chunks_count INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT NOW()
        )
    """)

    # Chunks table with vectors
    cur.execute("""
        CREATE TABLE IF NOT EXISTS chunks (
            id SERIAL PRIMARY KEY,
            document_id TEXT REFERENCES documents(id)
                ON DELETE CASCADE,
            content TEXT NOT NULL,
            chunk_index INTEGER,
            embedding vector(384)
        )
    """)

    # Analytics table
    cur.execute("""
        CREATE TABLE IF NOT EXISTS analytics (
            id SERIAL PRIMARY KEY,
            document_id TEXT,
            query TEXT,
            response_time FLOAT,
            tokens_used INTEGER,
            created_at TIMESTAMP DEFAULT NOW()
        )
    """)

    # Vector index
    cur.execute("""
        CREATE INDEX IF NOT EXISTS chunks_embedding_idx
        ON chunks USING ivfflat (embedding vector_cosine_ops)
        WITH (lists = 10)
    """)

    conn.commit()
    cur.close()
    conn.close()
    print("✅ Database ready!")

def save_document(filename: str,
                  file_type: str = "pdf") -> str:
    doc_id = str(uuid.uuid4())[:8]
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO documents (id, filename, file_type) VALUES (%s, %s, %s)",
        (doc_id, filename, file_type)
    )
    conn.commit()
    cur.close()
    conn.close()
    return doc_id

def save_chunks(document_id: str,
                chunks: list, vectors: list):
    conn = get_conn()
    cur = conn.cursor()
    for i, (chunk, vector) in enumerate(zip(chunks, vectors)):
        cur.execute("""
            INSERT INTO chunks
            (document_id, content, chunk_index, embedding)
            VALUES (%s, %s, %s, %s)
        """, (document_id, chunk, i, np.array(vector)))

    cur.execute("""
        UPDATE documents SET chunks_count = %s WHERE id = %s
    """, (len(chunks), document_id))

    conn.commit()
    cur.close()
    conn.close()

def vector_search(document_id: str,
                  query_vector: list, k: int = 5):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT content,
               1 - (embedding <=> %s::vector) AS similarity
        FROM chunks
        WHERE document_id = %s
        ORDER BY embedding <=> %s::vector
        LIMIT %s
    """, (
        np.array(query_vector),
        document_id,
        np.array(query_vector),
        k
    ))
    results = cur.fetchall()
    cur.close()
    conn.close()
    return results

def get_all_chunks(document_id: str) -> list:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT content FROM chunks
        WHERE document_id = %s
        ORDER BY chunk_index
    """, (document_id,))
    results = [row[0] for row in cur.fetchall()]
    cur.close()
    conn.close()
    return results

def get_all_documents() -> list:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, filename, chunks_count,
               created_at, file_type
        FROM documents
        ORDER BY created_at DESC
    """)
    results = cur.fetchall()
    cur.close()
    conn.close()
    return results

def delete_document(document_id: str) -> bool:
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(
        "DELETE FROM documents WHERE id = %s",
        (document_id,)
    )
    deleted = cur.rowcount > 0
    conn.commit()
    cur.close()
    conn.close()
    return deleted

def save_analytics(document_id: str, query: str,
                   response_time: float, tokens: int):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO analytics
        (document_id, query, response_time, tokens_used)
        VALUES (%s, %s, %s, %s)
    """, (document_id, query, response_time, tokens))
    conn.commit()
    cur.close()
    conn.close()

def get_analytics() -> dict:
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM documents")
    total_docs = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM analytics")
    total_queries = cur.fetchone()[0]

    cur.execute("""
        SELECT AVG(response_time) FROM analytics
    """)
    avg_time = cur.fetchone()[0] or 0

    cur.execute("""
        SELECT query FROM analytics
        ORDER BY created_at DESC LIMIT 10
    """)
    recent_queries = [row[0] for row in cur.fetchall()]

    cur.close()
    conn.close()

    return {
        "total_documents": total_docs,
        "total_queries": total_queries,
        "avg_response_time": round(float(avg_time), 2),
        "recent_queries": recent_queries
    }