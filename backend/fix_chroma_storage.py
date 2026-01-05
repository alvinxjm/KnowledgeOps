#!/usr/bin/env python3
"""
Fix ChromaDB storage by processing existing database chunks.
"""

import sys
import asyncio
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from models.base import SessionLocal
from models.document import DocumentChunk, Document
from services.chroma_service import chroma_service, StoredChunk
from services.ollama_service import ollama_service

async def fix_chroma_storage():
    """Process existing database chunks and store them in ChromaDB."""
    db = SessionLocal()
    try:
        # Get all chunks from database
        chunks = db.query(DocumentChunk).all()
        print(f"Found {len(chunks)} chunks in database")
        
        if not chunks:
            print("No chunks to process")
            return
        
        # Group chunks by workspace
        workspace_chunks = {}
        for chunk in chunks:
            if chunk.workspace_id not in workspace_chunks:
                workspace_chunks[chunk.workspace_id] = []
            workspace_chunks[chunk.workspace_id].append(chunk)
        
        print(f"Processing {len(workspace_chunks)} workspaces")
        
        for workspace_id, chunk_list in workspace_chunks.items():
            print(f"\nProcessing workspace {workspace_id} with {len(chunk_list)} chunks")
            
            # Get document info for metadata
            doc_ids = list(set(chunk.document_id for chunk in chunk_list))
            documents = {}
            for doc_id in doc_ids:
                doc = db.query(Document).filter(Document.id == doc_id).first()
                if doc:
                    documents[doc_id] = doc
            
            # Process chunks in batches to avoid overwhelming Ollama
            batch_size = 10
            stored_chunks = []
            
            for i in range(0, len(chunk_list), batch_size):
                batch = chunk_list[i:i + batch_size]
                print(f"  Processing batch {i//batch_size + 1}/{(len(chunk_list) + batch_size - 1)//batch_size}")
                
                # Generate embeddings for batch
                texts = [chunk.content for chunk in batch]
                try:
                    embedding_results = await ollama_service.generate_embeddings_batch(texts)
                    
                    # Create StoredChunk objects
                    for chunk, embedding_result in zip(batch, embedding_results):
                        doc = documents.get(chunk.document_id)
                        filename = doc.filename if doc else "unknown.pdf"
                        file_type = doc.file_type if doc else "pdf"
                        
                        # Create metadata without None values
                        metadata = {
                            'document_id': chunk.document_id,
                            'workspace_id': chunk.workspace_id,
                            'filename': filename,
                            'chunk_index': chunk.chunk_index,
                            'file_type': file_type,
                            'token_count': chunk.token_count
                        }
                        
                        # Add optional fields only if they're not None
                        if chunk.page_number is not None:
                            metadata['page_number'] = chunk.page_number
                        if chunk.section_path is not None:
                            metadata['section_path'] = chunk.section_path
                        
                        stored_chunk = StoredChunk(
                            id=f"{chunk.document_id}_{chunk.chunk_index}",
                            content=chunk.content,
                            metadata=metadata,
                            embedding=embedding_result.embedding
                        )
                        stored_chunks.append(stored_chunk)
                
                except Exception as e:
                    print(f"  Error processing batch: {e}")
                    continue
            
            # Store all chunks for this workspace in ChromaDB
            if stored_chunks:
                print(f"  Storing {len(stored_chunks)} chunks in ChromaDB...")
                try:
                    await chroma_service.store_chunks(stored_chunks, workspace_id)
                    print(f"  Successfully stored {len(stored_chunks)} chunks")
                except Exception as e:
                    print(f"  Error storing in ChromaDB: {e}")
            
            # Verify storage
            try:
                collection_name = f"workspace_{workspace_id}"
                collection = chroma_service.client.get_collection(name=collection_name)
                count = collection.count()
                print(f"  ChromaDB collection now has {count} documents")
            except Exception as e:
                print(f"  Error checking ChromaDB: {e}")
        
        print("\nChromaDB storage fix completed!")
        
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    asyncio.run(fix_chroma_storage())