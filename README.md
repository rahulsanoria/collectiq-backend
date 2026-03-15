# CollectIQ Backend

AI-powered collections management system built with Django. Automates loan recovery through intelligent scoring, agent assistance, and multi-language communication.

## Features

- **Customer Management**: Profiles with financial data, risk scoring, and language preferences
- **Loan Tracking**: EMI monitoring, payment history, and overdue detection
- **AI Scoring**: LLM-powered propensity scoring and collection strategies
- **Agent Assistance**: LangGraph ReAct agent for live call support with customer/payment tools
- **RAG Pipeline**: Policy document ingestion, chunking, embeddings, and retrieval-augmented generation
- **Multi-Language Messaging**: Automated WhatsApp/SMS/Email in 8 languages (Hindi, English, Telugu, Tamil, Marathi, Kannada, Gujarati, Bengali)
- **Call Transcription**: Audio transcription and sentiment analysis (currently mock, ready for AWS Transcribe)
- **Async Processing**: Celery tasks for heavy AI workloads
- **Vector Search**: pgvector for efficient policy document retrieval

## Tech Stack

- **Backend**: Django 4.2 + Django REST Framework
- **Database**: PostgreSQL with pgvector extension
- **Cache/Queue**: Redis + Celery
- **AI**: Ollama (local LLM/embeddings), LangChain, LangGraph
- **Dependencies**: Poetry for package management
- **External**: Mock services (swap to AWS Twilio/Transcribe in production)

## Quick Start

### Prerequisites

- Python 3.11+
- PostgreSQL with pgvector
- Redis
- Ollama (for local AI models)

### Installation

1. **Clone & Install Dependencies**
   ```bash
   git clone <repo-url>
   cd collectiq-backend
   poetry install
   ```

2. **Environment Setup**
   ```bash
   cp .env.example .env  # Create .env file
   # Edit .env with your DB, Redis, Ollama settings
   ```

3. **Database Setup**
   ```bash
   poetry run python manage.py migrate
   poetry run python manage.py createsuperuser
   ```

4. **Start Services**
   ```bash
   # Terminal 1: Django server
   poetry run python manage.py runserver

   # Terminal 2: Celery worker
   poetry run celery -A config worker --loglevel=info

   # Terminal 3: Ollama server (if not running)
   ollama serve
   ```

### Environment Variables

Create a `.env` file with:

```env
# Database
DB_NAME=collectiq
DB_USER=postgres
DB_PASSWORD=password
DB_HOST=localhost
DB_PORT=5432

# Redis
REDIS_URL=redis://localhost:6379/0

# AI Models
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2
EMBEDDINGS_MODEL=nomic-embed-text

# Optional: LangSmith tracing
LANGCHAIN_TRACING_V2=true
LANGCHAIN_API_KEY=your-key
LANGCHAIN_PROJECT=collectiq
```

## Usage

### API Endpoints

- `GET /api/cases/` - List collection cases (filter by status, bucket, sort by AI priority)
- `GET /api/cases/<id>/` - Case details with customer/loan data
- `POST /api/agent/query/` - Query agent for customer assistance
- `POST /api/rag/query/` - Query policy documents
- `POST /api/messaging/send/` - Generate and send messages
- `POST /api/transcription/analyze/` - Analyze call transcripts

### RAG Evaluation

Test RAG quality with the built-in evaluation pipeline:

```python
from agent.rag_eval import run_evaluation
results = run_evaluation()
print(f"Accuracy: {results['accuracy']}%")
```

### Ingest Policy Documents

Place PDFs in `media/policies/` and run:

```python
from rag.rag_service import ingest_document
ingest_document(document_id)
```

## Development

### Project Structure

```
collectiq-backend/
├── config/                 # Django settings
├── customers/              # Customer profiles
├── loans/                  # Loan accounts
├── collections_engine/     # Collection cases & scoring
├── agent/                  # LangGraph agent service
├── rag/                    # RAG pipeline
├── transcription/          # Call transcription
├── messaging/              # Multi-language messaging
└── media/policies/         # Policy documents
```

### Key Patterns

- **Service Layer**: Business logic in `*_service.py` files
- **LLM Integration**: All AI via `rag.rag_service.get_llm()`
- **Mock Services**: Transcription/messaging use mocks (replace with real APIs)
- **AI Fields**: Models include LLM-generated fields
- **Caching**: Redis for conversation memory (1-hour TTL)

### Testing

```bash
poetry run python manage.py test
```

### Migrations

```bash
poetry run python manage.py makemigrations <app>
poetry run python manage.py migrate
```

## Deployment

1. **Dockerize** the application
2. **Production DB**: Set up PostgreSQL with pgvector
3. **Redis**: Configure production Redis instance
4. **Ollama**: Use cloud-hosted models or scale local deployment
5. **Celery**: Run workers on separate instances
6. **Monitoring**: Track Celery logs, API performance

## Contributing

1. Follow Django best practices
2. Add tests for new features
3. Update documentation
4. Use Poetry for dependencies

## License

MIT License</content>
<parameter name="filePath">/Users/rahulsainty/Documents/work/collectiq-backend/README.md
