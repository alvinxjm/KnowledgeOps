/**
 * Hook for managing scroll position restoration across session switches
 */

import { useRef, useCallback, useEffect } from 'react';

interface ScrollPosition {
  top: number;
  timestamp: number;
}

interface UseScrollPositionOptions {
  sessionId: string | null;
  enabled?: boolean;
  restoreDelay?: number; // Delay before restoring scroll position
  saveThreshold?: number; // Minimum scroll distance to save position
}

interface UseScrollPositionReturn {
  saveScrollPosition: (element: HTMLElement) => void;
  restoreScrollPosition: (element: HTMLElement) => void;
  clearScrollPosition: (sessionId: string) => void;
  getScrollPosition: (sessionId: string) => ScrollPosition | null;
}

export function useScrollPosition({
  sessionId,
  enabled = true,
  restoreDelay = 100,
  saveThreshold = 50
}: UseScrollPositionOptions): UseScrollPositionReturn {
  const scrollPositions = useRef<Map<string, ScrollPosition>>(new Map());
  const restoreTimeoutRef = useRef<NodeJS.Timeout>();

  /**
   * Save current scroll position for a session
   */
  const saveScrollPosition = useCallback((element: HTMLElement) => {
    if (!enabled || !sessionId || !element) return;

    const scrollTop = element.scrollTop;
    
    // Only save if scrolled beyond threshold
    if (scrollTop >= saveThreshold) {
      scrollPositions.current.set(sessionId, {
        top: scrollTop,
        timestamp: Date.now()
      });
    }
  }, [enabled, sessionId, saveThreshold]);

  /**
   * Restore scroll position for current session
   */
  const restoreScrollPosition = useCallback((element: HTMLElement) => {
    if (!enabled || !sessionId || !element) return;

    const position = scrollPositions.current.get(sessionId);
    if (!position) return;

    // Clear any existing restore timeout
    if (restoreTimeoutRef.current) {
      clearTimeout(restoreTimeoutRef.current);
    }

    // Delay restoration to allow content to render
    restoreTimeoutRef.current = setTimeout(() => {
      // Check if position is still valid (not beyond content height)
      const maxScrollTop = element.scrollHeight - element.clientHeight;
      const targetScrollTop = Math.min(position.top, maxScrollTop);

      if (targetScrollTop > 0) {
        element.scrollTo({
          top: targetScrollTop,
          behavior: 'auto' // Use auto for instant restoration
        });
      }
    }, restoreDelay);
  }, [enabled, sessionId, restoreDelay]);

  /**
   * Clear scroll position for a specific session
   */
  const clearScrollPosition = useCallback((targetSessionId: string) => {
    scrollPositions.current.delete(targetSessionId);
  }, []);

  /**
   * Get scroll position for a specific session
   */
  const getScrollPosition = useCallback((targetSessionId: string): ScrollPosition | null => {
    return scrollPositions.current.get(targetSessionId) || null;
  }, []);

  /**
   * Cleanup timeout on unmount
   */
  useEffect(() => {
    return () => {
      if (restoreTimeoutRef.current) {
        clearTimeout(restoreTimeoutRef.current);
      }
    };
  }, []);

  /**
   * Auto-cleanup old scroll positions (older than 1 hour)
   */
  useEffect(() => {
    const cleanup = () => {
      const now = Date.now();
      const maxAge = 60 * 60 * 1000; // 1 hour

      const keysToDelete: string[] = [];
      scrollPositions.current.forEach((position, key) => {
        if (now - position.timestamp > maxAge) {
          keysToDelete.push(key);
        }
      });
      
      keysToDelete.forEach(key => {
        scrollPositions.current.delete(key);
      });
    };

    // Cleanup every 10 minutes
    const interval = setInterval(cleanup, 10 * 60 * 1000);
    return () => clearInterval(interval);
  }, []);

  return {
    saveScrollPosition,
    restoreScrollPosition,
    clearScrollPosition,
    getScrollPosition
  };
}