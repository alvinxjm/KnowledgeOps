# Requirements Document

## Introduction

KnowledgeOps in a Box is a fully local document management and chat system that enables users to upload, process, and query documents using local LLM capabilities. The system provides a complete knowledge management solution without external dependencies, designed for privacy-conscious organizations requiring local-only deployment.

## Glossary

- **System**: The complete KnowledgeOps in a Box application
- **Document_Processor**: Service responsible for parsing, chunking, and embedding documents
- **Chat_Engine**: Service that handles user queries and retrieval-augmented generation
- **Progress_Service**: Service managing upload and processing progress tracking
- **Queue_Service**: Service managing document processing job queues
- **Auth_Service**: Service handling user authentication and authorization
- **Workspace**: A logical container for documents and chat sessions belonging to a user
- **Document_Chunk**: A processed segment of a document with embeddings and metadata
- **Job**: A unit of work in the processing queue (upload, parse, embed, store)
- **Citation**: A reference to the source document and location of retrieved information

## Requirements

### Requirement 1: User Authentication and Management

**User Story:** As a system administrator, I want to manage local user accounts, so that I can control access to the knowledge management system.

#### Acceptance Criteria

1. THE Auth_Service SHALL authenticate users against a local SQLite database
2. WHEN an administrator creates a user account, THE System SHALL store user credentials locally
3. THE System SHALL NOT provide self-signup functionality for users
4. THE Auth_Service SHALL implement a pluggable AuthProvider interface for future LDAP/OIDC integration
5. WHEN the system starts for the first time, THE System SHALL provide an admin bootstrap mechanism via environment variable or CLI
6. THE System SHALL NOT integrate with external authentication services

### Requirement 2: Workspace Management

**User Story:** As a user, I want to create and manage workspaces, so that I can organize my documents and chat sessions logically.

#### Acceptance Criteria

1. WHEN a user creates a workspace, THE System SHALL store workspace metadata in SQLite
2. WHEN a user requests workspace deletion, THE System SHALL perform a hard delete of all associated data
3. WHEN deleting a workspace, THE System SHALL remove workspace metadata, documents, document chunks, uploaded files, Chroma embeddings, chat sessions, and messages
4. THE System SHALL ensure workspace deletion is atomic with best-effort compensation on failure
5. THE System SHALL isolate workspaces so users can only access their own workspaces

### Requirement 3: Document Upload and Processing

**User Story:** As a user, I want to upload documents to my workspace, so that I can query their content using the chat interface.

#### Acceptance Criteria

1. WHEN a user uploads a document, THE System SHALL accept PDF, DOCX, and HTML file types only
2. WHEN a document is uploaded, THE System SHALL validate the file size does not exceed MAX_UPLOAD_MB (default 200MB)
3. WHEN a document is uploaded, THE System SHALL prevent duplicate uploads using SHA-256 content hash within the same workspace
4. THE System SHALL limit each workspace to MAX_DOCS_PER_WORKSPACE (default 500) documents
5. WHEN a document is uploaded, THE System SHALL queue it for processing in FIFO order
6. THE System SHALL process a maximum of 2 concurrent document processing jobs
7. WHEN a document upload fails validation, THE System SHALL return a descriptive error message
8. WHEN a duplicate document is detected, THE System SHALL inform the user and not create a new processing job

### Requirement 4: Document Processing Pipeline

**User Story:** As a user, I want my uploaded documents to be processed and made searchable, so that I can query their content effectively.

#### Acceptance Criteria

1. WHEN processing a document, THE Document_Processor SHALL use a hybrid chunking strategy that preserves document structure
2. THE Document_Processor SHALL chunk text with CHUNK_TOKENS (default 700) tokens per chunk
3. THE Document_Processor SHALL use CHUNK_OVERLAP (default 120) tokens between adjacent chunks
4. WHEN creating document chunks, THE System SHALL include filename, document_id, workspace_id, page_number or section_path, and chunk_index in metadata
5. THE Document_Processor SHALL generate embeddings using the nomic-embed-text model via Ollama
6. THE Document_Processor SHALL store embeddings in ChromaDB with workspace-based isolation

### Requirement 5: Progress Tracking and State Management

**User Story:** As a user, I want to track the progress of document processing, so that I know when my documents are ready for querying.

#### Acceptance Criteria

1. THE Progress_Service SHALL implement a state machine with states: UPLOADING, PARSING, EMBEDDING, STORING, COMPLETED, FAILED
2. WHEN a user requests progress information, THE System SHALL provide current state via GET /progress/{id}
3. THE System SHALL support real-time progress streaming via Server-Sent Events
4. THE Progress_Service SHALL persist progress state in SQLite to survive backend restarts
5. WHEN a processing job fails, THE System SHALL update the state to FAILED and provide error details
6. THE Progress_Service SHALL support progress polling that survives page refresh and reconnection

### Requirement 6: Queue Management and Persistence

**User Story:** As a system administrator, I want document processing to be reliable and resumable, so that system restarts don't lose work.

#### Acceptance Criteria

1. THE Queue_Service SHALL persist job queue state in SQLite
2. WHEN the backend restarts, THE System SHALL resume processing jobs from their last known state
3. THE Queue_Service SHALL process jobs in FIFO order within the concurrency limit
4. WHEN a job fails, THE System SHALL update its state and not retry automatically
5. THE Queue_Service SHALL maintain job history for debugging and monitoring

### Requirement 7: Chat and Retrieval System

**User Story:** As a user, I want to ask questions about my documents, so that I can quickly find relevant information.

#### Acceptance Criteria

1. WHEN a user submits a chat query, THE Chat_Engine SHALL retrieve TOP_K (default 8) most relevant document chunks
2. THE Chat_Engine SHALL use the llama3.1:8b model via Ollama for response generation
3. WHEN generating responses, THE System SHALL include citations in the format [filename, page/section] for PDFs and [filename, section path] for DOCX/HTML
4. THE System SHALL collapse multiple chunks from the same document into a single citation
5. THE Chat_Engine SHALL store chat sessions and messages in SQLite
6. THE System SHALL associate chat sessions with specific workspaces
7. WHEN no relevant documents are found, THE System SHALL inform the user that no matching content was found
8. THE System SHALL maintain conversation context within a chat session

### Requirement 8: Data Storage and Persistence

**User Story:** As a system administrator, I want all data stored locally, so that the system operates without external dependencies.

#### Acceptance Criteria

1. THE System SHALL store all metadata in SQLite database at ./data/app.db
2. THE System SHALL store uploaded files in ./data/uploads directory
3. THE System SHALL store vector embeddings in ChromaDB at ./data/chroma
4. THE System SHALL use workspace-based namespacing in ChromaDB for data isolation
5. WHEN deleting a workspace, THE System SHALL remove corresponding ChromaDB collections
6. THE System SHALL NOT connect to external databases or storage services

### Requirement 9: Configuration Management

**User Story:** As a system administrator, I want to configure system behavior via environment variables, so that I can tune performance for my deployment.

#### Acceptance Criteria

1. THE System SHALL support configurable CHUNK_TOKENS with default 700
2. THE System SHALL support configurable CHUNK_OVERLAP with default 120
3. THE System SHALL support configurable TOP_K with default 8
4. THE System SHALL support configurable MAX_UPLOAD_MB with default 200
5. THE System SHALL support configurable MAX_DOCS_PER_WORKSPACE with default 500
6. THE System SHALL support configurable ALLOWED_TYPES with default "pdf,docx,html"

### Requirement 10: System Architecture and Technology Stack

**User Story:** As a system administrator, I want a well-architected system using specified technologies, so that the system is maintainable and performant.

#### Acceptance Criteria

1. THE System SHALL use Next.js for the frontend application
2. THE System SHALL use FastAPI for the backend API
3. THE System SHALL use Ollama for LLM runtime with llama3.1:8b chat model
4. THE System SHALL use nomic-embed-text model for document embeddings
5. THE System SHALL use ChromaDB for vector storage
6. THE System SHALL use SQLite for metadata and relational data storage
7. THE System SHALL operate entirely locally without external API dependencies

### Requirement 11: Error Handling and Recovery

**User Story:** As a user, I want the system to handle errors gracefully, so that I understand what went wrong and can take appropriate action.

#### Acceptance Criteria

1. WHEN a document parsing fails, THE System SHALL update the job state to FAILED with a descriptive error message
2. WHEN Ollama is unavailable, THE System SHALL return an appropriate error message for chat requests
3. WHEN ChromaDB is unavailable, THE System SHALL handle the error gracefully and inform the user
4. WHEN SQLite database operations fail, THE System SHALL log the error and return appropriate HTTP status codes
5. WHEN file system operations fail, THE System SHALL handle the error and clean up partial state
6. THE System SHALL provide meaningful error messages that help users understand the issue without exposing internal details

### Requirement 12: API Security and Validation

**User Story:** As a system administrator, I want the API to validate inputs and enforce security, so that the system is protected from malicious requests.

#### Acceptance Criteria

1. THE System SHALL validate all API request parameters and return 400 Bad Request for invalid inputs
2. THE System SHALL enforce authentication on all protected endpoints
3. THE System SHALL validate file uploads for malicious content before processing
4. THE System SHALL sanitize user inputs to prevent injection attacks
5. THE System SHALL enforce workspace isolation so users cannot access other users' data
6. THE System SHALL rate limit API requests to prevent abuse