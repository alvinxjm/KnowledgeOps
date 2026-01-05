# Design Document: KnowledgeOps in a Box

## Overview

KnowledgeOps in a Box is a fully local document management and chat system that provides retrieval-augmented generation (RAG) capabilities without external dependencies. The system follows a microservices-inspired architecture with clear separation of concerns, using FastAPI for the backend, Next.js for the frontend, and local AI services via Ollama.

The design emphasizes reliability, data isolation, and graceful error handling while maintaining simplicity for local deployment. All data processing and storage occurs locally, ensuring privacy and eliminating external service dependencies.

## Architecture

```mermaid
graph TB
    subgraph "Frontend Layer"
        UI[Next.js Frontend]
    end
    
    subgraph "API Layer"
        API[FastAPI Backend]
        Auth[Auth Router]
        Workspace[Workspace Router]
        Document[Document Router]
        Chat[Chat Router]
        Progress[Progress Router]
    end
    
    subgraph "Service Layer"
        AuthSvc[Auth Service]
        WorkspaceSvc[Workspace Service]
        DocProcessor[Document Processor]
        ChatEngine[Chat Engine]
        ProgressSvc[Progress Service]
        QueueSvc[Queue Service]
    end
    
    subgraph "Data Layer"
        SQLite[(SQLite Database)]
        ChromaDB[(ChromaDB)]
        FileSystem[File System]
    end
    
    subgraph "External Services"
        Ollama[Ollama Runtime]
    end
    
    UI --> API
    API --> Auth
    API --> Workspace
    API --> Document
    API --> Chat
    API --> Progress
    
    Auth --> AuthSvc
    Workspace --> WorkspaceSvc
    Document --> DocProcessor
    Chat --> ChatEngine
    Progress --> ProgressSvc
    
    DocProcessor --> QueueSvc
    ChatEngine --> Ollama
    DocProcessor --> Ollama
    
    AuthSvc --> SQLite
    WorkspaceSvc --> SQLite
    DocProcessor --> SQLite
    DocProcessor --> ChromaDB
    DocProcessor --> FileSystem
    ChatEngine --> SQLite
    ChatEngine --> ChromaDB
    ProgressSvc --> SQLite
    QueueSvc --> SQLite
```

## Components and Interfaces

### Frontend Layer

**Next.js Frontend**
- Provides user interface for document upload, workspace management, and chat
- Implements real-time progress tracking via Server-Sent Events
- Handles authentication state and workspace context
- Responsive design for document management workflows

### API Layer

**FastAPI Backend**
- Implements RESTful API with clear endpoint organization
- Provides authentication middleware and request validation
- Handles file uploads with streaming and progress tracking
- Implements Server-Sent Events for real-time updates

**Router Organization:**
```python
# Authentication endpoints
POST /auth/login
POST /auth/logout
GET /auth/me

# Workspace management
GET /workspaces
POST /workspaces
PUT /workspaces/{id}
DELETE /workspaces/{id}

# Document operations
POST /documents/upload
GET /documents/workspace/{workspace_id}
DELETE /documents/{id}

# Progress tracking
GET /progress/{progress_id}
GET /progress/stream/{progress_id}  # SSE endpoint

# Chat functionality
POST /chat
GET /chat/sessions/{workspace_id}
GET /chat/messages/{session_id}
```

### Service Layer

**Auth Service**
```python
class AuthProvider(ABC):
    @abstractmethod
    async def authenticate(self, username: str, password: str) -> Optional[User]
    
    @abstractmethod
    async def get_user(self, user_id: str) -> Optional[User]

class LocalAuthProvider(AuthProvider):
    # SQLite-based authentication implementation
    # Pluggable interface for future LDAP/OIDC integration
```

**Document Processor**
```python
class DocumentProcessor:
    async def process_document(self, document_id: str) -> ProcessingResult
    async def parse_document(self, file_path: str, file_type: str) -> ParsedDocument
    async def chunk_document(self, parsed_doc: ParsedDocument) -> List[DocumentChunk]
    async def generate_embeddings(self, chunks: List[DocumentChunk]) -> List[Embedding]
    async def store_embeddings(self, chunks_with_embeddings: List[DocumentChunk])
```

**Chat Engine**
```python
class ChatEngine:
    async def process_query(self, query: str, workspace_id: str) -> ChatResponse
    async def retrieve_relevant_chunks(self, query: str, workspace_id: str) -> List[DocumentChunk]
    async def generate_response(self, query: str, context: List[DocumentChunk]) -> str
    async def format_citations(self, chunks: List[DocumentChunk]) -> List[Citation]
```

**Queue Service**
```python
class QueueService:
    async def enqueue_job(self, job: ProcessingJob) -> str
    async def get_next_job(self) -> Optional[ProcessingJob]
    async def update_job_status(self, job_id: str, status: JobStatus)
    async def resume_pending_jobs(self) -> List[ProcessingJob]
```

**Progress Service**
```python
class ProgressService:
    async def create_progress_tracker(self, job_id: str) -> str
    async def update_progress(self, progress_id: str, state: ProcessingState, details: dict)
    async def get_progress(self, progress_id: str) -> ProgressInfo
    async def stream_progress(self, progress_id: str) -> AsyncGenerator[ProgressUpdate]
```

## Data Models

### SQLite Schema

```sql
-- Users table
CREATE TABLE users (
    id TEXT PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    is_admin BOOLEAN DEFAULT FALSE
);

-- Workspaces table
CREATE TABLE workspaces (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    user_id TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- Documents table
CREATE TABLE documents (
    id TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    original_filename TEXT NOT NULL,
    file_type TEXT NOT NULL,
    file_size INTEGER NOT NULL,
    content_hash TEXT NOT NULL,
    workspace_id TEXT NOT NULL,
    upload_path TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE,
    UNIQUE(workspace_id, content_hash)
);

-- Document chunks table
CREATE TABLE document_chunks (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    workspace_id TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    content TEXT NOT NULL,
    page_number INTEGER,
    section_path TEXT,
    token_count INTEGER NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE,
    FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE
);

-- Processing jobs table
CREATE TABLE processing_jobs (
    id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,
    workspace_id TEXT NOT NULL,
    job_type TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    error_message TEXT,
    retry_count INTEGER DEFAULT 0,
    FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE CASCADE,
    FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE
);

-- Progress tracking table
CREATE TABLE progress_tracking (
    id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL,
    current_state TEXT NOT NULL,
    progress_percentage REAL DEFAULT 0.0,
    details TEXT, -- JSON string
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (job_id) REFERENCES processing_jobs(id) ON DELETE CASCADE
);

-- Chat sessions table
CREATE TABLE chat_sessions (
    id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    title TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

-- Chat messages table
CREATE TABLE chat_messages (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL,
    role TEXT NOT NULL, -- 'user' or 'assistant'
    content TEXT NOT NULL,
    citations TEXT, -- JSON array of citations
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (session_id) REFERENCES chat_sessions(id) ON DELETE CASCADE
);

-- Indexes for performance
CREATE INDEX idx_documents_workspace ON documents(workspace_id);
CREATE INDEX idx_documents_hash ON documents(content_hash);
CREATE INDEX idx_chunks_document ON document_chunks(document_id);
CREATE INDEX idx_chunks_workspace ON document_chunks(workspace_id);
CREATE INDEX idx_jobs_status ON processing_jobs(status);
CREATE INDEX idx_jobs_workspace ON processing_jobs(workspace_id);
CREATE INDEX idx_progress_job ON progress_tracking(job_id);
CREATE INDEX idx_sessions_workspace ON chat_sessions(workspace_id);
CREATE INDEX idx_messages_session ON chat_messages(session_id);
```

### ChromaDB Design

**Collection Naming Strategy:**
- Use workspace-based isolation: `workspace_{workspace_id}`
- Each workspace gets its own collection for complete data isolation
- Enables atomic workspace deletion by dropping entire collections

**Document Chunk Metadata:**
```python
{
    "document_id": "doc_uuid",
    "workspace_id": "workspace_uuid", 
    "filename": "report.pdf",
    "chunk_index": 0,
    "page_number": 12,  # For PDFs
    "section_path": "Introduction/Overview",  # For DOCX/HTML
    "token_count": 650,
    "file_type": "pdf"
}
```

**Embedding Storage:**
```python
# ChromaDB collection per workspace
collection = chroma_client.get_or_create_collection(
    name=f"workspace_{workspace_id}",
    metadata={"workspace_id": workspace_id}
)

# Store chunks with embeddings
collection.add(
    documents=[chunk.content],
    embeddings=[chunk.embedding],
    metadatas=[chunk.metadata],
    ids=[chunk.id]
)
```

## Processing Pipeline

### Document Processing State Machine

```mermaid
stateDiagram-v2
    [*] --> UPLOADING
    UPLOADING --> PARSING : Upload Complete
    UPLOADING --> FAILED : Upload Error
    PARSING --> EMBEDDING : Parse Success
    PARSING --> FAILED : Parse Error
    EMBEDDING --> STORING : Embeddings Generated
    EMBEDDING --> FAILED : Embedding Error
    STORING --> COMPLETED : Storage Success
    STORING --> FAILED : Storage Error
    FAILED --> [*]
    COMPLETED --> [*]
```

### Hybrid Chunking Strategy

**Structure Preservation:**
1. **PDF Documents:** Preserve page boundaries, then chunk within pages
2. **DOCX Documents:** Preserve section hierarchy, then chunk within sections  
3. **HTML Documents:** Preserve semantic structure (headers, sections), then chunk content

**Chunking Algorithm:**
```python
class HybridChunker:
    def chunk_document(self, parsed_doc: ParsedDocument) -> List[DocumentChunk]:
        if parsed_doc.file_type == "pdf":
            return self._chunk_by_pages(parsed_doc)
        elif parsed_doc.file_type == "docx":
            return self._chunk_by_sections(parsed_doc)
        elif parsed_doc.file_type == "html":
            return self._chunk_by_semantic_structure(parsed_doc)
    
    def _chunk_by_pages(self, doc: ParsedDocument) -> List[DocumentChunk]:
        chunks = []
        for page in doc.pages:
            page_chunks = self._split_text_with_overlap(
                page.content, 
                max_tokens=CHUNK_TOKENS,
                overlap_tokens=CHUNK_OVERLAP
            )
            for i, chunk_text in enumerate(page_chunks):
                chunks.append(DocumentChunk(
                    content=chunk_text,
                    page_number=page.number,
                    chunk_index=len(chunks),
                    metadata=self._build_metadata(doc, page.number, None)
                ))
        return chunks
```

### Queue Management

**Concurrency Control:**
- Maximum 2 concurrent processing jobs
- FIFO queue ordering within concurrency limits
- Job persistence in SQLite for restart recovery

**Worker Loop:**
```python
class DocumentWorker:
    async def run(self):
        while True:
            if self.active_jobs < MAX_CONCURRENT_JOBS:
                job = await self.queue_service.get_next_job()
                if job:
                    asyncio.create_task(self.process_job(job))
            await asyncio.sleep(1)
    
    async def process_job(self, job: ProcessingJob):
        try:
            await self.progress_service.update_progress(
                job.progress_id, ProcessingState.PARSING
            )
            # Process document through pipeline
            result = await self.document_processor.process_document(job.document_id)
            await self.progress_service.update_progress(
                job.progress_id, ProcessingState.COMPLETED
            )
        except Exception as e:
            await self.progress_service.update_progress(
                job.progress_id, ProcessingState.FAILED, {"error": str(e)}
            )
```

## Error Handling

### Error Categories and Responses

**Document Processing Errors:**
- **Parse Failures:** Invalid file format, corrupted files, unsupported content
- **Embedding Failures:** Ollama unavailable, model loading errors, token limit exceeded
- **Storage Failures:** Disk space, ChromaDB connection, SQLite constraints

**Service Integration Errors:**
- **Ollama Unavailable:** Graceful degradation, informative error messages
- **ChromaDB Connection:** Retry logic with exponential backoff
- **SQLite Errors:** Transaction rollback, data consistency preservation

**Error Response Format:**
```python
class ErrorResponse(BaseModel):
    error_code: str
    message: str
    details: Optional[Dict[str, Any]] = None
    timestamp: datetime
    request_id: str

# Example error responses
{
    "error_code": "DOCUMENT_PARSE_FAILED",
    "message": "Unable to parse PDF document",
    "details": {"file_type": "pdf", "error": "Corrupted file header"},
    "timestamp": "2024-01-04T10:30:00Z",
    "request_id": "req_123"
}
```

### Recovery Mechanisms

**Job Recovery on Restart:**
```python
async def resume_pending_jobs(self):
    pending_jobs = await self.db.get_jobs_by_status([
        JobStatus.UPLOADING, 
        JobStatus.PARSING, 
        JobStatus.EMBEDDING, 
        JobStatus.STORING
    ])
    
    for job in pending_jobs:
        # Determine recovery action based on last known state
        if job.status == JobStatus.UPLOADING:
            # Check if file exists, restart or fail
            await self._recover_upload_job(job)
        elif job.status in [JobStatus.PARSING, JobStatus.EMBEDDING]:
            # Restart processing from beginning
            await self.queue_service.enqueue_job(job)
```

**Atomic Workspace Deletion:**
```python
async def delete_workspace(self, workspace_id: str):
    async with self.db.transaction():
        try:
            # Delete in dependency order
            await self._delete_chat_data(workspace_id)
            await self._delete_document_chunks(workspace_id)
            await self._delete_documents(workspace_id)
            await self._delete_jobs(workspace_id)
            await self._delete_workspace_record(workspace_id)
            
            # Delete ChromaDB collection
            await self._delete_chroma_collection(workspace_id)
            
            # Delete uploaded files
            await self._delete_uploaded_files(workspace_id)
            
        except Exception as e:
            # Transaction will rollback automatically
            # Attempt compensation for external resources
            await self._compensate_external_deletions(workspace_id)
            raise
```

## Testing Strategy

### Unit Testing Approach

**Service Layer Testing:**
- Mock external dependencies (Ollama, ChromaDB, file system)
- Test business logic in isolation
- Verify error handling and edge cases
- Test configuration parameter handling

**Repository Layer Testing:**
- Use in-memory SQLite for fast, isolated tests
- Test database operations and constraints
- Verify transaction handling and rollback behavior
- Test migration and schema evolution

**API Layer Testing:**
- Use FastAPI TestClient for endpoint testing
- Mock service layer dependencies
- Test authentication and authorization
- Verify request/response validation

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system—essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: User Authentication Consistency
*For any* valid user credentials stored in the system, authentication should succeed, and for any invalid credentials, authentication should fail
**Validates: Requirements 1.1, 1.2**

### Property 2: Workspace Data Isolation
*For any* user and workspace combination, users should only be able to access workspaces they own and never access other users' workspaces
**Validates: Requirements 2.5, 12.5**

### Property 3: Complete Workspace Deletion
*For any* workspace deletion operation, all associated data (metadata, documents, chunks, files, embeddings, chat sessions, messages) should be completely removed from all storage systems
**Validates: Requirements 2.2, 2.3, 8.5**

### Property 4: Atomic Workspace Operations
*For any* workspace deletion that encounters an error, the system should either complete successfully or leave the workspace in its original state without partial deletions
**Validates: Requirements 2.4**

### Property 5: File Type and Size Validation
*For any* file upload, the system should accept only PDF, DOCX, and HTML files under the configured size limit, and reject all other files with appropriate error messages
**Validates: Requirements 3.1, 3.2, 3.7**

### Property 6: Duplicate Prevention Within Workspace
*For any* document uploaded to a workspace, if a document with the same content hash already exists in that workspace, the system should prevent the duplicate upload and inform the user
**Validates: Requirements 3.3, 3.8**

### Property 7: Workspace Document Limits
*For any* workspace at its document limit, attempting to upload additional documents should be rejected with an appropriate error message
**Validates: Requirements 3.4**

### Property 8: FIFO Queue Processing
*For any* sequence of document uploads, the system should process them in first-in-first-out order while respecting the concurrency limit of 2 jobs
**Validates: Requirements 3.5, 6.3**

### Property 9: Concurrency Limit Enforcement
*For any* point in time, the system should never have more than 2 document processing jobs running simultaneously
**Validates: Requirements 3.6**

### Property 10: Chunking Token Limits
*For any* document chunk created by the system, the chunk should not exceed the configured CHUNK_TOKENS limit and should include the configured CHUNK_OVERLAP with adjacent chunks
**Validates: Requirements 4.2, 4.3**

### Property 11: Chunk Metadata Completeness
*For any* document chunk created, the metadata should include all required fields: filename, document_id, workspace_id, page_number or section_path, and chunk_index
**Validates: Requirements 4.4**

### Property 12: Workspace-Based Embedding Isolation
*For any* document embeddings stored in ChromaDB, they should be isolated by workspace such that queries from one workspace never return chunks from another workspace
**Validates: Requirements 4.6, 8.4**

### Property 13: Processing State Machine Validity
*For any* document processing job, state transitions should follow the valid state machine: UPLOADING → PARSING → EMBEDDING → STORING → COMPLETED, with FAILED as a terminal state reachable from any processing state
**Validates: Requirements 5.1**

### Property 14: Progress Information Accuracy
*For any* progress tracking request, the system should return the current accurate state and progress information for the specified job
**Validates: Requirements 5.2**

### Property 15: Progress State Persistence
*For any* processing job progress, the state should be persisted in SQLite and survive backend restarts without data loss
**Validates: Requirements 5.4, 6.2**

### Property 16: Job Failure State Recording
*For any* processing job that encounters an error, the system should update the job state to FAILED and record descriptive error details
**Validates: Requirements 5.5, 6.4, 11.1**

### Property 17: Queue State Persistence
*For any* job queue state, it should be persisted in SQLite and correctly restored after system restart, allowing jobs to resume from their last known state
**Validates: Requirements 6.1, 6.2**

### Property 18: Job History Retention
*For any* completed or failed processing job, the system should maintain a complete history record for debugging and monitoring purposes
**Validates: Requirements 6.5**

### Property 19: Retrieval Result Count
*For any* chat query, the system should retrieve exactly TOP_K (or fewer if insufficient documents exist) most relevant document chunks from the user's workspace
**Validates: Requirements 7.1**

### Property 20: Citation Format Consistency
*For any* chat response with document references, citations should follow the correct format: [filename, page X] for PDFs and [filename, section path] for DOCX/HTML documents
**Validates: Requirements 7.3**

### Property 21: Citation Deduplication
*For any* chat response that references multiple chunks from the same document, those chunks should be collapsed into a single citation for that document
**Validates: Requirements 7.4**

### Property 22: Chat Data Persistence and Association
*For any* chat session and messages, they should be stored in SQLite and correctly associated with the appropriate workspace
**Validates: Requirements 7.5, 7.6**

### Property 23: Conversation Context Maintenance
*For any* chat session, the system should maintain conversation context across multiple messages within that session
**Validates: Requirements 7.8**

### Property 24: Configuration Parameter Respect
*For any* configurable parameter (CHUNK_TOKENS, CHUNK_OVERLAP, TOP_K, MAX_UPLOAD_MB, MAX_DOCS_PER_WORKSPACE, ALLOWED_TYPES), the system should respect the configured values in its behavior
**Validates: Requirements 9.1, 9.2, 9.3, 9.4, 9.5, 9.6**

### Property 25: Local-Only Operation
*For any* system operation, no external network connections should be made except to the local Ollama service
**Validates: Requirements 10.7**

### Property 26: Service Unavailability Error Handling
*For any* request when Ollama or ChromaDB is unavailable, the system should return appropriate error messages without crashing
**Validates: Requirements 11.2, 11.3**

### Property 27: Database Error Handling
*For any* SQLite database operation failure, the system should log the error and return appropriate HTTP status codes
**Validates: Requirements 11.4**

### Property 28: File System Error Recovery
*For any* file system operation failure, the system should handle the error gracefully and clean up any partial state
**Validates: Requirements 11.5**

### Property 29: Input Validation and Authentication
*For any* API request with invalid parameters or missing authentication, the system should return appropriate 400 or 401 status codes
**Validates: Requirements 12.1, 12.2**

### Property 30: Security Input Sanitization
*For any* user input, the system should sanitize it to prevent injection attacks and validate file uploads for malicious content
**Validates: Requirements 12.3, 12.4**

### Property 31: API Rate Limiting
*For any* sequence of API requests exceeding the configured rate limit, the system should throttle requests appropriately
**Validates: Requirements 12.6**

### Property-Based Testing Configuration

**Testing Framework:** Use `hypothesis` for Python property-based testing
**Test Configuration:** Minimum 100 iterations per property test
**Test Tagging:** Each property test references design document property

**Example Property Test Structure:**
```python
from hypothesis import given, strategies as st
import pytest

@given(
    workspace_id=st.uuids(),
    document_content=st.text(min_size=1, max_size=10000),
    chunk_size=st.integers(min_value=100, max_value=1000)
)
async def test_chunking_preserves_content(workspace_id, document_content, chunk_size):
    """
    Feature: knowledgeops-in-a-box, Property 10: Chunking Token Limits
    """
    # Test implementation
    pass
```

## Error Handling

### Error Classification and Response Strategy

**Client Errors (4xx):**
- **400 Bad Request:** Invalid input parameters, malformed requests, validation failures
- **401 Unauthorized:** Missing or invalid authentication credentials
- **403 Forbidden:** Valid authentication but insufficient permissions
- **404 Not Found:** Requested resource does not exist or user lacks access
- **409 Conflict:** Duplicate resource creation, workspace limits exceeded
- **413 Payload Too Large:** File upload exceeds size limits
- **429 Too Many Requests:** Rate limiting triggered

**Server Errors (5xx):**
- **500 Internal Server Error:** Unexpected application errors, database failures
- **502 Bad Gateway:** Ollama service unavailable or unresponsive
- **503 Service Unavailable:** ChromaDB unavailable, system maintenance mode

### Error Response Format

```python
class ErrorResponse(BaseModel):
    error_code: str
    message: str
    details: Optional[Dict[str, Any]] = None
    timestamp: datetime
    request_id: str

# Example responses
{
    "error_code": "DOCUMENT_SIZE_EXCEEDED",
    "message": "Document size exceeds maximum allowed limit",
    "details": {
        "file_size_mb": 250,
        "max_allowed_mb": 200,
        "filename": "large_document.pdf"
    },
    "timestamp": "2024-01-04T10:30:00Z",
    "request_id": "req_abc123"
}
```

### Graceful Degradation Strategies

**Ollama Service Unavailable:**
- Return informative error messages for chat requests
- Allow document uploads to continue (processing will resume when service returns)
- Provide system status endpoint to check service availability

**ChromaDB Connection Issues:**
- Implement retry logic with exponential backoff
- Queue embedding storage operations for retry
- Prevent data loss through transaction rollback

**SQLite Database Errors:**
- Use database transactions for atomic operations
- Implement connection pooling and retry logic
- Provide database health check endpoints

## Testing Strategy

### Dual Testing Approach

The system requires both unit testing and property-based testing for comprehensive coverage:

**Unit Tests:**
- Test specific examples and edge cases
- Verify integration points between components
- Test error conditions and boundary values
- Mock external dependencies for isolated testing
- Focus on concrete scenarios and known failure modes

**Property-Based Tests:**
- Verify universal properties across all inputs
- Test system behavior with randomized data
- Validate correctness properties from design document
- Ensure comprehensive input space coverage
- Catch edge cases that unit tests might miss

### Testing Configuration

**Unit Testing Framework:** `pytest` with `pytest-asyncio` for async support
**Property Testing Framework:** `hypothesis` for property-based testing
**Mocking Framework:** `pytest-mock` for dependency mocking
**Database Testing:** In-memory SQLite for fast, isolated tests

**Test Organization:**
```
tests/
├── unit/
│   ├── services/
│   ├── repositories/
│   └── api/
├── property/
│   ├── test_document_processing.py
│   ├── test_workspace_management.py
│   └── test_chat_functionality.py
├── integration/
│   ├── test_document_pipeline.py
│   └── test_workspace_lifecycle.py
└── fixtures/
    ├── sample_documents/
    └── test_data.py
```

### Property Test Implementation Guidelines

**Test Data Generation:**
- Use `hypothesis` strategies for realistic test data
- Generate valid document content, user credentials, workspace configurations
- Create edge cases: empty inputs, maximum sizes, special characters
- Ensure generated data respects system constraints

**Test Execution:**
- Run minimum 100 iterations per property test
- Use deterministic seeds for reproducible failures
- Tag tests with feature and property references
- Include performance bounds where applicable

**Example Property Test:**
```python
@given(
    user_id=st.uuids(),
    workspace_name=st.text(min_size=1, max_size=100),
    documents=st.lists(
        st.tuples(
            st.text(min_size=1, max_size=1000),  # content
            st.sampled_from(['pdf', 'docx', 'html'])  # type
        ),
        min_size=0,
        max_size=10
    )
)
async def test_workspace_isolation_property(user_id, workspace_name, documents):
    """
    Feature: knowledgeops-in-a-box, Property 2: Workspace Data Isolation
    """
    # Create workspace and documents for user
    workspace = await create_workspace(user_id, workspace_name)
    for content, doc_type in documents:
        await upload_document(workspace.id, content, doc_type)
    
    # Create different user and verify no access
    other_user_id = uuid4()
    accessible_workspaces = await get_user_workspaces(other_user_id)
    
    assert workspace.id not in [w.id for w in accessible_workspaces]
```

### Integration Testing Strategy

**End-to-End Workflows:**
- Complete document upload and processing pipeline
- Full chat interaction with document retrieval
- Workspace creation, population, and deletion
- Error recovery and system restart scenarios

**Performance Testing:**
- Document processing throughput under load
- Concurrent user access patterns
- Large document handling and chunking performance
- Database query performance with realistic data volumes

**Security Testing:**
- Authentication and authorization enforcement
- Input sanitization and injection prevention
- File upload security validation
- Rate limiting effectiveness