/**
 * Property-based tests for error handling functionality
 * Feature: chat-ui-improvements
 */

import React from 'react';
import { render, screen, fireEvent, cleanup, waitFor } from '@testing-library/react';
import * as fc from 'fast-check';
import ErrorDisplay from '../ErrorDisplay';
import NetworkStatus from '../NetworkStatus';
import ChatInput from '../ChatInput';
import { categorizeError, retryWithBackoff, InputPreserver, NetworkChecker } from '../../utils/errorUtils';
import { TestProviders } from '../../test-utils/TestProviders';

// Clean up after each test to prevent interference
afterEach(() => {
  cleanup();
});

// Mock network checker for testing
jest.mock('../../utils/errorUtils', () => ({
  ...jest.requireActual('../../utils/errorUtils'),
  NetworkChecker: {
    getStatus: jest.fn(() => true),
    addListener: jest.fn(() => () => {}),
  },
}));

// Arbitraries for generating test data
const errorTypeArbitrary = fc.constantFrom('network', 'service', 'validation', 'unknown');

const errorInfoArbitrary = fc.record({
  type: errorTypeArbitrary,
  message: fc.string({ minLength: 10, maxLength: 200 })
    .filter(s => s.trim().length > 9)
    .filter(s => /^[a-zA-Z0-9\s.,!?-]+$/.test(s))
    .map(s => s.replace(/\s+/g, ' ').trim())
    .filter(s => s.length > 0), // Ensure non-empty after processing
  canRetry: fc.boolean(),
  retryAfter: fc.option(fc.integer({ min: 1, max: 300 }), { nil: undefined }),
  userAction: fc.option(
    fc.string({ minLength: 10, maxLength: 100 })
      .filter(s => s.trim().length > 9)
      .filter(s => /^[a-zA-Z0-9\s.,!?-]+$/.test(s))
      .map(s => s.replace(/\s+/g, ' ').trim())
      .filter(s => s.length > 0), // Ensure non-empty after processing
    { nil: undefined }
  ),
});

const httpErrorArbitrary = fc.record({
  response: fc.option(fc.record({
    status: fc.integer({ min: 400, max: 599 }),
    data: fc.option(fc.record({
      message: fc.string({ minLength: 5, maxLength: 100 })
        .filter(s => s.trim().length > 4)
        .filter(s => /^[a-zA-Z0-9\s.,!?-]+$/.test(s))
        .map(s => s.replace(/\s+/g, ' ').trim()),
    }), { nil: undefined }),
    headers: fc.option(fc.record({
      'retry-after': fc.option(fc.integer({ min: 1, max: 300 }).map(n => n.toString()), { nil: undefined }),
    }), { nil: undefined }),
  }), { nil: undefined }),
  code: fc.option(fc.constantFrom('ECONNABORTED', 'NETWORK_ERROR'), { nil: undefined }),
  message: fc.string({ minLength: 5, maxLength: 100 })
    .filter(s => s.trim().length > 4)
    .filter(s => /^[a-zA-Z0-9\s.,!?-]+$/.test(s))
    .map(s => s.replace(/\s+/g, ' ').trim()),
});

describe('Error Handling Property Tests', () => {
  /**
   * Property 5: Error State Recovery
   * For any failed message send operation, the UI should display an error state with retry functionality 
   * and preserve the original user input
   * **Validates: Requirements 2.4, 5.5**
   */
  test('Property 5: Error State Recovery', () => {
    fc.assert(
      fc.property(errorInfoArbitrary, fc.string({ minLength: 1, maxLength: 1000 }), (errorInfo, userInput) => {
        const mockOnRetry = jest.fn();
        const mockOnDismiss = jest.fn();
        
        // Test ErrorDisplay component with retry functionality
        render(
          <ErrorDisplay
            error={errorInfo}
            onRetry={errorInfo.canRetry ? mockOnRetry : undefined}
            onDismiss={mockOnDismiss}
            isRetrying={false}
          />
        );

        // Property 1: Error message should be displayed
        expect(screen.getByText(errorInfo.message)).toBeInTheDocument();
        
        // Property 2: If error can be retried, retry button should be available
        if (errorInfo.canRetry) {
          const retryButton = screen.getByText('Try Again');
          expect(retryButton).toBeInTheDocument();
          
          // Property 3: Retry button should be functional
          fireEvent.click(retryButton);
          expect(mockOnRetry).toHaveBeenCalledTimes(1);
        }
        
        // Property 4: Dismiss button should always be available
        const dismissButton = screen.getByText('Dismiss');
        expect(dismissButton).toBeInTheDocument();
        fireEvent.click(dismissButton);
        expect(mockOnDismiss).toHaveBeenCalledTimes(1);
        
        // Property 5: User action guidance should be shown when available
        if (errorInfo.userAction) {
          expect(screen.getByText(errorInfo.userAction)).toBeInTheDocument();
        }
        
        return true;
      }),
      { numRuns: 50 }
    );
  });

  /**
   * Property 12: Network Error Handling
   * For any network error that occurs during chat operations, the UI should display a clear error message 
   * with retry functionality
   * **Validates: Requirements 5.1**
   */
  test('Property 12: Network Error Handling', () => {
    fc.assert(
      fc.property(httpErrorArbitrary, (httpError) => {
        // Test error categorization
        const errorInfo = categorizeError(httpError);
        
        // Property 1: All errors should be categorized
        expect(errorInfo.type).toMatch(/^(network|service|validation|unknown)$/);
        expect(errorInfo.message).toBeTruthy();
        expect(typeof errorInfo.canRetry).toBe('boolean');
        
        // Property 2: Network errors should be properly identified
        if (httpError.code === 'ECONNABORTED' || !httpError.response) {
          expect(errorInfo.type).toBe('network');
          expect(errorInfo.canRetry).toBe(true);
        }
        
        // Property 3: HTTP status codes should be properly categorized
        if (httpError.response?.status) {
          const status = httpError.response.status;
          
          if (status === 401 || status === 403 || status === 404) {
            expect(errorInfo.canRetry).toBe(false);
          } else if (status === 429) {
            expect(errorInfo.canRetry).toBe(true);
            expect(errorInfo.type).toBe('service');
          } else if (status >= 500) {
            expect(errorInfo.canRetry).toBe(true);
            expect(errorInfo.type).toBe('service');
          } else if (status === 413 || status === 422) {
            expect(errorInfo.type).toBe('validation');
          }
        }
        
        // Property 4: Error messages should be user-friendly
        expect(errorInfo.message.length).toBeGreaterThan(0);
        expect(errorInfo.message).not.toMatch(/undefined|null|\[object Object\]/);
        
        return true;
      }),
      { numRuns: 100 }
    );
  });

  /**
   * Property: Input Preservation During Errors
   * For any user input that fails to send, the input should be preserved for retry
   */
  test('Property: Input Preservation During Errors', () => {
    fc.assert(
      fc.property(fc.string({ minLength: 1, maxLength: 500 }), fc.string({ minLength: 5, maxLength: 20 }), (userInput, workspaceId) => {
        const inputPreserver = InputPreserver.getInstance();
        const key = `test-${workspaceId}`;
        
        // Property 1: Input should be preserved
        inputPreserver.preserve(key, userInput);
        const retrieved = inputPreserver.retrieve(key);
        expect(retrieved).toBe(userInput);
        
        // Property 2: Input should be clearable
        inputPreserver.clear(key);
        const clearedValue = inputPreserver.retrieve(key);
        expect(clearedValue).toBeUndefined();
        
        // Property 3: Multiple inputs can be preserved independently
        const key2 = `test2-${workspaceId}`;
        const input2 = userInput + '-modified';
        
        inputPreserver.preserve(key, userInput);
        inputPreserver.preserve(key2, input2);
        
        expect(inputPreserver.retrieve(key)).toBe(userInput);
        expect(inputPreserver.retrieve(key2)).toBe(input2);
        
        // Cleanup
        inputPreserver.clear(key);
        inputPreserver.clear(key2);
        
        return true;
      }),
      { numRuns: 50 }
    );
  });

  /**
   * Property: Retry Mechanism Consistency
   * For any retryable operation, the retry mechanism should work with exponential backoff
   */
  test('Property: Retry Mechanism Consistency', async () => {
    await fc.assert(
      fc.asyncProperty(fc.integer({ min: 1, max: 2 }), fc.integer({ min: 100, max: 500 }), async (maxRetries, baseDelay) => {
        let attemptCount = 0;
        const mockOperation = jest.fn().mockImplementation(() => {
          attemptCount++;
          if (attemptCount <= maxRetries) {
            throw new Error(`Attempt ${attemptCount} failed`);
          }
          return Promise.resolve('success');
        });

        const config = {
          maxRetries,
          baseDelay,
          maxDelay: baseDelay * 5,
          backoffFactor: 2,
        };

        // Property 1: Successful retry should return result
        const result = await retryWithBackoff(mockOperation, config);
        expect(result).toBe('success');
        expect(attemptCount).toBe(maxRetries + 1);
        
        return true;
      }),
      { numRuns: 5, timeout: 10000 }
    );
  }, 15000);

  /**
   * Property: Error Display Visual Consistency
   * For any error type, the error display should have appropriate visual styling
   */
  test('Property: Error Display Visual Consistency', () => {
    fc.assert(
      fc.property(errorInfoArbitrary, (errorInfo) => {
        const mockOnRetry = jest.fn();
        const mockOnDismiss = jest.fn();
        
        const { container } = render(
          <ErrorDisplay
            error={errorInfo}
            onRetry={errorInfo.canRetry ? mockOnRetry : undefined}
            onDismiss={mockOnDismiss}
          />
        );

        // Property 1: Error display should have appropriate color coding
        const errorElement = container.firstChild as HTMLElement;
        expect(errorElement).toHaveClass('rounded-md', 'border', 'p-4');
        
        // Property 2: Different error types should have different styling
        switch (errorInfo.type) {
          case 'network':
            expect(errorElement).toHaveClass('bg-orange-50', 'border-orange-200', 'text-orange-800');
            break;
          case 'service':
            expect(errorElement).toHaveClass('bg-red-50', 'border-red-200', 'text-red-800');
            break;
          case 'validation':
            expect(errorElement).toHaveClass('bg-yellow-50', 'border-yellow-200', 'text-yellow-800');
            break;
          default:
            expect(errorElement).toHaveClass('bg-red-50', 'border-red-200', 'text-red-800');
        }
        
        // Property 3: Icons should be present
        const iconElement = container.querySelector('svg');
        expect(iconElement).toBeInTheDocument();
        
        return true;
      }),
      { numRuns: 50 }
    );
  });

  /**
   * Property: Network Status Indicator Consistency
   * For any network state, the network status indicator should display appropriate information
   */
  test('Property: Network Status Indicator Consistency', () => {
    fc.assert(
      fc.property(fc.boolean(), fc.boolean(), (isOnline, showWhenOnline) => {
        // Mock NetworkChecker
        (NetworkChecker.getStatus as jest.Mock).mockReturnValue(isOnline);
        
        const { container } = render(
          <NetworkStatus showWhenOnline={showWhenOnline} className="test-network-status" />
        );

        // Property 1: Component should render appropriately based on network state
        if (isOnline && !showWhenOnline) {
          expect(container.firstChild).toBeNull();
        } else {
          const statusElement = container.firstChild as HTMLElement;
          expect(statusElement).toBeInTheDocument();
          
          // Property 2: Online/offline state should be clearly indicated
          if (isOnline) {
            expect(container).toHaveTextContent('Connected');
          } else {
            expect(container).toHaveTextContent('No connection');
          }
        }
        
        return true;
      }),
      { numRuns: 20 }
    );
  });

  /**
   * Property: Input Validation Error Display
   * For any invalid input, appropriate validation errors should be displayed
   */
  test('Property: Input Validation Error Display', () => {
    fc.assert(
      fc.property(
        fc.string({ minLength: 0, maxLength: 5000 }), 
        fc.integer({ min: 100, max: 2000 }), 
        fc.boolean(),
        (message, maxLength, hasDocuments) => {
          const mockOnSendMessage = jest.fn();
          
          const { container } = render(
            <TestProviders>
              <div data-testid="input-container">
                <ChatInput
                  onSendMessage={mockOnSendMessage}
                  isLoading={false}
                  disabled={false}
                  maxLength={maxLength}
                  hasDocuments={hasDocuments}
                />
              </div>
            </TestProviders>
          );

          const textarea = container.querySelector('textarea');
          const submitButton = container.querySelector('button[type="submit"]');
          
          expect(textarea).toBeInTheDocument();
          expect(submitButton).toBeInTheDocument();
          
          // Property 1: Empty messages should not be sendable
          if (message.trim() === '') {
            expect(submitButton).toBeDisabled();
          }
          
          // Property 2: Messages over limit should show validation error
          if (message.length > maxLength) {
            fireEvent.change(textarea!, { target: { value: message } });
            
            // Should show character count warning
            const overLimitText = container.querySelector('.text-red-500');
            expect(overLimitText).toBeInTheDocument();
            expect(submitButton).toBeDisabled();
          }
          
          // Property 3: Valid messages should be sendable when documents exist
          if (message.trim().length > 0 && message.length <= maxLength && hasDocuments) {
            fireEvent.change(textarea!, { target: { value: message } });
            expect(submitButton).not.toBeDisabled();
          }
          
          // Property 4: No documents should show appropriate message
          if (!hasDocuments) {
            const uploadText = container.querySelector('[class*="text-red-600"]');
            if (uploadText) {
              expect(uploadText).toHaveTextContent(/upload documents/i);
            }
          }
          
          return true;
        }
      ),
      { numRuns: 50 }
    );
  });
});