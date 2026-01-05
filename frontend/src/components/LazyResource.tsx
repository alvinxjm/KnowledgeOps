import React, { useState, useEffect, useRef } from 'react';
import { Citation } from '@/types';
import { useLazyLoading } from '@/hooks/useLazyLoading';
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

const MAX_RETRIES = 2;
const RETRY_DELAY = 1000;

export default function LazyResource({
  citation,
  className = '',
  onLoad,
  onError
}: LazyResourceProps) {
  const {
    isInView,
    isLoading,
    hasError,
    error,
    elementRef,
    setLoading,
    setError,
    retry,
    retryCount
  } = useLazyLoading({
    threshold: 0.1,
    rootMargin: '50px',
    triggerOnce: true,
    enabled: true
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
    if (retryCount >= MAX_RETRIES) return;
    
    retry();

    // Simulate retry delay
    retryTimeoutRef.current = setTimeout(() => {
      // In a real implementation, this would retry the resource loading
      const retryError = new Error('Resource preview not available');
      setError(retryError);
      onError?.(retryError);
    }, RETRY_DELAY);
  };

  const handleResourceLoad = () => {
    setLoading(false);
    onLoad?.();
  };

  const handleResourceError = (error: Error) => {
    setError(error);
    onError?.(error);
  };

  // Start loading when in view
  useEffect(() => {
    if (isInView && !isLoading && !hasError) {
      setLoading(true);
      
      // Simulate loading for demonstration
      const timer = setTimeout(() => {
        if (!resourceUrl) {
          const loadError = new Error('Resource preview not available');
          setError(loadError);
          onError?.(loadError);
        } else {
          setLoading(false);
          onLoad?.();
        }
      }, 1000);

      return () => clearTimeout(timer);
    }
  }, [isInView, resourceUrl, isLoading, hasError, setLoading, setError, onLoad, onError]);

  // Cleanup timeout on unmount
  useEffect(() => {
    return () => {
      if (retryTimeoutRef.current) {
        clearTimeout(retryTimeoutRef.current);
      }
    };
  }, []);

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
          {error?.message || 'Failed to load resource preview'}
        </p>
        
        {retryCount < MAX_RETRIES && (
          <button
            onClick={handleRetry}
            className="inline-flex items-center px-3 py-1 text-xs bg-red-100 text-red-700 rounded hover:bg-red-200 transition-colors"
          >
            <ArrowPathIcon className="w-3 h-3 mr-1" />
            Retry ({retryCount + 1}/{MAX_RETRIES + 1})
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
    <div ref={elementRef as React.RefObject<HTMLDivElement>} className={`${className}`}>
      {!isInView ? (
        <div className="flex items-center justify-center bg-gray-100 text-gray-500 p-8 rounded-lg">
          <div className="text-center">
            {renderResourceIcon()}
            <p className="text-sm mt-2">Resource preview will load when visible</p>
          </div>
        </div>
      ) : isLoading ? renderLoadingState() : 
        hasError ? renderErrorState() : 
        renderResourcePreview()}
    </div>
  );
}