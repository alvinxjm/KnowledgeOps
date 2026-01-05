import React from 'react';
import { DocumentPlusIcon, InformationCircleIcon } from '@heroicons/react/24/outline';

interface EmptyWorkspaceGuideProps {
  workspaceName?: string;
  onUploadClick?: () => void;
  className?: string;
}

export default function EmptyWorkspaceGuide({ 
  workspaceName, 
  onUploadClick,
  className = ''
}: EmptyWorkspaceGuideProps) {
  return (
    <div className={`text-center max-w-md mx-auto ${className}`}>
      <DocumentPlusIcon className="mx-auto h-12 w-12 text-gray-400 mb-4" />
      
      <h3 className="text-lg font-medium text-gray-900 mb-2">
        No documents in workspace
      </h3>
      
      <p className="text-sm text-gray-600 mb-4">
        {workspaceName ? `"${workspaceName}"` : 'This workspace'} doesn't have any documents yet. 
        Upload some documents to start chatting with your content.
      </p>
      
      <div className="bg-blue-50 border border-blue-200 rounded-md p-4 mb-4">
        <div className="flex items-start">
          <InformationCircleIcon className="w-5 h-5 text-blue-500 mr-2 mt-0.5 flex-shrink-0" />
          <div className="text-left">
            <h4 className="text-sm font-medium text-blue-900 mb-1">
              Supported file types:
            </h4>
            <ul className="text-sm text-blue-800 space-y-1">
              <li>• PDF documents (.pdf)</li>
              <li>• Word documents (.docx)</li>
              <li>• HTML files (.html)</li>
            </ul>
          </div>
        </div>
      </div>
      
      {onUploadClick && (
        <button
          onClick={onUploadClick}
          className="inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
        >
          <DocumentPlusIcon className="w-4 h-4 mr-2" />
          Upload Documents
        </button>
      )}
      
      <div className="mt-4 text-xs text-gray-500">
        <p>
          Once you upload documents, you'll be able to ask questions and get AI-powered responses 
          with citations from your content.
        </p>
      </div>
    </div>
  );
}