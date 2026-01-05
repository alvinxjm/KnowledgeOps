import React from 'react';
import { ChatMessage as ChatMessageType, MessageStatus as MessageStatusType, Citation } from '@/types';
import { UserIcon, ComputerDesktopIcon, DocumentIcon, ExclamationTriangleIcon, ArrowPathIcon } from '@heroicons/react/24/outline';
import MessageStatus from './MessageStatus';

interface ChatMessageProps {
  message: ChatMessageType;
  status?: MessageStatusType;
  onRetry?: () => void;
  error?: string;
  onCitationClick?: (citation: Citation) => void;
}

export default function ChatMessage({ message, status, onRetry, error, onCitationClick }: ChatMessageProps) {
  const isUser = message.role === 'user';
  const currentStatus = status || message.status;

  const formatCitation = (citation: Citation) => {
    if (citation.page_number) {
      return `${citation.filename}, page ${citation.page_number}`;
    } else if (citation.section_path) {
      return `${citation.filename}, ${citation.section_path}`;
    } else {
      return citation.filename;
    }
  };

  const handleCitationClick = (citation: Citation) => {
    if (onCitationClick) {
      onCitationClick(citation);
    }
  };

  // Enhanced message formatting with better line breaks and spacing
  const formatMessageContent = (content: string) => {
    // Split by double newlines for paragraphs
    const paragraphs = content.split('\n\n');
    
    return paragraphs.map((paragraph, index) => (
      <div key={index} className={index > 0 ? 'mt-3' : ''}>
        {paragraph.split('\n').map((line, lineIndex) => (
          <React.Fragment key={lineIndex}>
            {lineIndex > 0 && <br />}
            {line}
          </React.Fragment>
        ))}
      </div>
    ));
  };

  return (
    <div className={`flex ${isUser ? 'justify-end' : 'justify-start'} mb-4`}>
      <div className={`flex max-w-3xl ${isUser ? 'flex-row-reverse' : 'flex-row'}`}>
        <div className={`flex-shrink-0 ${isUser ? 'ml-3' : 'mr-3'}`}>
          <div className={`w-8 h-8 rounded-full flex items-center justify-center ${
            isUser ? 'bg-blue-500' : 'bg-gray-500'
          }`}>
            {isUser ? (
              <UserIcon className="w-5 h-5 text-white" />
            ) : (
              <ComputerDesktopIcon className="w-5 h-5 text-white" />
            )}
          </div>
        </div>
        
        <div className={`flex flex-col ${isUser ? 'items-end' : 'items-start'}`}>
          <div className={`px-4 py-2 rounded-lg ${
            isUser 
              ? 'bg-blue-500 text-white' 
              : 'bg-gray-100 text-gray-900'
          }`}>
            <div className="break-words">
              {formatMessageContent(message.content)}
            </div>
          </div>
          
          {/* Message Status and Error Handling */}
          {isUser && currentStatus && (
            <div className="mt-1 flex items-center space-x-2">
              <MessageStatus status={currentStatus} />
              {currentStatus === 'error' && onRetry && (
                <button
                  onClick={onRetry}
                  className="text-xs text-red-600 hover:text-red-800 flex items-center space-x-1"
                  title="Retry sending message"
                >
                  <ArrowPathIcon className="w-3 h-3" />
                  <span>Retry</span>
                </button>
              )}
            </div>
          )}
          
          {/* Error Message */}
          {error && (
            <div className="mt-1 text-xs text-red-600 flex items-center space-x-1">
              <ExclamationTriangleIcon className="w-3 h-3" />
              <span>{error}</span>
            </div>
          )}
          
          {/* Citations */}
          {message.citations && message.citations.length > 0 && (
            <div className="mt-2 max-w-full">
              <div className="text-xs text-gray-500 mb-1">Sources:</div>
              <div className="flex flex-wrap gap-1">
                {message.citations.map((citation, index) => (
                  <button
                    key={index}
                    onClick={() => handleCitationClick(citation)}
                    className="inline-flex items-center px-2 py-1 bg-gray-50 border border-gray-200 rounded text-xs text-gray-700 hover:bg-blue-50 hover:border-blue-300 hover:text-blue-800 transition-colors duration-150 cursor-pointer focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-1"
                    title={`Click to highlight in ${citation.filename}`}
                    aria-label={`View source: ${formatCitation(citation)}`}
                  >
                    <DocumentIcon className="w-3 h-3 mr-1" />
                    {formatCitation(citation)}
                  </button>
                ))}
              </div>
            </div>
          )}
          
          <div className="text-xs text-gray-400 mt-1">
            {new Date(message.created_at).toLocaleTimeString()}
          </div>
        </div>
      </div>
    </div>
  );
}