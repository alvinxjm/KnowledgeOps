import { ChatSession, ChatMessage } from '@/types';

/**
 * Utility functions for chat session management
 */

/**
 * Generate a session title from the first message content
 * @param content - The first message content
 * @param maxLength - Maximum length of the generated title
 * @returns Generated title
 */
export function generateSessionTitle(content: string, maxLength: number = 50): string {
  if (!content || content.trim().length === 0) {
    return 'New Chat';
  }

  // Clean the content - remove extra whitespace and newlines
  const cleaned = content.trim().replace(/\s+/g, ' ');
  
  // If content is short enough, return as is
  if (cleaned.length <= maxLength) {
    return cleaned;
  }

  // Truncate at word boundary
  const truncated = cleaned.substring(0, maxLength);
  const lastSpaceIndex = truncated.lastIndexOf(' ');
  
  if (lastSpaceIndex > maxLength * 0.7) {
    return truncated.substring(0, lastSpaceIndex) + '...';
  }
  
  return truncated + '...';
}

/**
 * Generate a preview from the latest message in a session
 * @param messages - Array of messages in the session
 * @param maxLength - Maximum length of the preview
 * @returns Message preview string
 */
export function generateMessagePreview(messages: ChatMessage[], maxLength: number = 60): string {
  if (!messages || messages.length === 0) {
    return 'No messages yet';
  }

  // Get the latest message
  const latestMessage = messages[messages.length - 1];
  const content = latestMessage.content.trim();

  if (content.length <= maxLength) {
    return content;
  }

  // Truncate at word boundary
  const truncated = content.substring(0, maxLength);
  const lastSpaceIndex = truncated.lastIndexOf(' ');
  
  if (lastSpaceIndex > maxLength * 0.7) {
    return truncated.substring(0, lastSpaceIndex) + '...';
  }
  
  return truncated + '...';
}

/**
 * Sort sessions by most recent activity
 * @param sessions - Array of chat sessions
 * @returns Sorted sessions array
 */
export function sortSessionsByActivity(sessions: ChatSession[]): ChatSession[] {
  return [...sessions].sort((a, b) => {
    const dateA = new Date(a.updated_at).getTime();
    const dateB = new Date(b.updated_at).getTime();
    return dateB - dateA; // Most recent first
  });
}

/**
 * Filter sessions based on search query
 * @param sessions - Array of chat sessions
 * @param query - Search query string
 * @param messages - Optional map of session messages for content search
 * @returns Filtered sessions array
 */
export function filterSessions(
  sessions: ChatSession[], 
  query: string,
  messages?: Map<string, ChatMessage[]>
): ChatSession[] {
  if (!query || query.trim().length === 0) {
    return sessions;
  }

  const searchTerm = query.toLowerCase().trim();

  return sessions.filter(session => {
    // Search in session title
    if (session.title && session.title.toLowerCase().includes(searchTerm)) {
      return true;
    }

    // Search in message content if messages are provided
    if (messages && messages.has(session.id)) {
      const sessionMessages = messages.get(session.id) || [];
      return sessionMessages.some(message => 
        message.content.toLowerCase().includes(searchTerm)
      );
    }

    return false;
  });
}

/**
 * Find the next session to select after deletion
 * @param sessions - Array of remaining sessions
 * @param deletedSessionId - ID of the deleted session
 * @param currentSessionId - ID of the currently selected session
 * @returns Next session to select or null
 */
export function findNextSession(
  sessions: ChatSession[], 
  deletedSessionId: string, 
  currentSessionId: string | null
): ChatSession | null {
  if (sessions.length === 0) {
    return null;
  }

  // If the deleted session wasn't the current one, keep current selection
  if (currentSessionId !== deletedSessionId) {
    return sessions.find(s => s.id === currentSessionId) || sessions[0];
  }

  // Return the most recent session (sessions should already be sorted)
  return sessions[0];
}

/**
 * Validate session title
 * @param title - Session title to validate
 * @returns Validation result
 */
export function validateSessionTitle(title: string): { isValid: boolean; error?: string } {
  if (!title || title.trim().length === 0) {
    return { isValid: false, error: 'Title cannot be empty' };
  }

  const trimmed = title.trim();
  
  if (trimmed.length > 100) {
    return { isValid: false, error: 'Title must be 100 characters or less' };
  }

  if (trimmed.length < 1) {
    return { isValid: false, error: 'Title must be at least 1 character' };
  }

  return { isValid: true };
}

/**
 * Check if a session has any messages
 * @param messages - Array of messages for the session
 * @returns True if session has messages
 */
export function hasMessages(messages: ChatMessage[]): boolean {
  return messages != null && messages.length > 0;
}

/**
 * Get session activity timestamp for sorting
 * @param session - Chat session
 * @returns Timestamp for comparison
 */
export function getSessionActivityTime(session: ChatSession): number {
  return new Date(session.updated_at).getTime();
}