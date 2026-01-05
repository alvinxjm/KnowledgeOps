/**
 * TypeScript type definitions for KnowledgeOps in a Box
 */

// API Response types
export interface ApiResponse<T = any> {
  data?: T;
  message?: string;
  error?: string;
}

// User types
export interface User {
  id: string;
  username: string;
  is_admin: boolean;
  created_at: string;
}

// Workspace types
export interface Workspace {
  id: string;
  name: string;
  description?: string;
  user_id: string;
  created_at: string;
  updated_at: string;
}

// Document types
export interface Document {
  id: string;
  filename: string;
  original_filename: string;
  file_type: string;
  file_size: number;
  content_hash: string;
  workspace_id: string;
  upload_path: string;
  processing_status: string;
  created_at: string;
}

// Chat types
export interface ChatSession {
  id: string;
  workspace_id: string;
  user_id: string;
  title?: string;
  created_at: string;
  updated_at: string;
  // Enhanced fields for UI improvements
  message_preview?: string; // First few words of latest message
  message_count?: number;   // Total messages in session
  last_activity?: string;   // ISO timestamp of last activity
}

export interface ChatMessage {
  id: string;
  session_id: string;
  role: 'user' | 'assistant';
  content: string;
  citations?: Citation[];
  created_at: string;
  // Enhanced fields for UI improvements
  status?: MessageStatus;
  retry_count?: number;
  temp_id?: string; // For optimistic updates
}

// Message status types
export type MessageStatus = 'sending' | 'delivered' | 'error' | 'retrying';

export interface MessageStatusInfo {
  status: MessageStatus;
  error?: string;
  retryCount: number;
  canRetry: boolean;
}

export interface Citation {
  document_id: string;
  filename: string;
  page_number?: number;
  section_path?: string;
  file_type: string;
  formatted: string;
}

// Progress tracking types
export type ProcessingState = 
  | 'UPLOADING'
  | 'PARSING'
  | 'EMBEDDING'
  | 'STORING'
  | 'COMPLETED'
  | 'FAILED';

export interface ProgressInfo {
  id: string;
  job_id: string;
  current_state: ProcessingState;
  progress_percentage: number;
  details?: Record<string, any>;
  created_at: string;
  updated_at: string;
}

// Error types
export interface ErrorResponse {
  error_code: string;
  message: string;
  details?: Record<string, any>;
  timestamp: string;
  request_id: string;
}