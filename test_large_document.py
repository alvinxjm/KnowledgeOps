#!/usr/bin/env python3
"""
Test with a larger document to reproduce the 30% embedding issue.
"""

import asyncio
import aiohttp
import json
import time
import tempfile
import os

# Test configuration
API_BASE = "http://localhost:8000"
TEST_USERNAME = "admin"
TEST_PASSWORD = "admin"

async def test_large_document():
    async with aiohttp.ClientSession() as session:
        # Login
        login_data = {"username": TEST_USERNAME, "password": TEST_PASSWORD}
        async with session.post(f"{API_BASE}/auth/login", json=login_data) as resp:
            data = await resp.json()
            token = data["access_token"]
            print("✅ Login successful")
        
        headers = {"Authorization": f"Bearer {token}"}
        
        # Get workspace
        async with session.get(f"{API_BASE}/workspaces", headers=headers) as resp:
            workspaces = await resp.json()
            workspace_id = workspaces[0]["id"]
            print(f"✅ Using workspace: {workspaces[0]['name']}")
        
        # Create a larger document that should trigger longer processing
        timestamp = int(time.time())
        large_content = f"""<!DOCTYPE html>
<html>
<head>
    <title>Large Test Document {timestamp}</title>
    <meta charset="UTF-8">
</head>
<body>
    <h1>Large Test Document for Progress Debugging</h1>
    <p>Created at timestamp: {timestamp}</p>
    
    <h2>Executive Summary</h2>
    <p>This document is specifically designed to test the document processing pipeline with substantial content that should trigger longer processing times, allowing us to observe all intermediate progress states including the EMBEDDING phase where users report getting stuck at 30%.</p>
    
    <h2>Technical Architecture Overview</h2>
    <p>The KnowledgeOps system implements a comprehensive document processing pipeline that transforms uploaded documents into searchable knowledge bases. The pipeline consists of several distinct phases:</p>
    
    <h3>Phase 1: Document Upload and Validation</h3>
    <p>During the initial upload phase (UPLOADING - 0-10%), the system performs several critical operations. First, it validates the file format against supported types including PDF, DOCX, and HTML documents. The system then checks file size constraints to ensure uploads don't exceed the configured maximum of 200MB. Security validation occurs to prevent malicious file uploads, and the file is temporarily stored in the uploads directory with a unique identifier.</p>
    
    <h3>Phase 2: Content Parsing and Extraction</h3>
    <p>The parsing phase (PARSING - 10-30%) involves extracting textual content from the uploaded document. For HTML documents like this one, the system uses BeautifulSoup to parse the DOM structure and extract meaningful text while preserving document hierarchy. PDF documents are processed using PyPDF2 to extract text from each page, maintaining page boundaries for citation purposes. DOCX documents are handled through the python-docx library, which extracts text while preserving document structure including headers, paragraphs, and formatting information.</p>
    
    <h3>Phase 3: Text Chunking and Preprocessing</h3>
    <p>After successful parsing, the extracted text undergoes chunking to create manageable segments for embedding generation. The system uses configurable parameters including chunk size (default 700 tokens) and overlap (default 120 tokens) to ensure semantic continuity across chunk boundaries. This phase is critical for maintaining context while creating appropriately sized segments for the embedding model.</p>
    
    <h3>Phase 4: Embedding Generation</h3>
    <p>The embedding phase (EMBEDDING - 30-70%) represents the most computationally intensive part of the pipeline. Each text chunk is processed through the Ollama embedding service using the nomic-embed-text model. This phase converts textual content into high-dimensional vector representations that enable semantic search capabilities. The embedding generation process can be time-intensive, particularly for documents with substantial content, as each chunk must be individually processed through the neural network model.</p>
    
    <h3>Phase 5: Vector Storage and Indexing</h3>
    <p>During the storage phase (STORING - 70-90%), the generated embeddings are persisted in ChromaDB, a specialized vector database optimized for similarity search operations. The system creates workspace-specific collections to ensure proper data isolation between different user workspaces. Metadata including chunk content, document references, and positional information is stored alongside the vector embeddings to enable accurate citation and retrieval.</p>
    
    <h3>Phase 6: Completion and Indexing</h3>
    <p>The final completion phase (COMPLETED - 90-100%) involves updating database records to reflect successful processing, creating search indices for efficient retrieval, and notifying the frontend that the document is ready for querying. The document status is updated from PROCESSING to COMPLETED, enabling it to appear in user document lists and become available for chat-based querying.</p>
    
    <h2>Common Processing Issues and Debugging</h2>
    <p>Users occasionally report that document processing appears to hang at specific percentage points, particularly during the embedding generation phase at 30%. This issue can occur due to several factors:</p>
    
    <h3>Ollama Service Connectivity</h3>
    <p>The embedding generation process depends on the Ollama service running locally and having the required models available. If the Ollama service becomes unresponsive or if there are model loading issues, the embedding phase may timeout or fail silently. The system includes timeout mechanisms to prevent indefinite hanging, but network issues or resource constraints can still cause delays.</p>
    
    <h3>Resource Constraints</h3>
    <p>Embedding generation is computationally intensive and may consume significant CPU and memory resources. On systems with limited resources or when processing multiple documents simultaneously, the embedding phase may take longer than expected. The system implements concurrency limits to prevent resource exhaustion, but processing times can still vary based on system load.</p>
    
    <h3>Progress Tracking Synchronization</h3>
    <p>The progress tracking system relies on database updates and frontend polling to communicate processing status. Network issues, database locks, or frontend timeout configurations can cause apparent hanging even when backend processing continues successfully. The system includes robust error handling and retry mechanisms, but edge cases can still occur.</p>
    
    <h2>Performance Optimization Strategies</h2>
    <p>To ensure optimal processing performance, the system implements several optimization strategies. Chunk size optimization balances processing efficiency with semantic coherence. Concurrent processing limits prevent resource exhaustion while maximizing throughput. Caching mechanisms reduce redundant processing for similar content. Error recovery procedures ensure robust handling of transient failures.</p>
    
    <h2>Monitoring and Observability</h2>
    <p>The system provides comprehensive monitoring capabilities including real-time progress tracking, detailed logging of processing stages, performance metrics collection, and error reporting mechanisms. These features enable administrators to monitor system health and diagnose processing issues effectively.</p>
    
    <h2>Conclusion</h2>
    <p>This comprehensive document processing pipeline enables efficient transformation of various document formats into searchable knowledge bases. While the system is designed for robustness and reliability, understanding the processing phases and potential issues helps users and administrators ensure optimal performance and troubleshoot any problems that may arise during document processing operations.</p>
    
    <p>The content in this document should provide sufficient material to trigger all processing phases and allow observation of the complete progress tracking flow from initial upload through final completion.</p>
</body>
</html>"""
        
        # Write to temporary file
        temp_file = tempfile.NamedTemporaryFile(mode='w', suffix='.html', delete=False)
        temp_file.write(large_content)
        temp_file.close()
        
        try:
            # Upload document
            print(f"📤 Uploading large document ({len(large_content)} characters)...")
            data = aiohttp.FormData()
            data.add_field('workspace_id', workspace_id)
            
            with open(temp_file.name, 'rb') as f:
                data.add_field('file', f, filename=os.path.basename(temp_file.name))
                
                async with session.post(f"{API_BASE}/documents/upload", data=data, headers=headers) as resp:
                    if resp.status != 200:
                        text = await resp.text()
                        print(f"❌ Upload failed: {resp.status} - {text}")
                        return
                    
                    result = await resp.json()
                    progress_id = result['progress_id']
                    print(f"✅ Upload successful, progress ID: {progress_id}")
            
            # Monitor progress with extended timeout
            print("📊 Monitoring progress (extended timeout for large document)...")
            start_time = time.time()
            last_state = None
            request_count = 0
            max_duration = 180  # 3 minutes for large document
            
            while time.time() - start_time < max_duration:
                request_count += 1
                
                try:
                    async with session.get(f"{API_BASE}/progress/job/{progress_id}", headers=headers, timeout=15) as resp:
                        elapsed = time.time() - start_time
                        
                        if resp.status == 404:
                            print(f"   [{elapsed:.1f}s] Progress not found - job may have completed")
                            break
                        elif resp.status == 429:
                            print(f"   [{elapsed:.1f}s] Rate limited - waiting...")
                            await asyncio.sleep(5)
                            continue
                        elif resp.status != 200:
                            text = await resp.text()
                            print(f"   [{elapsed:.1f}s] Error: {resp.status} - {text}")
                            break
                        
                        progress_data = await resp.json()
                        current_state = progress_data.get('current_state')
                        percentage = progress_data.get('progress_percentage', 0)
                        
                        if current_state != last_state:
                            print(f"   [{elapsed:.1f}s] {current_state} ({percentage}%)")
                            last_state = current_state
                            
                            # Pay special attention to EMBEDDING phase
                            if current_state == 'EMBEDDING':
                                print(f"      🔍 Entered EMBEDDING phase - this is where users report hanging")
                                print(f"      📊 Will monitor this phase closely...")
                        
                        if current_state in ['COMPLETED', 'FAILED']:
                            print(f"   [{elapsed:.1f}s] Processing finished: {current_state}")
                            if current_state == 'FAILED':
                                details = progress_data.get('details', {})
                                error = details.get('error', 'Unknown error')
                                print(f"      Error: {error}")
                            break
                
                except asyncio.TimeoutError:
                    elapsed = time.time() - start_time
                    print(f"   [{elapsed:.1f}s] Request timeout - this might be the issue!")
                    print(f"      Frontend might be timing out while backend continues processing")
                    break
                except Exception as e:
                    elapsed = time.time() - start_time
                    print(f"   [{elapsed:.1f}s] Request error: {e}")
                    break
                
                await asyncio.sleep(2)
            
            # Check final document state regardless of progress tracking
            print(f"\n📄 Checking final document state...")
            async with session.get(f"{API_BASE}/documents/workspace/{workspace_id}", headers=headers) as resp:
                if resp.status == 200:
                    documents = await resp.json()
                    print(f"📄 Documents in workspace: {len(documents)}")
                    for doc in documents:
                        if doc['filename'].startswith('tmp'):  # Our test file
                            print(f"   🎯 Test document: {doc['filename']} (status: {doc['processing_status']})")
                            if doc['processing_status'] == 'COMPLETED':
                                print(f"      ✅ Document completed successfully despite progress tracking issues")
                            elif doc['processing_status'] == 'PROCESSING':
                                print(f"      ⚠️ Document still processing - backend may be working")
                            else:
                                print(f"      ❌ Document in unexpected state: {doc['processing_status']}")
        
        finally:
            os.unlink(temp_file.name)
            print(f"🗑️ Cleaned up test file")

if __name__ == "__main__":
    print("🚀 Large document progress test...")
    print("This test uses a larger document to reproduce the 30% embedding hang issue")
    print("=" * 70)
    asyncio.run(test_large_document())
    print("=" * 70)
    print("✅ Test completed!")