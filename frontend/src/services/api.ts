/**
 * API client for KnowledgeOps in a Box backend
 */

import axios, { AxiosInstance, AxiosResponse } from 'axios';
import { ApiResponse } from '@/types';

class ApiClient {
  private client: AxiosInstance;

  constructor(baseURL: string = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000') {
    this.client = axios.create({
      baseURL,
      timeout: 30000,
      headers: {
        'Content-Type': 'application/json',
      },
    });

    // Request interceptor for auth tokens
    this.client.interceptors.request.use(
      (config) => {
        const token = localStorage.getItem('access_token');
        if (token) {
          config.headers.Authorization = `Bearer ${token}`;
        }
        return config;
      },
      (error) => Promise.reject(error)
    );

    // Response interceptor for error handling
    this.client.interceptors.response.use(
      (response) => response,
      (error) => {
        if (error.response?.status === 401) {
          // Handle unauthorized - redirect to login
          localStorage.removeItem('access_token');
          if (typeof window !== 'undefined') {
            window.location.href = '/login';
          }
        } else if (error.response?.status === 429) {
          // Handle rate limiting
          const retryAfter = error.response.headers['retry-after'] || '60';
          error.message = `Rate limit exceeded. Please wait ${retryAfter} seconds before trying again.`;
        } else if (error.code === 'ECONNABORTED' || error.message.includes('timeout')) {
          // Handle timeout errors
          error.message = 'Request timed out. Please try again.';
        } else if (!error.response) {
          // Handle network errors
          error.message = 'Network error. Please check your connection and try again.';
        }
        return Promise.reject(error);
      }
    );
  }

  // Generic request methods
  async get<T>(url: string): Promise<ApiResponse<T>> {
    const response: AxiosResponse<T> = await this.client.get(url);
    return { data: response.data };
  }

  async post<T>(url: string, data?: any): Promise<ApiResponse<T>> {
    const response: AxiosResponse<T> = await this.client.post(url, data);
    return { data: response.data };
  }

  async put<T>(url: string, data?: any): Promise<ApiResponse<T>> {
    const response: AxiosResponse<T> = await this.client.put(url, data);
    return { data: response.data };
  }

  async delete<T>(url: string): Promise<ApiResponse<T>> {
    const response: AxiosResponse<T> = await this.client.delete(url);
    return { data: response.data };
  }

  // Health check
  async healthCheck(): Promise<ApiResponse<{ status: string; timestamp: string }>> {
    return this.get('/health');
  }
}

// Export singleton instance
export const apiClient = new ApiClient();