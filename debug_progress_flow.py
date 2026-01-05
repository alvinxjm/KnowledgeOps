#!/usr/bin/env python3
"""
Debug script to trace the complete progress tracking flow.
"""

import asyncio
import aiohttp
import json
import time
import tempfile
import os
import sys

# Test configuration
API_BASE = "http://localhost:8000"
TEST_USERNAME = "admin"
TEST_PASSWORD = "admin"

class ProgressFlowDebugger:
    def __init__(self):
        self.session = None
        self.token = None
        self.workspace_id = None
    
    async def __aenter__(self):
        self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
    
    async def login(self):
        """Login and get access token."""
        print("🔐 Logging in...")
        
        login_data = {"username": TEST_USERNAME, "password": TEST_PASSWORD}
        async with self.session.post(f"{API_BASE}/auth/login", json=login_data) as resp:
            if resp.status != 200:
                text = await resp.text()
                raise Exception(f"Login failed: {resp.status} - {text}")
            
            data = await resp.json()
            self.token = data["access_token"]
            print(f"✅ Login successful")
    
    async def get_workspace(self):
        """Get existing workspace."""
        headers = {"Authorization": f"Bearer {self.token}"}
        
        async with self.session.get(f"{API_BASE}/workspaces", headers=headers) as resp:
            workspaces = await resp.json()
            if workspaces:
                self.workspace_id = workspaces[0]["id"]
                print(f"✅ Using workspace: {workspaces[0]['name']}")
            else:
                # Create workspace
                workspace_data = {"name": "Debug Progress Flow"}
                async with self.session.post(f"{API_BASE}/workspaces", json=workspace_data, headers=headers) as resp:
                    workspace = await resp.json()
                    self.workspace_id = workspace["id"]
                    print(f"✅ Created workspace: {workspace['name']}")
    
    async def check_backend_database(self):
        """Check backend database state directly."""
        print("🔍 Checking backend database state...")
        
        # This would require direct database access, but let's check via API
        headers = {"Authorization": f"Bearer {self.token}"}
        
        # Check if there are any pending jobs
        try:
            async with self.session.get(f"{API_BASE}/worker/status", headers=headers) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    print(f"📊 Worker status: {data}")
                else:
                    print(f"⚠️ Could not get worker status: {resp.status}")
        except Exception as e:
            print(f"⚠️ Worker status check failed: {e}")
    
    async def upload_and_trace_progress(self):
        """Upload document and trace every step of progress tracking."""
        print("📤 Starting upload and progress trace...")
        
        # Create test file
        timestamp = int(time.time())
        test_content = f"""<!DOCTYPE html>
<html><head><title>Progress Debug {timestamp}</title></head>
<body><h1>Progress Debug Document</h1><p>Timestamp: {timestamp}</p>
<p>This document is used to debug the progress tracking flow.</p>
<p>It should go through: UPLOADING → PARSING → EMBEDDING → STORING → COMPLETED</p>
</body></html>"""
        
        temp_file = tempfile.NamedTemporaryFile(mode='w', suffix='.html', delete=False)
        temp_file.write(test_content)
        temp_file.close()
        
        headers = {"Authorization": f"Bearer {self.token}"}
        
        try:
            # Step 1: Upload document
            print("\n📤 Step 1: Uploading document...")
            data = aiohttp.FormData()
            data.add_field('workspace_id', self.workspace_id)
            
            with open(temp_file.name, 'rb') as f:
                data.add_field('file', f, filename=os.path.basename(temp_file.name))
                
                upload_start = time.time()
                async with self.session.post(f"{API_BASE}/documents/upload", data=data, headers=headers) as resp:
                    upload_time = time.time() - upload_start
                    
                    if resp.status != 200:
                        text = await resp.text()
                        print(f"❌ Upload failed: {resp.status} - {text}")
                        return
                    
                    result = await resp.json()
                    job_id = result['progress_id']  # This is actually the job ID
                    document_id = result['document']['id']
                    
                    print(f"✅ Upload successful in {upload_time:.2f}s")
                    print(f"   Document ID: {document_id}")
                    print(f"   Job ID (progress_id): {job_id}")
            
            # Step 2: Immediately check progress
            print(f"\n📊 Step 2: Checking initial progress...")
            async with self.session.get(f"{API_BASE}/progress/job/{job_id}", headers=headers) as resp:
                if resp.status == 200:
                    progress_data = await resp.json()
                    print(f"✅ Initial progress found:")
                    print(f"   Progress ID: {progress_data.get('id')}")
                    print(f"   Job ID: {progress_data.get('job_id')}")
                    print(f"   State: {progress_data.get('current_state')}")
                    print(f"   Percentage: {progress_data.get('progress_percentage')}%")
                elif resp.status == 404:
                    print(f"⚠️ Progress not found immediately after upload (404)")
                    # Wait a bit and try again
                    await asyncio.sleep(1)
                    async with self.session.get(f"{API_BASE}/progress/job/{job_id}", headers=headers) as resp2:
                        if resp2.status == 200:
                            progress_data = await resp2.json()
                            print(f"✅ Progress found after 1s delay:")
                            print(f"   State: {progress_data.get('current_state')}")
                        else:
                            print(f"❌ Still no progress after delay: {resp2.status}")
                            return
                else:
                    text = await resp.text()
                    print(f"❌ Progress check failed: {resp.status} - {text}")
                    return
            
            # Step 3: Monitor progress with detailed logging
            print(f"\n📊 Step 3: Monitoring progress with detailed logging...")
            start_time = time.time()
            last_state = None
            last_percentage = None
            state_changes = []
            request_count = 0
            max_requests = 60  # 2 minutes at 2-second intervals
            
            while request_count < max_requests:
                request_count += 1
                request_start = time.time()
                
                try:
                    async with self.session.get(f"{API_BASE}/progress/job/{job_id}", headers=headers, timeout=10) as resp:
                        request_time = time.time() - request_start
                        elapsed = time.time() - start_time
                        
                        if resp.status == 404:
                            print(f"   [{elapsed:.1f}s] Request #{request_count}: Progress not found (404)")
                            print(f"      This might mean the job completed and progress was cleaned up")
                            break
                        elif resp.status == 429:
                            print(f"   [{elapsed:.1f}s] Request #{request_count}: Rate limited (429)")
                            retry_after = resp.headers.get('Retry-After', '60')
                            await asyncio.sleep(int(retry_after))
                            continue
                        elif resp.status != 200:
                            text = await resp.text()
                            print(f"   [{elapsed:.1f}s] Request #{request_count}: Error {resp.status} - {text}")
                            break
                        
                        progress_data = await resp.json()
                        current_state = progress_data.get('current_state')
                        current_percentage = progress_data.get('progress_percentage', 0)
                        
                        # Log state changes
                        if current_state != last_state or current_percentage != last_percentage:
                            state_changes.append({
                                'time': elapsed,
                                'state': current_state,
                                'percentage': current_percentage,
                                'request': request_count
                            })
                            
                            print(f"   [{elapsed:.1f}s] Request #{request_count}: {current_state} ({current_percentage}%)")
                            print(f"      Request took {request_time:.3f}s")
                            
                            last_state = current_state
                            last_percentage = current_percentage
                        
                        # Check if completed
                        if current_state in ['COMPLETED', 'FAILED']:
                            print(f"   [{elapsed:.1f}s] Processing finished: {current_state}")
                            if current_state == 'FAILED':
                                details = progress_data.get('details', {})
                                error = details.get('error', 'Unknown error')
                                print(f"      Error: {error}")
                            break
                
                except asyncio.TimeoutError:
                    elapsed = time.time() - start_time
                    print(f"   [{elapsed:.1f}s] Request #{request_count}: Timeout after 10s")
                    break
                except Exception as e:
                    elapsed = time.time() - start_time
                    print(f"   [{elapsed:.1f}s] Request #{request_count}: Exception - {e}")
                    break
                
                await asyncio.sleep(2)  # 2-second polling interval
            
            # Step 4: Check final document state
            print(f"\n📄 Step 4: Checking final document state...")
            async with self.session.get(f"{API_BASE}/documents/workspace/{self.workspace_id}", headers=headers) as resp:
                if resp.status == 200:
                    documents = await resp.json()
                    print(f"✅ Found {len(documents)} documents in workspace:")
                    for doc in documents:
                        if doc['id'] == document_id:
                            print(f"   🎯 Our document: {doc['filename']} (status: {doc['processing_status']})")
                        else:
                            print(f"   📄 Other: {doc['filename']} (status: {doc['processing_status']})")
                else:
                    print(f"❌ Could not get documents: {resp.status}")
            
            # Step 5: Summary
            print(f"\n📋 Step 5: Progress Flow Summary")
            print(f"   Total monitoring time: {time.time() - start_time:.1f}s")
            print(f"   Total requests made: {request_count}")
            print(f"   State changes observed: {len(state_changes)}")
            
            if state_changes:
                print(f"   Progress timeline:")
                for i, change in enumerate(state_changes):
                    duration = ""
                    if i > 0:
                        prev_time = state_changes[i-1]['time']
                        duration = f" (after {change['time'] - prev_time:.1f}s)"
                    print(f"      {change['time']:.1f}s: {change['state']} ({change['percentage']}%){duration}")
            else:
                print(f"   ⚠️ No state changes observed - this indicates a problem!")
        
        finally:
            os.unlink(temp_file.name)
            print(f"🗑️ Cleaned up test file")
    
    async def run_debug(self):
        """Run complete progress flow debugging."""
        try:
            await self.login()
            await self.get_workspace()
            await self.check_backend_database()
            await self.upload_and_trace_progress()
        except Exception as e:
            print(f"❌ Debug failed: {e}")
            import traceback
            traceback.print_exc()

async def main():
    print("🔍 Progress Flow Debugger")
    print("This will trace the complete progress tracking flow to identify disconnects")
    print("=" * 80)
    
    async with ProgressFlowDebugger() as debugger:
        await debugger.run_debug()
    
    print("=" * 80)
    print("✅ Debug completed!")

if __name__ == "__main__":
    asyncio.run(main())