import React from 'react';
import { ComputerDesktopIcon } from '@heroicons/react/24/outline';

interface TypingIndicatorProps {
  isVisible: boolean;
  message?: string;
  className?: string;
}

export default function TypingIndicator({ 
  isVisible, 
  message = 'AI is thinking...', 
  className = '' 
}: TypingIndicatorProps) {
  if (!isVisible) return null;

  return (
    <div className={`flex justify-start mb-4 ${className}`}>
      <div className="flex max-w-3xl">
        <div className="flex-shrink-0 mr-3">
          <div className="w-8 h-8 rounded-full flex items-center justify-center bg-gray-500">
            <ComputerDesktopIcon className="w-5 h-5 text-white" />
          </div>
        </div>
        
        <div className="flex flex-col items-start">
          <div className="px-4 py-2 rounded-lg bg-gray-100 text-gray-900">
            <div className="flex items-center space-x-1">
              <span className="text-sm text-gray-600">{message}</span>
              <div className="flex space-x-1 ml-2">
                <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" style={{ animationDelay: '0ms' }}></div>
                <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" style={{ animationDelay: '150ms' }}></div>
                <div className="w-2 h-2 bg-gray-400 rounded-full animate-bounce" style={{ animationDelay: '300ms' }}></div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}