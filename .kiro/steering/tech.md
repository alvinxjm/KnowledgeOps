# Technology Stack & Development

## Architecture

**Layered Architecture Pattern:**
- Frontend Layer: Next.js (TypeScript)
- API Layer: FastAPI (Python) with router organization
- Service Layer: Business logic services with clear separation of concerns
- Data Layer: SQLite + ChromaDB + Local filesystem
- External Services: Ollama runtime

## Tech Stack

### Backend
- **Framework:** FastAPI (Python)
- **ORM:** SQLAlchemy
- **Database:** SQLite (local at `./data/app.db`)
- **Vector DB:** ChromaDB (local at `./data/chroma`)
- **Authentication:** JWT tokens with pluggable AuthProvider interface
- **File Storage:** Local filesystem (`./data/uploads`)

### Frontend
- **Framework:** Next.js (React + TypeScript)
- **Real-time Updates:** Server-Sent Events (SSE)
- **HTTP Client:** Fetch API / axios

### AI/ML Services
- **LLM Runtime:** Ollama (local)
- **Chat Model:** llama3.1:8b
- **Embedding Model:** nomic-embed-text

### Key Dependencies
- **Document Processing:** PyPDF2, python-docx, BeautifulSoup
- **Validation:** Pydantic
- **Testing:** pytest, pytest-asyncio, hypothesis (property-based testing)
- **Concurrency:** AsyncIO with max 2 concurrent document processing jobs

## Development Commands

### Environment Setup
```bash
# Backend setup
pip install -r requirements.txt
# Frontend setup  
npm install
```

### Development
```bash
# Start backend (FastAPI)
uvicorn main:app --reload --host 0.0.0.0 --port 8000

# Start frontend (Next.js)
npm run dev

# Start Ollama (required dependency)
ollama serve
ollama pull llama3.1:8b
ollama pull nomic-embed-text
```

### Testing
```bash
# Run all tests
pytest

# Run specific test types
pytest tests/unit/          # Unit tests
pytest tests/property/      # Property-based tests  
pytest tests/integration/   # Integration tests

# Run with coverage
pytest --cov=src tests/
```

### Database Management
```bash
# Initialize database
python scripts/init_db.py

# Create admin user (bootstrap)
python scripts/create_admin.py
```

## Configuration

### Environment Variables
- `CHUNK_TOKENS=700` - Tokens per document chunk
- `CHUNK_OVERLAP=120` - Overlap between chunks
- `TOP_K=8` - Number of retrieval results
- `MAX_UPLOAD_MB=200` - File size limit
- `MAX_DOCS_PER_WORKSPACE=500` - Document limit per workspace
- `ALLOWED_TYPES=pdf,docx,html` - Supported file types

### Data Directories
- `./data/app.db` - SQLite database
- `./data/uploads/` - Uploaded files
- `./data/chroma/` - ChromaDB vector storage