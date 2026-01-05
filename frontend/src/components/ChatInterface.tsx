import React, { useState, useEffect, useRef, useCallback, useMemo } from 'react';
import { useWorkspace } from '@/hooks/useWorkspace';
import { cachedChatService } from '@/services/cachedChatService';
import { documentService } from '@/services/documentService';
import { useLazySessionLoading } from '@/hooks/useLazySessionLoading';
import { useScrollPosition } from '@/hooks/useScrollPosition';
import { ChatSession, ChatMessage as ChatMessageType, MessageStatus, MessageStatusInfo, Citation } from '@/types';
import ChatSessionSidebar from './ChatSessionSidebar';
import OptimizedChatMessage from './OptimizedChatMessage';
import VirtualizedMessageList from './VirtualizedMessageList';
import ChatInput from './ChatInput';
import TypingIndicator from './TypingIndicator';
import ErrorDisplay from './ErrorDisplay';
import NetworkStatus from './NetworkStatus';
import ErrorBoundary from './ErrorBoundary';
import EmptyWorkspaceGuide from './EmptyWorkspaceGuide';
import EmptyStateExamples from './EmptyStateExamples';
import DocumentHighlighter from './DocumentHighlighter';
import { ChatBubbleLeftRightIcon } from '@heroicons/react/24/outline';
import { 
  categorizeError, 
  retryWithBackoff, 
  InputPreserver, 
  NetworkChecker,
  ErrorInfo,
  DEFAULT_RETRY_CONFIG
} from '@/utils/errorUtils';

export default function ChatInterface() {
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [currentSession, setCurrentSession] = useState<ChatSession | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isSending, setIsSending] = useState(false);
  const [error, setError] = useState<ErrorInfo | null>(null);
  const [searchQuery, setSearchQuery] = useState('');
  const [isRetrying, setIsRetrying] = useState(false);
  const [hasDocuments, setHasDocuments] = useState(true);
  const [isOnline, setIsOnline] = useState(NetworkChecker.getStatus());
  
  // New state for message status tracking
  const [messageStatuses, setMessageStatuses] = useState<Map<string, MessageStatusInfo>>(new Map());
  const [lastUserMessage, setLastUserMessage] = useState('');
  const [isTyping, setIsTyping] = useState(false);
  const [selectedCitation, setSelectedCitation] = useState<Citation | null>(null);
  
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const chatInterfaceRef = useRef<HTMLDivElement>(null);
  const messagesContainerRef = useRef<HTMLDivElement>(null);
  const { currentWorkspace } = useWorkspace();
  const inputPreserver = InputPreserver.getInstance();

  // Use lazy session loading hook
  const {
    messages,
    isLoading: isLoadingMessages,
    error: messagesError,
    loadSession,
    preloadAdjacentSessions,
    setMessages,
    addMessage,
    updateMessage,
    removeMessage
  } = useLazySessionLoading();

  // Use scroll position management
  const {
    saveScrollPosition,
    restoreScrollPosition,
    clearScrollPosition
  } = useScrollPosition({
    sessionId: currentSession?.id || null,
    enabled: true
  });

  // Determine if we should use virtualization (for sessions with many messages)
  const shouldUseVirtualization = useMemo(() => {
    return messages.length > 100; // Use virtualization for sessions with >100 messages
  }, [messages.length]);

  // Memoized scroll function
  const scrollToBottom = useCallback(() => {
    if (shouldUseVirtualization) {
      // Virtualized list handles its own scrolling
      return;
    }
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [shouldUseVirtualization]);

  // Memoized keyboard shortcut handler
  const handleKeyDown = useCallback((e: KeyboardEvent) => {
    // Ctrl/Cmd+N for new session
    if ((e.ctrlKey || e.metaKey) && e.key === 'n') {
      e.preventDefault();
      handleNewSession();
    }
  }, []);

  // Memoized session index calculation
  const currentSessionIndex = useMemo(() => {
    if (!currentSession) return -1;
    return sessions.findIndex(s => s.id === currentSession.id);
  }, [sessions, currentSession]);

  useEffect(() => {
    // Add keyboard event listener
    const chatInterface = chatInterfaceRef.current;
    if (chatInterface) {
      chatInterface.addEventListener('keydown', handleKeyDown);
      return () => {
        chatInterface.removeEventListener('keydown', handleKeyDown);
      };
    }
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  // Network status monitoring
  useEffect(() => {
    const unsubscribe = NetworkChecker.addListener(setIsOnline);
    return unsubscribe;
  }, []);

  // Clear error when network comes back online
  useEffect(() => {
    if (isOnline && error?.type === 'network') {
      setError(null);
    }
  }, [isOnline, error]);

  // Enhanced error handling
  const handleError = (err: any, context: string = 'operation') => {
    console.error(`Error in ${context}:`, err);
    const errorInfo = categorizeError(err);
    setError(errorInfo);
    
    // Preserve user input for retry
    if (context === 'send-message' && lastUserMessage) {
      inputPreserver.preserve(`retry-message-${currentWorkspace?.id}`, lastUserMessage);
    }
  };

  const clearError = () => {
    setError(null);
  };

  const retryLastOperation = async () => {
    if (!error || !error.canRetry) return;
    
    setIsRetrying(true);
    setError(null);
    
    try {
      // Check if there's a preserved message to retry
      const preservedMessage = inputPreserver.retrieve(`retry-message-${currentWorkspace?.id}`);
      if (preservedMessage) {
        await handleSendMessage(preservedMessage);
        inputPreserver.clear(`retry-message-${currentWorkspace?.id}`);
      } else {
        // Retry fetching sessions if that was the last operation
        await fetchSessions();
      }
    } catch (err) {
      handleError(err, 'retry');
    } finally {
      setIsRetrying(false);
    }
  };

  // Utility functions for message status management
  const updateMessageStatus = (messageId: string, status: MessageStatus, error?: string) => {
    setMessageStatuses(prev => {
      const newMap = new Map(prev);
      const currentStatus = newMap.get(messageId) || { status: 'sending', retryCount: 0, canRetry: true };
      newMap.set(messageId, {
        ...currentStatus,
        status,
        error,
        canRetry: status === 'error' && currentStatus.retryCount < 3
      });
      return newMap;
    });
  };

  const generateTempId = () => `temp-${Date.now()}-${Math.random().toString(36).substring(2, 9)}`;

  const retryMessage = async (messageId: string, content: string) => {
    if (!currentWorkspace) return;

    // Update retry count and status
    setMessageStatuses(prev => {
      const newMap = new Map(prev);
      const currentStatus = newMap.get(messageId) || { status: 'error', retryCount: 0, canRetry: true };
      newMap.set(messageId, {
        ...currentStatus,
        status: 'retrying',
        retryCount: currentStatus.retryCount + 1,
        error: undefined
      });
      return newMap;
    });

    try {
      // Show typing indicator during retry
      setIsTyping(true);

      const response = await retryWithBackoff(
        () => cachedChatService.sendMessage(currentWorkspace.id, content),
        { ...DEFAULT_RETRY_CONFIG, maxRetries: 2 }
      );

      if (response.data) {
        // Update session if it's new
        if (!currentSession) {
          const sessionResponse = await cachedChatService.getChatSessions(currentWorkspace.id);
          if (sessionResponse.data) {
            setSessions(sessionResponse.data);
            const newSession = sessionResponse.data.find(s => s.id === response.data!.user_message.session_id);
            if (newSession) {
              setCurrentSession(newSession);
            }
          }
        }

        // Hide typing indicator
        setIsTyping(false);

        // Replace temp message with real messages
        setMessages(prev => {
          const filtered = prev.filter(m => m.id !== messageId);
          return [...filtered, response.data!.user_message, response.data!.assistant_message];
        });

        // Update status to delivered
        updateMessageStatus(response.data.user_message.id, 'delivered');
        
        // Remove temp message status
        setMessageStatuses(prev => {
          const newMap = new Map(prev);
          newMap.delete(messageId);
          return newMap;
        });

        // Refresh sessions to update timestamps
        fetchSessions();
      }
    } catch (error: any) {
      setIsTyping(false); // Hide typing indicator on error
      const errorInfo = categorizeError(error);
      updateMessageStatus(messageId, 'error', errorInfo.message);
    }
  };

  const fetchSessions = useCallback(async () => {
    if (!currentWorkspace) {
      setSessions([]);
      setCurrentSession(null);
      return;
    }

    try {
      setIsLoading(true);
      clearError();
      
      const response = await retryWithBackoff(
        () => cachedChatService.getChatSessions(currentWorkspace.id),
        DEFAULT_RETRY_CONFIG
      );
      
      if (response.data) {
        setSessions(response.data);
        
        // If no current session and we have sessions, select the most recent one
        if (!currentSession && response.data.length > 0) {
          const mostRecent = response.data.sort((a, b) => 
            new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime()
          )[0];
          setCurrentSession(mostRecent);
        }
      }
    } catch (error: any) {
      handleError(error, 'fetch-sessions');
    } finally {
      setIsLoading(false);
    }
  }, [currentWorkspace, currentSession]);

  // Optimized session selection with preloading and scroll position management
  const handleSessionSelect = useCallback(async (session: ChatSession) => {
    if (currentSession?.id === session.id) return;
    
    // Save current scroll position before switching
    if (currentSession && messagesContainerRef.current) {
      saveScrollPosition(messagesContainerRef.current);
    }
    
    setCurrentSession(session);
    clearError();
    
    // Load session messages
    await loadSession(session.id);
    
    // Restore scroll position after loading
    setTimeout(() => {
      if (messagesContainerRef.current) {
        restoreScrollPosition(messagesContainerRef.current);
      }
    }, 100);
    
    // Preload adjacent sessions for faster switching
    const sessionIndex = sessions.findIndex(s => s.id === session.id);
    if (sessionIndex !== -1) {
      preloadAdjacentSessions(sessions, sessionIndex);
    }
  }, [currentSession, sessions, loadSession, preloadAdjacentSessions, saveScrollPosition, restoreScrollPosition]);

  // Check for documents in workspace
  const checkWorkspaceDocuments = async () => {
    if (!currentWorkspace) {
      setHasDocuments(false);
      return;
    }

    try {
      const response = await documentService.getDocuments(currentWorkspace.id);
      setHasDocuments(response.data ? response.data.length > 0 : false);
    } catch (error) {
      // If we can't check documents, assume they exist to avoid blocking chat
      setHasDocuments(true);
    }
  };

  useEffect(() => {
    checkWorkspaceDocuments();
  }, [currentWorkspace]);

  useEffect(() => {
    fetchSessions();
  }, [fetchSessions]);

  // Load messages when session changes
  useEffect(() => {
    if (currentSession) {
      loadSession(currentSession.id);
      
      // Preload adjacent sessions
      if (currentSessionIndex !== -1) {
        preloadAdjacentSessions(sessions, currentSessionIndex);
      }
    }
  }, [currentSession, loadSession, currentSessionIndex, sessions, preloadAdjacentSessions]);

  const handleNewSession = useCallback(async () => {
    if (!currentWorkspace) return;

    try {
      clearError();
      
      const response = await retryWithBackoff(
        () => cachedChatService.createChatSession(currentWorkspace.id),
        DEFAULT_RETRY_CONFIG
      );
      
      if (response.data) {
        setSessions(prev => [response.data!, ...prev]);
        setCurrentSession(response.data);
      }
    } catch (error: any) {
      handleError(error, 'create-session');
    }
  }, [currentWorkspace]);

  const handleDeleteSession = useCallback(async (sessionId: string) => {
    try {
      clearError();
      
      // Clear scroll position for deleted session
      clearScrollPosition(sessionId);
      
      await retryWithBackoff(
        () => cachedChatService.deleteSession(sessionId),
        { ...DEFAULT_RETRY_CONFIG, maxRetries: 2 }
      );
      
      // Remove session from UI state
      setSessions(prev => prev.filter(session => session.id !== sessionId));
      
      // Handle active session management after deletion
      if (currentSession?.id === sessionId) {
        const remainingSessions = sessions.filter(session => session.id !== sessionId);
        if (remainingSessions.length > 0) {
          // Select the most recent remaining session
          const mostRecent = remainingSessions.sort((a, b) => 
            new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime()
          )[0];
          setCurrentSession(mostRecent);
        } else {
          // No sessions left, show empty state
          setCurrentSession(null);
        }
      }
    } catch (error: any) {
      handleError(error, 'delete-session');
      throw error; // Re-throw to let the component handle loading states
    }
  }, [currentSession, sessions, clearScrollPosition]);

  const handleRenameSession = useCallback(async (sessionId: string, newTitle: string) => {
    try {
      clearError();
      
      const response = await retryWithBackoff(
        () => cachedChatService.updateSessionTitle(sessionId, newTitle),
        DEFAULT_RETRY_CONFIG
      );
      
      if (response.data) {
        // Update session in UI state
        setSessions(prev => prev.map(session => 
          session.id === sessionId 
            ? { ...session, title: response.data!.title, updated_at: response.data!.updated_at }
            : session
        ));
        
        // Update current session if it's the one being renamed
        if (currentSession?.id === sessionId) {
          setCurrentSession(prev => prev ? { ...prev, title: response.data!.title, updated_at: response.data!.updated_at } : null);
        }
      }
    } catch (error: any) {
      handleError(error, 'rename-session');
      throw error; // Re-throw to let the component handle loading states
    }
  }, [currentSession]);

  const handleSearchChange = useCallback((query: string) => {
    setSearchQuery(query);
  }, []);

  const handleCitationClick = useCallback((citation: Citation) => {
    setSelectedCitation(citation);
  }, []);

  const handleCloseCitationViewer = useCallback(() => {
    setSelectedCitation(null);
  }, []);

  const handleExampleClick = useCallback((example: string) => {
    handleSendMessage(example);
  }, []);

  const handleSendMessage = async (messageContent: string) => {
    if (!currentWorkspace || isSending) return;

    // Store last user message for recall functionality
    setLastUserMessage(messageContent);

    // Generate temporary ID for optimistic update
    const tempId = generateTempId();
    
    // Add user message to UI immediately with sending status
    const userMessage: ChatMessageType = {
      id: tempId,
      session_id: currentSession?.id || '',
      role: 'user',
      content: messageContent,
      created_at: new Date().toISOString(),
      status: 'sending',
      temp_id: tempId,
    };
    
    // Use functional update to avoid stale closure
    setMessages(prev => [...prev, userMessage]);
    updateMessageStatus(tempId, 'sending');

    try {
      setIsSending(true);
      clearError();

      // Update user message status to delivered immediately after sending
      updateMessageStatus(tempId, 'delivered');

      // Show typing indicator while waiting for AI response
      setIsTyping(true);

      const response = await retryWithBackoff(
        () => cachedChatService.sendMessage(currentWorkspace.id, messageContent),
        DEFAULT_RETRY_CONFIG
      );

      if (response.data) {
        // Update session if it's new
        if (!currentSession) {
          const sessionResponse = await cachedChatService.getChatSessions(currentWorkspace.id);
          if (sessionResponse.data) {
            setSessions(sessionResponse.data);
            const newSession = sessionResponse.data.find(s => s.id === response.data!.user_message.session_id);
            if (newSession) {
              setCurrentSession(newSession);
            }
          }
        }

        // Hide typing indicator
        setIsTyping(false);

        // Replace temp user message and add both user and assistant messages
        setMessages(prev => {
          const filtered = prev.filter(m => m.id !== tempId);
          return [...filtered, 
            { ...response.data!.user_message, status: 'delivered' }, 
            response.data!.assistant_message
          ];
        });

        // Update status to delivered and remove temp status
        updateMessageStatus(response.data.user_message.id, 'delivered');
        setMessageStatuses(prev => {
          const newMap = new Map(prev);
          newMap.delete(tempId);
          return newMap;
        });

        // Refresh sessions to update timestamps
        fetchSessions();
      }
    } catch (error: any) {
      setIsTyping(false); // Hide typing indicator on error
      
      const errorInfo = categorizeError(error);
      
      // Check if it's an empty workspace error
      if (errorInfo.message.includes('no documents')) {
        setHasDocuments(false);
      }
      
      // Update temp message status to error instead of removing it
      updateMessageStatus(tempId, 'error', errorInfo.message);
      
      // Handle specific error types
      if (errorInfo.type === 'network' && !isOnline) {
        // Don't show additional error if we're already offline
        return;
      }
      
      handleError(error, 'send-message');
    } finally {
      setIsSending(false);
    }
  };

  if (!currentWorkspace) {
    return (
      <div className="flex items-center justify-center h-full">
        <div className="text-center">
          <ChatBubbleLeftRightIcon className="mx-auto h-12 w-12 text-gray-400" />
          <h3 className="mt-2 text-sm font-medium text-gray-900">No workspace selected</h3>
          <p className="mt-1 text-sm text-gray-500">
            Please select a workspace to start chatting with your documents.
          </p>
        </div>
      </div>
    );
  }

  return (
    <ErrorBoundary>
      <div 
        ref={chatInterfaceRef}
        className="flex h-full bg-white rounded-lg shadow-md overflow-hidden focus:outline-none"
        tabIndex={0}
        role="main"
        aria-label="Chat interface"
      >
        <ChatSessionSidebar
          sessions={sessions}
          currentSession={currentSession}
          onSessionSelect={handleSessionSelect}
          onNewSession={handleNewSession}
          onDeleteSession={handleDeleteSession}
          onRenameSession={handleRenameSession}
          isLoading={isLoading}
          searchQuery={searchQuery}
          onSearchChange={handleSearchChange}
        />
        
        <div className="flex-1 flex flex-col">
          {/* Network Status */}
          {!isOnline && (
            <div className="p-2 bg-red-50 border-b border-red-200">
              <NetworkStatus className="justify-center" />
            </div>
          )}
          
          {/* Error Display */}
          {error && (
            <div className="p-4 border-b">
              <ErrorDisplay
                error={error}
                onRetry={error.canRetry ? retryLastOperation : undefined}
                onDismiss={clearError}
                isRetrying={isRetrying}
              />
            </div>
          )}
          
          {currentSession ? (
            <>
              <div className="flex-1 overflow-y-auto p-4" ref={messagesContainerRef}>
                {messages.length === 0 ? (
                  <div className="flex items-center justify-center h-full">
                    {!hasDocuments ? (
                      <EmptyWorkspaceGuide 
                        workspaceName={currentWorkspace?.name}
                        onUploadClick={() => {
                          // Navigate to documents tab or trigger upload
                          // This would need to be implemented based on your routing
                          console.log('Navigate to upload documents');
                        }}
                      />
                    ) : (
                      <EmptyStateExamples 
                        onExampleClick={handleExampleClick}
                      />
                    )}
                  </div>
                ) : shouldUseVirtualization ? (
                  <VirtualizedMessageList
                    messages={messages}
                    messageStatuses={messageStatuses}
                    onRetryMessage={retryMessage}
                    isTyping={isTyping}
                    className="h-full"
                    onCitationClick={handleCitationClick}
                  />
                ) : (
                  <div className="space-y-4">
                    {messages.map((message) => {
                      const statusInfo = messageStatuses.get(message.id) || messageStatuses.get(message.temp_id || '');
                      return (
                        <OptimizedChatMessage 
                          key={message.id} 
                          message={message} 
                          status={statusInfo?.status || message.status}
                          onRetry={statusInfo?.canRetry ? () => retryMessage(message.id, message.content) : undefined}
                          error={statusInfo?.error}
                          onCitationClick={handleCitationClick}
                        />
                      );
                    })}
                    
                    {/* Typing Indicator */}
                    <TypingIndicator 
                      isVisible={isTyping} 
                      message="AI is generating response..."
                    />
                    
                    <div ref={messagesEndRef} />
                  </div>
                )}
              </div>
              
              <ChatInput
                onSendMessage={handleSendMessage}
                isLoading={isSending}
                disabled={!isOnline}
                lastMessage={lastUserMessage}
                workspaceId={currentWorkspace?.id}
                hasDocuments={hasDocuments}
                placeholder={!isOnline ? "No internet connection..." : undefined}
              />
            </>
          ) : (
            <div className="flex-1 flex items-center justify-center">
              <div className="text-center">
                <ChatBubbleLeftRightIcon className="mx-auto h-12 w-12 text-gray-400" />
                <h3 className="mt-2 text-sm font-medium text-gray-900">No chat selected</h3>
                <p className="mt-1 text-sm text-gray-500">
                  Select an existing chat or create a new one to get started.
                </p>
              </div>
            </div>
          )}
        </div>
      </div>
      
      {/* Document Highlighter Modal */}
      <DocumentHighlighter
        citation={selectedCitation}
        onClose={handleCloseCitationViewer}
      />
    </ErrorBoundary>
  );
}