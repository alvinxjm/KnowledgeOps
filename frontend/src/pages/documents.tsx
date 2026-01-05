import React, { useState, useEffect } from 'react';
import Layout from '@/components/Layout';
import ProtectedRoute from '@/components/ProtectedRoute';
import DocumentUpload from '@/components/DocumentUpload';
import DocumentList from '@/components/DocumentList';
import ProgressTracker from '@/components/ProgressTracker';
import { useWorkspace } from '@/hooks/useWorkspace';
import { documentService } from '@/services/documentService';
import { Document, ProgressInfo, ProcessingState } from '@/types';

interface ProgressItem {
  progressId: string;
  filename: string;
  progress: ProgressInfo | null;
}

export default function Documents() {
  const [documents, setDocuments] = useState<Document[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');
  const [progressItems, setProgressItems] = useState<ProgressItem[]>([]);
  const [isRefreshing, setIsRefreshing] = useState(false);
  
  const { currentWorkspace } = useWorkspace();

  const fetchDocuments = async (showRefreshing = false) => {
    if (!currentWorkspace) {
      setDocuments([]);
      setIsLoading(false);
      return;
    }

    try {
      if (showRefreshing) setIsRefreshing(true);
      if (!showRefreshing) setIsLoading(true);
      setError('');
      const response = await documentService.getDocuments(currentWorkspace.id);
      if (response.data) {
        setDocuments(response.data);
      }
    } catch (error: any) {
      setError(error.message || 'Failed to fetch documents');
    } finally {
      setIsLoading(false);
      setIsRefreshing(false);
    }
  };

  useEffect(() => {
    fetchDocuments();
  }, [currentWorkspace]);

  // Auto-refresh document list every 30 seconds if there are active progress items
  useEffect(() => {
    if (progressItems.length === 0) return;
    
    const interval = setInterval(() => {
      console.log('Auto-refreshing document list due to active progress items');
      fetchDocuments(true);
    }, 30000); // Increased to 30 seconds to reduce frequency further
    
    return () => clearInterval(interval);
  }, [progressItems.length, currentWorkspace]);

  // Simple completion detection - remove progress when document appears
  useEffect(() => {
    if (progressItems.length === 0 || documents.length === 0) return;
    
    // Find progress items whose documents are now completed
    const completedProgressIds: string[] = [];
    
    progressItems.forEach(progressItem => {
      const matchingDoc = documents.find(doc => 
        doc.original_filename === progressItem.filename && 
        doc.processing_status === 'COMPLETED'
      );
      
      if (matchingDoc) {
        console.log(`✅ Document ${progressItem.filename} completed - will show completion first`);
        completedProgressIds.push(progressItem.progressId);
      }
    });
    
    // Show completion state first, then remove progress tracker
    if (completedProgressIds.length > 0) {
      completedProgressIds.forEach(progressId => {
        // Update progress items to show completion state immediately
        setProgressItems(prev => prev.map(item => 
          item.progressId === progressId 
            ? { 
                ...item, 
                progress: item.progress ? {
                  ...item.progress,
                  current_state: 'COMPLETED' as ProcessingState,
                  progress_percentage: 100
                } : {
                  id: progressId,
                  job_id: progressId,
                  current_state: 'COMPLETED' as ProcessingState,
                  progress_percentage: 100,
                  created_at: new Date().toISOString(),
                  updated_at: new Date().toISOString()
                }
              }
            : item
        ));
      });
      
      // Remove progress tracker after showing completion
      setTimeout(() => {
        completedProgressIds.forEach(progressId => {
          handleRemoveProgress(progressId);
        });
      }, 3000); // 3 second delay to show completion state
    }
  }, [documents, progressItems]);

  const handleUploadStart = (progressId: string, filename: string) => {
    console.log('📤 Upload started:', { progressId, filename });
    setProgressItems(prev => [...prev, {
      progressId,
      filename,
      progress: null
    }]);
  };

  const handleUploadComplete = () => {
    // Add a small delay before refreshing to let progress tracker show completion first
    setTimeout(() => {
      fetchDocuments(true);
    }, 1000); // 1 second delay
  };

  const handleProgressComplete = (progressId: string) => {
    // Refresh documents when processing completes
    fetchDocuments(true);
    
    // Remove the progress item after a short delay to show completion
    setTimeout(() => {
      handleRemoveProgress(progressId);
    }, 3000); // Increased to 3 seconds to show completion state
  };

  const handleRemoveProgress = (progressId: string) => {
    setProgressItems(prev => prev.filter(p => p.progressId !== progressId));
  };

  const handleManualRefresh = () => {
    fetchDocuments(true);
  };

  if (isLoading) {
    return (
      <Layout title="Documents - KnowledgeOps in a Box">
        <ProtectedRoute>
          <div className="container mx-auto px-4 py-8">
            <div className="flex items-center justify-center min-h-64">
              <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600"></div>
            </div>
          </div>
        </ProtectedRoute>
      </Layout>
    );
  }

  return (
    <Layout title="Documents - KnowledgeOps in a Box">
      <ProtectedRoute>
        <div className="container mx-auto px-4 py-8">
          <div className="mb-8">
            <h1 className="text-3xl font-bold text-gray-900">Documents</h1>
            <p className="mt-2 text-gray-600">
              Upload and manage your documents for processing and chat.
            </p>
            {currentWorkspace && (
              <p className="mt-1 text-sm text-blue-600">
                Current workspace: <span className="font-medium">{currentWorkspace.name}</span>
              </p>
            )}
          </div>

          {error && (
            <div className="mb-6 bg-red-50 border border-red-200 rounded-lg p-4">
              <p className="text-red-800">{error}</p>
            </div>
          )}

          <div className="space-y-8">
            {/* Document Upload */}
            <div>
              <h2 className="text-xl font-semibold text-gray-900 mb-4">Upload Documents</h2>
              <DocumentUpload
                onUploadStart={handleUploadStart}
                onUploadComplete={handleUploadComplete}
              />
            </div>

            {/* Progress Tracking */}
            {progressItems.length > 0 && (
              <ProgressTracker
                progressItems={progressItems}
                onProgressComplete={handleProgressComplete}
                onRemoveProgress={handleRemoveProgress}
              />
            )}

            {/* Document List */}
            <div>
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-xl font-semibold text-gray-900">Your Documents</h2>
                <button
                  onClick={handleManualRefresh}
                  disabled={isRefreshing}
                  className="inline-flex items-center px-3 py-2 border border-gray-300 shadow-sm text-sm leading-4 font-medium rounded-md text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:opacity-50"
                >
                  {isRefreshing ? (
                    <>
                      <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-gray-600 mr-2"></div>
                      Refreshing...
                    </>
                  ) : (
                    <>
                      <svg className="h-4 w-4 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15" />
                      </svg>
                      Refresh
                    </>
                  )}
                </button>
              </div>
              <DocumentList
                documents={documents}
                onDocumentDeleted={fetchDocuments}
              />
            </div>
          </div>
        </div>
      </ProtectedRoute>
    </Layout>
  );
}