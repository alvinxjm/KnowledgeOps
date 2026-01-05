import React, { useState } from 'react';
import { Document } from '@/types';
import { documentService } from '@/services/documentService';
import { 
  DocumentIcon, 
  TrashIcon,
  CalendarIcon,
  DocumentTextIcon
} from '@heroicons/react/24/outline';

interface DocumentListProps {
  documents: Document[];
  onDocumentDeleted: () => void;
}

export default function DocumentList({ documents, onDocumentDeleted }: DocumentListProps) {
  const [deletingIds, setDeletingIds] = useState<Set<string>>(new Set());
  const [error, setError] = useState('');

  const handleDelete = async (document: Document) => {
    if (!window.confirm(`Are you sure you want to delete "${document.original_filename}"?`)) {
      return;
    }

    setDeletingIds(prev => new Set(prev).add(document.id));
    setError('');

    try {
      await documentService.deleteDocument(document.id);
      onDocumentDeleted();
    } catch (error: any) {
      setError(error.message || 'Failed to delete document');
    } finally {
      setDeletingIds(prev => {
        const newSet = new Set(prev);
        newSet.delete(document.id);
        return newSet;
      });
    }
  };

  const formatFileSize = (bytes: number): string => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
  };

  const getFileTypeIcon = (fileType: string) => {
    switch (fileType) {
      case 'application/pdf':
        return <DocumentIcon className="h-8 w-8 text-red-500" />;
      case 'application/vnd.openxmlformats-officedocument.wordprocessingml.document':
        return <DocumentTextIcon className="h-8 w-8 text-blue-500" />;
      case 'text/html':
        return <DocumentIcon className="h-8 w-8 text-orange-500" />;
      default:
        return <DocumentIcon className="h-8 w-8 text-gray-500" />;
    }
  };

  const getFileTypeLabel = (fileType: string) => {
    switch (fileType) {
      case 'application/pdf':
        return 'PDF';
      case 'application/vnd.openxmlformats-officedocument.wordprocessingml.document':
        return 'DOCX';
      case 'text/html':
        return 'HTML';
      default:
        return 'Unknown';
    }
  };

  if (documents.length === 0) {
    return (
      <div className="text-center py-12">
        <DocumentIcon className="mx-auto h-12 w-12 text-gray-400" />
        <h3 className="mt-2 text-sm font-medium text-gray-900">No documents</h3>
        <p className="mt-1 text-sm text-gray-500">
          Upload your first document to get started.
        </p>
      </div>
    );
  }

  return (
    <div className="bg-white border border-gray-200 rounded-lg">
      {error && (
        <div className="p-4 bg-red-50 border-b border-red-200">
          <p className="text-red-800">{error}</p>
        </div>
      )}
      
      <div className="px-4 py-3 border-b border-gray-200">
        <h3 className="text-lg font-medium text-gray-900">
          Documents ({documents.length})
        </h3>
      </div>
      
      <div className="divide-y divide-gray-200">
        {documents.map((document) => (
          <div
            key={document.id}
            className={`p-4 hover:bg-gray-50 transition-colors ${
              deletingIds.has(document.id) ? 'opacity-50' : ''
            }`}
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center space-x-4 flex-1 min-w-0">
                {getFileTypeIcon(document.file_type)}
                
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-medium text-gray-900 truncate">
                    {document.original_filename}
                  </p>
                  <div className="flex items-center space-x-4 mt-1">
                    <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-gray-100 text-gray-800">
                      {getFileTypeLabel(document.file_type)}
                    </span>
                    <span className="text-xs text-gray-500">
                      {formatFileSize(document.file_size)}
                    </span>
                    <div className="flex items-center text-xs text-gray-500">
                      <CalendarIcon className="h-4 w-4 mr-1" />
                      {new Date(document.created_at).toLocaleDateString()}
                    </div>
                  </div>
                </div>
              </div>
              
              <div className="flex items-center space-x-2">
                <button
                  onClick={() => handleDelete(document)}
                  disabled={deletingIds.has(document.id)}
                  className="p-2 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded-lg transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                  title="Delete document"
                >
                  {deletingIds.has(document.id) ? (
                    <div className="animate-spin rounded-full h-5 w-5 border-b-2 border-red-600"></div>
                  ) : (
                    <TrashIcon className="h-5 w-5" />
                  )}
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}