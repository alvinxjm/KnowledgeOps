# KnowledgeOps in a Box

A fully local document management and chat system that enables users to upload, process, and query documents using local LLM capabilities. The system provides a complete knowledge management solution without external dependencies, designed for privacy-conscious organizations requiring local-only deployment.

## Features

- **Privacy-First**: All processing occurs locally - no external API calls or cloud dependencies
- **Complete RAG Pipeline**: Upload documents → Process with local LLM → Query via chat interface
- **Enterprise-Ready**: Multi-user workspaces with authentication and data isolation
- **Self-Contained**: Single deployment with SQLite, ChromaDB, and Ollama integration
- **Enhanced Chat UI**: Improved session management, real-time progress tracking, and optimized performance
- **Advanced Error Handling**: Comprehensive error recovery with user-friendly messaging
- **Performance Optimizations**: Session caching, lazy loading, and virtualized message lists
- **Comprehensive Testing**: Property-based testing with 80%+ coverage for reliability

## Architecture

- **Frontend**: Next.js (React + TypeScript)
- **Backend**: FastAPI (Python)
- **Database**: SQLite + ChromaDB
- **AI/ML**: Ollama (llama3.1:8b for chat, nomic-embed-text for embeddings)
- **File Storage**: Local filesystem

## Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- Ollama installed locally

### Installation

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd knowledgeops-in-a-box
   ```

2. **Set up Ollama**
   ```bash
   # Install Ollama (see https://ollama.ai)
   ollama serve
   
   # Pull required models
   ollama pull llama3.1:8b
   ollama pull nomic-embed-text
   ```

3. **Backend Setup**
   ```bash
   cd backend
   pip install -r requirements.txt
   
   # Copy environment file and configure
   cp .env.example .env
   
   # Initialize database
   python scripts/init_db.py
   ```

4. **Frontend Setup**
   ```bash
   cd frontend
   npm install
   
   # Copy environment file
   cp .env.example .env.local
   ```

### Development

1. **Start Backend**
   ```bash
   cd backend
   uvicorn main:app --reload --host 0.0.0.0 --port 8000
   ```

2. **Start Frontend**
   ```bash
   cd frontend
   npm run dev
   ```

3. **Access the Application**
   - Frontend: http://localhost:3000
   - Backend API: http://localhost:8000
   - API Documentation: http://localhost:8000/docs

### Default Login Credentials

For initial setup and testing, use these default admin credentials:
- **Username**: `admin`
- **Password**: `admin`

> **Security Note**: Change the default admin password in production by updating the `ADMIN_PASSWORD` environment variable in your `.env` file.

### Docker Deployment

```bash
# Start all services
docker-compose up -d

# Pull Ollama models (first time only)
docker exec knowledgeops-ollama ollama pull llama3.1:8b
docker exec knowledgeops-ollama ollama pull nomic-embed-text
```

## Configuration

### Environment Variables

**Backend (.env)**
```bash
# Document processing
CHUNK_TOKENS=700
CHUNK_OVERLAP=120
TOP_K=8
MAX_UPLOAD_MB=200
MAX_DOCS_PER_WORKSPACE=500
ALLOWED_TYPES=pdf,docx,html

# Ollama settings
OLLAMA_BASE_URL=http://localhost:11434
CHAT_MODEL=llama3.1:8b
EMBEDDING_MODEL=nomic-embed-text

# Authentication
SECRET_KEY=your-secret-key-change-in-production
ADMIN_USERNAME=admin
ADMIN_PASSWORD=admin
```

**Frontend (.env.local)**
```bash
NEXT_PUBLIC_API_URL=http://localhost:8000
```

## Key Components

### Chat Interface
- **Session Management**: Create, delete, and switch between chat sessions
- **Real-time Progress**: Live updates during document processing with SSE
- **Message History**: Persistent chat history with citation support
- **Auto-resize Input**: Dynamic text area that adapts to content length
- **Error Recovery**: Graceful error handling with retry mechanisms

### Document Processing
- **Multi-format Support**: PDF, DOCX, HTML with intelligent chunking
- **Progress Tracking**: Real-time processing status with detailed feedback
- **Workspace Isolation**: Documents organized by workspace with data isolation
- **Performance Optimization**: Concurrent processing with configurable limits

### User Experience
- **Responsive Design**: Mobile-friendly interface with Tailwind CSS
- **Accessibility**: WCAG compliant with keyboard navigation support
- **Performance**: Optimized with session caching and lazy loading
- **Error Boundaries**: Comprehensive error handling with user-friendly messages

## Project Structure

```
knowledgeops-in-a-box/
├── backend/                    # FastAPI Python backend
│   ├── src/
│   │   ├── api/               # FastAPI routers
│   │   ├── services/          # Business logic layer
│   │   ├── models/            # SQLAlchemy models
│   │   ├── auth/              # Authentication providers
│   │   ├── config/            # Configuration management
│   │   └── utils/             # Shared utilities
│   ├── tests/                 # Test suites
│   │   ├── unit/              # Unit tests with mocking
│   │   ├── property/          # Property-based tests (hypothesis)
│   │   └── integration/       # End-to-end tests
│   ├── scripts/               # Database initialization
│   └── requirements.txt
├── frontend/                   # Next.js TypeScript frontend
│   ├── src/
│   │   ├── pages/             # Next.js pages
│   │   ├── components/        # React components
│   │   ├── hooks/             # Custom React hooks
│   │   ├── services/          # API client functions
│   │   ├── types/             # TypeScript definitions
│   │   ├── utils/             # Frontend utilities
│   │   └── test-utils/        # Testing utilities
│   └── package.json
├── data/                      # Local data storage
│   ├── app.db                 # SQLite database
│   ├── uploads/               # Uploaded files
│   └── chroma/                # ChromaDB vector storage
└── docker-compose.yml         # Container orchestration
```

## API Endpoints

### Authentication
- `POST /auth/login` - User login
- `POST /auth/logout` - User logout
- `GET /auth/me` - Current user info

### Workspaces
- `GET /workspaces` - List user workspaces
- `POST /workspaces` - Create workspace
- `DELETE /workspaces/{id}` - Delete workspace

### Documents
- `POST /documents/upload` - Upload document
- `GET /documents` - List workspace documents
- `DELETE /documents/{id}` - Delete document

### Chat
- `POST /chat/sessions` - Create chat session
- `POST /chat/sessions/{id}/messages` - Send message
- `GET /chat/sessions/{id}/messages` - Get chat history

### Progress
- `GET /progress/stream` - Server-Sent Events for real-time updates

## Testing

```bash
# Backend tests
cd backend
pytest                          # All tests
pytest tests/unit/             # Unit tests
pytest tests/property/         # Property-based tests (hypothesis)
pytest tests/integration/     # Integration tests
pytest --cov=src tests/       # Run with coverage

# Frontend tests
cd frontend
npm test                       # All tests
npm test -- --coverage        # Run with coverage
npm test -- --testPathPatterns="*.property.test.*"  # Property-based tests only
```

### Test Coverage

The project maintains comprehensive test coverage:
- **Backend**: 80%+ coverage with property-based testing for universal guarantees
- **Frontend**: Component testing with React Testing Library and property-based validation
- **Integration**: End-to-end workflow testing
- **Property Tests**: Universal correctness properties using Hypothesis (Python) and fast-check (TypeScript)

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Ensure all tests pass
6. Submit a pull request

## License

[License information]

## Support

For issues and questions, please use the GitHub issue tracker.