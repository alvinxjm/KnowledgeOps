import React, { useState, useEffect } from 'react';
import { WifiIcon, ExclamationTriangleIcon } from '@heroicons/react/24/outline';
import { NetworkChecker } from '@/utils/errorUtils';

interface NetworkStatusProps {
  className?: string;
  showWhenOnline?: boolean;
}

export default function NetworkStatus({ 
  className = '', 
  showWhenOnline = false 
}: NetworkStatusProps) {
  const [isOnline, setIsOnline] = useState(NetworkChecker.getStatus());

  useEffect(() => {
    const unsubscribe = NetworkChecker.addListener(setIsOnline);
    return unsubscribe;
  }, []);

  if (isOnline && !showWhenOnline) {
    return null;
  }

  return (
    <div className={`flex items-center space-x-2 ${className}`}>
      {isOnline ? (
        <>
          <WifiIcon className="w-4 h-4 text-green-500" />
          <span className="text-sm text-green-600">Connected</span>
        </>
      ) : (
        <>
          <ExclamationTriangleIcon className="w-4 h-4 text-red-500" />
          <span className="text-sm text-red-600">No connection</span>
        </>
      )}
    </div>
  );
}