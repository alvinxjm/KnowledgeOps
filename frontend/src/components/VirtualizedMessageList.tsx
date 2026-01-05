/**
 * Virtualized message list component for performance optimization
 */

import React, { useState, useEffect, useRef, useCallback, useMemo } from 'react';
import { ChatMessage as ChatMessageType, MessageStatus, Citation } from '@/types';
import OptimizedChatMessage from './OptimizedChatMessage';
import TypingIndicator from './TypingIndicator';

interface VirtualizedMessageListProps {
  messages: ChatMessageType[];
  messageStatuses: Map<string, any>;
  onRetryMessage: (messageId: string, content: string) => void;
  isTyping: boolean;
  className?: string;
  onCitationClick?: (citation: Citation) => void;
}

interface VirtualItem {
  index: number;
  height: number;
  offset: number;
}

const ESTIMATED_MESSAGE_HEIGHT = 120; // Estimated height per message in pixels
const OVERSCAN = 5; // Number of items to render outside visible area
const SCROLL_DEBOUNCE_MS = 16; // ~60fps

export default function VirtualizedMessageList({
  messages,
  messageStatuses,
  onRetryMessage,
  isTyping,
  className = '',
  onCitationClick
}: VirtualizedMessageListProps) {
  const [scrollTop, setScrollTop] = useState(0);
  const [containerHeight, setContainerHeight] = useState(0);
  const [itemHeights, setItemHeights] = useState<Map<number, number>>(new Map());
  const [shouldAutoScroll, setShouldAutoScroll] = useState(true);
  
  const containerRef = useRef<HTMLDivElement>(null);
  const scrollTimeoutRef = useRef<NodeJS.Timeout>();
  const itemRefs = useRef<Map<number, HTMLDivElement>>(new Map());
  const lastScrollTop = useRef(0);
  const isScrollingToBottom = useRef(false);

  // Calculate virtual items based on scroll position
  const virtualItems = useMemo(() => {
    if (!containerHeight || messages.length === 0) return [];

    const items: VirtualItem[] = [];
    let offset = 0;

    for (let i = 0; i < messages.length; i++) {
      const height = itemHeights.get(i) || ESTIMATED_MESSAGE_HEIGHT;
      items.push({
        index: i,
        height,
        offset
      });
      offset += height;
    }

    return items;
  }, [messages.length, containerHeight, itemHeights]);

  // Calculate which items should be visible
  const visibleItems = useMemo(() => {
    if (virtualItems.length === 0) return [];

    const start = Math.max(0, 
      virtualItems.findIndex(item => item.offset + item.height >= scrollTop) - OVERSCAN
    );
    
    const end = Math.min(virtualItems.length - 1,
      virtualItems.findIndex(item => item.offset > scrollTop + containerHeight) + OVERSCAN
    );

    return virtualItems.slice(start, end === -1 ? virtualItems.length : end + 1);
  }, [virtualItems, scrollTop, containerHeight]);

  // Total height of all items
  const totalHeight = useMemo(() => {
    return virtualItems.reduce((sum, item) => sum + item.height, 0);
  }, [virtualItems]);

  // Update container height on resize
  useEffect(() => {
    const updateHeight = () => {
      if (containerRef.current) {
        setContainerHeight(containerRef.current.clientHeight);
      }
    };

    updateHeight();
    window.addEventListener('resize', updateHeight);
    return () => window.removeEventListener('resize', updateHeight);
  }, []);

  // Handle scroll events with debouncing
  const handleScroll = useCallback((e: React.UIEvent<HTMLDivElement>) => {
    const newScrollTop = e.currentTarget.scrollTop;
    const maxScrollTop = e.currentTarget.scrollHeight - e.currentTarget.clientHeight;
    
    setScrollTop(newScrollTop);
    
    // Determine if user is near bottom (within 100px)
    const isNearBottom = newScrollTop >= maxScrollTop - 100;
    
    // Update auto-scroll behavior
    if (!isScrollingToBottom.current) {
      setShouldAutoScroll(isNearBottom);
    }
    
    lastScrollTop.current = newScrollTop;

    // Clear existing timeout
    if (scrollTimeoutRef.current) {
      clearTimeout(scrollTimeoutRef.current);
    }

    // Debounce scroll end detection
    scrollTimeoutRef.current = setTimeout(() => {
      isScrollingToBottom.current = false;
    }, 150);
  }, []);

  // Smooth scroll to bottom
  const scrollToBottom = useCallback((smooth: boolean = true) => {
    if (containerRef.current) {
      isScrollingToBottom.current = true;
      containerRef.current.scrollTo({
        top: containerRef.current.scrollHeight,
        behavior: smooth ? 'smooth' : 'auto'
      });
    }
  }, []);

  // Auto-scroll when new messages arrive
  useEffect(() => {
    if (shouldAutoScroll && messages.length > 0) {
      // Small delay to ensure DOM is updated
      setTimeout(() => scrollToBottom(), 50);
    }
  }, [messages.length, shouldAutoScroll, scrollToBottom]);

  // Auto-scroll when typing indicator appears
  useEffect(() => {
    if (isTyping && shouldAutoScroll) {
      setTimeout(() => scrollToBottom(), 50);
    }
  }, [isTyping, shouldAutoScroll, scrollToBottom]);

  // Update item heights when items are rendered
  const updateItemHeight = useCallback((index: number, height: number) => {
    setItemHeights(prev => {
      const current = prev.get(index);
      if (current !== height) {
        const newMap = new Map(prev);
        newMap.set(index, height);
        return newMap;
      }
      return prev;
    });
  }, []);

  // Intersection observer to measure item heights
  useEffect(() => {
    const observer = new ResizeObserver((entries) => {
      entries.forEach((entry) => {
        const element = entry.target as HTMLDivElement;
        const index = parseInt(element.dataset.index || '0', 10);
        const height = entry.contentRect.height;
        updateItemHeight(index, height);
      });
    });

    // Observe all current item refs
    itemRefs.current.forEach((element) => {
      observer.observe(element);
    });

    return () => observer.disconnect();
  }, [updateItemHeight, visibleItems]);

  // Cleanup timeouts
  useEffect(() => {
    return () => {
      if (scrollTimeoutRef.current) {
        clearTimeout(scrollTimeoutRef.current);
      }
    };
  }, []);

  // Render message item
  const renderMessage = useCallback((item: VirtualItem) => {
    const message = messages[item.index];
    const statusInfo = messageStatuses.get(message.id) || messageStatuses.get(message.temp_id || '');

    return (
      <div
        key={message.id}
        data-index={item.index}
        ref={(el) => {
          if (el) {
            itemRefs.current.set(item.index, el);
          } else {
            itemRefs.current.delete(item.index);
          }
        }}
        style={{
          position: 'absolute',
          top: item.offset,
          left: 0,
          right: 0,
          minHeight: item.height
        }}
      >
        <div className="px-4 py-2">
          <OptimizedChatMessage
            message={message}
            status={statusInfo?.status || message.status}
            onRetry={statusInfo?.canRetry ? () => onRetryMessage(message.id, message.content) : undefined}
            error={statusInfo?.error}
            onCitationClick={onCitationClick}
          />
        </div>
      </div>
    );
  }, [messages, messageStatuses, onRetryMessage, onCitationClick]);

  // Show loading state if no messages
  if (messages.length === 0) {
    return (
      <div className={`flex-1 flex items-center justify-center ${className}`}>
        <div className="text-center text-gray-500">
          <p>No messages yet</p>
        </div>
      </div>
    );
  }

  return (
    <div className={`flex-1 relative ${className}`}>
      <div
        ref={containerRef}
        className="h-full overflow-auto"
        onScroll={handleScroll}
        style={{ scrollBehavior: 'auto' }}
      >
        {/* Virtual container with total height */}
        <div
          style={{
            height: totalHeight + (isTyping ? 60 : 0), // Add space for typing indicator
            position: 'relative'
          }}
        >
          {/* Render visible items */}
          {visibleItems.map(renderMessage)}
          
          {/* Typing indicator at the bottom */}
          {isTyping && (
            <div
              style={{
                position: 'absolute',
                top: totalHeight,
                left: 0,
                right: 0,
                height: 60
              }}
            >
              <div className="px-4 py-2">
                <TypingIndicator 
                  isVisible={true} 
                  message="AI is generating response..."
                />
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Scroll to bottom button */}
      {!shouldAutoScroll && (
        <button
          onClick={() => {
            setShouldAutoScroll(true);
            scrollToBottom();
          }}
          className="absolute bottom-4 right-4 bg-blue-600 text-white p-2 rounded-full shadow-lg hover:bg-blue-700 transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2"
          aria-label="Scroll to bottom"
        >
          <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M19 14l-7 7m0 0l-7-7m7 7V3" />
          </svg>
        </button>
      )}
    </div>
  );
}