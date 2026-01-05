#!/usr/bin/env python3
"""
Debug document processing to identify the exact failure point.
"""

import sys
import asyncio
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from models.base import SessionLocal
from models.document import Document
from services.document_processor import DocumentProcessor
from services.ollama_service import ollama_service

async def debug_processing():
    """Debug the document processing pipeline step by step."""
    db = SessionLocal()
    try:
        # Get the document
        doc = db.query(Document).first()
        if not doc:
            print("No document found")
            return
        
        print(f"Processing document: {doc.filename}")
        print(f"File path: {doc.upload_path}")
        print(f"File type: {doc.file_type}")
        
        # Check if file exists (try both relative and backend-relative paths)
        file_path = Path(doc.upload_path)
        if not file_path.exists():
            # Try backend-relative path
            backend_path = Path("backend") / doc.upload_path
            if backend_path.exists():
                file_path = backend_path
                print(f"Found file at: {file_path}")
            else:
                print(f"ERROR: File does not exist at {doc.upload_path} or {backend_path}")
                return
        
        # Update the path for processing
        doc.upload_path = str(file_path)
        
        processor = DocumentProcessor()
        
        # Step 1: Parse document
        print("\n=== STEP 1: PARSING ===")
        try:
            parsed_doc = await processor.parse_document(doc.upload_path, doc.file_type)
            print(f"Parsed {len(parsed_doc.content)} sections/pages")
            for i, content in enumerate(parsed_doc.content[:3]):  # Show first 3
                print(f"Section {i}: {len(content.text)} chars - {content.text[:100]}...")
        except Exception as e:
            print(f"PARSING FAILED: {e}")
            return
        
        # Step 2: Chunk document
        print("\n=== STEP 2: CHUNKING ===")
        try:
            chunks = await processor.chunk_document(parsed_doc, doc.id, doc.workspace_id, doc.filename)
            print(f"Created {len(chunks)} chunks")
            for i, chunk in enumerate(chunks[:3]):  # Show first 3
                print(f"Chunk {i}: {chunk.token_count} tokens - {chunk.content[:100]}...")
        except Exception as e:
            print(f"CHUNKING FAILED: {e}")
            return
        
        # Step 3: Test Ollama health
        print("\n=== STEP 3: OLLAMA HEALTH CHECK ===")
        try:
            health = await ollama_service.check_health()
            print(f"Ollama health: {health}")
            
            models = await ollama_service.list_models()
            print(f"Available models: {[m['name'] for m in models]}")
        except Exception as e:
            print(f"OLLAMA HEALTH CHECK FAILED: {e}")
            return
        
        # Step 4: Test single embedding
        print("\n=== STEP 4: SINGLE EMBEDDING TEST ===")
        try:
            test_text = chunks[0].content[:500]  # First 500 chars of first chunk
            print(f"Testing embedding for text: {test_text[:100]}...")
            result = await ollama_service.generate_embedding(test_text)
            print(f"Single embedding successful: {len(result.embedding)} dimensions")
        except Exception as e:
            print(f"SINGLE EMBEDDING FAILED: {e}")
            return
        
        # Step 5: Test batch embedding with small batch
        print("\n=== STEP 5: SMALL BATCH EMBEDDING TEST ===")
        try:
            small_batch = [chunk.content[:500] for chunk in chunks[:3]]  # First 3 chunks, truncated
            print(f"Testing batch embedding for {len(small_batch)} texts")
            results = await ollama_service.generate_embeddings_batch(small_batch)
            print(f"Small batch embedding successful: {len(results)} embeddings")
        except Exception as e:
            print(f"SMALL BATCH EMBEDDING FAILED: {e}")
            return
        
        # Step 6: Test full batch embedding
        print("\n=== STEP 6: FULL BATCH EMBEDDING TEST ===")
        try:
            all_texts = [chunk.content for chunk in chunks]
            print(f"Testing full batch embedding for {len(all_texts)} texts")
            print(f"Text lengths: {[len(text) for text in all_texts[:5]]}...")  # Show first 5 lengths
            
            results = await ollama_service.generate_embeddings_batch(all_texts)
            print(f"Full batch embedding successful: {len(results)} embeddings")
        except Exception as e:
            print(f"FULL BATCH EMBEDDING FAILED: {e}")
            print(f"Error details: {e}")
            
            # Try to identify which text is causing the issue
            print("\n=== DEBUGGING INDIVIDUAL TEXTS ===")
            for i, text in enumerate(all_texts):
                try:
                    print(f"Testing text {i+1}/{len(all_texts)} (length: {len(text)})")
                    await ollama_service.generate_embedding(text)
                    print(f"  ✓ Text {i+1} OK")
                except Exception as text_error:
                    print(f"  ✗ Text {i+1} FAILED: {text_error}")
                    print(f"  Problem text preview: {text[:200]}...")
                    break
            return
        
        print("\n=== ALL STEPS COMPLETED SUCCESSFULLY ===")
        
    finally:
        db.close()

if __name__ == "__main__":
    asyncio.run(debug_processing())