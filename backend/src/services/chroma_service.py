"""
ChromaDB integration service for vector storage and retrieval with workspace isolation.
"""

import uuid
from typing import List, Dict, Any, Optional, Tuple
from dataclasses import dataclass
import chromadb
from chromadb.config import Settings as ChromaSettings

from config.settings import settings
from config.logging import get_logger

logger = get_logger(__name__)


@dataclass
class QueryResult:
    """Result from vector similarity search."""
    id: str
    content: str
    metadata: Dict[str, Any]
    distance: float


@dataclass
class StoredChunk:
    """Represents a stored document chunk in ChromaDB."""
    id: str
    content: str
    metadata: Dict[str, Any]
    embedding: List[float]


class ChromaServiceError(Exception):
    """Exception raised for ChromaDB service errors."""
    pass


class ChromaService:
    """Service for interacting with ChromaDB for vector storage and retrieval."""
    
    def __init__(self):
        self.client = None
        self._initialize_client()
    
    def _initialize_client(self):
        """Initialize ChromaDB client."""
        try:
            # Configure ChromaDB to use local persistent storage
            chroma_settings = ChromaSettings(
                persist_directory=str(settings.chroma_dir),
                anonymized_telemetry=False
            )
            
            self.client = chromadb.PersistentClient(
                path=str(settings.chroma_dir),
                settings=chroma_settings
            )
            
            logger.info(f"Initialized ChromaDB client with persistent storage at {settings.chroma_dir}")
            
        except Exception as e:
            logger.error(f"Failed to initialize ChromaDB client: {e}")
            raise ChromaServiceError(f"Cannot initialize ChromaDB: {str(e)}")
    
    def _get_collection_name(self, workspace_id: str) -> str:
        """
        Get collection name for workspace with proper isolation.
        
        Args:
            workspace_id: Workspace ID
            
        Returns:
            Collection name for the workspace
        """
        # Use workspace-based naming for complete isolation
        return f"workspace_{workspace_id}"
    
    def _ensure_collection(self, workspace_id: str) -> chromadb.Collection:
        """
        Ensure collection exists for workspace.
        
        Args:
            workspace_id: Workspace ID
            
        Returns:
            ChromaDB collection
            
        Raises:
            ChromaServiceError: If collection cannot be created
        """
        collection_name = self._get_collection_name(workspace_id)
        
        try:
            # Try to get existing collection
            collection = self.client.get_collection(name=collection_name)
            logger.debug(f"Using existing collection {collection_name}")
            return collection
            
        except Exception:
            # Collection doesn't exist, create it
            try:
                collection = self.client.create_collection(
                    name=collection_name,
                    metadata={"workspace_id": workspace_id}
                )
                logger.info(f"Created new collection {collection_name} for workspace {workspace_id}")
                return collection
                
            except Exception as e:
                logger.error(f"Failed to create collection {collection_name}: {e}")
                raise ChromaServiceError(f"Cannot create collection for workspace: {str(e)}")
    
    async def store_chunks(self, chunks: List[StoredChunk], workspace_id: str) -> None:
        """
        Store document chunks with embeddings in ChromaDB.
        
        Args:
            chunks: List of chunks to store
            workspace_id: Workspace ID for isolation
            
        Raises:
            ChromaServiceError: If storage fails
        """
        if not chunks:
            logger.warning("No chunks provided for storage")
            return
        
        try:
            collection = self._ensure_collection(workspace_id)
            
            # Prepare data for ChromaDB
            ids = [chunk.id for chunk in chunks]
            documents = [chunk.content for chunk in chunks]
            embeddings = [chunk.embedding for chunk in chunks]
            metadatas = [chunk.metadata for chunk in chunks]
            
            # Validate embeddings
            for i, embedding in enumerate(embeddings):
                if not embedding or not isinstance(embedding, list):
                    raise ChromaServiceError(f"Invalid embedding for chunk {i}: {type(embedding)}")
                if not all(isinstance(x, (int, float)) for x in embedding):
                    raise ChromaServiceError(f"Invalid embedding values for chunk {i}")
            
            # Store in ChromaDB
            collection.add(
                ids=ids,
                documents=documents,
                embeddings=embeddings,
                metadatas=metadatas
            )
            
            logger.info(f"Stored {len(chunks)} chunks in collection {collection.name}")
            
        except ChromaServiceError:
            raise
        except Exception as e:
            logger.error(f"Failed to store chunks in ChromaDB: {e}")
            raise ChromaServiceError(f"Storage failed: {str(e)}")
    
    async def query_similar_chunks(
        self, 
        query_embedding: List[float], 
        workspace_id: str, 
        top_k: int = None,
        filter_metadata: Optional[Dict[str, Any]] = None
    ) -> List[QueryResult]:
        """
        Query for similar chunks using vector similarity.
        
        Args:
            query_embedding: Query embedding vector
            workspace_id: Workspace ID for isolation
            top_k: Number of results to return (defaults to settings.top_k)
            filter_metadata: Optional metadata filters
            
        Returns:
            List of similar chunks ordered by similarity
            
        Raises:
            ChromaServiceError: If query fails
        """
        if not query_embedding or not isinstance(query_embedding, list):
            raise ChromaServiceError("Invalid query embedding")
        
        top_k = top_k or settings.top_k
        collection_name = self._get_collection_name(workspace_id)
        
        try:
            # Check if collection exists
            try:
                collection = self.client.get_collection(name=collection_name)
            except Exception:
                logger.info(f"Collection {collection_name} does not exist, returning empty results")
                return []
            
            # Perform similarity search
            results = collection.query(
                query_embeddings=[query_embedding],
                n_results=top_k,
                where=filter_metadata
            )
            
            # Process results
            query_results = []
            if results['ids'] and results['ids'][0]:  # Check if we have results
                for i in range(len(results['ids'][0])):
                    query_results.append(QueryResult(
                        id=results['ids'][0][i],
                        content=results['documents'][0][i],
                        metadata=results['metadatas'][0][i],
                        distance=results['distances'][0][i]
                    ))
            
            logger.debug(f"Found {len(query_results)} similar chunks in workspace {workspace_id}")
            return query_results
            
        except ChromaServiceError:
            raise
        except Exception as e:
            logger.error(f"Failed to query ChromaDB: {e}")
            raise ChromaServiceError(f"Query failed: {str(e)}")
    
    async def delete_chunks(self, chunk_ids: List[str], workspace_id: str) -> None:
        """
        Delete specific chunks from ChromaDB.
        
        Args:
            chunk_ids: List of chunk IDs to delete
            workspace_id: Workspace ID for isolation
            
        Raises:
            ChromaServiceError: If deletion fails
        """
        if not chunk_ids:
            return
        
        collection_name = self._get_collection_name(workspace_id)
        
        try:
            collection = self.client.get_collection(name=collection_name)
            collection.delete(ids=chunk_ids)
            
            logger.info(f"Deleted {len(chunk_ids)} chunks from collection {collection_name}")
            
        except Exception as e:
            logger.error(f"Failed to delete chunks from ChromaDB: {e}")
            raise ChromaServiceError(f"Deletion failed: {str(e)}")
    
    async def delete_workspace_collection(self, workspace_id: str) -> None:
        """
        Delete entire collection for a workspace (used during workspace deletion).
        
        Args:
            workspace_id: Workspace ID
            
        Raises:
            ChromaServiceError: If deletion fails
        """
        collection_name = self._get_collection_name(workspace_id)
        
        try:
            # Check if collection exists before trying to delete
            try:
                self.client.get_collection(name=collection_name)
                self.client.delete_collection(name=collection_name)
                logger.info(f"Deleted collection {collection_name} for workspace {workspace_id}")
            except Exception:
                logger.info(f"Collection {collection_name} does not exist, nothing to delete")
                
        except Exception as e:
            logger.error(f"Failed to delete collection {collection_name}: {e}")
            raise ChromaServiceError(f"Collection deletion failed: {str(e)}")
    
    async def get_chunk_by_id(self, chunk_id: str, workspace_id: str) -> Optional[QueryResult]:
        """
        Get a specific chunk by ID.
        
        Args:
            chunk_id: Chunk ID
            workspace_id: Workspace ID for isolation
            
        Returns:
            QueryResult if found, None otherwise
            
        Raises:
            ChromaServiceError: If retrieval fails
        """
        collection_name = self._get_collection_name(workspace_id)
        
        try:
            collection = self.client.get_collection(name=collection_name)
            results = collection.get(ids=[chunk_id])
            
            if results['ids'] and results['ids'][0]:
                return QueryResult(
                    id=results['ids'][0],
                    content=results['documents'][0],
                    metadata=results['metadatas'][0],
                    distance=0.0  # Exact match
                )
            
            return None
            
        except Exception as e:
            logger.error(f"Failed to get chunk {chunk_id}: {e}")
            raise ChromaServiceError(f"Chunk retrieval failed: {str(e)}")
    
    async def list_workspace_chunks(self, workspace_id: str, limit: int = 100) -> List[QueryResult]:
        """
        List all chunks in a workspace.
        
        Args:
            workspace_id: Workspace ID
            limit: Maximum number of chunks to return
            
        Returns:
            List of chunks in the workspace
            
        Raises:
            ChromaServiceError: If listing fails
        """
        collection_name = self._get_collection_name(workspace_id)
        
        try:
            try:
                collection = self.client.get_collection(name=collection_name)
            except Exception:
                logger.info(f"Collection {collection_name} does not exist")
                return []
            
            results = collection.get(limit=limit)
            
            chunks = []
            if results['ids']:
                for i in range(len(results['ids'])):
                    chunks.append(QueryResult(
                        id=results['ids'][i],
                        content=results['documents'][i],
                        metadata=results['metadatas'][i],
                        distance=0.0
                    ))
            
            logger.debug(f"Listed {len(chunks)} chunks from workspace {workspace_id}")
            return chunks
            
        except Exception as e:
            logger.error(f"Failed to list chunks for workspace {workspace_id}: {e}")
            raise ChromaServiceError(f"Chunk listing failed: {str(e)}")
    
    async def get_collection_stats(self, workspace_id: str) -> Dict[str, Any]:
        """
        Get statistics about a workspace collection.
        
        Args:
            workspace_id: Workspace ID
            
        Returns:
            Dictionary with collection statistics
            
        Raises:
            ChromaServiceError: If stats retrieval fails
        """
        collection_name = self._get_collection_name(workspace_id)
        
        try:
            try:
                collection = self.client.get_collection(name=collection_name)
                count = collection.count()
                
                return {
                    "collection_name": collection_name,
                    "workspace_id": workspace_id,
                    "chunk_count": count,
                    "exists": True
                }
            except Exception:
                return {
                    "collection_name": collection_name,
                    "workspace_id": workspace_id,
                    "chunk_count": 0,
                    "exists": False
                }
                
        except Exception as e:
            logger.error(f"Failed to get collection stats for {workspace_id}: {e}")
            raise ChromaServiceError(f"Stats retrieval failed: {str(e)}")
    
    def health_check(self) -> bool:
        """
        Check if ChromaDB service is healthy.
        
        Returns:
            True if service is healthy, False otherwise
        """
        try:
            # Try to list collections as a health check
            collections = self.client.list_collections()
            logger.debug(f"ChromaDB health check passed, {len(collections)} collections found")
            return True
        except Exception as e:
            logger.error(f"ChromaDB health check failed: {e}")
            return False


# Global service instance
chroma_service = ChromaService()