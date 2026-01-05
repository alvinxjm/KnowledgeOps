/**
 * Optimized session item component with React.memo
 */

import React, { memo } from 'react';
import { ChatSession } from '@/types';
import { 
  CalendarIcon,
  TrashIcon,
  PencilIcon,
  CheckIcon,
  XMarkIcon
} from '@heroicons/react/24/outline';

interface OptimizedSessionItemProps {
  session: ChatSession;
  isActive: boolean;
  isHovered: boolean;
  isEditing: boolean;
  editingTitle: string;
  renameError: string;
  isRenamingSession: boolean;
  onSelect: () => void;
  onDelete: (e: React.MouseEvent) => void;
  onRename: (e: React.MouseEvent) => void;
  onRenameSubmit: () => void;
  onRenameCancel: () => void;
  onEditingTitleChange: (title: string) => void;
  onRenameKeyDown: (e: React.KeyboardEvent) => void;
  formatSessionTitle: (session: ChatSession) => string;
}

/**
 * Memoized session item component to prevent unnecessary re-renders
 */
const OptimizedSessionItem = memo<OptimizedSessionItemProps>(
  ({
    session,
    isActive,
    isHovered,
    isEditing,
    editingTitle,
    renameError,
    isRenamingSession,
    onSelect,
    onDelete,
    onRename,
    onRenameSubmit,
    onRenameCancel,
    onEditingTitleChange,
    onRenameKeyDown,
    formatSessionTitle
  }) => {
    return (
      <div className="relative">
        <button
          onClick={onSelect}
          disabled={isEditing}
          className={`w-full text-left p-3 rounded-lg transition-colors ${
            isActive
              ? 'bg-blue-100 border border-blue-200'
              : 'hover:bg-gray-100'
          } ${isEditing ? 'cursor-default' : ''}`}
        >
          <div className="flex items-start justify-between">
            <div className="flex-1 min-w-0 pr-8">
              {isEditing ? (
                <div className="space-y-1">
                  <input
                    type="text"
                    value={editingTitle}
                    onChange={(e) => onEditingTitleChange(e.target.value)}
                    onKeyDown={onRenameKeyDown}
                    disabled={isRenamingSession}
                    className="w-full text-sm font-medium text-gray-900 bg-white border border-gray-300 rounded px-2 py-1 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent disabled:opacity-50"
                    placeholder="Session title"
                    maxLength={100}
                    autoFocus
                  />
                  {renameError && (
                    <p className="text-xs text-red-600">{renameError}</p>
                  )}
                  <div className="flex items-center space-x-1">
                    <button
                      onClick={onRenameSubmit}
                      disabled={isRenamingSession}
                      className="p-1 text-green-600 hover:text-green-700 hover:bg-green-50 rounded disabled:opacity-50"
                      title="Save"
                    >
                      <CheckIcon className="h-3 w-3" />
                    </button>
                    <button
                      onClick={onRenameCancel}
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
            {isActive && !isEditing && (
              <div className="ml-2 h-2 w-2 bg-blue-600 rounded-full"></div>
            )}
          </div>
        </button>
        
        {/* Action buttons - shown on hover when not editing */}
        {isHovered && !isEditing && (
          <div className="absolute top-2 right-2 flex space-x-1">
            <button
              onClick={onRename}
              className="p-1.5 text-gray-400 hover:text-blue-600 hover:bg-blue-50 rounded-md transition-colors focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-1"
              aria-label={`Rename ${formatSessionTitle(session)}`}
              title="Rename session"
            >
              <PencilIcon className="h-4 w-4" />
            </button>
            <button
              onClick={onDelete}
              className="p-1.5 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded-md transition-colors focus:outline-none focus:ring-2 focus:ring-red-500 focus:ring-offset-1"
              aria-label={`Delete ${formatSessionTitle(session)}`}
              title="Delete session"
            >
              <TrashIcon className="h-4 w-4" />
            </button>
          </div>
        )}
      </div>
    );
  },
  (prevProps, nextProps) => {
    // Custom comparison function for better performance
    return (
      prevProps.session.id === nextProps.session.id &&
      prevProps.session.title === nextProps.session.title &&
      prevProps.session.updated_at === nextProps.session.updated_at &&
      prevProps.session.message_preview === nextProps.session.message_preview &&
      prevProps.session.message_count === nextProps.session.message_count &&
      prevProps.isActive === nextProps.isActive &&
      prevProps.isHovered === nextProps.isHovered &&
      prevProps.isEditing === nextProps.isEditing &&
      prevProps.editingTitle === nextProps.editingTitle &&
      prevProps.renameError === nextProps.renameError &&
      prevProps.isRenamingSession === nextProps.isRenamingSession
    );
  }
);

OptimizedSessionItem.displayName = 'OptimizedSessionItem';

export default OptimizedSessionItem;