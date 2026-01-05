/**
 * Error handling utilities for chat UI
 */

export interface RetryConfig {
  maxRetries: number;
  baseDelay: number; // milliseconds
  maxDelay: number; // milliseconds
  backoffFactor: number;
}

export interface ErrorInfo {
  type: 'network' | 'service' | 'validation' | 'unknown';
  message: string;
  canRetry: boolean;
  retryAfter?: number; // seconds
  userAction?: string;
}

export const DEFAULT_RETRY_CONFIG: RetryConfig = {
  maxRetries: 3,
  baseDelay: 1000,
  maxDelay: 10000,
  backoffFactor: 2,
};

/**
 * Categorizes errors and provides user-friendly information
 */
export function categorizeError(error: any): ErrorInfo {
  // Network errors
  if (error.code === 'ECONNABORTED' || error.message?.includes('timeout')) {
    return {
      type: 'network',
      message: 'Request timed out. Please check your connection and try again.',
      canRetry: true,
      userAction: 'Check your internet connection and try again.',
    };
  }

  if (!error.response) {
    return {
      type: 'network',
      message: 'Network error. Please check your connection and try again.',
      canRetry: true,
      userAction: 'Check your internet connection and try again.',
    };
  }

  // HTTP status-based errors
  const status = error.response?.status;
  const data = error.response?.data;

  switch (status) {
    case 401:
      return {
        type: 'service',
        message: 'Authentication failed. Please log in again.',
        canRetry: false,
        userAction: 'Please log in again.',
      };

    case 403:
      return {
        type: 'service',
        message: 'Access denied. You don\'t have permission to perform this action.',
        canRetry: false,
        userAction: 'Contact your administrator for access.',
      };

    case 404:
      return {
        type: 'service',
        message: 'Resource not found. It may have been deleted or moved.',
        canRetry: false,
        userAction: 'Refresh the page and try again.',
      };

    case 429:
      const retryAfter = parseInt(error.response.headers['retry-after'] || '60');
      return {
        type: 'service',
        message: `Rate limit exceeded. Please wait ${retryAfter} seconds before trying again.`,
        canRetry: true,
        retryAfter,
        userAction: `Wait ${retryAfter} seconds and try again.`,
      };

    case 500:
    case 502:
    case 503:
    case 504:
      return {
        type: 'service',
        message: 'Service temporarily unavailable. Please try again in a few moments.',
        canRetry: true,
        userAction: 'The service is temporarily down. Try again in a few minutes.',
      };

    case 413:
      return {
        type: 'validation',
        message: 'Message is too long. Please shorten your message and try again.',
        canRetry: false,
        userAction: 'Reduce the length of your message.',
      };

    case 422:
      return {
        type: 'validation',
        message: data?.message || 'Invalid input. Please check your message and try again.',
        canRetry: false,
        userAction: 'Check your input and correct any errors.',
      };

    default:
      return {
        type: 'unknown',
        message: data?.message || error.message || 'An unexpected error occurred.',
        canRetry: true,
        userAction: 'Try again or contact support if the problem persists.',
      };
  }
}

/**
 * Calculates delay for exponential backoff
 */
export function calculateRetryDelay(attempt: number, config: RetryConfig = DEFAULT_RETRY_CONFIG): number {
  const delay = Math.min(
    config.baseDelay * Math.pow(config.backoffFactor, attempt),
    config.maxDelay
  );
  
  // Add jitter to prevent thundering herd
  const jitter = delay * 0.1 * Math.random();
  return Math.floor(delay + jitter);
}

/**
 * Retry function with exponential backoff
 */
export async function retryWithBackoff<T>(
  operation: () => Promise<T>,
  config: RetryConfig = DEFAULT_RETRY_CONFIG
): Promise<T> {
  let lastError: any;

  for (let attempt = 0; attempt <= config.maxRetries; attempt++) {
    try {
      return await operation();
    } catch (error) {
      lastError = error;
      
      const errorInfo = categorizeError(error);
      
      // Don't retry if error is not retryable
      if (!errorInfo.canRetry) {
        throw error;
      }
      
      // Don't retry on last attempt
      if (attempt === config.maxRetries) {
        break;
      }
      
      // Wait before retrying
      const delay = errorInfo.retryAfter 
        ? errorInfo.retryAfter * 1000 
        : calculateRetryDelay(attempt, config);
      
      await new Promise(resolve => setTimeout(resolve, delay));
    }
  }

  throw lastError;
}

/**
 * Checks if the workspace has documents
 */
export function isEmptyWorkspaceError(error: any): boolean {
  return error.response?.status === 422 && 
         error.response?.data?.message?.includes('no documents');
}

/**
 * Preserves user input during error states
 */
export class InputPreserver {
  private static instance: InputPreserver;
  private preservedInputs: Map<string, string> = new Map();

  static getInstance(): InputPreserver {
    if (!InputPreserver.instance) {
      InputPreserver.instance = new InputPreserver();
    }
    return InputPreserver.instance;
  }

  preserve(key: string, input: string): void {
    this.preservedInputs.set(key, input);
  }

  retrieve(key: string): string | undefined {
    return this.preservedInputs.get(key);
  }

  clear(key: string): void {
    this.preservedInputs.delete(key);
  }

  clearAll(): void {
    this.preservedInputs.clear();
  }
}

/**
 * Network connectivity checker
 */
export class NetworkChecker {
  private static isOnline = typeof navigator !== 'undefined' ? navigator.onLine : true;
  private static listeners: ((online: boolean) => void)[] = [];
  private static initialized = false;

  private static initialize() {
    if (NetworkChecker.initialized || typeof window === 'undefined') return;
    
    window.addEventListener('online', () => {
      NetworkChecker.isOnline = true;
      NetworkChecker.notifyListeners(true);
    });

    window.addEventListener('offline', () => {
      NetworkChecker.isOnline = false;
      NetworkChecker.notifyListeners(false);
    });
    
    NetworkChecker.initialized = true;
  }

  static getStatus(): boolean {
    NetworkChecker.initialize();
    return NetworkChecker.isOnline;
  }

  static addListener(callback: (online: boolean) => void): () => void {
    NetworkChecker.initialize();
    NetworkChecker.listeners.push(callback);
    
    // Return unsubscribe function
    return () => {
      const index = NetworkChecker.listeners.indexOf(callback);
      if (index > -1) {
        NetworkChecker.listeners.splice(index, 1);
      }
    };
  }

  private static notifyListeners(online: boolean): void {
    NetworkChecker.listeners.forEach(callback => callback(online));
  }
}