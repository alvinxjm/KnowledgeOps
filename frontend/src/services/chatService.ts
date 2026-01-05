/**
 * Chat service for API calls
 */

import { apiClient } from './api';
import { ChatSession, ChatMessage, ApiResponse } from '@/types';

interface SendMessageRequest {
  content: string;
}

interface SendMessageResponse {
  user_message: ChatMessage;
  assistant_message: ChatMessage;
}

class ChatService {
  async getChatSessions(workspaceId: string, includePreviews: boolean = true): Promise<ApiResponse<ChatSession[]>> {
    try {
      const url = `/chat/sessions/${workspaceId}${includePreviews ? '?include_previews=true' : '?include_previews=false'}`;
      return await apiClient.get<ChatSession[]>(url);
    } catch (error) {
      console.error('Get chat sessions error:', error);
      throw error;
    }
  }

  async getChatSession(workspaceId: string, sessionId: string): Promise<ApiResponse<ChatSession>> {
    try {
      return await apiClient.get<ChatSession>(`/chat/sessions/${workspaceId}/${sessionId}`);
    } catch (error) {
      console.error('Get chat session error:', error);
      throw error;
    }
  }

  async getChatMessages(sessionId: string): Promise<ApiResponse<ChatMessage[]>> {
    try {
      return await apiClient.get<ChatMessage[]>(`/chat/sessions/${sessionId}/messages`);
    } catch (error) {
      console.error('Get chat messages error:', error);
      throw error;
    }
  }

  async sendMessage(workspaceId: string, message: string): Promise<ApiResponse<SendMessageResponse>> {
    try {
      return await apiClient.post<SendMessageResponse>(`/chat?workspace_id=${workspaceId}`, {
        content: message
      });
    } catch (error) {
      console.error('Send message error:', error);
      throw error;
    }
  }

  async createChatSession(workspaceId: string, title?: string): Promise<ApiResponse<ChatSession>> {
    try {
      return await apiClient.post<ChatSession>('/chat/sessions', {
        workspace_id: workspaceId,
        title
      });
    } catch (error) {
      console.error('Create chat session error:', error);
      throw error;
    }
  }

  async deleteSession(sessionId: string): Promise<ApiResponse<void>> {
    try {
      return await apiClient.delete<void>(`/chat/sessions/${sessionId}`);
    } catch (error) {
      console.error('Delete chat session error:', error);
      throw error;
    }
  }

  async updateSessionTitle(sessionId: string, title: string): Promise<ApiResponse<ChatSession>> {
    try {
      return await apiClient.put<ChatSession>(`/chat/sessions/${sessionId}/title`, {
        title
      });
    } catch (error) {
      console.error('Update session title error:', error);
      throw error;
    }
  }
}

export const chatService = new ChatService();