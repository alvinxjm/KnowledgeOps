/**
 * Session caching utility for performance optimization
 */

import { ChatSession, ChatMessage } from '@/types';

interface CachedSession {
  session: ChatSession;
  messages: ChatMessage[];
  timestamp: number;
  lastAccessed: number;
}

interface CacheStats {
  hits: number;
  misses: number;
  evictions: number;
}

class SessionCache {
  private cache = new Map<string, CachedSession>();
  private sessionListCache = new Map<string, { sessions: ChatSession[]; timestamp: number }>();
  private readonly TTL = 5 * 60 * 1000; // 5 minutes
  private readonly MAX_SESSIONS = 50; // Maximum sessions to cache
  private stats: CacheStats = { hits: 0, misses: 0, evictions: 0 };

  /**
   * Cache session data
   */
  cacheSession(sessionId: string, session: ChatSession, messages: ChatMessage[]): void {
    const now = Date.now();
    
    // If cache is full and this is a new session, evict least recently used session
    if (this.cache.size >= this.MAX_SESSIONS && !this.cache.has(sessionId)) {
      this.evictLRU();
    }

    this.cache.set(sessionId, {
      session,
      messages,
      timestamp: now,
      lastAccessed: now
    });

    // Double-check cache size and evict more if needed (safety measure)
    while (this.cache.size > this.MAX_SESSIONS) {
      this.evictLRU();
    }
  }

  /**
   * Get cached session data
   */
  getSession(sessionId: string): { session: ChatSession; messages: ChatMessage[] } | null {
    const cached = this.cache.get(sessionId);
    
    if (!cached) {
      this.stats.misses++;
      return null;
    }

    const now = Date.now();
    
    // Check if cache entry is expired
    if (now - cached.timestamp > this.TTL) {
      this.cache.delete(sessionId);
      this.stats.misses++;
      return null;
    }

    // Update last accessed time
    cached.lastAccessed = now;
    this.stats.hits++;
    
    return {
      session: cached.session,
      messages: cached.messages
    };
  }

  /**
   * Cache session list for a workspace
   */
  cacheSessionList(workspaceId: string, sessions: ChatSession[]): void {
    this.sessionListCache.set(workspaceId, {
      sessions,
      timestamp: Date.now()
    });
  }

  /**
   * Get cached session list
   */
  getSessionList(workspaceId: string): ChatSession[] | null {
    const cached = this.sessionListCache.get(workspaceId);
    
    if (!cached) {
      return null;
    }

    const now = Date.now();
    
    // Check if cache entry is expired
    if (now - cached.timestamp > this.TTL) {
      this.sessionListCache.delete(workspaceId);
      return null;
    }

    return cached.sessions;
  }

  /**
   * Update a specific session in cache
   */
  updateSession(sessionId: string, updates: Partial<ChatSession>): void {
    const cached = this.cache.get(sessionId);
    if (cached) {
      cached.session = { ...cached.session, ...updates };
      cached.timestamp = Date.now();
      cached.lastAccessed = Date.now();
    }

    // Also update in session list cache
    this.sessionListCache.forEach((listCache, workspaceId) => {
      const sessionIndex = listCache.sessions.findIndex(s => s.id === sessionId);
      if (sessionIndex !== -1) {
        listCache.sessions[sessionIndex] = { ...listCache.sessions[sessionIndex], ...updates };
        listCache.timestamp = Date.now();
      }
    });
  }

  /**
   * Add a message to cached session
   */
  addMessage(sessionId: string, message: ChatMessage): void {
    const cached = this.cache.get(sessionId);
    if (cached) {
      cached.messages = [...cached.messages, message];
      cached.timestamp = Date.now();
      cached.lastAccessed = Date.now();
    }
  }

  /**
   * Remove session from cache
   */
  removeSession(sessionId: string): void {
    this.cache.delete(sessionId);
    
    // Also remove from session list caches
    this.sessionListCache.forEach((listCache, workspaceId) => {
      listCache.sessions = listCache.sessions.filter(s => s.id !== sessionId);
      listCache.timestamp = Date.now();
    });
  }

  /**
   * Clear cache for a workspace
   */
  clearWorkspace(workspaceId: string): void {
    // Remove session list cache
    this.sessionListCache.delete(workspaceId);
    
    // Remove individual session caches for this workspace
    const keysToDelete: string[] = [];
    this.cache.forEach((cached, sessionId) => {
      if (cached.session.workspace_id === workspaceId) {
        keysToDelete.push(sessionId);
      }
    });
    
    keysToDelete.forEach(key => {
      this.cache.delete(key);
    });
  }

  /**
   * Clear all cache
   */
  clear(): void {
    this.cache.clear();
    this.sessionListCache.clear();
    this.stats = { hits: 0, misses: 0, evictions: 0 };
  }

  /**
   * Evict least recently used session
   */
  private evictLRU(): void {
    let oldestTime = Date.now();
    let oldestKey = '';

    this.cache.forEach((cached, key) => {
      if (cached.lastAccessed < oldestTime) {
        oldestTime = cached.lastAccessed;
        oldestKey = key;
      }
    });

    if (oldestKey) {
      this.cache.delete(oldestKey);
      this.stats.evictions++;
    }
  }

  /**
   * Get cache statistics
   */
  getStats(): CacheStats & { size: number; hitRate: number } {
    const total = this.stats.hits + this.stats.misses;
    return {
      ...this.stats,
      size: this.cache.size,
      hitRate: total > 0 ? this.stats.hits / total : 0
    };
  }

  /**
   * Cleanup expired entries
   */
  cleanup(): void {
    const now = Date.now();
    
    // Cleanup session cache
    const sessionKeysToDelete: string[] = [];
    this.cache.forEach((cached, key) => {
      if (now - cached.timestamp > this.TTL) {
        sessionKeysToDelete.push(key);
      }
    });
    
    sessionKeysToDelete.forEach(key => {
      this.cache.delete(key);
    });

    // Cleanup session list cache
    const listKeysToDelete: string[] = [];
    this.sessionListCache.forEach((cached, key) => {
      if (now - cached.timestamp > this.TTL) {
        listKeysToDelete.push(key);
      }
    });
    
    listKeysToDelete.forEach(key => {
      this.sessionListCache.delete(key);
    });
  }
}

// Export singleton instance
export const sessionCache = new SessionCache();

// Cleanup expired entries every 2 minutes
if (typeof window !== 'undefined') {
  setInterval(() => {
    sessionCache.cleanup();
  }, 2 * 60 * 1000);
}