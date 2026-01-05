import React, { useState, useEffect, useRef } from 'react';
import { Citation } from '@/types';
import LazyImage from './LazyImage';
import { 
  DocumentIcon, 
  PhotoIcon, 
  FilmIcon,
  SpeakerWaveIcon,
  DocumentTextIcon,
  ExclamationTriangleIcon,
  ArrowPathIcon
} from '@heroicons/react/24/outline';

interface LazyResourceProps {
  citation: Citation;
  className?: string;
  onLoad?: () => void;
  onError?: (error: Error) => void;
}

interface ResourceState {
  isLoading: boolean;
  hasError: boolean;
  errorMessage?: string;
  retryCount: number;
}

const MAX_RETRIES = 2;
const RETRY_DELAY = 1000;

export default function LazyResource({
  citation,
  className = '',
  onLoad,
  onError
}: LazyResourceProps) {
  const [state, setState] = useState<ResourceState>({
    isLoading: true,
    hasError: false,
    retryCount: 0
  });
  
  const retryTimeoutRef = useRef<NodeJS.Timeout>();

  // Determine resource type from file extension or MIME type
  const getResourceType = (citation: Citation): 'image' | 'video' | 'audio' | 'document' | 'unknown' => {
    const fileType = citation.file_type?.toLowerCase() || '';
    const filename = citation.filename?.toLowerCase() || '';
    
    // Check file type first
    if (fileType.startsWith('image/')) return 'image';
    if (fileType.startsWith('video/')) return 'video';
    if (fileType.startsWith('audio/')) return 'audio';
    
    // Check file extension
    const extension = filename.split('.').pop() || '';
    
    if (['jpg', 'jpeg', 'png', 'gif', 'webp', 'svg', 'bmp'].includes(extension)) {
      return 'image';
    }
    
    if (['mp4', 'webm', 'ogg', 'avi', 'mov'].includes(extension)) {
      return 'video';
    }
    
    if (['mp3', 'wav', 'ogg', 'aac', 'm4a'].includes(extension)) {
      return 'audio';
    }
    
    if (['pdf', 'doc', 'docx', 'txt', 'html', 'md'].includes(extension)) {
      return 'document';
    }
    
    return 'unknown';
  };

  const resourceType = getResourceType(citation);

  // Generate resource URL (this would be implemented based on your backend API)
  const getResourceUrl = (citation: Citation): string | null => {
    // For now, return null since we don't have actual resource URLs
    // In a real implementation, this would construct URLs like:
    // return `/api/documents/${citation.document_id}/preview`;
    return null;
  };

  const resourceUrl = getResourceUrl(citation);

  const handleRetry = () => {
    if (state.retryCount >= MAX_RETRIES) return;
    
    setState(prev => ({
      ...prev,
      isLoading: true,
      hasError: false,
      retryCount: prev.retryCount + 1
    }));

    // Simulate retry delay
    retryTimeoutRef.current = setTimeout(() => {
      // In a real implementation, this would retry the resource loading
      setState(prev => ({
        ...prev,
        isLoading: false,
        hasError: true,
        errorMessage: 'Resource preview not available'
      }));
    }, RETRY_DELAY);
  };

  const handleResourceLoad = () => {
    setState(prev => ({
      ...prev,
      isLoading: false,
      hasError: false
    }));
    onLoad?.();
  };

  const handleResourceError = (error: Error) => {
    setState(prev => ({
      ...prev,
      isLoading: false,
      hasError: true,
      errorMessage: error.message
    }));
    onError?.(error);
  };

  // Cleanup timeout on unmount
  useEffect(() => {
    return () => {
      if (retryTimeoutRef.current) {
        clearTimeout(retryTimeoutRef.current);
      }
    };
  }, []);

  // Simulate loading for demonstration
  useEffect(() => {
    const timer = setTimeout(() => {
      setState(prev => ({
        ...prev,
        isLoading: false,
        hasError: !resourceUrl, // Error if no URL available
        errorMessage: resourceUrl ? undefined : 'Resource preview not available'
      }));
    }, 1000);

    return () => clearTimeout(timer);
  }, [resourceUrl, state.retryCount]);

  const renderResourceIcon = () => {
    switch (resourceType) {
      case 'image':
        return <PhotoIcon className="w-8 h-8" />;
      case 'video':
        return <FilmIcon className="w-8 h-8" />;
      case 'audio':
        return <SpeakerWaveIcon className="w-8 h-8" />;
      case 'document':
        return <DocumentTextIcon className="w-8 h-8" />;
      default:
        return <DocumentIcon className="w-8 h-8" />;
    }
  };

  const renderLoadingState = () => (
    <div className="flex items-center justify-center bg-gray-100 text-gray-500 p-8 rounded-lg">
      <div className="text-center">
        <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-blue-600 mx-auto mb-3"></div>
        <p className="text-sm">Loading {resourceType} preview...</p>
      </div>
    </div>
  );

  const renderErrorState = () => (
    <div className="flex items-center justify-center bg-red-50 text-red-600 p-8 rounded-lg border border-red-200">
      <div className="text-center">
        <ExclamationTriangleIcon className="w-8 h-8 mx-auto mb-3" />
        <p className="text-sm font-medium mb-2">Preview unavailable</p>
        <p className="text-xs text-red-500 mb-3">
          {state.errorMessage || 'Failed to load resource preview'}
        </p>
        
        {state.retryCount < MAX_RETRIES && (
          <button
            onClick={handleRetry}
            className="inline-flex items-center px-3 py-1 text-xs bg-red-100 text-red-700 rounded hover:bg-red-200 transition-colors"
          >
            <ArrowPathIcon className="w-3 h-3 mr-1" />
            Retry ({state.retryCount + 1}/{MAX_RETRIES + 1})
          </button>
        )}
      </div>
    </div>
  );

  const renderResourcePreview = () => {
    if (!resourceUrl) {
      return renderErrorState();
    }

    switch (resourceType) {
      case 'image':
        return (
          <LazyImage
            src={resourceUrl}
            alt={`Preview of ${citation.filename}`}
            className="w-full h-auto rounded-lg"
            onLoad={handleResourceLoad}
            onError={handleResourceError}
          />
        );
      
      case 'video':
        return (
          <video
            src={resourceUrl}
            controls
            className="w-full h-auto rounded-lg"
            onLoadedData={handleResourceLoad}
            onError={() => handleResourceError(new Error('Failed to load video'))}
          >
            Your browser does not support video playback.
          </video>
        );
      
      case 'audio':
        return (
          <div className="bg-gray-50 p-4 rounded-lg">
            <div className="flex items-center mb-3">
              <SpeakerWaveIcon className="w-5 h-5 text-gray-600 mr-2" />
              <span className="text-sm font-medium text-gray-900">{citation.filename}</span>
            </div>
            <audio
              src={resourceUrl}
              controls
              className="w-full"
              onLoadedData={handleResourceLoad}
              onError={() => handleResourceError(new Error('Failed to load audio'))}
            >
              Your browser does not support audio playback.
            </audio>
          </div>
        );
      
      default:
        return (
          <div className="bg-gray-50 p-6 rounded-lg text-center">
            <div className="text-gray-600 mb-2">
              {renderResourceIcon()}
            </div>
            <p className="text-sm text-gray-700 font-medium">{citation.filename}</p>
            <p className="text-xs text-gray-500 mt-1">
              {resourceType.charAt(0).toUpperCase() + resourceType.slice(1)} preview not available
            </p>
          </div>
        );
    }
  };

  return (
    <div className={`${className}`}>
      {state.isLoading ? renderLoadingState() : 
       state.hasError ? renderErrorState() : 
       renderResourcePreview()}
    </div>
  );
}