import React from 'react';
import { 
  CheckIcon, 
  ClockIcon, 
  ExclamationTriangleIcon,
  ArrowPathIcon 
} from '@heroicons/react/24/outline';

export type MessageStatus = 'sending' | 'delivered' | 'error' | 'retrying';

interface MessageStatusProps {
  status: MessageStatus;
  onRetry?: () => void;
  className?: string;
  showText?: boolean;
}

export default function MessageStatus({ 
  status, 
  onRetry, 
  className = '',
  showText = false 
}: MessageStatusProps) {
  const getStatusConfig = () => {
    switch (status) {
      case 'sending':
        return {
          icon: ClockIcon,
          color: 'text-gray-400',
          text: 'Sending...',
          animate: 'animate-pulse'
        };
      case 'delivered':
        return {
          icon: CheckIcon,
          color: 'text-green-500',
          text: 'Delivered',
          animate: ''
        };
      case 'error':
        return {
          icon: ExclamationTriangleIcon,
          color: 'text-red-500',
          text: 'Failed to send',
          animate: ''
        };
      case 'retrying':
        return {
          icon: ArrowPathIcon,
          color: 'text-blue-500',
          text: 'Retrying...',
          animate: 'animate-spin'
        };
      default:
        return {
          icon: ClockIcon,
          color: 'text-gray-400',
          text: '',
          animate: ''
        };
    }
  };

  const config = getStatusConfig();
  const IconComponent = config.icon;

  return (
    <div className={`flex items-center space-x-1 ${className}`}>
      <IconComponent 
        className={`h-4 w-4 ${config.color} ${config.animate}`}
        aria-hidden="true"
      />
      
      {showText && (
        <span className={`text-xs ${config.color}`}>
          {config.text}
        </span>
      )}
      
      {status === 'error' && onRetry && (
        <button
          onClick={onRetry}
          className="text-xs text-blue-600 hover:text-blue-800 underline ml-1 focus:outline-none focus:ring-2 focus:ring-blue-500 rounded"
          aria-label="Retry sending message"
        >
          Retry
        </button>
      )}
    </div>
  );
}