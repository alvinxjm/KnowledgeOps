#!/usr/bin/env python3
"""
Create a new job and process it manually.
"""

import sys
import asyncio
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from models.base import SessionLocal
from services.queue_service import QueueService, JobType
from services.document_worker import DocumentWorker

async def create_and_process():
    """Create a new job and process it."""
    db = SessionLocal()
    try:
        queue_service = QueueService(db)
        
        # Create new processing job for the document
        document_id = "c272e96e-687d-4f95-bf20-743805e80c4f"
        workspace_id = "4d1f11cc-9410-462f-81d4-a4f75f984c9d"
        
        print("Creating new job...")
        job = queue_service.enqueue_job(
            document_id=document_id,
            workspace_id=workspace_id,
            job_type=JobType.DOCUMENT_PROCESSING
        )
        
        print(f"Created job: {job.id}")
        
        # Get the job for processing
        job = queue_service.get_next_job()
        if job:
            print(f"Processing job: {job.id}")
            
            # Create worker and process the job
            worker = DocumentWorker()
            await worker._process_job(job)
            print("Job processing completed!")
        else:
            print("Failed to get job for processing")
            
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    asyncio.run(create_and_process())