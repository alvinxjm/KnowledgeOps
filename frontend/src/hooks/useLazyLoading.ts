/**
 * Hook for managing lazy loading state and intersection observer
 */

import { useState, useEffect, useRef, useCallback } from 'react';

interface UseLazyLoadingOptions {
  threshold?: number;
  rootMargin?: string;
  triggerOnce?: boolean;
  enabled?: boolean;
}

interface UseLazyLoadingReturn {
  isInView: boolean;
  isLoading: boolean;
  hasError: boolean;
  error: Error | null;
  elementRef: React.RefObject<HTMLElement>;
  setLoading: (loading: boolean) => void;
  setError: (error: Error | null) => void;
  retry: () => void;
  retryCount: number;
}

export function useLazyLoading(
  options: UseLazyLoadingOptions = {}
): UseLazyLoadingReturn {
  const {
    threshold = 0.1,
    rootMargin = '50px',
    triggerOnce = true,
    enabled = true
  } = options;

  const [isInView, setIsInView] = useState(!enabled);
  const [isLoading, setIsLoading] = useState(false);
  const [hasError, setHasError] = useState(false);
  const [error, setErrorState] = useState<Error | null>(null);
  const [retryCount, setRetryCount] = useState(0);
  
  const elementRef = useRef<HTMLElement>(null);
  const observerRef = useRef<IntersectionObserver | null>(null);

  // Set up intersection observer
  useEffect(() => {
    if (!enabled || isInView) return;

    const element = elementRef.current;
    if (!element) return;

    observerRef.current = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          setIsInView(true);
          
          if (triggerOnce && observerRef.current) {
            observerRef.current.disconnect();
          }
        }
      },
      {
        threshold,
        rootMargin
      }
    );

    observerRef.current.observe(element);

    return () => {
      if (observerRef.current) {
        observerRef.current.disconnect();
      }
    };
  }, [enabled, isInView, threshold, rootMargin, triggerOnce]);

  // Set loading state
  const setLoading = useCallback((loading: boolean) => {
    setIsLoading(loading);
    if (loading) {
      setHasError(false);
      setErrorState(null);
    }
  }, []);

  // Set error state
  const setError = useCallback((err: Error | null) => {
    setErrorState(err);
    setHasError(!!err);
    setIsLoading(false);
  }, []);

  // Retry function
  const retry = useCallback(() => {
    setRetryCount(prev => prev + 1);
    setHasError(false);
    setErrorState(null);
    setIsLoading(true);
  }, []);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (observerRef.current) {
        observerRef.current.disconnect();
      }
    };
  }, []);

  return {
    isInView,
    isLoading,
    hasError,
    error,
    elementRef,
    setLoading,
    setError,
    retry,
    retryCount
  };
}

/**
 * Hook for managing multiple lazy-loaded resources
 */
interface UseMultipleLazyLoadingOptions extends UseLazyLoadingOptions {
  resourceCount?: number;
}

interface UseMultipleLazyLoadingReturn extends Omit<UseLazyLoadingReturn, 'setLoading' | 'setError'> {
  loadedCount: number;
  errorCount: number;
  allLoaded: boolean;
  hasAnyErrors: boolean;
  onResourceLoad: () => void;
  onResourceError: (error: Error) => void;
  reset: () => void;
}

export function useMultipleLazyLoading(
  options: UseMultipleLazyLoadingOptions = {}
): UseMultipleLazyLoadingReturn {
  const { resourceCount = 1, ...lazyOptions } = options;
  
  const [loadedCount, setLoadedCount] = useState(0);
  const [errorCount, setErrorCount] = useState(0);
  const [errors, setErrors] = useState<Error[]>([]);
  
  const lazyLoading = useLazyLoading(lazyOptions);

  const onResourceLoad = useCallback(() => {
    setLoadedCount(prev => prev + 1);
  }, []);

  const onResourceError = useCallback((error: Error) => {
    setErrorCount(prev => prev + 1);
    setErrors(prev => [...prev, error]);
  }, []);

  const reset = useCallback(() => {
    setLoadedCount(0);
    setErrorCount(0);
    setErrors([]);
  }, []);

  const allLoaded = loadedCount === resourceCount;
  const hasAnyErrors = errorCount > 0;

  // Update main loading state based on resource loading
  useEffect(() => {
    if (lazyLoading.isInView) {
      const isLoading = loadedCount + errorCount < resourceCount;
      lazyLoading.setLoading(isLoading);
      
      if (hasAnyErrors && !isLoading) {
        const combinedError = new Error(
          `${errorCount} of ${resourceCount} resources failed to load`
        );
        lazyLoading.setError(combinedError);
      }
    }
  }, [lazyLoading, loadedCount, errorCount, resourceCount, hasAnyErrors]);

  return {
    ...lazyLoading,
    loadedCount,
    errorCount,
    allLoaded,
    hasAnyErrors,
    onResourceLoad,
    onResourceError,
    reset
  };
}