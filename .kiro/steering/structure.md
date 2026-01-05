# Project Structure & Organization

## Directory Layout

```
knowledgeops-in-a-box/
├── backend/                    # FastAPI Python backend
│   ├── src/
│   │   ├── api/               # FastAPI routers
│   │   │   ├── auth.py        # Authentication endpoints
│   │   │   ├── workspaces.py  # Workspace management
│   │   │   ├── documents.py   # Document operations
│   │   │   ├── chat.py        # Chat functionality
│   │   │   └── progress.py    # Progress tracking (SSE)
│   │   ├── services/          # Business logic layer
│   │   │   ├── auth_service.py
│   │   │   ├── workspace_service.py
│   │   │   ├── document_processor.py
│   │   │   ├── chat_engine.py
│   │   │   ├── progress_service.py
│   │   │   └── queue_service.py
│   │   ├── models/            # SQLAlchemy models
│   │   │   ├── user.py
│   │   │   ├── workspace.py
│   │   │   ├── document.py
│   │   │   ├── chat.py
│   │   │   └── job.py
│   │   ├── auth/              # Authentication providers
│   │   │   ├── auth_provider.py    # Abstract interface
│   │   │   └── local_auth.py       # SQLite implementation
│   │   ├── config/            # Configuration management
│   │   └── utils/             # Shared utilities
│   ├── tests/
│   │   ├── unit/              # Unit tests with mocking
│   │   ├── property/          # Property-based tests (hypothesis)
│   │   └── integration/       # End-to-end tests
│   ├── scripts/               # Database initialization, admin setup
│   └── requirements.txt
├── frontend/                   # Next.js TypeScript frontend
│   ├── src/
│   │   ├── pages/             # Next.js pages
│   │   ├── components/        # React components
│   │   ├── hooks/             # Custom React hooks
│   │   ├── services/          # API client functions
│   │   ├── types/             # TypeScript type definitions
│   │   └── utils/             # Frontend utilities
│   ├── public/                # Static assets
│   └── package.json
├── data/                      # Local data storage (gitignored)
│   ├── app.db                 # SQLite database
│   ├── uploads/               # Uploaded files
│   └── chroma/                # ChromaDB vector storage
└── docker-compose.yml         # Local development setup
```

## API Endpoint Organization

### Authentication (`/auth`)
- `POST /auth/login` - User login
- `POST /auth/logout` - User logout  
- `GET /auth/me` - Current user info

### Workspaces (`/workspaces`)
- `GET /workspaces` - List user workspaces
- `POST /workspaces` - Create workspace
- `DELETE /workspaces/{id}` - Delete workspace (atomic)

### Documents (`/documents`)
- `POST /documents/upload` - Upload document
- `GET /documents` - List workspace documents
- `DELETE /documents/{id}` - Delete document

### Chat (`/chat`)
- `POST /chat/sessions` - Create chat session
- `POST /chat/sessions/{id}/messages` - Send message
- `GET /chat/sessions/{id}/messages` - Get chat history

### Progress (`/progress`)
- `GET /progress/stream` - Server-Sent Events for real-time updates

## Service Layer Architecture

### Core Services
- **AuthService**: User authentication with pluggable providers
- **WorkspaceService**: CRUD operations with data isolation
- **DocumentProcessor**: Parse → Chunk → Embed → Store pipeline
- **ChatEngine**: Query processing with RAG retrieval
- **QueueService**: FIFO job queue with SQLite persistence
- **ProgressService**: State machine-based progress tracking

### Processing Pipeline States
```
UPLOADING → PARSING → EMBEDDING → STORING → COMPLETED
                ↓         ↓         ↓
              FAILED    FAILED    FAILED
```

## Data Models & Relationships

### Core Entities
- **User**: Authentication and workspace ownership
- **Workspace**: Logical container for documents and chats
- **Document**: Uploaded files with metadata
- **DocumentChunk**: Processed segments with embeddings
- **ChatSession**: Conversation containers
- **ChatMessage**: Individual messages with citations
- **ProcessingJob**: Queue management and state tracking

### Key Relationships
- User → Workspaces (1:many)
- Workspace → Documents (1:many)
- Document → DocumentChunks (1:many)
- Workspace → ChatSessions (1:many)
- ChatSession → ChatMessages (1:many)

## Coding Conventions

### Python Backend
- **Async/Await**: All I/O operations use asyncio
- **Dependency Injection**: FastAPI dependencies for services
- **Error Handling**: Structured error responses with codes
- **Type Hints**: Full type annotations required
- **Pydantic Models**: Request/response validation

### TypeScript Frontend
- **Functional Components**: React hooks pattern
- **Type Safety**: Strict TypeScript configuration
- **API Client**: Centralized service layer for backend calls
- **State Management**: React hooks (useState, useEffect, useContext)

### Testing Strategy
- **Unit Tests**: Mock external dependencies (Ollama, ChromaDB)
- **Property Tests**: Universal guarantees using hypothesis
- **Integration Tests**: Full pipeline testing
- **Test Coverage**: Minimum 80% coverage requirement

## Data Isolation Patterns

### Workspace Isolation
- ChromaDB collections per workspace (`workspace_{id}`)
- SQLite queries filtered by workspace ownership
- File uploads organized by workspace directories

### Security Boundaries
- JWT authentication on all protected endpoints
- User can only access their own workspaces
- Atomic workspace deletion removes all associated data