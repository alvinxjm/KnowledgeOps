import React, { useState, useRef, useEffect, useMemo } from 'react';
import { ChatSession } from '@/types';
import { 
  ChatBubbleLeftRightIcon, 
  PlusIcon,
  CalendarIcon,
  TrashIcon,
  PencilIcon,
  CheckIcon,
  XMarkIcon,
  MagnifyingGlassIcon,
  XCircleIcon
} from '@heroicons/react/24/outline';
import ConfirmDialog from './ConfirmDialog';
import { validateSessionTitle, sortSessionsByActivity, filterSessions } from '@/utils/sessionUtils';

interface ChatSessionSidebarProps {
  sessions: ChatSession[];
  currentSession: ChatSession | null;
  onSessionSelect: (session: ChatSession) => void;
  onNewSession: () => void;
  onDeleteSession: (sessionId: string) => void;
  onRenameSession?: (sessionId: string, newTitle: string) => void;
  isLoading: boolean;
  searchQuery?: string;
  onSearchChange?: (query: string) => void;
}

export default function ChatSessionSidebar({ 
  sessions, 
  currentSession, 
  onSessionSelect, 
  onNewSession,
  onDeleteSession,
  onRenameSession,
  isLoading,
  searchQuery = '',
  onSearchChange
}: ChatSessionSidebarProps) {
  const [hoveredSession, setHoveredSession] = useState<string | null>(null);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [sessionToDelete, setSessionToDelete] = useState<ChatSession | null>(null);
  const [isDeletingSession, setIsDeletingSession] = useState(false);
  const [editingSessionId, setEditingSessionId] = useState<string | null>(null);
  const [editingTitle, setEditingTitle] = useState('');
  const [isRenamingSession, setIsRenamingSession] = useState(false);
  const [renameError, setRenameError] = useState('');
  const [localSearchQuery, setLocalSearchQuery] = useState(searchQuery);
  const editInputRef = useRef<HTMLInputElement>(null);
  const searchInputRef = useRef<HTMLInputElement>(null);

  // Sync local search query with prop
  useEffect(() => {
    setLocalSearchQuery(searchQuery);
  }, [searchQuery]);

  // Focus input when editing starts
  useEffect(() => {
    if (editingSessionId && editInputRef.current) {
      editInputRef.current.focus();
      editInputRef.current.select();
    }
  }, [editingSessionId]);

  // Process and filter sessions
  const processedSessions = useMemo(() => {
    // First sort by activity (most recent first)
    const sortedSessions = sortSessionsByActivity(sessions);
    
    // Then filter by search query if provided
    const effectiveSearchQuery = onSearchChange ? localSearchQuery : searchQuery;
    if (effectiveSearchQuery.trim()) {
      return filterSessions(sortedSessions, effectiveSearchQuery);
    }
    
    return sortedSessions;
  }, [sessions, localSearchQuery, searchQuery, onSearchChange]);

  const handleSearchChange = (query: string) => {
    setLocalSearchQuery(query);
    if (onSearchChange) {
      onSearchChange(query);
    }
  };

  const handleSearchClear = () => {
    handleSearchChange('');
    if (searchInputRef.current) {
      searchInputRef.current.focus();
    }
  };
  const formatSessionTitle = (session: ChatSession) => {
    if (session.title) {
      return session.title;
    }
    return `Chat ${new Date(session.created_at).toLocaleDateString()}`;
  };

  const handleDeleteClick = (session: ChatSession, e: React.MouseEvent) => {
    e.stopPropagation(); // Prevent session selection
    setSessionToDelete(session);
    setShowDeleteConfirm(true);
  };

  const handleDeleteConfirm = async () => {
    if (!sessionToDelete) return;
    
    setIsDeletingSession(true);
    try {
      await onDeleteSession(sessionToDelete.id);
      setShowDeleteConfirm(false);
      setSessionToDelete(null);
    } catch (error) {
      console.error('Failed to delete session:', error);
      // Error handling will be managed by parent component
    } finally {
      setIsDeletingSession(false);
    }
  };

  const handleDeleteCancel = () => {
    if (isDeletingSession) return; // Prevent canceling during deletion
    setShowDeleteConfirm(false);
    setSessionToDelete(null);
  };

  const handleRenameClick = (session: ChatSession, e: React.MouseEvent) => {
    e.stopPropagation(); // Prevent session selection
    setEditingSessionId(session.id);
    setEditingTitle(session.title || '');
    setRenameError('');
  };

  const handleRenameSubmit = async (session: ChatSession) => {
    if (!onRenameSession || isRenamingSession) return;

    const trimmedTitle = editingTitle.trim();
    const validation = validateSessionTitle(trimmedTitle);
    
    if (!validation.isValid) {
      setRenameError(validation.error || 'Invalid title');
      return;
    }

    // If title hasn't changed, just cancel editing
    if (trimmedTitle === session.title) {
      handleRenameCancel();
      return;
    }

    try {
      setIsRenamingSession(true);
      setRenameError('');
      await onRenameSession(session.id, trimmedTitle);
      setEditingSessionId(null);
      setEditingTitle('');
    } catch (error) {
      console.error('Failed to rename session:', error);
      setRenameError('Failed to rename session');
    } finally {
      setIsRenamingSession(false);
    }
  };

  const handleRenameCancel = () => {
    if (isRenamingSession) return; // Prevent canceling during rename
    setEditingSessionId(null);
    setEditingTitle('');
    setRenameError('');
  };

  const handleRenameKeyDown = (e: React.KeyboardEvent, session: ChatSession) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      handleRenameSubmit(session);
    } else if (e.key === 'Escape') {
      e.preventDefault();
      handleRenameCancel();
    }
  };

  return (
    <div className="w-64 bg-gray-50 border-r border-gray-200 flex flex-col h-full">
      <div className="p-4 border-b border-gray-200 space-y-3">
        <button
          onClick={onNewSession}
          disabled={isLoading}
          className="w-full inline-flex items-center justify-center px-4 py-2 border border-transparent text-sm font-medium rounded-md shadow-sm text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:opacity-50 disabled:cursor-not-allowed"
        >
          <PlusIcon className="h-4 w-4 mr-2" />
          New Chat
        </button>
        
        {/* Search input */}
        {(onSearchChange || searchQuery) && (
          <div className="relative">
            <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
              <MagnifyingGlassIcon className="h-4 w-4 text-gray-400" />
            </div>
            <input
              ref={searchInputRef}
              type="text"
              value={localSearchQuery}
              onChange={(e) => handleSearchChange(e.target.value)}
              placeholder="Search sessions..."
              className="w-full pl-10 pr-10 py-2 text-sm border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent"
            />
            {localSearchQuery && (
              <button
                onClick={handleSearchClear}
                className="absolute inset-y-0 right-0 pr-3 flex items-center"
                title="Clear search"
              >
                <XCircleIcon className="h-4 w-4 text-gray-400 hover:text-gray-600" />
              </button>
            )}
          </div>
        )}
      </div>
      
      <div className="flex-1 overflow-y-auto">
        {processedSessions.length === 0 ? (
          <div className="p-4 text-center">
            <ChatBubbleLeftRightIcon className="mx-auto h-8 w-8 text-gray-400" />
            {localSearchQuery.trim() ? (
              <>
                <p className="mt-2 text-sm text-gray-500">No sessions found</p>
                <p className="text-xs text-gray-400">Try a different search term</p>
              </>
            ) : (
              <>
                <p className="mt-2 text-sm text-gray-500">No chat sessions yet</p>
                <p className="text-xs text-gray-400">Start a new conversation</p>
              </>
            )}
          </div>
        ) : (
          <div className="p-2 space-y-1">
            {processedSessions.map((session) => (
              <div
                key={session.id}
                className="relative"
                onMouseEnter={() => setHoveredSession(session.id)}
                onMouseLeave={() => setHoveredSession(null)}
              >
                <button
                  onClick={() => onSessionSelect(session)}
                  disabled={editingSessionId === session.id}
                  className={`w-full text-left p-3 rounded-lg transition-colors ${
                    currentSession?.id === session.id
                      ? 'bg-blue-100 border border-blue-200'
                      : 'hover:bg-gray-100'
                  } ${editingSessionId === session.id ? 'cursor-default' : ''}`}
                >
                  <div className="flex items-start justify-between">
                    <div className="flex-1 min-w-0 pr-8">
                      {editingSessionId === session.id ? (
                        <div className="space-y-1">
                          <input
                            ref={editInputRef}
                            type="text"
                            value={editingTitle}
                            onChange={(e) => setEditingTitle(e.target.value)}
                            onKeyDown={(e) => handleRenameKeyDown(e, session)}
                            disabled={isRenamingSession}
                            className="w-full text-sm font-medium text-gray-900 bg-white border border-gray-300 rounded px-2 py-1 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent disabled:opacity-50"
                            placeholder="Session title"
                            maxLength={100}
                          />
                          {renameError && (
                            <p className="text-xs text-red-600">{renameError}</p>
                          )}
                          <div className="flex items-center space-x-1">
                            <button
                              onClick={() => handleRenameSubmit(session)}
                              disabled={isRenamingSession}
                              className="p-1 text-green-600 hover:text-green-700 hover:bg-green-50 rounded disabled:opacity-50"
                              title="Save"
                            >
                              <CheckIcon className="h-3 w-3" />
                            </button>
                            <button
                              onClick={handleRenameCancel}
                              disabled={isRenamingSession}
                              className="p-1 text-gray-600 hover:text-gray-700 hover:bg-gray-50 rounded disabled:opacity-50"
                              title="Cancel"
                            >
                              <XMarkIcon className="h-3 w-3" />
                            </button>
                          </div>
                        </div>
                      ) : (
                        <>
                          <p className="text-sm font-medium text-gray-900 truncate">
                            {formatSessionTitle(session)}
                          </p>
                          {session.message_preview && (
                            <p className="text-xs text-gray-600 truncate mt-0.5">
                              {session.message_preview}
                            </p>
                          )}
                          <div className="flex items-center mt-1 text-xs text-gray-500">
                            <CalendarIcon className="h-3 w-3 mr-1" />
                            {new Date(session.updated_at).toLocaleDateString()}
                            {session.message_count !== undefined && (
                              <span className="ml-2">
                                {session.message_count} message{session.message_count !== 1 ? 's' : ''}
                              </span>
                            )}
                          </div>
                        </>
                      )}
                    </div>
                    {currentSession?.id === session.id && editingSessionId !== session.id && (
                      <div className="ml-2 h-2 w-2 bg-blue-600 rounded-full"></div>
                    )}
                  </div>
                </button>
                
                {/* Action buttons - shown on hover when not editing */}
                {hoveredSession === session.id && editingSessionId !== session.id && (
                  <div className="absolute top-2 right-2 flex space-x-1">
                    {onRenameSession && (
                      <button
                        onClick={(e) => handleRenameClick(session, e)}
                        className="p-1.5 text-gray-400 hover:text-blue-600 hover:bg-blue-50 rounded-md transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-1"
                        aria-label={`Rename ${formatSessionTitle(session)}`}
                        title="Rename session"
                      >
                        <PencilIcon className="h-4 w-4" />
                      </button>
                    )}
                    <button
                      onClick={(e) => handleDeleteClick(session, e)}
                      className="p-1.5 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded-md transition-colors focus:outline-none focus:ring-2 focus:ring-red-500 focus:ring-offset-1"
                      aria-label={`Delete ${formatSessionTitle(session)}`}
                      title="Delete session"
                    >
                      <TrashIcon className="h-4 w-4" />
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Delete confirmation dialog */}
      <ConfirmDialog
        isOpen={showDeleteConfirm}
        title="Delete Chat Session"
        message={`Are you sure you want to delete "${sessionToDelete ? formatSessionTitle(sessionToDelete) : ''}"? This action cannot be undone.`}
        confirmText="Delete"
        cancelText="Cancel"
        onConfirm={handleDeleteConfirm}
        onCancel={handleDeleteCancel}
        isLoading={isDeletingSession}
        variant="danger"
      />
    </div>
  );
}