import React, { useState, useEffect } from 'react';
import Layout from '@/components/Layout';
import ProtectedRoute from '@/components/ProtectedRoute';
import WorkspaceCard from '@/components/WorkspaceCard';
import CreateWorkspaceModal from '@/components/CreateWorkspaceModal';
import { useWorkspace } from '@/hooks/useWorkspace';
import { useAuth } from '@/hooks/useAuth';
import { PlusIcon, FolderIcon } from '@heroicons/react/24/outline';

export default function Workspaces() {
  const [isCreateModalOpen, setIsCreateModalOpen] = useState(false);
  const { 
    workspaces, 
    currentWorkspace, 
    isLoading, 
    setCurrentWorkspace,
    refreshWorkspaces 
  } = useWorkspace();
  const { user } = useAuth();

  // Fetch workspaces when component mounts and user is authenticated
  useEffect(() => {
    if (user) {
      refreshWorkspaces();
    }
  }, [user, refreshWorkspaces]);

  const handleWorkspaceSelect = (workspace: any) => {
    setCurrentWorkspace(workspace);
  };

  if (isLoading) {
    return (
      <Layout title="Workspaces - KnowledgeOps in a Box">
        <ProtectedRoute>
          <div className="container mx-auto px-4 py-8">
            <div className="flex items-center justify-center min-h-64">
              <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-blue-600"></div>
            </div>
          </div>
        </ProtectedRoute>
      </Layout>
    );
  }

  return (
    <Layout title="Workspaces - KnowledgeOps in a Box">
      <ProtectedRoute>
        <div className="container mx-auto px-4 py-8">
          <div className="flex items-center justify-between mb-8">
            <div>
              <h1 className="text-3xl font-bold text-gray-900">Workspaces</h1>
              <p className="mt-2 text-gray-600">
                Manage your document workspaces and organize your knowledge base.
              </p>
            </div>
            
            <button
              onClick={() => setIsCreateModalOpen(true)}
              className="inline-flex items-center px-4 py-2 border border-transparent text-sm font-medium rounded-md shadow-sm text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
            >
              <PlusIcon className="h-5 w-5 mr-2" />
              New Workspace
            </button>
          </div>

          {currentWorkspace && (
            <div className="mb-6 p-4 bg-blue-50 border border-blue-200 rounded-lg">
              <div className="flex items-center">
                <FolderIcon className="h-5 w-5 text-blue-600 mr-2" />
                <span className="text-sm font-medium text-blue-800">
                  Current workspace: <span className="font-semibold">{currentWorkspace.name}</span>
                </span>
              </div>
            </div>
          )}

          {workspaces.length === 0 ? (
            <div className="text-center py-12">
              <FolderIcon className="mx-auto h-12 w-12 text-gray-400" />
              <h3 className="mt-2 text-sm font-medium text-gray-900">No workspaces</h3>
              <p className="mt-1 text-sm text-gray-500">
                Get started by creating your first workspace.
              </p>
              <div className="mt-6">
                <button
                  onClick={() => setIsCreateModalOpen(true)}
                  className="inline-flex items-center px-4 py-2 border border-transparent shadow-sm text-sm font-medium rounded-md text-white bg-blue-600 hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-offset-2 focus:ring-blue-500"
                >
                  <PlusIcon className="h-5 w-5 mr-2" />
                  Create Workspace
                </button>
              </div>
            </div>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
              {workspaces.map((workspace) => (
                <WorkspaceCard
                  key={workspace.id}
                  workspace={workspace}
                  isSelected={currentWorkspace?.id === workspace.id}
                  onSelect={handleWorkspaceSelect}
                />
              ))}
            </div>
          )}

          <CreateWorkspaceModal
            isOpen={isCreateModalOpen}
            onClose={() => setIsCreateModalOpen(false)}
          />
        </div>
      </ProtectedRoute>
    </Layout>
  );
}