"""
Document processing worker service.
Implements async worker loop that processes jobs from queue with progress tracking.
"""

import asyncio
import traceback
from datetime import datetime
from typing import Optional, Dict, Any
from pathlib import Path
from sqlalchemy.orm import Session

from config.settings import settings
from config.logging import get_logger
from models.base import get_db
from services.queue_service import QueueService, JobStatus, ProcessingState
from services.progress_service import ProgressService
from services.document_processor import DocumentProcessor
from services.ollama_service import OllamaServiceError
from services.chroma_service import ChromaServiceError

logger = get_logger(__name__)


class DocumentWorker:
    """
    Async worker that processes document processing jobs from the queue.
    Integrates parsing, chunking, embedding, and storage with progress tracking.
    """
    
    def __init__(self):
        self.document_processor = DocumentProcessor()
        self.is_running = False
        self.worker_task: Optional[asyncio.Task] = None
        self._shutdown_event = asyncio.Event()
    
    async def start(self) -> None:
        """Start the document processing worker."""
        if self.is_running:
            logger.warning("Document worker is already running")
            return
        
        self.is_running = True
        self._shutdown_event.clear()
        
        # Resume any interrupted jobs on startup
        await self._resume_interrupted_jobs()
        
        # Start the main worker loop
        self.worker_task = asyncio.create_task(self._worker_loop())
        logger.info("Document processing worker started")
    
    async def stop(self) -> None:
        """Stop the document processing worker gracefully."""
        if not self.is_running:
            return
        
        logger.info("Stopping document processing worker...")
        self.is_running = False
        self._shutdown_event.set()
        
        if self.worker_task:
            try:
                await asyncio.wait_for(self.worker_task, timeout=30.0)
            except asyncio.TimeoutError:
                logger.warning("Worker task did not stop gracefully, cancelling...")
                self.worker_task.cancel()
                try:
                    await self.worker_task
                except asyncio.CancelledError:
                    pass
        
        logger.info("Document processing worker stopped")
    
    async def _resume_interrupted_jobs(self) -> None:
        """Resume jobs that were interrupted by system restart."""
        try:
            db = next(get_db())
            try:
                queue_service = QueueService(db)
                resumed_jobs = queue_service.resume_pending_jobs()
                
                if resumed_jobs:
                    logger.info(f"Resumed {len(resumed_jobs)} interrupted jobs")
                else:
                    logger.info("No interrupted jobs to resume")
            finally:
                db.close()
        except Exception as e:
            logger.error(f"Failed to resume interrupted jobs: {e}")
    
    async def _worker_loop(self) -> None:
        """Main worker loop that processes jobs from the queue."""
        logger.info("Starting document processing worker loop")
        
        while self.is_running:
            try:
                # Check for shutdown signal
                if self._shutdown_event.is_set():
                    break
                
                # Get next job from queue
                job = await self._get_next_job()
                
                if job is None:
                    # No jobs available, wait before checking again
                    await asyncio.sleep(1.0)
                    continue
                
                # Process the job
                logger.info(f"Processing job {job.id} for document {job.document_id}")
                await self._process_job(job)
                
            except asyncio.CancelledError:
                logger.info("Worker loop cancelled")
                break
            except Exception as e:
                logger.error(f"Unexpected error in worker loop: {e}")
                logger.error(traceback.format_exc())
                # Continue processing other jobs
                await asyncio.sleep(5.0)  # Wait before retrying
        
        logger.info("Document processing worker loop stopped")
    
    async def _get_next_job(self):
        """Get the next job from the queue."""
        try:
            db = next(get_db())
            try:
                queue_service = QueueService(db)
                return queue_service.get_next_job()
            finally:
                db.close()
        except Exception as e:
            logger.error(f"Failed to get next job: {e}")
            return None
    
    async def _process_job(self, job) -> None:
        """
        Process a single document processing job.
        
        Args:
            job: ProcessingJob to process
        """
        db = next(get_db())
        try:
            queue_service = QueueService(db)
            progress_service = ProgressService(db)
            
            # Get document information
            from models.document import Document
            document = db.query(Document).filter(Document.id == job.document_id).first()
            
            if not document:
                error_msg = f"Document {job.document_id} not found"
                logger.error(error_msg)
                await self._handle_job_failure(job.id, error_msg, queue_service, progress_service)
                return
            
            try:
                # Step 1: Update progress to PARSING
                logger.info(f"🔄 Step 1: Starting PARSING phase for job {job.id}")
                await self._update_progress(progress_service, job.id, ProcessingState.PARSING, 10.0)
                
                # Step 2: Parse document with timeout
                logger.info(f"📄 Step 2: Parsing document {document.filename}")
                
                # Check if file exists at the stored path, if not try backend-relative path
                file_path = Path(document.upload_path)
                if not file_path.exists():
                    # Try backend-relative path
                    backend_path = Path("backend") / document.upload_path
                    if backend_path.exists():
                        file_path = backend_path
                    else:
                        # Try current directory relative path
                        current_path = Path(".") / document.upload_path
                        if current_path.exists():
                            file_path = current_path
                        else:
                            raise ValueError(f"Document file not found at {document.upload_path}")
                
                # Parse document with timeout
                try:
                    parsed_doc = await asyncio.wait_for(
                        self.document_processor.parse_document(str(file_path), document.file_type),
                        timeout=30.0  # 30 second timeout for parsing
                    )
                    logger.info(f"✅ Document parsing completed for {document.filename}")
                except asyncio.TimeoutError:
                    raise ValueError(f"Document parsing timed out after 30 seconds")
                
                # Step 3: Update progress to EMBEDDING
                logger.info(f"🔄 Step 3: Starting EMBEDDING phase for job {job.id}")
                await self._update_progress(progress_service, job.id, ProcessingState.EMBEDDING, 30.0)
                
                # Step 4: Chunk document with timeout
                logger.info(f"✂️ Step 4: Chunking document {document.original_filename}")
                try:
                    chunks = await asyncio.wait_for(
                        self.document_processor.chunk_document(
                            parsed_doc, 
                            document.id, 
                            document.workspace_id, 
                            document.original_filename
                        ),
                        timeout=15.0  # 15 second timeout for chunking
                    )
                    logger.info(f"✅ Document chunking completed: {len(chunks)} chunks")
                except asyncio.TimeoutError:
                    raise ValueError(f"Document chunking timed out after 15 seconds")
                
                # Step 5: Generate embeddings with timeout and progress updates
                logger.info(f"🧠 Step 5: Generating embeddings for {len(chunks)} chunks")
                
                # Create progress callback for embedding generation
                async def embedding_progress_callback(current: int, total: int):
                    # Progress from 30% to 70% during embedding generation
                    embedding_progress = 30.0 + (40.0 * current / total)
                    await self._update_progress(progress_service, job.id, ProcessingState.EMBEDDING, embedding_progress)
                
                try:
                    chunks_with_embeddings = await asyncio.wait_for(
                        self.document_processor.generate_embeddings_for_chunks(chunks, progress_callback=embedding_progress_callback),
                        timeout=120.0  # 2 minute timeout for embeddings (this can be slow)
                    )
                    logger.info(f"✅ Embedding generation completed for {len(chunks_with_embeddings)} chunks")
                except asyncio.TimeoutError:
                    raise ValueError(f"Embedding generation timed out after 2 minutes")
                
                # Step 6: Update progress to STORING
                logger.info(f"🔄 Step 6: Starting STORING phase for job {job.id}")
                await self._update_progress(progress_service, job.id, ProcessingState.STORING, 70.0)
                
                # Step 7: Store in ChromaDB with timeout
                logger.info(f"💾 Step 7: Storing chunks in ChromaDB")
                try:
                    await asyncio.wait_for(
                        self.document_processor.store_chunks_in_chroma(
                            chunks_with_embeddings, 
                            document.workspace_id
                        ),
                        timeout=30.0  # 30 second timeout for storage
                    )
                    logger.info(f"✅ ChromaDB storage completed")
                except asyncio.TimeoutError:
                    raise ValueError(f"ChromaDB storage timed out after 30 seconds")
                
                # Step 8: Store chunk metadata in database
                logger.info(f"💾 Step 8: Storing chunk metadata in database")
                await self._store_chunk_metadata(db, chunks_with_embeddings, document.id, document.workspace_id)
                logger.info(f"✅ Chunk metadata storage completed")
                
                # Step 9: Mark job as completed
                logger.info(f"🔄 Step 9: Marking job as COMPLETED for job {job.id}")
                await self._update_progress(progress_service, job.id, ProcessingState.COMPLETED, 100.0)
                queue_service.update_job_status(job.id, JobStatus.COMPLETED)
                
                # Step 10: Update document status to COMPLETED
                document.processing_status = "COMPLETED"
                db.commit()
                
                logger.info(f"🎉 Successfully completed processing job {job.id} for document {document.filename}")
                
            except OllamaServiceError as e:
                error_msg = f"Ollama service error: {str(e)}"
                logger.error(f"Job {job.id} failed due to Ollama error: {error_msg}")
                await self._handle_job_failure(job.id, error_msg, queue_service, progress_service)
                
            except ChromaServiceError as e:
                error_msg = f"ChromaDB service error: {str(e)}"
                logger.error(f"Job {job.id} failed due to ChromaDB error: {error_msg}")
                await self._handle_job_failure(job.id, error_msg, queue_service, progress_service)
                
            except ValueError as e:
                error_msg = f"Document processing error: {str(e)}"
                logger.error(f"Job {job.id} failed due to processing error: {error_msg}")
                await self._handle_job_failure(job.id, error_msg, queue_service, progress_service)
                
            except asyncio.TimeoutError as e:
                error_msg = f"Processing timeout: {str(e)}"
                logger.error(f"Job {job.id} failed due to timeout: {error_msg}")
                await self._handle_job_failure(job.id, error_msg, queue_service, progress_service)
                
            except Exception as e:
                error_msg = f"Unexpected error: {str(e)}"
                logger.error(f"Job {job.id} failed due to unexpected error: {error_msg}")
                logger.error(traceback.format_exc())
                await self._handle_job_failure(job.id, error_msg, queue_service, progress_service)
        
        finally:
            db.close()
    
    async def _update_progress(
        self, 
        progress_service: ProgressService, 
        job_id: str, 
        state: ProcessingState, 
        percentage: float,
        details: Optional[Dict[str, Any]] = None
    ) -> None:
        """Update job progress with error handling."""
        try:
            logger.info(f"🔄 Updating progress for job {job_id}: {state.value} ({percentage}%)")
            
            # Get progress tracker by job ID
            progress_info = progress_service.get_progress_by_job_id(job_id)
            if progress_info:
                logger.info(f"   Found progress tracker: {progress_info['id']}")
                success = progress_service.update_progress(
                    progress_info["id"], 
                    state, 
                    percentage, 
                    details
                )
                if success:
                    logger.info(f"✅ Successfully updated progress to {state.value} ({percentage}%)")
                else:
                    logger.warning(f"❌ Failed to update progress for job {job_id} to state {state}")
            else:
                logger.warning(f"❌ No progress tracker found for job {job_id}")
        except Exception as e:
            logger.error(f"❌ Error updating progress for job {job_id}: {e}")
    
    async def _handle_job_failure(
        self, 
        job_id: str, 
        error_message: str, 
        queue_service: QueueService, 
        progress_service: ProgressService
    ) -> None:
        """Handle job failure by updating status and progress."""
        try:
            # Update job status to failed
            queue_service.update_job_status(job_id, JobStatus.FAILED, error_message)
            
            # Update progress to failed state
            progress_info = progress_service.get_progress_by_job_id(job_id)
            if progress_info:
                progress_service.update_progress(
                    progress_info["id"], 
                    ProcessingState.FAILED, 
                    details={"error": error_message}
                )
            
            # Update document status to FAILED
            db = next(get_db())
            try:
                from models.job import ProcessingJob
                from models.document import Document
                
                job = db.query(ProcessingJob).filter(ProcessingJob.id == job_id).first()
                if job and job.document:
                    job.document.processing_status = "FAILED"
                    db.commit()
            finally:
                db.close()
            
            logger.error(f"Job {job_id} marked as failed: {error_message}")
            
        except Exception as e:
            logger.error(f"Failed to handle job failure for {job_id}: {e}")
    
    async def _store_chunk_metadata(
        self, 
        db: Session, 
        chunks: list, 
        document_id: str, 
        workspace_id: str
    ) -> None:
        """Store document chunk metadata in the database."""
        try:
            from models.document import DocumentChunk as DocumentChunkModel
            import uuid
            
            # Clear existing chunks for this document
            db.query(DocumentChunkModel).filter(
                DocumentChunkModel.document_id == document_id
            ).delete()
            
            # Store new chunks
            for chunk in chunks:
                chunk_model = DocumentChunkModel(
                    id=str(uuid.uuid4()),  # Generate unique ID
                    document_id=document_id,
                    workspace_id=workspace_id,
                    chunk_index=chunk.chunk_index,
                    content=chunk.content,
                    page_number=chunk.metadata.get('page_number'),
                    section_path=chunk.metadata.get('section_path'),
                    token_count=chunk.token_count
                )
                db.add(chunk_model)
            
            db.commit()
            logger.info(f"Stored metadata for {len(chunks)} chunks in database")
            
        except Exception as e:
            logger.error(f"Failed to store chunk metadata: {e}")
            db.rollback()
            raise
    
    def get_worker_status(self) -> Dict[str, Any]:
        """Get current worker status information."""
        return {
            "is_running": self.is_running,
            "worker_task_active": self.worker_task is not None and not self.worker_task.done(),
            "max_concurrent_jobs": settings.max_concurrent_jobs,
            "configuration": {
                "chunk_tokens": settings.chunk_tokens,
                "chunk_overlap": settings.chunk_overlap,
                "max_upload_mb": settings.max_upload_mb,
                "max_docs_per_workspace": settings.max_docs_per_workspace,
                "allowed_types": settings.allowed_file_types
            }
        }


# Global worker instance
document_worker = DocumentWorker()


async def start_document_worker():
    """Start the global document worker."""
    await document_worker.start()


async def stop_document_worker():
    """Stop the global document worker."""
    await document_worker.stop()


def get_worker_status() -> Dict[str, Any]:
    """Get the status of the global document worker."""
    return document_worker.get_worker_status()