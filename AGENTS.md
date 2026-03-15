# AI Agent Guidelines for CollectIQ Backend

## Architecture Overview
This is a Django-based AI collections management system using microservice-style apps. Core flow: Customer loans → Overdue detection → AI-scored CollectionCase → Agent-assisted calls + messaging.

**Key Apps & Responsibilities:**
- `customers`: Customer profiles with financial data, risk scores, language preferences
- `loans`: Loan accounts with EMI tracking, payment history
- `collections_engine`: CollectionCase model (overdue loans), scoring service, call/communication logs
- `agent`: LangGraph ReAct agent for live call assistance with customer/payment tools
- `rag`: Policy document ingestion (PDF→chunks→embeddings in pgvector), retrieval-augmented generation
- `transcription`: Call audio transcription and LLM analysis (currently mock)
- `messaging`: Multi-language message generation (WhatsApp/SMS/Email) using customer preferences

**Data Flow:**
1. Overdue loans create CollectionCase with AI priority/strategy scores
2. Agent queries customer profile, payment history, policy docs during calls
3. Calls transcribed and analyzed for sentiment/PTP detection
4. Automated messaging in customer's preferred language

## Tech Stack & Dependencies
- **Package Management:** Poetry (use `poetry install`, `poetry add`, `poetry run`)
- **Database:** PostgreSQL with pgvector extension for embeddings
- **Cache/Queue:** Redis for conversation memory and Celery tasks
- **AI Stack:** Ollama (local LLM/embeddings), LangChain/LangGraph for agents/RAG
- **External Services:** Mock transcription/messaging (swap to AWS Twilio in production)

**Environment Variables (`.env`):**
- `DB_NAME/USER/PASSWORD/HOST/PORT`
- `REDIS_URL`
- `OLLAMA_BASE_URL/MODEL` (default: llama3.2)
- `EMBEDDINGS_MODEL` (default: nomic-embed-text)
- `LANGCHAIN_*` for tracing

## Development Workflows
- **Setup:** `poetry install` → `poetry run python manage.py migrate` → `poetry run python manage.py createsuperuser`
- **Run Server:** `poetry run python manage.py runserver`
- **Run Celery:** `poetry run celery -A config worker --loglevel=info`
- **Run Ollama:** Ensure Ollama server running locally (`ollama serve`)
- **Migrations:** `poetry run python manage.py makemigrations <app>` → `poetry run python manage.py migrate`
- **Tests:** `poetry run python manage.py test` (minimal tests currently)
- **Debugging:** Use Django debug toolbar, check Celery logs, Ollama API calls

## Key Patterns & Conventions
- **Service Layer:** Each app has a `*_service.py` for business logic (e.g., `scoring_service.py` uses LLM for propensity scoring)
- **LLM Integration:** All AI calls via `rag.rag_service.get_llm()` (ChatOllama) or `get_embeddings()` (OllamaEmbeddings)
- **Mock Services:** Transcription and messaging use realistic mocks (e.g., `MOCK_TRANSCRIPTS` in `transcript_service.py`) - replace with real APIs later
- **Model Relationships:** `Customer` → `Loan` → `CollectionCase` (one-to-many)
- **AI Fields:** Models include LLM-generated fields like `propensity_score`, `ai_strategy`, `ai_priority_score`
- **Language Support:** 8 languages (Hindi default), messages generated via prompts in `message_service.py`
- **RAG Pipeline:** PDFs in `media/policies/` → chunked (500 chars, 50 overlap) → embedded → stored in pgvector
- **Agent Tools:** LangGraph agent uses `@tool` decorated functions for customer/payment data access
- **Caching:** Redis for conversation memory (1-hour TTL), configured in `settings.py`

## Integration Points
- **External APIs:** Ollama for LLM/embeddings (local), future: AWS Transcribe, Twilio/SES for messaging
- **Async Tasks:** Celery for heavy processing (document ingestion, bulk scoring)
- **Vector Search:** Raw SQL queries on pgvector for similarity search in RAG
- **Cross-App Communication:** Services import models directly (e.g., `agent_service` imports `customers.models`)

## Common Tasks
- **Add New AI Feature:** Create service function using `get_llm()`, add to views/serializers
- **Update Scoring:** Modify prompt in `scoring_service.py`, test with sample case
- **Add Language:** Update `LANGUAGE_INSTRUCTIONS` in `message_service.py`, add to Customer choices
- **Debug Agent:** Check tool outputs, LLM responses in agent logs
- **Ingest Document:** Place PDF in `media/policies/`, call `rag_service.ingest_document()`

Reference: `collections_engine/scoring_service.py` (LLM scoring), `agent/agent_service.py` (LangGraph agent), `rag/rag_service.py` (RAG pipeline)</content>
<parameter name="filePath">/Users/rahulsainty/Documents/work/collectiq-backend/AGENTS.md
