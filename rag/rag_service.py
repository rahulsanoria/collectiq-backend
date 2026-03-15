"""
RAG Pipeline Service
────────────────────
Flow:
  PDF → chunks → embeddings → pgvector
  Question → embed → similarity search → Ollama → answer
"""

import time
import logging
from pathlib import Path
from django.conf import settings
from django.db import connection

from langchain_community.document_loaders import PyPDFLoader
from langchain_ollama import OllamaEmbeddings, ChatOllama
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.prompts import PromptTemplate
# from langchain_core.runnables import RunnablePassthrough
from langchain_core.output_parsers import StrOutputParser

logger = logging.getLogger(__name__)


# ─────────────────────────────────────────────
# EMBEDDINGS + LLM
# ─────────────────────────────────────────────

def get_embeddings():
    return OllamaEmbeddings(
        model=getattr(settings, 'EMBEDDINGS_MODEL', 'nomic-embed-text'),
        base_url=getattr(settings, 'OLLAMA_BASE_URL', 'http://localhost:11434'),
    )

def get_llm():
    return ChatOllama(
        model=getattr(settings, 'OLLAMA_MODEL', 'llama3.2'),
        base_url=getattr(settings, 'OLLAMA_BASE_URL', 'http://localhost:11434'),
        temperature=0.1,
        num_predict=1024,
    )


# ─────────────────────────────────────────────
# STEP 1: INGEST DOCUMENT
# ─────────────────────────────────────────────

def ingest_document(document_id: int) -> dict:
    """
    Full ingestion pipeline:
    PDF → chunks → embeddings → pgvector
    """
    from .models import PolicyDocument, DocumentChunk

    doc = PolicyDocument.objects.get(id=document_id)
    doc.status = 'processing'
    doc.save()

    try:
        # 1. Load PDF
        logger.info(f"Loading PDF: {doc.file_path}")
        loader = PyPDFLoader(doc.file_path)
        pages = loader.load()
        logger.info(f"Loaded {len(pages)} pages")

        # 2. Split into chunks
        splitter = RecursiveCharacterTextSplitter(
            chunk_size=getattr(settings, 'CHUNK_SIZE', 500),
            chunk_overlap=getattr(settings, 'CHUNK_OVERLAP', 50),
            separators=["\n\n", "\n", ".", " "],
        )
        chunks = splitter.split_documents(pages)
        logger.info(f"Split into {len(chunks)} chunks")

        # 3. Get embeddings model
        embeddings_model = get_embeddings()

        # 4. Ensure pgvector table exists
        _ensure_vector_table()

        # 5. Clear old chunks for this document
        DocumentChunk.objects.filter(document=doc).delete()
        _delete_vectors_for_document(document_id)

        # 6. Embed + store each chunk
        chunk_texts = [chunk.page_content for chunk in chunks]
        logger.info(f"Generating embeddings for {len(chunk_texts)} chunks...")
        vectors = embeddings_model.embed_documents(chunk_texts)
        logger.info("Embeddings generated!")

        for i, (chunk, vector) in enumerate(zip(chunks, vectors)):
            # Detect section from content
            section = _extract_section(chunk.page_content)

            # Store chunk metadata in Django
            db_chunk = DocumentChunk.objects.create(
                document=doc,
                content=chunk.page_content,
                chunk_index=i,
                page_number=chunk.metadata.get('page', 1) + 1,
                section=section,
                word_count=len(chunk.page_content.split()),
            )

            # Store vector in pgvector
            vector_id = _store_vector(
                chunk_id=db_chunk.id,
                document_id=document_id,
                content=chunk.page_content,
                vector=vector,
                section=section,
            )
            db_chunk.embedding_id = vector_id
            db_chunk.save(update_fields=['embedding_id'])

        # 7. Update document status
        doc.status = 'ingested'
        doc.chunk_count = len(chunks)
        doc.save()

        logger.info(f"✅ Ingested {len(chunks)} chunks for: {doc.name}")
        return {
            'success': True,
            'document': doc.name,
            'chunks': len(chunks),
            'pages': len(pages),
        }

    except Exception as e:
        logger.error(f"Ingestion failed for {doc.name}: {e}")
        doc.status = 'failed'
        doc.error = str(e)
        doc.save()
        return {'success': False, 'error': str(e)}


# ─────────────────────────────────────────────
# STEP 2: QUERY — RAG PIPELINE
# ─────────────────────────────────────────────

def query_rag(question: str, top_k: int = 4, agent=None, case=None) -> dict:
    """
    Full RAG query pipeline:
    Question → embed → similarity search → LLM → answer
    """
    from .models import RAGQuery

    start_time = time.time()

    try:
        # 1. Embed the question
        embeddings_model = get_embeddings()
        question_vector = embeddings_model.embed_query(question)

        # 2. Similarity search in pgvector
        relevant_chunks = _similarity_search(question_vector, top_k=top_k)

        if not relevant_chunks:
            return {
                'answer': 'No relevant policy information found. Please check if documents have been ingested.',
                'sources': [],
                'response_time': time.time() - start_time,
            }

        # 3. Build context from retrieved chunks
        context = "\n\n---\n\n".join([
            f"[Source: {chunk['section'] or 'Policy Document'}, Page {chunk['page_number']}]\n{chunk['content']}"
            for chunk in relevant_chunks
        ])

        # 4. Build prompt
        prompt = PromptTemplate(
            input_variables=["context", "question"],
            template="""You are a collections policy assistant for OTO Capital, an Indian two-wheeler lending company.

            IMPORTANT RULES:
            - PTP always means "Promise to Pay" — never anything else
            - Answer ONLY from the policy context below
            - Be direct and specific
            - If not in context, say "Not covered in current policy"
            - Always mention authorization levels and timelines when relevant

            Policy Context:
            {context}

            Question: {question}

            Answer:"""
        )

        # 5. Get LLM answer
        llm = get_llm()
        chain = prompt | llm | StrOutputParser()
        answer = chain.invoke({"context": context, "question": question})

        response_time = time.time() - start_time

        # 6. Log the query
        sources = [
            {
                'chunk_id': c['chunk_id'],
                'section': c['section'],
                'page': c['page_number'],
                'similarity': round(c['similarity'], 3),
            }
            for c in relevant_chunks
        ]

        RAGQuery.objects.create(
            question=question,
            answer=answer,
            sources=sources,
            response_time=response_time,
            agent=agent,
            case=case,
        )

        return {
            'answer': answer,
            'sources': sources,
            'response_time': round(response_time, 2),
            'chunks_used': len(relevant_chunks),
        }

    except Exception as e:
        logger.error(f"RAG query failed: {e}")
        return {
            'answer': f'Error processing query: {str(e)}',
            'sources': [],
            'response_time': time.time() - start_time,
        }


# ─────────────────────────────────────────────
# PGVECTOR HELPERS
# ─────────────────────────────────────────────

def _ensure_vector_table():
    """Create pgvector table if it doesn't exist"""
    with connection.cursor() as cursor:
        cursor.execute("CREATE EXTENSION IF NOT EXISTS vector;")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS policy_vectors (
                id          SERIAL PRIMARY KEY,
                chunk_id    INTEGER,
                document_id INTEGER,
                content     TEXT,
                section     VARCHAR(255),
                page_number INTEGER DEFAULT 1,
                embedding   vector(768)
            );
        """)
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS policy_vectors_embedding_idx
            ON policy_vectors
            USING ivfflat (embedding vector_cosine_ops)
            WITH (lists = 10);
        """)


def _store_vector(chunk_id, document_id, content, vector, section=''):
    """Store a vector in pgvector table"""
    vector_str = '[' + ','.join(map(str, vector)) + ']'
    with connection.cursor() as cursor:
        cursor.execute("""
            INSERT INTO policy_vectors (chunk_id, document_id, content, section, embedding)
            VALUES (%s, %s, %s, %s, %s::vector)
            RETURNING id;
        """, [chunk_id, document_id, content, section, vector_str])
        return cursor.fetchone()[0]


def _similarity_search(query_vector, top_k=4):
    vector_str = '[' + ','.join(map(str, query_vector)) + ']'
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT
                id,
                chunk_id,
                document_id,
                content,
                section,
                page_number,
                1 - (embedding <=> %s::vector) AS similarity
            FROM policy_vectors
            WHERE 1 - (embedding <=> %s::vector) > 0.3
            ORDER BY embedding <=> %s::vector
            LIMIT %s;
        """, [vector_str, vector_str, vector_str, top_k])

        columns = [col[0] for col in cursor.description]
        results = []
        for row in cursor.fetchall():
            results.append(dict(zip(columns, row)))
        return results


def _delete_vectors_for_document(document_id):
    """Remove all vectors for a document (for re-ingestion)"""
    with connection.cursor() as cursor:
        cursor.execute(
            "DELETE FROM policy_vectors WHERE document_id = %s;",
            [document_id]
        )


def _extract_section(content: str) -> str:
    """Try to extract section name from chunk content"""
    lines = content.strip().split('\n')
    for line in lines[:3]:
        line = line.strip()
        if line.startswith('SECTION') or line.startswith('Section'):
            return line[:100]
        if len(line) < 80 and line.isupper():
            return line[:100]
    return ''
