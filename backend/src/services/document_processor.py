"""
Document processing service for parsing, chunking, and embedding documents.
"""

import asyncio
import re
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple, Callable, Awaitable
from dataclasses import dataclass
from abc import ABC, abstractmethod

# Document parsing libraries
import PyPDF2
from docx import Document as DocxDocument
from bs4 import BeautifulSoup, NavigableString, Tag
import httpx

from config.settings import settings
from config.logging import get_logger
from services.ollama_service import ollama_service, OllamaServiceError
from services.chroma_service import chroma_service, ChromaServiceError, StoredChunk

logger = get_logger(__name__)


@dataclass
class ParsedContent:
    """Represents parsed content from a document."""
    text: str
    metadata: Dict[str, Any]


@dataclass
class DocumentChunk:
    """Represents a chunk of processed document content."""
    content: str
    metadata: Dict[str, Any]
    token_count: int
    chunk_index: int
    embedding: Optional[List[float]] = None


@dataclass
class ParsedDocument:
    """Represents a fully parsed document with structure information."""
    content: List[ParsedContent]
    file_type: str
    total_pages: Optional[int] = None
    total_sections: Optional[int] = None


class DocumentParser(ABC):
    """Abstract base class for document parsers."""
    
    @abstractmethod
    async def parse(self, file_path: str) -> ParsedDocument:
        """Parse a document and return structured content."""
        pass


class PDFParser(DocumentParser):
    """Parser for PDF documents."""
    
    async def parse(self, file_path: str) -> ParsedDocument:
        """
        Parse PDF document and extract text by pages.
        
        Args:
            file_path: Path to PDF file
            
        Returns:
            ParsedDocument with page-based content structure
        """
        try:
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                pages_content = []
                
                for page_num, page in enumerate(pdf_reader.pages, 1):
                    try:
                        text = page.extract_text()
                        if text.strip():  # Only include pages with content
                            pages_content.append(ParsedContent(
                                text=text.strip(),
                                metadata={
                                    'page_number': page_num,
                                    'content_type': 'page'
                                }
                            ))
                    except Exception as e:
                        logger.warning(f"Failed to extract text from page {page_num}: {e}")
                        continue
                
                return ParsedDocument(
                    content=pages_content,
                    file_type='pdf',
                    total_pages=len(pdf_reader.pages)
                )
                
        except Exception as e:
            logger.error(f"Failed to parse PDF {file_path}: {e}")
            raise ValueError(f"Failed to parse PDF document: {e}")


class DOCXParser(DocumentParser):
    """Parser for DOCX documents."""
    
    async def parse(self, file_path: str) -> ParsedDocument:
        """
        Parse DOCX document and extract text by sections/paragraphs.
        
        Args:
            file_path: Path to DOCX file
            
        Returns:
            ParsedDocument with section-based content structure
        """
        try:
            doc = DocxDocument(file_path)
            sections_content = []
            current_section = ""
            current_section_path = "Document"
            section_index = 0
            
            for paragraph in doc.paragraphs:
                text = paragraph.text.strip()
                if not text:
                    continue
                
                # Check if this is a heading (basic heuristic)
                if self._is_heading(paragraph):
                    # Save previous section if it has content
                    if current_section.strip():
                        sections_content.append(ParsedContent(
                            text=current_section.strip(),
                            metadata={
                                'section_path': current_section_path,
                                'section_index': section_index,
                                'content_type': 'section'
                            }
                        ))
                        section_index += 1
                    
                    # Start new section
                    current_section_path = text
                    current_section = text + "\n\n"
                else:
                    current_section += text + "\n"
            
            # Add final section
            if current_section.strip():
                sections_content.append(ParsedContent(
                    text=current_section.strip(),
                    metadata={
                        'section_path': current_section_path,
                        'section_index': section_index,
                        'content_type': 'section'
                    }
                ))
            
            # If no sections were identified, treat entire document as one section
            if not sections_content:
                full_text = "\n".join([p.text for p in doc.paragraphs if p.text.strip()])
                if full_text.strip():
                    sections_content.append(ParsedContent(
                        text=full_text.strip(),
                        metadata={
                            'section_path': 'Document',
                            'section_index': 0,
                            'content_type': 'document'
                        }
                    ))
            
            return ParsedDocument(
                content=sections_content,
                file_type='docx',
                total_sections=len(sections_content)
            )
            
        except Exception as e:
            logger.error(f"Failed to parse DOCX {file_path}: {e}")
            raise ValueError(f"Failed to parse DOCX document: {e}")
    
    def _is_heading(self, paragraph) -> bool:
        """
        Determine if a paragraph is likely a heading.
        
        Args:
            paragraph: DOCX paragraph object
            
        Returns:
            True if paragraph appears to be a heading
        """
        # Check if paragraph has heading style
        if paragraph.style.name.startswith('Heading'):
            return True
        
        # Check for short text that might be a heading
        text = paragraph.text.strip()
        if len(text) < 100 and len(text) > 0:
            # Check if text is all caps or title case
            if text.isupper() or text.istitle():
                return True
        
        return False


class HTMLParser(DocumentParser):
    """Parser for HTML documents."""
    
    async def parse(self, file_path: str) -> ParsedDocument:
        """
        Parse HTML document and extract text by semantic structure.
        
        Args:
            file_path: Path to HTML file
            
        Returns:
            ParsedDocument with section-based content structure
        """
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                content = file.read()
            
            soup = BeautifulSoup(content, 'html.parser')
            sections_content = []
            
            # Extract content by semantic sections
            sections = self._extract_sections(soup)
            
            for i, (section_path, section_text) in enumerate(sections):
                if section_text.strip():
                    sections_content.append(ParsedContent(
                        text=section_text.strip(),
                        metadata={
                            'section_path': section_path,
                            'section_index': i,
                            'content_type': 'section'
                        }
                    ))
            
            # If no sections found, extract all text
            if not sections_content:
                text = soup.get_text(separator='\n', strip=True)
                if text:
                    sections_content.append(ParsedContent(
                        text=text,
                        metadata={
                            'section_path': 'Document',
                            'section_index': 0,
                            'content_type': 'document'
                        }
                    ))
            
            return ParsedDocument(
                content=sections_content,
                file_type='html',
                total_sections=len(sections_content)
            )
            
        except Exception as e:
            logger.error(f"Failed to parse HTML {file_path}: {e}")
            raise ValueError(f"Failed to parse HTML document: {e}")
    
    def _extract_sections(self, soup: BeautifulSoup) -> List[Tuple[str, str]]:
        """
        Extract sections from HTML based on semantic structure.
        
        Args:
            soup: BeautifulSoup parsed HTML
            
        Returns:
            List of (section_path, content) tuples
        """
        sections = []
        
        # Look for main content areas
        main_content = soup.find('main') or soup.find('article') or soup.find('div', class_=re.compile(r'content|main'))
        if main_content:
            soup = main_content
        
        # Extract sections based on headings
        current_section = ""
        current_path = "Introduction"
        
        for element in soup.find_all(['h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'p', 'div', 'section']):
            if element.name in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
                # Save previous section
                if current_section.strip():
                    sections.append((current_path, current_section.strip()))
                
                # Start new section
                current_path = element.get_text(strip=True)
                current_section = current_path + "\n\n"
            
            elif element.name in ['p', 'div', 'section']:
                text = element.get_text(separator=' ', strip=True)
                if text and len(text) > 10:  # Only include substantial text
                    current_section += text + "\n"
        
        # Add final section
        if current_section.strip():
            sections.append((current_path, current_section.strip()))
        
        return sections


class DocumentProcessor:
    """Main document processing service."""
    
    def __init__(self):
        self.parsers = {
            'pdf': PDFParser(),
            'docx': DOCXParser(),
            'html': HTMLParser()
        }
    
    async def parse_document(self, file_path: str, file_type: str) -> ParsedDocument:
        """
        Parse a document based on its type.
        
        Args:
            file_path: Path to the document file
            file_type: Type of document (pdf, docx, html)
            
        Returns:
            ParsedDocument with structured content
            
        Raises:
            ValueError: If file type is not supported or parsing fails
        """
        if file_type not in self.parsers:
            raise ValueError(f"Unsupported file type: {file_type}")
        
        parser = self.parsers[file_type]
        
        try:
            logger.info(f"Starting to parse {file_type} document: {file_path}")
            parsed_doc = await parser.parse(file_path)
            logger.info(f"Successfully parsed {file_type} document with {len(parsed_doc.content)} sections/pages")
            return parsed_doc
            
        except Exception as e:
            logger.error(f"Failed to parse document {file_path}: {e}")
            raise
    
    def estimate_token_count(self, text: str) -> int:
        """
        Estimate token count for text (conservative approximation).
        
        Args:
            text: Text to count tokens for
            
        Returns:
            Estimated token count
        """
        # Conservative approximation: 1 token ≈ 3 characters for English text
        # This is more conservative to avoid exceeding model limits
        # Ensure minimum of 1 token for any non-empty text
        return max(1, len(text) // 3)
    
    async def chunk_document(self, parsed_doc: ParsedDocument, document_id: str, workspace_id: str, filename: str) -> List[DocumentChunk]:
        """
        Chunk a parsed document into smaller pieces with overlap.
        
        Args:
            parsed_doc: Parsed document to chunk
            document_id: Document ID for metadata
            workspace_id: Workspace ID for metadata
            filename: Original filename for metadata
            
        Returns:
            List of document chunks
        """
        chunks = []
        chunk_index = 0
        
        for content_item in parsed_doc.content:
            text = content_item.text.strip()
            
            # Skip empty content
            if not text:
                continue
            
            # If content is small enough, use as single chunk
            token_count = self.estimate_token_count(text)
            if token_count <= settings.chunk_tokens:
                chunks.append(DocumentChunk(
                    content=text,
                    metadata={
                        'document_id': document_id,
                        'workspace_id': workspace_id,
                        'filename': filename,
                        'chunk_index': chunk_index,
                        'file_type': parsed_doc.file_type,
                        **content_item.metadata
                    },
                    token_count=token_count,
                    chunk_index=chunk_index
                ))
                chunk_index += 1
            else:
                # Split large content into smaller chunks with overlap
                text_chunks = self._split_text_with_overlap(text, settings.chunk_tokens, settings.chunk_overlap)
                
                for i, chunk_text in enumerate(text_chunks):
                    chunk_token_count = self.estimate_token_count(chunk_text)
                    chunks.append(DocumentChunk(
                        content=chunk_text,
                        metadata={
                            'document_id': document_id,
                            'workspace_id': workspace_id,
                            'filename': filename,
                            'chunk_index': chunk_index,
                            'file_type': parsed_doc.file_type,
                            'sub_chunk_index': i,
                            **content_item.metadata
                        },
                        token_count=chunk_token_count,
                        chunk_index=chunk_index
                    ))
                    chunk_index += 1
        
        logger.info(f"Created {len(chunks)} chunks from document {filename}")
        return chunks
    
    async def generate_embeddings_for_chunks(
        self, 
        chunks: List[DocumentChunk], 
        progress_callback: Optional[Callable[[int, int], Awaitable[None]]] = None
    ) -> List[DocumentChunk]:
        """
        Generate embeddings for document chunks using Ollama.
        
        Args:
            chunks: List of document chunks
            progress_callback: Optional callback for progress updates (current, total)
            
        Returns:
            List of chunks with embeddings added
            
        Raises:
            OllamaServiceError: If embedding generation fails
        """
        if not chunks:
            return chunks
        
        try:
            logger.info(f"Generating embeddings for {len(chunks)} chunks")
            
            # Process chunks one by one to provide progress updates
            for i, chunk in enumerate(chunks):
                try:
                    # Generate embedding for this chunk
                    embedding_result = await ollama_service.generate_embedding(chunk.content)
                    chunk.embedding = embedding_result.embedding
                    
                    # Call progress callback if provided
                    if progress_callback:
                        await progress_callback(i + 1, len(chunks))
                    
                    # Small delay to avoid overwhelming Ollama
                    if i < len(chunks) - 1:
                        await asyncio.sleep(0.1)
                        
                except Exception as e:
                    logger.error(f"Failed to generate embedding for chunk {i+1}: {e}")
                    raise OllamaServiceError(f"Embedding generation failed for chunk {i+1}: {str(e)}")
            
            logger.info(f"Successfully generated embeddings for {len(chunks)} chunks")
            return chunks
            
        except OllamaServiceError as e:
            logger.error(f"Failed to generate embeddings: {e}")
            raise
        except Exception as e:
            logger.error(f"Unexpected error generating embeddings: {e}")
            raise OllamaServiceError(f"Embedding generation failed: {str(e)}")
    
    async def store_chunks_in_chroma(self, chunks: List[DocumentChunk], workspace_id: str) -> None:
        """
        Store document chunks with embeddings in ChromaDB.
        
        Args:
            chunks: List of document chunks with embeddings
            workspace_id: Workspace ID for isolation
            
        Raises:
            ChromaServiceError: If storage fails
        """
        if not chunks:
            return
        
        # Verify all chunks have embeddings
        chunks_without_embeddings = [i for i, chunk in enumerate(chunks) if not chunk.embedding]
        if chunks_without_embeddings:
            raise ChromaServiceError(f"Chunks {chunks_without_embeddings} missing embeddings")
        
        # Convert to StoredChunk format
        stored_chunks = []
        for chunk in chunks:
            # Generate unique ID for the chunk
            chunk_id = f"{chunk.metadata['document_id']}_{chunk.chunk_index}"
            
            stored_chunks.append(StoredChunk(
                id=chunk_id,
                content=chunk.content,
                metadata=chunk.metadata,
                embedding=chunk.embedding
            ))
        
        # Store in ChromaDB
        await chroma_service.store_chunks(stored_chunks, workspace_id)
        logger.info(f"Stored {len(stored_chunks)} chunks in ChromaDB for workspace {workspace_id}")
    
    async def process_document_complete(self, file_path: str, file_type: str, document_id: str, workspace_id: str, filename: str) -> List[DocumentChunk]:
        """
        Complete document processing pipeline: parse, chunk, embed, and store.
        
        Args:
            file_path: Path to the document file
            file_type: Type of document (pdf, docx, html)
            document_id: Document ID for metadata
            workspace_id: Workspace ID for metadata
            filename: Original filename for metadata
            
        Returns:
            List of document chunks with embeddings
            
        Raises:
            ValueError: If parsing fails
            OllamaServiceError: If embedding generation fails
            ChromaServiceError: If storage fails
        """
        try:
            # Step 1: Parse document
            logger.info(f"Starting complete processing for {filename}")
            parsed_doc = await self.parse_document(file_path, file_type)
            
            # Step 2: Chunk document
            chunks = await self.chunk_document(parsed_doc, document_id, workspace_id, filename)
            
            # Step 3: Generate embeddings
            chunks_with_embeddings = await self.generate_embeddings_for_chunks(chunks, progress_callback=None)
            
            # Step 4: Store in ChromaDB
            await self.store_chunks_in_chroma(chunks_with_embeddings, workspace_id)
            
            logger.info(f"Completed processing for {filename}: {len(chunks_with_embeddings)} chunks processed and stored")
            return chunks_with_embeddings
            
        except Exception as e:
            logger.error(f"Failed to process document {filename}: {e}")
            raise
    
    def _split_text_with_overlap(self, text: str, max_tokens: int, overlap_tokens: int) -> List[str]:
        """
        Split text into chunks with specified overlap.
        
        Args:
            text: Text to split
            max_tokens: Maximum tokens per chunk
            overlap_tokens: Number of tokens to overlap between chunks
            
        Returns:
            List of text chunks
        """
        # Convert tokens to approximate character counts (conservative)
        # Use 3 chars per token to be more conservative
        max_chars = max_tokens * 3
        overlap_chars = overlap_tokens * 3
        
        if len(text) <= max_chars:
            return [text]
        
        chunks = []
        start = 0
        
        while start < len(text):
            end = start + max_chars
            
            if end >= len(text):
                # Last chunk
                chunks.append(text[start:])
                break
            
            # Try to break at sentence or word boundary
            chunk_text = text[start:end]
            
            # Look for sentence boundary
            last_sentence = chunk_text.rfind('. ')
            if last_sentence > max_chars * 0.6:  # At least 60% of max length
                end = start + last_sentence + 1
            else:
                # Look for word boundary
                last_space = chunk_text.rfind(' ')
                if last_space > max_chars * 0.6:
                    end = start + last_space
            
            chunks.append(text[start:end])
            
            # Move start position with overlap
            start = max(start + 1, end - overlap_chars)
        
        return chunks