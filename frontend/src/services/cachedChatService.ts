/**
 * Enhanced chat service with caching capabilities
 */

import { chatService } from './chatService';
import { sessionCache } from '@/utils/sessionCache';
import { ChatSession, ChatMessage, ApiResponse } from '@/types';

class CachedChatService {
  /**
   * Get chat sessions with caching
   */
  async getChatSessions(workspaceId: string, includePreviews: boolean = true): Promise<ApiResponse<ChatSession[]>> {
    // Try to get from cache first
    const cached = sessionCache.getSessionList(workspaceId);
    if (cached) {
      return { data: cached };
    }

    // Fetch from API and cache the result
    const response = await chatService.getChatSessions(workspaceId, includePreviews);
    if (response.data) {
      sessionCache.cacheSessionList(workspaceId, response.data);
    }

    return response;
  }

  /**
   * Get chat session with caching
   */
  async getChatSession(workspaceId: string, sessionId: string): Promise<ApiResponse<ChatSession>> {
    // Try to get from cache first
    const cached = sessionCache.getSession(sessionId);
    if (cached) {
      return { data: cached.session };
    }

    // Fetch from API
    return await chatService.getChatSession(workspaceId, sessionId);
  }

  /**
   * Get chat messages with caching
   */
  async getChatMessages(sessionId: string): Promise<ApiResponse<ChatMessage[]>> {
    // Try to get from cache first
    const cached = sessionCache.getSession(sessionId);
    if (cached) {
      return { data: cached.messages };
    }

    // Fetch from API and cache the result
    const response = await chatService.getChatMessages(sessionId);
    if (response.data) {
      // We need the session data to cache properly, so fetch it if not cached
      const sessionResponse = await chatService.getChatSession('', sessionId);
      if (sessionResponse.data) {
        sessionCache.cacheSession(sessionId, sessionResponse.data, response.data);
      }
    }

    return response;
  }

  /**
   * Send message with cache updates
   */
  async sendMessage(workspaceId: string, message: string): Promise<ApiResponse<any>> {
    const response = await chatService.sendMessage(workspaceId, message);
    
    if (response.data) {
      const { user_message, assistant_message } = response.data;
      
      // Update cache with new messages
      sessionCache.addMessage(user_message.session_id, user_message);
      sessionCache.addMessage(assistant_message.session_id, assistant_message);
      
      // Invalidate session list cache to refresh timestamps
      sessionCache.clearWorkspace(workspaceId);
    }

    return response;
  }

  /**
   * Create chat session with cache updates
   */
  async createChatSession(workspaceId: string, title?: string): Promise<ApiResponse<ChatSession>> {
    const response = await chatService.createChatSession(workspaceId, title);
    
    if (response.data) {
      // Cache the new session with empty messages
      sessionCache.cacheSession(response.data.id, response.data, []);
      
      // Invalidate session list cache to include new session
      sessionCache.clearWorkspace(workspaceId);
    }

    return response;
  }

  /**
   * Delete session with cache updates
   */
  async deleteSession(sessionId: string): Promise<ApiResponse<void>> {
    const response = await chatService.deleteSession(sessionId);
    
    // Remove from cache regardless of response (optimistic update)
    sessionCache.removeSession(sessionId);

    return response;
  }

  /**
   * Update session title with cache updates
   */
  async updateSessionTitle(sessionId: string, title: string): Promise<ApiResponse<ChatSession>> {
    const response = await chatService.updateSessionTitle(sessionId, title);
    
    if (response.data) {
      // Update cache with new title and timestamp
      sessionCache.updateSession(sessionId, {
        title: response.data.title,
        updated_at: response.data.updated_at
      });
    }

    return response;
  }

  /**
   * Preload session data for faster switching
   */
  async preloadSession(sessionId: string): Promise<void> {
    // Check if already cached
    const cached = sessionCache.getSession(sessionId);
    if (cached) {
      return;
    }

    try {
      // Fetch messages in background
      const messagesResponse = await this.getChatMessages(sessionId);
      // Messages will be cached by getChatMessages method
    } catch (error) {
      // Ignore preload errors
      console.warn('Failed to preload session:', sessionId, error);
    }
  }

  /**
   * Clear cache for workspace
   */
  clearWorkspaceCache(workspaceId: string): void {
    sessionCache.clearWorkspace(workspaceId);
  }

  /**
   * Clear all cache
   */
  clearAllCache(): void {
    sessionCache.clear();
  }

  /**
   * Get cache statistics
   */
  getCacheStats() {
    return sessionCache.getStats();
  }
}

// Export singleton instance
export const cachedChatService = new CachedChatService();