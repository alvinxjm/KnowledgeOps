import React, { useState, useEffect } from 'react';
import { Citation } from '@/types';
import LazyResource from './LazyResource';
import { 
  XMarkIcon, 
  DocumentIcon, 
  ExclamationTriangleIcon,
  ArrowTopRightOnSquareIcon 
} from '@heroicons/react/24/outline';

interface DocumentHighlighterProps {
  citation: Citation | null;
  onClose: () => void;
  className?: string;
}

export default function DocumentHighlighter({ 
  citation, 
  onClose, 
  className = '' 
}: DocumentHighlighterProps) {
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [documentContent, setDocumentContent] = useState<string | null>(null);
  const [resourceLoadCount, setResourceLoadCount] = useState(0);
  const [resourceErrorCount, setResourceErrorCount] = useState(0);

  // Reset state when citation changes
  useEffect(() => {
    if (citation) {
      setIsLoading(true);
      setError(null);
      setDocumentContent(null);
      setResourceLoadCount(0);
      setResourceErrorCount(0);
      
      // Simulate loading document content
      // In a real implementation, this would fetch the document content
      // and highlight the relevant section
      setTimeout(() => {
        setIsLoading(false);
        // For now, we'll show a placeholder message
        setDocumentContent(`Document content for ${citation.filename} would be displayed here with highlighting around the relevant section.`);
      }, 1000);
    }
  }, [citation]);

  const handleResourceLoad = () => {
    setResourceLoadCount(prev => prev + 1);
  };

  const handleResourceError = (error: Error) => {
    setResourceErrorCount(prev => prev + 1);
    console.warn('Resource loading error:', error.message);
  };

  if (!citation) return null;

  const formatCitationInfo = () => {
    const parts = [];
    parts.push(citation.filename);
    
    if (citation.page_number) {
      parts.push(`Page ${citation.page_number}`);
    }
    
    if (citation.section_path) {
      parts.push(citation.section_path);
    }
    
    return parts.join(' • ');
  };

  return (
    <div className={`fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4 ${className}`}>
      <div className="bg-white rounded-lg shadow-xl max-w-4xl w-full max-h-[90vh] flex flex-col">
        {/* Header */}
        <div className="flex items-center justify-between p-4 border-b border-gray-200">
          <div className="flex items-center space-x-3">
            <DocumentIcon className="w-6 h-6 text-blue-600" />
            <div>
              <h3 className="text-lg font-semibold text-gray-900">
                Document Source
              </h3>
              <p className="text-sm text-gray-600">
                {formatCitationInfo()}
              </p>
            </div>
          </div>
          
          <div className="flex items-center space-x-2">
            {/* Future: Add external link button for full document view */}
            <button
              className="p-2 text-gray-400 hover:text-gray-600 rounded-lg hover:bg-gray-100 transition-colors"
              title="Open full document (coming soon)"
              disabled
            >
              <ArrowTopRightOnSquareIcon className="w-5 h-5" />
            </button>
            
            <button
              onClick={onClose}
              className="p-2 text-gray-400 hover:text-gray-600 rounded-lg hover:bg-gray-100 transition-colors"
              aria-label="Close document viewer"
            >
              <XMarkIcon className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-auto p-4">
          {isLoading && (
            <div className="flex items-center justify-center h-64">
              <div className="text-center">
                <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600 mx-auto mb-4"></div>
                <p className="text-gray-600">Loading document content...</p>
              </div>
            </div>
          )}

          {error && (
            <div className="flex items-center justify-center h-64">
              <div className="text-center">
                <ExclamationTriangleIcon className="w-12 h-12 text-red-500 mx-auto mb-4" />
                <h4 className="text-lg font-medium text-gray-900 mb-2">
                  Unable to load document
                </h4>
                <p className="text-gray-600 mb-4">{error}</p>
                <button
                  onClick={() => {
                    setError(null);
                    setIsLoading(true);
                    // Retry loading logic would go here
                  }}
                  className="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors"
                >
                  Try Again
                </button>
              </div>
            </div>
          )}

          {documentContent && !isLoading && !error && (
            <div className="prose max-w-none">
              {/* Resource Preview Section */}
              <div className="mb-6">
                <h4 className="text-lg font-medium text-gray-900 mb-4">Resource Preview</h4>
                <LazyResource
                  citation={citation}
                  className="mb-4"
                  onLoad={handleResourceLoad}
                  onError={handleResourceError}
                />
                
                {/* Resource Loading Stats (for development) */}
                {(resourceLoadCount > 0 || resourceErrorCount > 0) && (
                  <div className="text-xs text-gray-500 mb-4">
                    Resources: {resourceLoadCount} loaded, {resourceErrorCount} failed
                  </div>
                )}
              </div>

              {/* Placeholder for document content */}
              <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-4 mb-4">
                <h4 className="text-sm font-medium text-yellow-800 mb-2">
                  🚧 Feature in Development
                </h4>
                <p className="text-sm text-yellow-700">
                  Document highlighting and full content viewing is coming soon. 
                  For now, you can see the citation information and resource preview above.
                </p>
              </div>
              
              <div className="bg-gray-50 border border-gray-200 rounded-lg p-4">
                <h5 className="font-medium text-gray-900 mb-2">Citation Details:</h5>
                <dl className="space-y-2 text-sm">
                  <div>
                    <dt className="font-medium text-gray-700">File:</dt>
                    <dd className="text-gray-600">{citation.filename}</dd>
                  </div>
                  
                  {citation.file_type && (
                    <div>
                      <dt className="font-medium text-gray-700">Type:</dt>
                      <dd className="text-gray-600">{citation.file_type.toUpperCase()}</dd>
                    </div>
                  )}
                  
                  {citation.page_number && (
                    <div>
                      <dt className="font-medium text-gray-700">Page:</dt>
                      <dd className="text-gray-600">{citation.page_number}</dd>
                    </div>
                  )}
                  
                  {citation.section_path && (
                    <div>
                      <dt className="font-medium text-gray-700">Section:</dt>
                      <dd className="text-gray-600">{citation.section_path}</dd>
                    </div>
                  )}
                  
                  {citation.formatted && (
                    <div>
                      <dt className="font-medium text-gray-700">Context:</dt>
                      <dd className="text-gray-600 italic">"{citation.formatted}"</dd>
                    </div>
                  )}
                </dl>
              </div>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="border-t border-gray-200 p-4">
          <div className="flex justify-end">
            <button
              onClick={onClose}
              className="px-4 py-2 bg-gray-100 text-gray-700 rounded-lg hover:bg-gray-200 transition-colors"
            >
              Close
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}