import React, { createContext, useContext, useState, useCallback } from 'react';
import { Workspace } from '@/types';
import { workspaceService } from '@/services/workspaceService';

interface WorkspaceContextType {
  workspaces: Workspace[];
  currentWorkspace: Workspace | null;
  isLoading: boolean;
  setCurrentWorkspace: (workspace: Workspace | null) => void;
  refreshWorkspaces: () => Promise<void>;
  createWorkspace: (name: string, description?: string) => Promise<Workspace>;
  updateWorkspace: (id: string, name: string, description?: string) => Promise<Workspace>;
  deleteWorkspace: (id: string) => Promise<void>;
}

const WorkspaceContext = createContext<WorkspaceContextType | undefined>(undefined);

export function useWorkspaceContext() {
  const context = useContext(WorkspaceContext);
  if (context === undefined) {
    throw new Error('useWorkspaceContext must be used within a WorkspaceProvider');
  }
  return context;
}

interface WorkspaceProviderProps {
  children: React.ReactNode;
}

export function WorkspaceProvider({ children }: WorkspaceProviderProps) {
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [currentWorkspace, setCurrentWorkspace] = useState<Workspace | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  const refreshWorkspaces = useCallback(async () => {
    try {
      setIsLoading(true);
      const response = await workspaceService.getWorkspaces();
      if (response.data) {
        setWorkspaces(response.data);
        
        // If no current workspace is set and we have workspaces, set the first one
        if (!currentWorkspace && response.data.length > 0) {
          setCurrentWorkspace(response.data[0]);
        }
        
        // If current workspace was deleted, clear it
        if (currentWorkspace && !response.data.find(w => w.id === currentWorkspace.id)) {
          setCurrentWorkspace(response.data.length > 0 ? response.data[0] : null);
        }
      }
    } catch (error) {
      console.error('Failed to fetch workspaces:', error);
      // Don't reset state on error - let the user retry
    } finally {
      setIsLoading(false);
    }
  }, [currentWorkspace]);

  const createWorkspace = async (name: string, description?: string): Promise<Workspace> => {
    try {
      const response = await workspaceService.createWorkspace({ name, description });
      if (response.data) {
        await refreshWorkspaces();
        setCurrentWorkspace(response.data);
        return response.data;
      }
      throw new Error('Failed to create workspace');
    } catch (error) {
      console.error('Failed to create workspace:', error);
      throw error;
    }
  };

  const updateWorkspace = async (id: string, name: string, description?: string): Promise<Workspace> => {
    try {
      const response = await workspaceService.updateWorkspace(id, { name, description });
      if (response.data) {
        await refreshWorkspaces();
        if (currentWorkspace?.id === id) {
          setCurrentWorkspace(response.data);
        }
        return response.data;
      }
      throw new Error('Failed to update workspace');
    } catch (error) {
      console.error('Failed to update workspace:', error);
      throw error;
    }
  };

  const deleteWorkspace = async (id: string): Promise<void> => {
    try {
      await workspaceService.deleteWorkspace(id);
      await refreshWorkspaces();
    } catch (error) {
      console.error('Failed to delete workspace:', error);
      throw error;
    }
  };

  // Don't auto-fetch workspaces on mount - let components fetch when needed
  // This prevents the race condition with authentication

  const value = {
    workspaces,
    currentWorkspace,
    isLoading,
    setCurrentWorkspace,
    refreshWorkspaces,
    createWorkspace,
    updateWorkspace,
    deleteWorkspace,
  };

  return (
    <WorkspaceContext.Provider value={value}>
      {children}
    </WorkspaceContext.Provider>
  );
}