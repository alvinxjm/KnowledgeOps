import React, { useState, useRef, useEffect } from 'react';
import { PaperAirplaneIcon, ExclamationTriangleIcon } from '@heroicons/react/24/outline';
import { InputPreserver } from '@/utils/errorUtils';
import { useWorkspace } from '@/hooks/useWorkspace';

interface ChatInputProps {
  onSendMessage: (message: string) => void;
  isLoading: boolean;
  disabled?: boolean;
  lastMessage?: string;
  maxLength?: number;
  placeholder?: string;
  workspaceId?: string;
  hasDocuments?: boolean;
}

// Screen reader announcements
const announceToScreenReader = (message: string) => {
  // Only run in browser environment
  if (typeof window === 'undefined') return;
  
  const announcement = document.createElement('div');
  announcement.setAttribute('aria-live', 'polite');
  announcement.setAttribute('aria-atomic', 'true');
  announcement.className = 'sr-only';
  announcement.textContent = message;
  document.body.appendChild(announcement);
  
  // Remove after announcement
  setTimeout(() => {
    if (document.body.contains(announcement)) {
      document.body.removeChild(announcement);
    }
  }, 1000);
};

export default function ChatInput({ 
  onSendMessage, 
  isLoading, 
  disabled = false, 
  lastMessage,
  maxLength = 4000,
  placeholder,
  workspaceId,
  hasDocuments = true
}: ChatInputProps) {
  const [message, setMessage] = useState('');
  const [validationError, setValidationError] = useState<string>('');
  const [previousLoadingState, setPreviousLoadingState] = useState(isLoading);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const inputPreserver = InputPreserver.getInstance();
  const { currentWorkspace } = useWorkspace();

  // Announce loading state changes to screen readers
  useEffect(() => {
    if (previousLoadingState !== isLoading) {
      if (isLoading) {
        announceToScreenReader('Sending message...');
      } else if (previousLoadingState) {
        announceToScreenReader('Message sent');
      }
      setPreviousLoadingState(isLoading);
    }
  }, [isLoading, previousLoadingState]);

  // Preserve input on component mount if there's a preserved value
  useEffect(() => {
    if (workspaceId) {
      const preserved = inputPreserver.retrieve(`chat-input-${workspaceId}`);
      if (preserved) {
        setMessage(preserved);
      }
    }
  }, [workspaceId]);

  // Preserve input when message changes
  useEffect(() => {
    if (workspaceId && message) {
      inputPreserver.preserve(`chat-input-${workspaceId}`, message);
    }
  }, [message, workspaceId]);

  const validateMessage = (text: string): string => {
    if (!text.trim()) {
      return 'Message cannot be empty';
    }
    
    if (text.length > maxLength) {
      return `Message is too long (${text.length}/${maxLength} characters)`;
    }
    
    if (!hasDocuments) {
      return 'No documents found in workspace. Please upload documents before chatting.';
    }
    
    return '';
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    
    const trimmedMessage = message.trim();
    const error = validateMessage(trimmedMessage);
    
    if (error) {
      setValidationError(error);
      announceToScreenReader(`Validation error: ${error}`);
      return;
    }
    
    if (!isLoading && !disabled) {
      onSendMessage(trimmedMessage);
      setMessage('');
      setValidationError('');
      
      // Clear preserved input after successful send
      if (workspaceId) {
        inputPreserver.clear(`chat-input-${workspaceId}`);
      }
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    } else if (e.key === 'ArrowUp' && message === '' && lastMessage) {
      // Recall last message when up arrow is pressed in empty input
      e.preventDefault();
      setMessage(lastMessage);
      setValidationError('');
      announceToScreenReader('Last message recalled');
      
      // Focus and position cursor at end
      setTimeout(() => {
        if (textareaRef.current) {
          textareaRef.current.focus();
          textareaRef.current.setSelectionRange(lastMessage.length, lastMessage.length);
        }
      }, 0);
    } else if (e.key === 'Escape') {
      // Clear input on escape
      e.preventDefault();
      setMessage('');
      setValidationError('');
      announceToScreenReader('Input cleared');
      if (workspaceId) {
        inputPreserver.clear(`chat-input-${workspaceId}`);
      }
      
      // Keep focus on textarea
      if (textareaRef.current) {
        textareaRef.current.focus();
      }
    }
  };

  const handleMessageChange = (e: React.ChangeEvent<HTMLTextAreaElement>) => {
    const newMessage = e.target.value;
    setMessage(newMessage);
    
    // Clear validation error when user starts typing
    if (validationError) {
      setValidationError('');
    }
  };

  // Auto-resize textarea with bounds checking
  useEffect(() => {
    if (textareaRef.current) {
      const textarea = textareaRef.current;
      textarea.style.height = 'auto';
      
      // Calculate new height with bounds
      const scrollHeight = textarea.scrollHeight;
      const minHeight = 40; // Minimum height in pixels
      const maxHeight = 120; // Maximum height in pixels
      
      const newHeight = Math.min(Math.max(scrollHeight, minHeight), maxHeight);
      textarea.style.height = `${newHeight}px`;
      
      // Enable/disable scrolling based on content
      textarea.style.overflowY = scrollHeight > maxHeight ? 'auto' : 'hidden';
    }
  }, [message]);

  const isOverLimit = message.length > maxLength;
  const isNearLimit = message.length > maxLength * 0.8;
  const remainingChars = maxLength - message.length;

  const getPlaceholder = () => {
    if (placeholder) return placeholder;
    if (disabled) return "Select a workspace to start chatting...";
    if (!hasDocuments) return "Upload documents to start chatting...";
    return "Ask a question about your documents...";
  };

  return (
    <div className="border-t border-gray-200 bg-white p-4">
      <form onSubmit={handleSubmit} className="flex items-end space-x-3">
        <div className="flex-1">
          <div className="relative">
            <label htmlFor="chat-input" className="sr-only">
              Type your message
            </label>
            <textarea
              id="chat-input"
              ref={textareaRef}
              value={message}
              onChange={handleMessageChange}
              onKeyDown={handleKeyDown}
              placeholder={getPlaceholder()}
              disabled={disabled || isLoading}
              rows={1}
              aria-describedby={validationError ? 'input-error' : 'input-help'}
              aria-invalid={!!validationError}
              className={`block w-full px-3 py-2 border rounded-md shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500 sm:text-sm resize-none disabled:bg-gray-50 disabled:text-gray-500 transition-colors duration-200 ${
                isOverLimit 
                  ? 'border-red-300 focus:ring-red-500 focus:border-red-500' 
                  : validationError
                  ? 'border-red-300 focus:ring-red-500 focus:border-red-500'
                  : 'border-gray-300'
              }`}
              style={{ minHeight: '40px', maxHeight: '120px' }}
            />
            
            {/* Character count */}
            {(isNearLimit || isOverLimit) && (
              <div className={`absolute bottom-1 right-2 text-xs ${
                isOverLimit ? 'text-red-500' : 'text-yellow-600'
              }`}>
                {remainingChars < 0 ? `${Math.abs(remainingChars)} over` : `${remainingChars} left`}
              </div>
            )}
          </div>
          
          {/* Validation error */}
          {validationError && (
            <div id="input-error" className="mt-1 flex items-center text-sm text-red-600" role="alert">
              <ExclamationTriangleIcon className="w-4 h-4 mr-1" aria-hidden="true" />
              {validationError}
            </div>
          )}
        </div>
        
        <button
          type="submit"
          disabled={!message.trim() || isLoading || disabled || isOverLimit || !!validationError}
          className="inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md shadow-sm text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:opacity-50 disabled:cursor-not-allowed transition-opacity duration-200"
          aria-label="Send message"
        >
          {isLoading ? (
            <>
              <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-white mr-2"></div>
              <span className="sr-only">Sending message...</span>
            </>
          ) : (
            <PaperAirplaneIcon className="h-4 w-4" aria-hidden="true" />
          )}
        </button>
      </form>
      
      <div id="input-help" className="mt-2 text-xs text-gray-500">
        Press Enter to send, Shift+Enter for new line, Escape to clear, ↑ to recall last message
        {currentWorkspace && (
          <span className="ml-2">
            • Press Ctrl/Cmd+N for new session
          </span>
        )}
      </div>
    </div>
  );
}