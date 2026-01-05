#!/usr/bin/env python3
"""
Test script to reproduce the progress timing issue with a larger document.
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

async def create_large_test_document():
    """Create a larger test document that should take more time to process."""
    import time
    timestamp = int(time.time() * 1000)  # Use milliseconds for uniqueness
    content = f"""<!DOCTYPE html>
<html>
<head>
    <title>Large Test Document for Progress Debugging - {timestamp}</title>
</head>
<body>
    <h1>Large Test Document - {timestamp}</h1>
    <p>This document is designed to test progress tracking with a larger file that should take longer to process.</p>
    <p>Unique timestamp: {timestamp}</p>
"""
    
    # Add many paragraphs to make it larger
    for i in range(100):
        content += f"""
    <h2>Section {i+1} - Timestamp {timestamp}</h2>
    <p>This is section {i+1} of the test document. It contains multiple paragraphs to increase the document size and processing time. Unique ID: {timestamp}-{i}</p>
    <p>Lorem ipsum dolor sit amet, consectetur adipiscing elit. Sed do eiusmod tempor incididunt ut labore et dolore magna aliqua. Ut enim ad minim veniam, quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat.</p>
    <p>Duis aute irure dolor in reprehenderit in voluptate velit esse cillum dolore eu fugiat nulla pariatur. Excepteur sint occaecat cupidatat non proident, sunt in culpa qui officia deserunt mollit anim id est laborum.</p>
    <p>Sed ut perspiciatis unde omnis iste natus error sit voluptatem accusantium doloremque laudantium, totam rem aperiam, eaque ipsa quae ab illo inventore veritatis et quasi architecto beatae vitae dicta sunt explicabo.</p>
    <ul>
        <li>List item 1 for section {i+1} - {timestamp}</li>
        <li>List item 2 for section {i+1} - {timestamp}</li>
        <li>List item 3 for section {i+1} - {timestamp}</li>
        <li>List item 4 for section {i+1} - {timestamp}</li>
        <li>List item 5 for section {i+1} - {timestamp}</li>
    </ul>
"""
    
    content += """
</body>
</html>"""
    
    return content

async def test_progress_timing():
    """Test progress timing with a larger document."""
    print("🔍 Testing Progress Timing with Large Document")
    print("=" * 60)
    
    # Create large test document
    print("📝 Creating large test document...")
    test_content = await create_large_test_document()
    print(f"   Document size: {len(test_content)} characters")
    
    temp_file = tempfile.NamedTemporaryFile(mode='w', suffix='.html', delete=False)
    temp_file.write(test_content)
    temp_file.close()
    
    async with aiohttp.ClientSession() as session:
        try:
            # Login
            print("🔐 Logging in...")
            login_data = {"username": TEST_USERNAME, "password": TEST_PASSWORD}
            async with session.post(f"{API_BASE}/auth/login", json=login_data) as resp:
                if resp.status != 200:
                    print(f"❌ Login failed: {resp.status}")
                    return
                data = await resp.json()
                token = data["access_token"]
                print("✅ Login successful")
            
            headers = {"Authorization": f"Bearer {token}"}
            
            # Get workspace
            async with session.get(f"{API_BASE}/workspaces", headers=headers) as resp:
                workspaces = await resp.json()
                workspace_id = workspaces[0]["id"]
                print(f"✅ Using workspace: {workspaces[0]['name']}")
            
            # Upload document
            print("📤 Uploading large document...")
            data = aiohttp.FormData()
            data.add_field('workspace_id', workspace_id)
            
            with open(temp_file.name, 'rb') as f:
                data.add_field('file', f, filename=os.path.basename(temp_file.name))
                
                upload_start = time.time()
                async with session.post(f"{API_BASE}/documents/upload", data=data, headers=headers) as resp:
                    upload_time = time.time() - upload_start
                    
                    if resp.status != 200:
                        text = await resp.text()
                        print(f"❌ Upload failed: {resp.status} - {text}")
                        return
                    
                    result = await resp.json()
                    job_id = result['progress_id']
                    document_id = result['document']['id']
                    
                    print(f"✅ Upload successful in {upload_time:.2f}s")
                    print(f"   Job ID: {job_id}")
            
            # Monitor progress with high frequency polling
            print("📊 Monitoring progress with high-frequency polling (0.5s intervals)...")
            start_time = time.time()
            last_state = None
            last_percentage = None
            state_changes = []
            request_count = 0
            max_requests = 240  # 2 minutes at 0.5-second intervals
            
            while request_count < max_requests:
                request_count += 1
                request_start = time.time()
                
                try:
                    async with session.get(f"{API_BASE}/progress/job/{job_id}", headers=headers, timeout=5) as resp:
                        request_time = time.time() - request_start
                        elapsed = time.time() - start_time
                        
                        if resp.status == 404:
                            print(f"   [{elapsed:.1f}s] Request #{request_count}: Progress not found (404)")
                            break
                        elif resp.status == 429:
                            print(f"   [{elapsed:.1f}s] Request #{request_count}: Rate limited (429)")
                            await asyncio.sleep(2)
                            continue
                        elif resp.status != 200:
                            text = await resp.text()
                            print(f"   [{elapsed:.1f}s] Request #{request_count}: Error {resp.status} - {text}")
                            break
                        
                        progress_data = await resp.json()
                        current_state = progress_data.get('current_state')
                        current_percentage = progress_data.get('progress_percentage', 0)
                        
                        # Log ALL requests to see timing
                        if current_state != last_state or current_percentage != last_percentage:
                            state_changes.append({
                                'time': elapsed,
                                'state': current_state,
                                'percentage': current_percentage,
                                'request': request_count
                            })
                            
                            print(f"   [{elapsed:.1f}s] Request #{request_count}: {current_state} ({current_percentage}%)")
                            
                            last_state = current_state
                            last_percentage = current_percentage
                        else:
                            # Show every 10th request even if no change
                            if request_count % 10 == 0:
                                print(f"   [{elapsed:.1f}s] Request #{request_count}: {current_state} ({current_percentage}%) [no change]")
                        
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
                    print(f"   [{elapsed:.1f}s] Request #{request_count}: Timeout after 5s")
                    break
                except Exception as e:
                    elapsed = time.time() - start_time
                    print(f"   [{elapsed:.1f}s] Request #{request_count}: Exception - {e}")
                    break
                
                await asyncio.sleep(0.5)  # 0.5-second polling interval
            
            # Summary
            print(f"\n📋 Progress Timing Summary")
            print(f"   Total monitoring time: {time.time() - start_time:.1f}s")
            print(f"   Total requests made: {request_count}")
            print(f"   State changes observed: {len(state_changes)}")
            
            if state_changes:
                print(f"   Detailed timeline:")
                for i, change in enumerate(state_changes):
                    duration = ""
                    if i > 0:
                        prev_time = state_changes[i-1]['time']
                        duration = f" (after {change['time'] - prev_time:.1f}s)"
                    print(f"      {change['time']:.1f}s: {change['state']} ({change['percentage']}%){duration}")
                
                # Analyze gaps
                print(f"\n   Gap Analysis:")
                for i in range(1, len(state_changes)):
                    gap = state_changes[i]['time'] - state_changes[i-1]['time']
                    if gap > 1.0:  # Gaps longer than 1 second
                        print(f"      ⚠️ Long gap: {gap:.1f}s between {state_changes[i-1]['state']} and {state_changes[i]['state']}")
            else:
                print(f"   ⚠️ No state changes observed!")
        
        finally:
            os.unlink(temp_file.name)
            print(f"🗑️ Cleaned up test file")

if __name__ == "__main__":
    asyncio.run(test_progress_timing())