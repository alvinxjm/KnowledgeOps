import { ChatMessage, Citation } from '@/types';
import { MessageStatus } from '@/components/MessageStatus';

/**
 * Utility functions for message formatting and handling
 */

/**
 * Format a citation for display
 * @param citation - Citation object
 * @returns Formatted citation string
 */
export function formatCitation(citation: Citation): string {
  if (citation.page_number) {
    return `${citation.filename}, page ${citation.page_number}`;
  } else if (citation.section_path) {
    return `${citation.filename}, ${citation.section_path}`;
  } else {
    return citation.filename;
  }
}

/**
 * Format timestamp for message display
 * @param timestamp - ISO timestamp string
 * @param format - Format type ('time', 'date', 'full')
 * @returns Formatted timestamp string
 */
export function formatMessageTimestamp(timestamp: string, format: 'time' | 'date' | 'full' = 'time'): string {
  const date = new Date(timestamp);
  
  switch (format) {
    case 'time':
      return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    case 'date':
      return date.toLocaleDateString();
    case 'full':
      return date.toLocaleString();
    default:
      return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  }
}

/**
 * Generate a temporary message ID for optimistic updates
 * @returns Temporary message ID
 */
export function generateTempMessageId(): string {
  return `temp-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
}

/**
 * Check if a message is a temporary/optimistic message
 * @param messageId - Message ID to check
 * @returns True if message is temporary
 */
export function isTempMessage(messageId: string): boolean {
  return messageId.startsWith('temp-');
}

/**
 * Validate message content before sending
 * @param content - Message content to validate
 * @param maxLength - Maximum allowed length
 * @returns Validation result
 */
export function validateMessageContent(content: string, maxLength: number = 4000): { isValid: boolean; error?: string; charCount: number } {
  const charCount = content.length;
  
  if (!content || content.trim().length === 0) {
    return { isValid: false, error: 'Message cannot be empty', charCount };
  }

  if (charCount > maxLength) {
    return { isValid: false, error: `Message exceeds ${maxLength} character limit`, charCount };
  }

  return { isValid: true, charCount };
}

/**
 * Create an optimistic user message for immediate UI display
 * @param content - Message content
 * @param sessionId - Session ID
 * @returns Optimistic message object
 */
export function createOptimisticMessage(content: string, sessionId: string): ChatMessage {
  return {
    id: generateTempMessageId(),
    session_id: sessionId,
    role: 'user',
    content: content.trim(),
    created_at: new Date().toISOString(),
  };
}

/**
 * Deduplicate citations in a message
 * @param citations - Array of citations
 * @returns Deduplicated citations array
 */
export function deduplicateCitations(citations: Citation[]): Citation[] {
  if (!citations || citations.length === 0) {
    return [];
  }

  const seen = new Set<string>();
  return citations.filter(citation => {
    const key = `${citation.document_id}-${citation.page_number || citation.section_path || ''}`;
    if (seen.has(key)) {
      return false;
    }
    seen.add(key);
    return true;
  });
}

/**
 * Get message status info for display
 * @param status - Message status
 * @returns Status display information
 */
export function getMessageStatusInfo(status: MessageStatus): { 
  text: string; 
  color: string; 
  showRetry: boolean;
} {
  switch (status) {
    case 'sending':
      return { text: 'Sending...', color: 'text-gray-400', showRetry: false };
    case 'delivered':
      return { text: 'Delivered', color: 'text-green-500', showRetry: false };
    case 'error':
      return { text: 'Failed to send', color: 'text-red-500', showRetry: true };
    case 'retrying':
      return { text: 'Retrying...', color: 'text-blue-500', showRetry: false };
    default:
      return { text: '', color: 'text-gray-400', showRetry: false };
  }
}

/**
 * Check if message content contains only whitespace
 * @param content - Message content
 * @returns True if content is only whitespace
 */
export function isWhitespaceOnly(content: string): boolean {
  return !content || content.trim().length === 0;
}

/**
 * Truncate message content for preview
 * @param content - Message content
 * @param maxLength - Maximum length
 * @returns Truncated content
 */
export function truncateMessageContent(content: string, maxLength: number = 100): string {
  if (!content || content.length <= maxLength) {
    return content;
  }

  const truncated = content.substring(0, maxLength);
  const lastSpaceIndex = truncated.lastIndexOf(' ');
  
  if (lastSpaceIndex > maxLength * 0.7) {
    return truncated.substring(0, lastSpaceIndex) + '...';
  }
  
  return truncated + '...';
}