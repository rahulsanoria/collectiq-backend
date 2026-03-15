"""
Multi-turn Conversation Service
────────────────────────────────
Stores conversation history in Redis.
Each session has a unique session_id.

Flow:
  Agent asks Q1 → stored in Redis
  Agent asks Q2 → Q1+A1 context sent to LLM → accurate answer
  Agent asks Q3 → Q1+A1+Q2+A2 context → even better answer
"""

import json
import uuid
import logging
from django.core.cache import cache
from django.conf import settings

from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_ollama import ChatOllama

from .rag_service import get_embeddings, get_llm, _similarity_search

logger = logging.getLogger(__name__)

# Max conversation turns to remember (older ones dropped)
MAX_HISTORY = 6
CONVERSATION_TTL = getattr(settings, 'CONVERSATION_TTL', 3600)


# ─────────────────────────────────────────────
# SESSION MANAGEMENT
# ─────────────────────────────────────────────

def create_session(agent_id=None, case_id=None) -> str:
    """Create a new conversation session, return session_id"""
    session_id = str(uuid.uuid4())
    session_data = {
        'history': [],          # list of {role, content} dicts
        'agent_id': agent_id,
        'case_id': case_id,
        'turn_count': 0,
    }
    _save_session(session_id, session_data)
    logger.info(f"Created session: {session_id}")
    return session_id


def get_session(session_id: str) -> dict:
    """Get session data from Redis"""
    data = cache.get(f"conv:{session_id}")
    if not data:
        return None
    return json.loads(data)


def clear_session(session_id: str):
    """Clear a conversation session"""
    cache.delete(f"conv:{session_id}")


def _save_session(session_id: str, data: dict):
    """Save session data to Redis with TTL"""
    cache.set(f"conv:{session_id}", json.dumps(data), timeout=CONVERSATION_TTL)


# ─────────────────────────────────────────────
# MULTI-TURN RAG QUERY
# ─────────────────────────────────────────────

def chat(session_id: str, question: str) -> dict:
    """
    Multi-turn RAG chat.
    Uses conversation history + policy context to answer.
    """
    import time
    start = time.time()

    # 1. Get or create session
    session = get_session(session_id)
    if not session:
        return {
            'error': 'Session not found. Create a new session first.',
            'session_id': session_id,
        }

    history = session['history']

    try:
        # 2. Build search query — combine history for better retrieval
        search_query = _build_search_query(question, history)

        # 3. Embed + search pgvector
        embeddings_model = get_embeddings()
        question_vector = embeddings_model.embed_query(search_query)
        relevant_chunks = _similarity_search(question_vector, top_k=4)

        # 4. Build context from retrieved chunks
        if relevant_chunks:
            context = "\n\n---\n\n".join([
                f"[{chunk['section'] or 'Policy'}]\n{chunk['content']}"
                for chunk in relevant_chunks
            ])
        else:
            context = "No specific policy found for this query."

        # 5. Format conversation history for prompt
        history_text = _format_history(history)

        # 6. Build multi-turn prompt
        prompt = PromptTemplate(
            input_variables=["context", "history", "question"],
            template="""You are a collections policy assistant for OTO Capital, an Indian two-wheeler lending company.

RULES:
- PTP always means "Promise to Pay"
- Answer ONLY from the policy context provided
- Use conversation history to understand follow-up questions
- Be concise and actionable
- Reference section names when possible

Policy Context:
{context}

Conversation History:
{history}

Agent Question: {question}

Answer:"""
        )

        # 7. Get LLM answer
        llm = get_llm()
        chain = prompt | llm | StrOutputParser()
        answer = chain.invoke({
            "context": context,
            "history": history_text,
            "question": question,
        })

        # 8. Update conversation history
        history.append({"role": "agent", "content": question})
        history.append({"role": "assistant", "content": answer})

        # Keep only last MAX_HISTORY messages
        if len(history) > MAX_HISTORY * 2:
            history = history[-(MAX_HISTORY * 2):]

        session['history'] = history
        session['turn_count'] += 1
        _save_session(session_id, session)

        # 9. Log to database
        from .models import RAGQuery
        from collections_engine.models import CollectionCase
        case = None
        if session.get('case_id'):
            try:
                case = CollectionCase.objects.get(id=session['case_id'])
            except CollectionCase.DoesNotExist:
                pass

        RAGQuery.objects.create(
            question=question,
            answer=answer,
            sources=[{
                'chunk_id': c['chunk_id'],
                'section': c['section'],
                'similarity': round(c['similarity'], 3),
            } for c in relevant_chunks],
            response_time=time.time() - start,
            case=case,
        )

        return {
            'answer': answer,
            'session_id': session_id,
            'turn': session['turn_count'],
            'sources': [{
                'section': c['section'],
                'similarity': round(c['similarity'], 3),
            } for c in relevant_chunks],
            'response_time': round(time.time() - start, 2),
        }

    except Exception as e:
        logger.error(f"Chat error: {e}")
        return {
            'error': str(e),
            'session_id': session_id,
        }


# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────

def _build_search_query(question: str, history: list) -> str:
    """
    Combine current question with recent history for better retrieval.
    Example:
      History: "What is hardship policy?"
      Question: "What documents do I need?"
      Combined: "hardship policy documents needed"
    """
    if not history:
        return question

    # Take last 2 exchanges (4 messages) for context
    recent = history[-4:] if len(history) >= 4 else history
    recent_text = " ".join([msg['content'] for msg in recent])

    # Combine — recent context helps find right chunks
    combined = f"{recent_text} {question}"

    # Limit length for embedding
    return combined[:500]


def _format_history(history: list) -> str:
    """Format history list into readable text for prompt"""
    if not history:
        return "No previous conversation."

    lines = []
    for msg in history[-6:]:  # last 3 exchanges
        role = "Agent" if msg['role'] == 'agent' else "Assistant"
        lines.append(f"{role}: {msg['content']}")

    return "\n".join(lines)