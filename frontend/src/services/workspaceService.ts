/**
 * Workspace service for API calls
 */

import { apiClient } from './api';
import { Workspace, ApiResponse } from '@/types';

interface CreateWorkspaceRequest {
  name: string;
  description?: string;
}

interface UpdateWorkspaceRequest {
  name?: string;
  description?: string;
}

class WorkspaceService {
  async getWorkspaces(): Promise<ApiResponse<Workspace[]>> {
    try {
      return await apiClient.get<Workspace[]>('/workspaces');
    } catch (error) {
      console.error('Get workspaces error:', error);
      throw error;
    }
  }

  async createWorkspace(data: CreateWorkspaceRequest): Promise<ApiResponse<Workspace>> {
    try {
      return await apiClient.post<Workspace>('/workspaces', data);
    } catch (error) {
      console.error('Create workspace error:', error);
      throw error;
    }
  }

  async updateWorkspace(id: string, data: UpdateWorkspaceRequest): Promise<ApiResponse<Workspace>> {
    try {
      return await apiClient.put<Workspace>(`/workspaces/${id}`, data);
    } catch (error) {
      console.error('Update workspace error:', error);
      throw error;
    }
  }

  async deleteWorkspace(id: string): Promise<ApiResponse<void>> {
    try {
      return await apiClient.delete<void>(`/workspaces/${id}`);
    } catch (error) {
      console.error('Delete workspace error:', error);
      throw error;
    }
  }
}

export const workspaceService = new WorkspaceService();