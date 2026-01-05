import React, { useState } from 'react';
import { Workspace } from '@/types';
import { useWorkspace } from '@/hooks/useWorkspace';
import { useToast } from '@/contexts/ToastContext';
import LoadingSpinner from './LoadingSpinner';
import { 
  PencilIcon, 
  TrashIcon, 
  FolderIcon,
  CheckIcon,
  XMarkIcon
} from '@heroicons/react/24/outline';

interface WorkspaceCardProps {
  workspace: Workspace;
  isSelected: boolean;
  onSelect: (workspace: Workspace) => void;
}

export default function WorkspaceCard({ workspace, isSelected, onSelect }: WorkspaceCardProps) {
  const [isEditing, setIsEditing] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);
  const [isUpdating, setIsUpdating] = useState(false);
  const [editName, setEditName] = useState(workspace.name);
  const [editDescription, setEditDescription] = useState(workspace.description || '');
  
  const { updateWorkspace, deleteWorkspace } = useWorkspace();
  const { success, error } = useToast();

  const handleEdit = async () => {
    if (!editName.trim()) {
      error('Validation Error', 'Workspace name is required');
      return;
    }

    try {
      setIsUpdating(true);
      await updateWorkspace(workspace.id, editName.trim(), editDescription.trim() || undefined);
      setIsEditing(false);
      success('Workspace Updated', `"${editName}" has been updated successfully`);
    } catch (err: any) {
      error('Update Failed', err.message || 'Failed to update workspace');
    } finally {
      setIsUpdating(false);
    }
  };

  const handleDelete = async () => {
    if (!window.confirm(`Are you sure you want to delete "${workspace.name}"? This will permanently delete all documents and chat sessions in this workspace.`)) {
      return;
    }

    try {
      setIsDeleting(true);
      await deleteWorkspace(workspace.id);
      success('Workspace Deleted', `"${workspace.name}" has been deleted successfully`);
    } catch (err: any) {
      error('Delete Failed', err.message || 'Failed to delete workspace');
      setIsDeleting(false);
    }
  };

  const handleCancel = () => {
    setIsEditing(false);
    setEditName(workspace.name);
    setEditDescription(workspace.description || '');
  };

  if (isDeleting) {
    return (
      <div className="bg-white rounded-lg shadow-md p-6 opacity-50">
        <div className="flex items-center justify-center">
          <LoadingSpinner size="sm" className="mr-2" />
          <span className="text-red-600">Deleting workspace...</span>
        </div>
      </div>
    );
  }

  return (
    <div 
      className={`bg-white rounded-lg shadow-md p-6 cursor-pointer transition-all duration-200 ${
        isSelected 
          ? 'ring-2 ring-blue-500 border-blue-500' 
          : 'hover:shadow-lg border border-gray-200'
      }`}
      onClick={() => !isEditing && onSelect(workspace)}
    >
      <div className="flex items-start justify-between">
        <div className="flex items-start space-x-3 flex-1">
          <div className={`p-2 rounded-lg ${isSelected ? 'bg-blue-100' : 'bg-gray-100'}`}>
            <FolderIcon className={`h-6 w-6 ${isSelected ? 'text-blue-600' : 'text-gray-600'}`} />
          </div>
          
          <div className="flex-1 min-w-0">
            {isEditing ? (
              <div className="space-y-3">
                <div>
                  <input
                    type="text"
                    value={editName}
                    onChange={(e) => setEditName(e.target.value)}
                    className="block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm"
                    placeholder="Workspace name"
                    onClick={(e) => e.stopPropagation()}
                  />
                </div>
                <div>
                  <textarea
                    value={editDescription}
                    onChange={(e) => setEditDescription(e.target.value)}
                    rows={2}
                    className="block w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-blue-500 focus:border-blue-500 sm:text-sm"
                    placeholder="Description (optional)"
                    onClick={(e) => e.stopPropagation()}
                  />
                </div>
                <div className="flex space-x-2">
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      handleEdit();
                    }}
                    disabled={isUpdating}
                    className="inline-flex items-center px-3 py-1.5 border border-transparent text-xs font-medium rounded text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:opacity-50"
                  >
                    {isUpdating ? (
                      <LoadingSpinner size="sm" color="white" className="mr-1" />
                    ) : (
                      <CheckIcon className="h-4 w-4 mr-1" />
                    )}
                    Save
                  </button>
                  <button
                    onClick={(e) => {
                      e.stopPropagation();
                      handleCancel();
                    }}
                    disabled={isUpdating}
                    className="inline-flex items-center px-3 py-1.5 border border-gray-300 text-xs font-medium rounded text-gray-700 bg-white hover:bg-gray-50 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500 disabled:opacity-50"
                  >
                    <XMarkIcon className="h-4 w-4 mr-1" />
                    Cancel
                  </button>
                </div>
              </div>
            ) : (
              <>
                <h3 className="text-lg font-medium text-gray-900 truncate">
                  {workspace.name}
                </h3>
                {workspace.description && (
                  <p className="mt-1 text-sm text-gray-500 line-clamp-2">
                    {workspace.description}
                  </p>
                )}
                <p className="mt-2 text-xs text-gray-400">
                  Created {new Date(workspace.created_at).toLocaleDateString()}
                </p>
              </>
            )}
          </div>
        </div>

        {!isEditing && (
          <div className="flex space-x-2 ml-4">
            <button
              onClick={(e) => {
                e.stopPropagation();
                setIsEditing(true);
              }}
              className="p-2 text-gray-400 hover:text-blue-600 hover:bg-blue-50 rounded-lg transition-colors"
              title="Edit workspace"
            >
              <PencilIcon className="h-4 w-4" />
            </button>
            <button
              onClick={(e) => {
                e.stopPropagation();
                handleDelete();
              }}
              className="p-2 text-gray-400 hover:text-red-600 hover:bg-red-50 rounded-lg transition-colors"
              title="Delete workspace"
            >
              <TrashIcon className="h-4 w-4" />
            </button>
          </div>
        )}
      </div>

      {isSelected && !isEditing && (
        <div className="mt-4 pt-4 border-t border-blue-100">
          <p className="text-sm text-blue-600 font-medium">
            Currently selected workspace
          </p>
        </div>
      )}
    </div>
  );
}