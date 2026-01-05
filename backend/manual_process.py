#!/usr/bin/env python3
"""
Manually process a single document job to debug the issue.
"""

import sys
import asyncio
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from models.base import SessionLocal
from services.queue_service import QueueService, JobStatus
from services.document_worker import DocumentWorker

async def manual_process():
    """Manually process a single job."""
    db = SessionLocal()
    try:
        queue_service = QueueService(db)
        
        # Check queue stats
        stats = queue_service.get_queue_stats()
        print("Queue stats:", stats)
        
        # Get next job
        job = queue_service.get_next_job()
        if job:
            print(f"Found job: {job.id}")
            print(f"Document ID: {job.document_id}")
            print(f"Status: {job.status}")
            
            # Create worker and process the job
            worker = DocumentWorker()
            print("Processing job...")
            await worker._process_job(job)
            print("Job processing completed!")
        else:
            print("No jobs found to process")
            
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    asyncio.run(manual_process())