import React, { useState } from 'react';
import { 
  CheckCircleIcon, 
  ExclamationCircleIcon,
  ArrowPathIcon,
  DocumentIcon
} from '@heroicons/react/24/outline';
import { ProgressInfo } from '@/types';

interface ProgressItem {
  progressId: string;
  filename: string;
  progress: ProgressInfo | null;
}

interface ProgressTrackerProps {
  progressItems: ProgressItem[];
  onProgressComplete: (progressId: string) => void;
  onRemoveProgress: (progressId: string) => void;
}

export default function ProgressTracker({ 
  progressItems, 
  onProgressComplete, 
  onRemoveProgress 
}: ProgressTrackerProps) {
  // Check if progress item is completed
  const isCompleted = (item: ProgressItem) => {
    return item.progress?.current_state === 'COMPLETED' || item.progress?.progress_percentage === 100;
  };

  // Get appropriate icon based on state
  const getStateIcon = (item: ProgressItem) => {
    if (isCompleted(item)) {
      return <CheckCircleIcon className="h-5 w-5 text-green-500" />;
    }
    return <ArrowPathIcon className="h-5 w-5 text-blue-500 animate-spin" />;
  };

  // Get appropriate text based on state
  const getStateText = (item: ProgressItem) => {
    if (isCompleted(item)) {
      return 'Processing completed!';
    }
    return 'Processing document...';
  };

  // Get appropriate progress bar color
  const getProgressColor = (item: ProgressItem) => {
    if (isCompleted(item)) {
      return 'bg-green-500';
    }
    return 'bg-blue-500';
  };

  // Get progress percentage
  const getProgressPercentage = (item: ProgressItem) => {
    if (isCompleted(item)) {
      return 100;
    }
    return item.progress?.progress_percentage || 30; // Use actual percentage or default to 30
  };

  if (progressItems.length === 0) {
    return null;
  }

  return (
    <div className="bg-white border border-gray-200 rounded-lg p-4">
      <h3 className="text-lg font-medium text-gray-900 mb-4">
        Processing Status
      </h3>
      
      <div className="space-y-4">
        {progressItems.map((item) => (
          <div key={item.progressId} className="border border-gray-200 rounded-lg p-4">
            <div className="flex items-center justify-between mb-2">
              <div className="flex items-center space-x-3">
                <DocumentIcon className="h-5 w-5 text-gray-400" />
                <span className="text-sm font-medium text-gray-900">
                  {item.filename}
                </span>
              </div>
              
              <div className="flex items-center space-x-2">
                {getStateIcon(item)}
                <span className={`text-sm ${isCompleted(item) ? 'text-green-600' : 'text-gray-600'}`}>
                  {getStateText(item)}
                </span>
                
                <button
                  onClick={() => onRemoveProgress(item.progressId)}
                  className="text-gray-400 hover:text-gray-600 ml-2"
                >
                  ×
                </button>
              </div>
            </div>
            
            <div className="w-full bg-gray-200 rounded-full h-2 mb-2">
              <div
                className={`h-2 rounded-full transition-all duration-300 ${getProgressColor(item)}`}
                style={{ width: `${getProgressPercentage(item)}%` }}
              ></div>
            </div>
            
            <div className="flex justify-between text-xs text-gray-500">
              <span>{isCompleted(item) ? 'Completed' : 'Processing...'}</span>
              <span className={isCompleted(item) ? 'text-green-600' : 'text-blue-600'}>
                {isCompleted(item) 
                  ? 'Document is now available in your list' 
                  : 'Document will appear in the list when ready'
                }
              </span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}