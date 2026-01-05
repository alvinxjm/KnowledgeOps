"""
Chat engine service for retrieval-augmented generation (RAG) functionality.
Handles document retrieval, response generation, and citation formatting.
"""

from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
import uuid
from datetime import datetime

from services.chroma_service import chroma_service, QueryResult
from services.ollama_service import ollama_service, OllamaServiceError
from config.settings import settings
from config.logging import get_logger

logger = get_logger(__name__)


@dataclass
class Citation:
    """Citation information for a document chunk."""
    document_id: str
    filename: str
    page_number: Optional[int] = None
    section_path: Optional[str] = None
    file_type: str = "unknown"
    
    def format(self) -> str:
        """
        Format citation according to file type requirements.
        
        Returns:
            Formatted citation string following the requirements:
            - PDFs: [filename, page X]
            - DOCX/HTML: [filename, section path]
            - Fallback: [filename]
        """
        if self.file_type == "pdf" and self.page_number is not None:
            return f"[{self.filename}, page {self.page_number}]"
        elif self.file_type in ["docx", "html"] and self.section_path:
            return f"[{self.filename}, {self.section_path}]"
        else:
            # Fallback for unknown types or missing metadata
            return f"[{self.filename}]"
    
    def __eq__(self, other) -> bool:
        """Enable citation comparison for deduplication."""
        if not isinstance(other, Citation):
            return False
        return self.document_id == other.document_id
    
    def __hash__(self) -> int:
        """Enable citation hashing for deduplication."""
        return hash(self.document_id)


@dataclass
class RetrievalResult:
    """Result from document retrieval."""
    chunks: List[QueryResult]
    citations: List[Citation]
    total_chunks: int


@dataclass
class ChatResponse:
    """Complete chat response with content and citations."""
    content: str
    citations: List[Citation]
    retrieved_chunks: int
    model_used: str


class ChatEngineError(Exception):
    """Exception raised for chat engine errors."""
    pass


class ChatEngine:
    """Service for handling chat queries with document retrieval."""
    
    def __init__(self):
        self.chroma_service = chroma_service
        self.ollama_service = ollama_service
    
    async def retrieve_relevant_chunks(
        self, 
        query: str, 
        workspace_id: str, 
        top_k: Optional[int] = None
    ) -> RetrievalResult:
        """
        Retrieve relevant document chunks for a query.
        
        Args:
            query: User query text
            workspace_id: Workspace ID for isolation
            top_k: Number of results to return (defaults to settings.top_k)
            
        Returns:
            RetrievalResult with chunks and citations
            
        Raises:
            ChatEngineError: If retrieval fails
        """
        if not query.strip():
            raise ChatEngineError("Query cannot be empty")
        
        top_k = top_k or settings.top_k
        
        try:
            # Generate query embedding
            logger.debug(f"Generating embedding for query: {query[:100]}...")
            embedding_result = await self.ollama_service.generate_embedding(query)
            
            # Query ChromaDB for similar chunks
            logger.debug(f"Querying ChromaDB for top {top_k} results in workspace {workspace_id}")
            chunks = await self.chroma_service.query_similar_chunks(
                query_embedding=embedding_result.embedding,
                workspace_id=workspace_id,
                top_k=top_k
            )
            
            # Generate citations
            citations = self._generate_citations(chunks)
            
            logger.info(f"Retrieved {len(chunks)} chunks with {len(citations)} unique citations")
            
            return RetrievalResult(
                chunks=chunks,
                citations=citations,
                total_chunks=len(chunks)
            )
            
        except OllamaServiceError as e:
            logger.error(f"Ollama service error during retrieval: {e}")
            raise ChatEngineError(f"Failed to generate query embedding: {str(e)}")
        
        except Exception as e:
            logger.error(f"Unexpected error during retrieval: {e}")
            raise ChatEngineError(f"Document retrieval failed: {str(e)}")
    
    def _generate_citations(self, chunks: List[QueryResult]) -> List[Citation]:
        """
        Generate citations from retrieved chunks with proper deduplication.
        
        Implements Requirements 7.3 and 7.4:
        - Format citations correctly based on file type
        - Deduplicate multiple chunks from the same document
        
        Args:
            chunks: List of retrieved chunks
            
        Returns:
            List of unique citations, deduplicated by document
        """
        citations_dict = {}  # Use dict to deduplicate by document_id
        
        for chunk in chunks:
            metadata = chunk.metadata
            document_id = metadata.get("document_id")
            filename = metadata.get("filename", "Unknown Document")
            file_type = metadata.get("file_type", "unknown")
            
            if not document_id:
                logger.warning(f"Chunk {chunk.id} missing document_id in metadata")
                continue
            
            # Create or update citation for this document
            if document_id not in citations_dict:
                citation = Citation(
                    document_id=document_id,
                    filename=filename,
                    file_type=file_type
                )
                
                # Add format-specific information
                if file_type == "pdf":
                    # For PDFs, use page number from metadata
                    page_number = metadata.get("page_number")
                    if page_number is not None:
                        citation.page_number = page_number
                    else:
                        logger.warning(f"PDF chunk {chunk.id} missing page_number")
                
                elif file_type in ["docx", "html"]:
                    # For DOCX/HTML, use section path from metadata
                    section_path = metadata.get("section_path")
                    if section_path:
                        citation.section_path = section_path
                    else:
                        logger.warning(f"{file_type.upper()} chunk {chunk.id} missing section_path")
                
                citations_dict[document_id] = citation
            
            else:
                # Document already has a citation - this implements deduplication
                # Multiple chunks from same document collapse to single citation
                existing_citation = citations_dict[document_id]
                
                # For PDFs, we might want to show the first page encountered
                # For DOCX/HTML, we might want to show the first section encountered
                # Current implementation keeps the first encountered metadata
                logger.debug(f"Deduplicating citation for document {document_id}")
        
        # Convert to list and sort by filename for consistent ordering
        citations = list(citations_dict.values())
        citations.sort(key=lambda c: c.filename.lower())
        
        logger.debug(f"Generated {len(citations)} unique citations from {len(chunks)} chunks")
        return citations
    
    def format_citations_for_response(self, citations: List[Citation]) -> str:
        """
        Format citations for inclusion in chat response.
        
        Args:
            citations: List of citations to format
            
        Returns:
            Formatted citation string for response
        """
        if not citations:
            return ""
        
        formatted_citations = [citation.format() for citation in citations]
        
        if len(formatted_citations) == 1:
            return f"\n\nSource: {formatted_citations[0]}"
        else:
            citation_list = "\n".join(f"- {citation}" for citation in formatted_citations)
            return f"\n\nSources:\n{citation_list}"
    
    def extract_citations_from_chunks(self, chunks: List[QueryResult]) -> List[Citation]:
        """
        Public method to extract citations from chunks (useful for testing and external use).
        
        Args:
            chunks: List of document chunks
            
        Returns:
            List of formatted citations
        """
        return self._generate_citations(chunks)
    
    async def generate_response(
        self, 
        query: str, 
        context_chunks: List[QueryResult],
        conversation_history: Optional[List[Dict[str, str]]] = None
    ) -> str:
        """
        Generate chat response using retrieved context.
        
        Args:
            query: User query
            context_chunks: Retrieved document chunks
            conversation_history: Previous messages in conversation
            
        Returns:
            Generated response text
            
        Raises:
            ChatEngineError: If response generation fails
        """
        try:
            # Build context from retrieved chunks
            context_text = self._build_context_text(context_chunks)
            
            # Build conversation messages
            messages = self._build_conversation_messages(
                query, context_text, conversation_history
            )
            
            # Generate response using Ollama
            logger.debug(f"Generating response with {len(context_chunks)} context chunks")
            response = await self.ollama_service.generate_chat_response(messages)
            
            return response
            
        except OllamaServiceError as e:
            logger.error(f"Ollama service error during response generation: {e}")
            raise ChatEngineError(f"Failed to generate response: {str(e)}")
        
        except Exception as e:
            logger.error(f"Unexpected error during response generation: {e}")
            raise ChatEngineError(f"Response generation failed: {str(e)}")
    
    def _build_context_text(self, chunks: List[QueryResult]) -> str:
        """
        Build context text from retrieved chunks.
        
        Args:
            chunks: Retrieved document chunks
            
        Returns:
            Formatted context text
        """
        if not chunks:
            return "No relevant documents found."
        
        context_parts = []
        for i, chunk in enumerate(chunks, 1):
            metadata = chunk.metadata
            filename = metadata.get("filename", "Unknown")
            
            # Add source information
            source_info = f"Source {i}: {filename}"
            if metadata.get("page_number"):
                source_info += f" (page {metadata['page_number']})"
            elif metadata.get("section_path"):
                source_info += f" ({metadata['section_path']})"
            
            context_parts.append(f"{source_info}\n{chunk.content}\n")
        
        return "\n".join(context_parts)
    
    def _build_conversation_messages(
        self, 
        query: str, 
        context_text: str,
        conversation_history: Optional[List[Dict[str, str]]] = None
    ) -> List[Dict[str, str]]:
        """
        Build conversation messages for Ollama chat API with proper context management.
        
        Args:
            query: Current user query
            context_text: Context from retrieved documents
            conversation_history: Previous messages in conversation
            
        Returns:
            List of message dictionaries
        """
        messages = []
        
        # System message with instructions
        system_message = {
            "role": "system",
            "content": (
                "You are a helpful assistant that answers questions based on the provided document context. "
                "Use only the information from the provided documents to answer questions. "
                "If the answer cannot be found in the provided context, say so clearly. "
                "Be concise and accurate in your responses. "
                "Maintain conversation context and refer to previous exchanges when relevant."
            )
        }
        messages.append(system_message)
        
        # Add conversation history if provided (limit to recent messages to avoid token limits)
        if conversation_history:
            # Keep only the last 10 messages to manage token usage
            recent_history = conversation_history[-10:] if len(conversation_history) > 10 else conversation_history
            
            # Validate message format
            for msg in recent_history:
                if isinstance(msg, dict) and "role" in msg and "content" in msg:
                    if msg["role"] in ["user", "assistant"]:
                        messages.append({
                            "role": msg["role"],
                            "content": msg["content"]
                        })
                else:
                    logger.warning(f"Invalid message format in conversation history: {msg}")
        
        # Add current query with context
        user_message = {
            "role": "user",
            "content": f"Context from documents:\n{context_text}\n\nQuestion: {query}"
        }
        messages.append(user_message)
        
        return messages
    
    def _is_document_listing_query(self, query: str) -> bool:
        """
        Check if the query is asking for a list of documents.
        
        Args:
            query: User query text
            
        Returns:
            True if this is a document listing query
        """
        query_lower = query.lower().strip()
        
        # Be very aggressive about detecting document listing queries
        # Any query that mentions documents/files and common listing words should be treated as listing
        
        doc_keywords = ["document", "documents", "file", "files", "pdf", "pdfs", "docx"]
        listing_indicators = [
            "how many", "what", "which", "list", "show", "have", "access", 
            "following", "these", "available", "do you have", "i have"
        ]
        
        has_doc_keyword = any(keyword in query_lower for keyword in doc_keywords)
        has_listing_indicator = any(indicator in query_lower for indicator in listing_indicators)
        
        # If it has both document keywords and listing indicators, treat as listing query
        if has_doc_keyword and has_listing_indicator:
            logger.info(f"DETECTED DOCUMENT LISTING QUERY: '{query}' (doc: {has_doc_keyword}, listing: {has_listing_indicator})")
            return True
        
        # Also catch specific common patterns
        common_patterns = [
            "how many documents",
            "what documents",
            "which documents", 
            "list documents",
            "show documents",
            "documents do you have",
            "do you have documents",
            "i have documents",
            "access to documents",
            "following documents"
        ]
        
        for pattern in common_patterns:
            if pattern in query_lower:
                logger.info(f"DETECTED DOCUMENT LISTING QUERY (pattern match): '{query}' -> '{pattern}'")
                return True
        
        logger.info(f"NOT a document listing query: '{query}'")
        return False
    
    async def _handle_document_listing_query(self, workspace_id: str) -> ChatResponse:
        """
        Handle document listing queries by querying the database directly.
        
        Args:
            workspace_id: Workspace ID to get documents for
            
        Returns:
            ChatResponse with document list
        """
        try:
            # Import here to avoid circular imports
            from models.base import get_db
            from models.document import Document
            
            # Get unique documents from database
            db = next(get_db())
            try:
                documents = db.query(Document).filter(
                    Document.workspace_id == workspace_id,
                    Document.processing_status == "COMPLETED"
                ).order_by(Document.original_filename).all()
                
                if not documents:
                    content = "I don't have any documents in this workspace yet. You can upload documents to get started!"
                    return ChatResponse(
                        content=content,
                        citations=[],
                        retrieved_chunks=0,
                        model_used="direct_query"
                    )
                
                # Format response
                if len(documents) == 1:
                    content = f"I have 1 document:\n\n1. {documents[0].original_filename}"
                else:
                    content = f"I have {len(documents)} documents:\n\n"
                    for i, doc in enumerate(documents, 1):
                        content += f"{i}. {doc.original_filename}\n"
                
                # Create citations for the documents (without page numbers since this is a listing)
                citations = []
                for doc in documents:
                    citation = Citation(
                        document_id=doc.id,
                        filename=doc.original_filename,
                        file_type=doc.file_type
                    )
                    citations.append(citation)
                
                return ChatResponse(
                    content=content.strip(),
                    citations=citations,
                    retrieved_chunks=0,
                    model_used="direct_query"
                )
                
            finally:
                db.close()
                
        except Exception as e:
            logger.error(f"Error handling document listing query: {e}")
            raise ChatEngineError(f"Failed to retrieve document list: {str(e)}")
    
    async def process_query(
        self, 
        query: str, 
        workspace_id: str,
        conversation_history: Optional[List[Dict[str, Any]]] = None,
        top_k: Optional[int] = None
    ) -> ChatResponse:
        """
        Process a complete chat query with retrieval and response generation.
        
        Args:
            query: User query
            workspace_id: Workspace ID for document isolation
            conversation_history: Previous conversation messages (from database format)
            top_k: Number of documents to retrieve
            
        Returns:
            ChatResponse with content and citations
            
        Raises:
            ChatEngineError: If query processing fails
        """
        if not query.strip():
            raise ChatEngineError("Query cannot be empty")
        
        # Check if this is a document listing query
        is_listing_query = self._is_document_listing_query(query)
        logger.info(f"Query: '{query}' - Is document listing query: {is_listing_query}")
        
        if is_listing_query:
            return await self._handle_document_listing_query(workspace_id)
        
        try:
            # Retrieve relevant documents
            retrieval_result = await self.retrieve_relevant_chunks(
                query=query,
                workspace_id=workspace_id,
                top_k=top_k
            )
            
            # Format and truncate conversation history
            formatted_history = None
            if conversation_history:
                formatted_history = self.format_conversation_history(conversation_history)
                formatted_history = self.truncate_conversation_for_context(formatted_history)
            
            # Generate response
            if retrieval_result.chunks:
                response_content = await self.generate_response(
                    query=query,
                    context_chunks=retrieval_result.chunks,
                    conversation_history=formatted_history
                )
            else:
                response_content = (
                    "I couldn't find any relevant documents in your workspace to answer this question. "
                    "Please make sure you have uploaded documents related to your query."
                )
            
            return ChatResponse(
                content=response_content,
                citations=retrieval_result.citations,
                retrieved_chunks=retrieval_result.total_chunks,
                model_used=settings.chat_model
            )
            
        except ChatEngineError:
            raise
        except Exception as e:
            logger.error(f"Unexpected error processing query: {e}")
            raise ChatEngineError(f"Query processing failed: {str(e)}")
    
    def format_conversation_history(
        self, 
        messages: List[Dict[str, Any]]
    ) -> List[Dict[str, str]]:
        """
        Format conversation history for use with Ollama chat API.
        
        Args:
            messages: List of message dictionaries from database
            
        Returns:
            Formatted messages for Ollama API
        """
        formatted_messages = []
        
        for msg in messages:
            # Extract role and content, handling different input formats
            if isinstance(msg, dict):
                role = msg.get("role", "user")
                content = msg.get("content", "")
                
                # Validate role
                if role not in ["user", "assistant"]:
                    logger.warning(f"Invalid message role: {role}, defaulting to 'user'")
                    role = "user"
                
                # Skip empty messages
                if content.strip():
                    formatted_messages.append({
                        "role": role,
                        "content": content.strip()
                    })
        
        return formatted_messages
    
    def truncate_conversation_for_context(
        self, 
        conversation_history: List[Dict[str, str]], 
        max_messages: int = 10
    ) -> List[Dict[str, str]]:
        """
        Truncate conversation history to manage token limits while preserving context.
        
        Args:
            conversation_history: Full conversation history
            max_messages: Maximum number of messages to keep
            
        Returns:
            Truncated conversation history
        """
        if not conversation_history or len(conversation_history) <= max_messages:
            return conversation_history
        
        # Keep the most recent messages
        truncated = conversation_history[-max_messages:]
        
        # Log truncation for debugging
        logger.debug(f"Truncated conversation history from {len(conversation_history)} to {len(truncated)} messages")
        
        return truncated
    
    async def health_check(self) -> Dict[str, bool]:
        """
        Check health of chat engine dependencies.
        
        Returns:
            Dictionary with health status of each component
        """
        health_status = {
            "ollama": False,
            "chroma": False,
            "overall": False
        }
        
        try:
            # Check Ollama
            health_status["ollama"] = await self.ollama_service.check_health()
            
            # Check ChromaDB
            health_status["chroma"] = self.chroma_service.health_check()
            
            # Overall health
            health_status["overall"] = health_status["ollama"] and health_status["chroma"]
            
        except Exception as e:
            logger.error(f"Health check failed: {e}")
        
        return health_status


# Global service instance
chat_engine = ChatEngine()