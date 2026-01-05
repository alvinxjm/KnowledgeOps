import React, { useState, useRef, useEffect } from 'react';
import { PhotoIcon, ExclamationTriangleIcon } from '@heroicons/react/24/outline';

interface LazyImageProps {
  src: string;
  alt: string;
  className?: string;
  placeholder?: React.ReactNode;
  errorFallback?: React.ReactNode;
  onLoad?: () => void;
  onError?: (error: Error) => void;
}

export default function LazyImage({
  src,
  alt,
  className = '',
  placeholder,
  errorFallback,
  onLoad,
  onError
}: LazyImageProps) {
  const [isLoading, setIsLoading] = useState(true);
  const [hasError, setHasError] = useState(false);
  const [isInView, setIsInView] = useState(false);
  const imgRef = useRef<HTMLImageElement>(null);
  const containerRef = useRef<HTMLDivElement>(null);

  // Intersection Observer for lazy loading
  useEffect(() => {
    const observer = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setIsInView(true);
          observer.disconnect();
        }
      },
      {
        threshold: 0.1,
        rootMargin: '50px'
      }
    );

    if (containerRef.current) {
      observer.observe(containerRef.current);
    }

    return () => observer.disconnect();
  }, []);

  const handleLoad = () => {
    setIsLoading(false);
    setHasError(false);
    onLoad?.();
  };

  const handleError = () => {
    setIsLoading(false);
    setHasError(true);
    const error = new Error(`Failed to load image: ${src}`);
    onError?.(error);
  };

  const defaultPlaceholder = (
    <div className="flex items-center justify-center bg-gray-100 text-gray-400">
      <div className="text-center">
        <PhotoIcon className="w-8 h-8 mx-auto mb-2" />
        <p className="text-sm">Loading image...</p>
      </div>
    </div>
  );

  const defaultErrorFallback = (
    <div className="flex items-center justify-center bg-red-50 text-red-400 border border-red-200">
      <div className="text-center">
        <ExclamationTriangleIcon className="w-8 h-8 mx-auto mb-2" />
        <p className="text-sm">Failed to load image</p>
      </div>
    </div>
  );

  return (
    <div ref={containerRef} className={`relative ${className}`}>
      {!isInView && (placeholder || defaultPlaceholder)}
      
      {isInView && (
        <>
          {isLoading && (placeholder || defaultPlaceholder)}
          
          {hasError && (errorFallback || defaultErrorFallback)}
          
          <img
            ref={imgRef}
            src={src}
            alt={alt}
            onLoad={handleLoad}
            onError={handleError}
            className={`${isLoading || hasError ? 'hidden' : ''} ${className}`}
            loading="lazy"
          />
        </>
      )}
    </div>
  );
}