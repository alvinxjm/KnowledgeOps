/**
 * Optimized ChatMessage component with React.memo
 */

import React, { memo } from 'react';
import ChatMessage from './ChatMessage';
import { ChatMessage as ChatMessageType, MessageStatus, Citation } from '@/types';

interface OptimizedChatMessageProps {
  message: ChatMessageType;
  status?: MessageStatus;
  onRetry?: () => void;
  error?: string;
  onCitationClick?: (citation: Citation) => void;
}

/**
 * Memoized ChatMessage component to prevent unnecessary re-renders
 */
const OptimizedChatMessage = memo<OptimizedChatMessageProps>(
  ({ message, status, onRetry, error, onCitationClick }) => {
    return (
      <ChatMessage
        message={message}
        status={status}
        onRetry={onRetry}
        error={error}
        onCitationClick={onCitationClick}
      />
    );
  },
  (prevProps, nextProps) => {
    // Custom comparison function for better performance
    return (
      prevProps.message.id === nextProps.message.id &&
      prevProps.message.content === nextProps.message.content &&
      prevProps.message.role === nextProps.message.role &&
      prevProps.status === nextProps.status &&
      prevProps.error === nextProps.error &&
      prevProps.onRetry === nextProps.onRetry &&
      prevProps.onCitationClick === nextProps.onCitationClick &&
      JSON.stringify(prevProps.message.citations) === JSON.stringify(nextProps.message.citations)
    );
  }
);

OptimizedChatMessage.displayName = 'OptimizedChatMessage';

export default OptimizedChatMessage;