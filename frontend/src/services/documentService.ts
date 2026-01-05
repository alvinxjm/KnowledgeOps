/**
 * Document service for API calls
 */

import { apiClient } from './api';
import { Document, ProgressInfo, ApiResponse } from '@/types';

class DocumentService {
  async getDocuments(workspaceId: string): Promise<ApiResponse<Document[]>> {
    try {
      return await apiClient.get<Document[]>(`/documents/workspace/${workspaceId}`);
    } catch (error) {
      console.error('Get documents error:', error);
      throw error;
    }
  }

  async uploadDocument(workspaceId: string, file: File): Promise<ApiResponse<{ progress_id: string }>> {
    try {
      const formData = new FormData();
      formData.append('file', file);
      formData.append('workspace_id', workspaceId);

      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 120000); // 2 minute timeout for uploads

      const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/documents/upload`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${localStorage.getItem('access_token')}`,
        },
        body: formData,
        signal: controller.signal,
      });

      clearTimeout(timeoutId);

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({ detail: 'Upload failed' }));
        
        // Handle specific error cases
        if (response.status === 401) {
          throw new Error('Authentication expired. Please log in again.');
        } else if (response.status === 429) {
          throw new Error('Too many requests. Please wait a moment and try again.');
        } else if (response.status === 413) {
          throw new Error('File too large. Please choose a smaller file.');
        } else if (response.status >= 500) {
          throw new Error('Server error. Please try again later.');
        }
        
        throw new Error(errorData.detail || `Upload failed (${response.status})`);
      }

      const data = await response.json();
      return { data };
    } catch (error: any) {
      console.error('Upload document error:', error);
      
      // Handle network errors specifically
      if (error.name === 'AbortError') {
        throw new Error('Upload timed out. Please try again with a smaller file.');
      } else if (error.message?.includes('fetch')) {
        throw new Error('Network error. Please check your connection and try again.');
      }
      
      throw error;
    }
  }

  async deleteDocument(documentId: string): Promise<ApiResponse<void>> {
    try {
      return await apiClient.delete<void>(`/documents/${documentId}`);
    } catch (error) {
      console.error('Delete document error:', error);
      throw error;
    }
  }

  async getProgress(progressId: string): Promise<ApiResponse<ProgressInfo>> {
    try {
      // Use the job-specific endpoint since progressId is actually a job ID
      return await apiClient.get<ProgressInfo>(`/progress/job/${progressId}`);
    } catch (error: any) {
      console.error('Get progress error:', error);
      
      // Handle specific error cases
      if (error.response?.status === 429) {
        const retryAfter = error.response.headers['retry-after'] || '60';
        throw new Error(`Rate limit exceeded. Retry after ${retryAfter} seconds.`);
      } else if (error.response?.status === 404) {
        // Progress not found - this is a real error, don't assume completion
        throw new Error('Progress information not found. The job may have been cleaned up.');
      } else if (error.response?.status === 401) {
        throw new Error('Authentication expired. Please refresh the page and log in again.');
      } else if (!error.response) {
        throw new Error('Network error. Please check your connection.');
      }
      
      throw error;
    }
  }

  // Server-Sent Events for real-time progress
  createProgressStream(progressId: string): EventSource {
    const token = localStorage.getItem('access_token');
    // Use the job-specific endpoint since progressId is actually a job ID
    const url = `${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/progress/job/${progressId}/stream`;
    
    console.log('Creating progress stream:', {
      progressId,
      url,
      hasToken: !!token,
      tokenLength: token?.length
    });
    
    // EventSource doesn't support custom headers, so we pass the token as a query parameter
    const eventSource = new EventSource(`${url}?token=${token}`);
    
    // Add debug logging
    eventSource.addEventListener('open', () => {
      console.log('EventSource connection opened for progress:', progressId);
    });
    
    eventSource.addEventListener('error', (error) => {
      console.error('EventSource error for progress:', progressId, error);
    });
    
    eventSource.addEventListener('message', (event) => {
      console.log('EventSource message for progress:', progressId, event.data);
    });
    
    return eventSource;
  }
}

export const documentService = new DocumentService();