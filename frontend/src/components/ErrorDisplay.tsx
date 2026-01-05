import React from 'react';
import { 
  ExclamationTriangleIcon, 
  ArrowPathIcon, 
  WifiIcon,
  ServerIcon,
  DocumentTextIcon,
  InformationCircleIcon
} from '@heroicons/react/24/outline';
import { ErrorInfo } from '@/utils/errorUtils';

interface ErrorDisplayProps {
  error: ErrorInfo;
  onRetry?: () => void;
  onDismiss?: () => void;
  isRetrying?: boolean;
  className?: string;
}

export default function ErrorDisplay({ 
  error, 
  onRetry, 
  onDismiss, 
  isRetrying = false,
  className = ''
}: ErrorDisplayProps) {
  const getIcon = () => {
    switch (error.type) {
      case 'network':
        return <WifiIcon className="w-5 h-5" />;
      case 'service':
        return <ServerIcon className="w-5 h-5" />;
      case 'validation':
        return <DocumentTextIcon className="w-5 h-5" />;
      default:
        return <ExclamationTriangleIcon className="w-5 h-5" />;
    }
  };

  const getColorClasses = () => {
    switch (error.type) {
      case 'network':
        return 'bg-orange-50 border-orange-200 text-orange-800';
      case 'service':
        return 'bg-red-50 border-red-200 text-red-800';
      case 'validation':
        return 'bg-yellow-50 border-yellow-200 text-yellow-800';
      default:
        return 'bg-red-50 border-red-200 text-red-800';
    }
  };

  const getButtonColorClasses = () => {
    switch (error.type) {
      case 'network':
        return 'text-orange-600 hover:text-orange-800 border-orange-300 hover:border-orange-400';
      case 'service':
        return 'text-red-600 hover:text-red-800 border-red-300 hover:border-red-400';
      case 'validation':
        return 'text-yellow-600 hover:text-yellow-800 border-yellow-300 hover:border-yellow-400';
      default:
        return 'text-red-600 hover:text-red-800 border-red-300 hover:border-red-400';
    }
  };

  return (
    <div className={`rounded-md border p-4 ${getColorClasses()} ${className}`}>
      <div className="flex">
        <div className="flex-shrink-0">
          {getIcon()}
        </div>
        <div className="ml-3 flex-1">
          <h3 className="text-sm font-medium">
            {error.type === 'network' && 'Connection Problem'}
            {error.type === 'service' && 'Service Error'}
            {error.type === 'validation' && 'Input Error'}
            {error.type === 'unknown' && 'Unexpected Error'}
          </h3>
          <div className="mt-2 text-sm">
            <p>{error.message}</p>
            {error.userAction && (
              <div className="mt-2 flex items-start">
                <InformationCircleIcon className="w-4 h-4 mr-1 mt-0.5 flex-shrink-0" />
                <p className="text-xs">{error.userAction}</p>
              </div>
            )}
          </div>
          <div className="mt-4 flex space-x-2">
            {error.canRetry && onRetry && (
              <button
                type="button"
                onClick={onRetry}
                disabled={isRetrying}
                className={`inline-flex items-center px-3 py-1.5 border text-xs font-medium rounded-md focus:outline-none focus:ring-2 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed ${getButtonColorClasses()}`}
              >
                {isRetrying ? (
                  <>
                    <div className="animate-spin rounded-full h-3 w-3 border-b-2 border-current mr-1"></div>
                    Retrying...
                  </>
                ) : (
                  <>
                    <ArrowPathIcon className="w-3 h-3 mr-1" />
                    Try Again
                  </>
                )}
              </button>
            )}
            {onDismiss && (
              <button
                type="button"
                onClick={onDismiss}
                className={`inline-flex items-center px-3 py-1.5 border text-xs font-medium rounded-md focus:outline-none focus:ring-2 focus:ring-offset-2 ${getButtonColorClasses()}`}
              >
                Dismiss
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}