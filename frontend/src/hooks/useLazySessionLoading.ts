/**
 * Hook for lazy loading session data with preloading capabilities
 */

import { useState, useEffect, useCallback, useRef } from 'react';
import { cachedChatService } from '@/services/cachedChatService';
import { ChatSession, ChatMessage } from '@/types';

interface UseLazySessionLoadingOptions {
  preloadDelay?: number; // Delay before preloading adjacent sessions
  preloadCount?: number; // Number of adjacent sessions to preload
}

interface UseLazySessionLoadingReturn {
  messages: ChatMessage[];
  isLoading: boolean;
  error: string | null;
  loadSession: (sessionId: string) => Promise<void>;
  preloadAdjacentSessions: (sessions: ChatSession[], currentIndex: number) => void;
  setMessages: React.Dispatch<React.SetStateAction<ChatMessage[]>>;
  addMessage: (message: ChatMessage) => void;
  updateMessage: (messageId: string, updates: Partial<ChatMessage>) => void;
  removeMessage: (messageId: string) => void;
}

export function useLazySessionLoading(
  options: UseLazySessionLoadingOptions = {}
): UseLazySessionLoadingReturn {
  const { preloadDelay = 1000, preloadCount = 2 } = options;
  
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  
  const preloadTimeoutRef = useRef<NodeJS.Timeout>();
  const currentSessionRef = useRef<string | null>(null);

  /**
   * Load session messages
   */
  const loadSession = useCallback(async (sessionId: string) => {
    if (currentSessionRef.current === sessionId) {
      return; // Already loading or loaded this session
    }

    currentSessionRef.current = sessionId;
    setIsLoading(true);
    setError(null);

    try {
      const response = await cachedChatService.getChatMessages(sessionId);
      
      // Only update if this is still the current session
      if (currentSessionRef.current === sessionId) {
        setMessages(response.data || []);
      }
    } catch (err: any) {
      if (currentSessionRef.current === sessionId) {
        setError(err.message || 'Failed to load session');
        setMessages([]);
      }
    } finally {
      if (currentSessionRef.current === sessionId) {
        setIsLoading(false);
      }
    }
  }, []);

  /**
   * Preload adjacent sessions for faster switching
   */
  const preloadAdjacentSessions = useCallback((sessions: ChatSession[], currentIndex: number) => {
    // Clear existing preload timeout
    if (preloadTimeoutRef.current) {
      clearTimeout(preloadTimeoutRef.current);
    }

    // Schedule preloading after delay
    preloadTimeoutRef.current = setTimeout(() => {
      const sessionsToPreload: string[] = [];
      
      // Preload previous sessions
      for (let i = 1; i <= preloadCount; i++) {
        const prevIndex = currentIndex - i;
        if (prevIndex >= 0) {
          sessionsToPreload.push(sessions[prevIndex].id);
        }
      }
      
      // Preload next sessions
      for (let i = 1; i <= preloadCount; i++) {
        const nextIndex = currentIndex + i;
        if (nextIndex < sessions.length) {
          sessionsToPreload.push(sessions[nextIndex].id);
        }
      }

      // Preload sessions in background
      sessionsToPreload.forEach(sessionId => {
        cachedChatService.preloadSession(sessionId);
      });
    }, preloadDelay);
  }, [preloadDelay, preloadCount]);

  /**
   * Add a message to the current session
   */
  const addMessage = useCallback((message: ChatMessage) => {
    setMessages(prev => [...prev, message]);
  }, []);

  /**
   * Update a message in the current session
   */
  const updateMessage = useCallback((messageId: string, updates: Partial<ChatMessage>) => {
    setMessages(prev => prev.map(msg => 
      msg.id === messageId ? { ...msg, ...updates } : msg
    ));
  }, []);

  /**
   * Remove a message from the current session
   */
  const removeMessage = useCallback((messageId: string) => {
    setMessages(prev => prev.filter(msg => msg.id !== messageId));
  }, []);

  /**
   * Clear current session when component unmounts
   */
  useEffect(() => {
    return () => {
      currentSessionRef.current = null;
      if (preloadTimeoutRef.current) {
        clearTimeout(preloadTimeoutRef.current);
      }
    };
  }, []);

  return {
    messages,
    isLoading,
    error,
    loadSession,
    preloadAdjacentSessions,
    setMessages,
    addMessage,
    updateMessage,
    removeMessage
  };
}