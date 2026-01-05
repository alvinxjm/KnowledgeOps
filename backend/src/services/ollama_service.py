"""
Ollama integration service for embeddings and chat functionality.
"""

import asyncio
from typing import List, Optional, Dict, Any
import httpx
from dataclasses import dataclass

from config.settings import settings
from config.logging import get_logger

logger = get_logger(__name__)


@dataclass
class EmbeddingResult:
    """Result from embedding generation."""
    embedding: List[float]
    model: str
    prompt_tokens: int


class OllamaServiceError(Exception):
    """Exception raised for Ollama service errors."""
    pass


class OllamaService:
    """Service for interacting with Ollama API."""
    
    def __init__(self):
        self.base_url = settings.ollama_base_url
        self.embedding_model = settings.embedding_model
        self.chat_model = settings.chat_model
        self.timeout = 60.0  # 60 seconds timeout for embedding requests
        
    async def _make_request(self, endpoint: str, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Make HTTP request to Ollama API.
        
        Args:
            endpoint: API endpoint
            data: Request data
            
        Returns:
            Response data
            
        Raises:
            OllamaServiceError: If request fails
        """
        url = f"{self.base_url}/{endpoint}"
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.post(url, json=data)
                response.raise_for_status()
                return response.json()
                
        except httpx.TimeoutException:
            logger.error(f"Timeout connecting to Ollama at {url}")
            raise OllamaServiceError(f"Timeout connecting to Ollama service")
        
        except httpx.ConnectError:
            logger.error(f"Failed to connect to Ollama at {url}")
            raise OllamaServiceError(f"Cannot connect to Ollama service at {self.base_url}")
        
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error from Ollama: {e.response.status_code} - {e.response.text}")
            raise OllamaServiceError(f"Ollama API error: {e.response.status_code}")
        
        except Exception as e:
            logger.error(f"Unexpected error calling Ollama: {e}")
            raise OllamaServiceError(f"Unexpected error: {str(e)}")
    
    async def check_health(self) -> bool:
        """
        Check if Ollama service is available.
        
        Returns:
            True if service is available, False otherwise
        """
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self.base_url}/api/tags")
                return response.status_code == 200
        except Exception:
            return False
    
    async def ensure_model_available(self, model_name: str) -> bool:
        """
        Ensure a model is available (pull if necessary).
        
        Args:
            model_name: Name of the model
            
        Returns:
            True if model is available
            
        Raises:
            OllamaServiceError: If model cannot be made available
        """
        try:
            # First try the exact model name
            response = await self._make_request("api/show", {"name": model_name})
            logger.info(f"Model {model_name} is available")
            return True
            
        except OllamaServiceError:
            # Model doesn't exist with exact name, try with :latest tag
            if ':' not in model_name:
                try:
                    model_with_tag = f"{model_name}:latest"
                    response = await self._make_request("api/show", {"name": model_with_tag})
                    logger.info(f"Model {model_with_tag} is available (using :latest tag)")
                    # Update the model name for future use
                    if model_name == self.embedding_model:
                        self.embedding_model = model_with_tag
                    elif model_name == self.chat_model:
                        self.chat_model = model_with_tag
                    return True
                except OllamaServiceError:
                    pass
            
            # Model doesn't exist, try to pull it
            logger.info(f"Model {model_name} not found, attempting to pull...")
            
            try:
                # Pull model (this can take a long time)
                pull_data = {"name": model_name}
                await self._make_request("api/pull", pull_data)
                logger.info(f"Successfully pulled model {model_name}")
                return True
                
            except Exception as e:
                logger.error(f"Failed to pull model {model_name}: {e}")
                raise OllamaServiceError(f"Model {model_name} is not available and cannot be pulled")
    
    async def generate_embedding(self, text: str, model: Optional[str] = None) -> EmbeddingResult:
        """
        Generate embedding for text using Ollama.
        
        Args:
            text: Text to embed
            model: Model to use (defaults to configured embedding model)
            
        Returns:
            EmbeddingResult with embedding vector
            
        Raises:
            OllamaServiceError: If embedding generation fails
        """
        if not text.strip():
            raise OllamaServiceError("Cannot generate embedding for empty text")
        
        model_name = model or self.embedding_model
        
        # Ensure model is available
        await self.ensure_model_available(model_name)
        
        data = {
            "model": model_name,
            "prompt": text
        }
        
        try:
            logger.debug(f"Generating embedding for text of length {len(text)} using model {model_name}")
            response = await self._make_request("api/embeddings", data)
            
            embedding = response.get("embedding")
            if not embedding:
                raise OllamaServiceError("No embedding returned from Ollama")
            
            if not isinstance(embedding, list) or not all(isinstance(x, (int, float)) for x in embedding):
                raise OllamaServiceError("Invalid embedding format returned from Ollama")
            
            result = EmbeddingResult(
                embedding=embedding,
                model=model_name,
                prompt_tokens=len(text.split())  # Rough token count
            )
            
            logger.debug(f"Generated embedding with {len(embedding)} dimensions")
            return result
            
        except OllamaServiceError:
            raise
        except Exception as e:
            logger.error(f"Unexpected error generating embedding: {e}")
            raise OllamaServiceError(f"Failed to generate embedding: {str(e)}")
    
    async def generate_embeddings_batch(self, texts: List[str], model: Optional[str] = None) -> List[EmbeddingResult]:
        """
        Generate embeddings for multiple texts.
        
        Args:
            texts: List of texts to embed
            model: Model to use (defaults to configured embedding model)
            
        Returns:
            List of EmbeddingResult objects
            
        Raises:
            OllamaServiceError: If any embedding generation fails
        """
        if not texts:
            return []
        
        # Filter out empty texts
        non_empty_texts = [text for text in texts if text.strip()]
        if not non_empty_texts:
            raise OllamaServiceError("No non-empty texts provided for embedding")
        
        model_name = model or self.embedding_model
        
        # Ensure model is available
        await self.ensure_model_available(model_name)
        
        results = []
        
        # Process texts sequentially to avoid overwhelming Ollama
        # In production, you might want to implement batching or concurrency limits
        for i, text in enumerate(non_empty_texts):
            try:
                logger.debug(f"Generating embedding {i+1}/{len(non_empty_texts)}")
                result = await self.generate_embedding(text, model_name)
                results.append(result)
                
                # Small delay to avoid overwhelming the service
                if i < len(non_empty_texts) - 1:
                    await asyncio.sleep(0.1)
                    
            except Exception as e:
                logger.error(f"Failed to generate embedding for text {i+1}: {e}")
                raise OllamaServiceError(f"Batch embedding failed at text {i+1}: {str(e)}")
        
        logger.info(f"Generated {len(results)} embeddings successfully")
        return results
    
    async def generate_chat_response(self, messages: List[Dict[str, str]], model: Optional[str] = None) -> str:
        """
        Generate chat response using Ollama.
        
        Args:
            messages: List of message dictionaries with 'role' and 'content'
            model: Model to use (defaults to configured chat model)
            
        Returns:
            Generated response text
            
        Raises:
            OllamaServiceError: If chat generation fails
        """
        model_name = model or self.chat_model
        
        # Ensure model is available
        await self.ensure_model_available(model_name)
        
        data = {
            "model": model_name,
            "messages": messages,
            "stream": False
        }
        
        try:
            logger.debug(f"Generating chat response using model {model_name}")
            response = await self._make_request("api/chat", data)
            
            message = response.get("message", {})
            content = message.get("content", "")
            
            if not content:
                raise OllamaServiceError("No response content returned from Ollama")
            
            logger.debug(f"Generated chat response of length {len(content)}")
            return content
            
        except OllamaServiceError:
            raise
        except Exception as e:
            logger.error(f"Unexpected error generating chat response: {e}")
            raise OllamaServiceError(f"Failed to generate chat response: {str(e)}")
    
    async def get_model_info(self, model_name: str) -> Dict[str, Any]:
        """
        Get information about a model.
        
        Args:
            model_name: Name of the model
            
        Returns:
            Model information dictionary
            
        Raises:
            OllamaServiceError: If model info cannot be retrieved
        """
        try:
            response = await self._make_request("api/show", {"name": model_name})
            return response
        except Exception as e:
            logger.error(f"Failed to get model info for {model_name}: {e}")
            raise OllamaServiceError(f"Cannot get model info: {str(e)}")
    
    async def list_models(self) -> List[Dict[str, Any]]:
        """
        List available models.
        
        Returns:
            List of model information dictionaries
            
        Raises:
            OllamaServiceError: If models cannot be listed
        """
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self.base_url}/api/tags")
                response.raise_for_status()
                result = response.json()
                return result.get("models", [])
        except Exception as e:
            logger.error(f"Failed to list models: {e}")
            raise OllamaServiceError(f"Cannot list models: {str(e)}")


# Global service instance
ollama_service = OllamaService()