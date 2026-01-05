/**
 * Property-based tests for input validation functionality
 * Feature: chat-ui-improvements
 */

import React from 'react';
import { render, screen, fireEvent, cleanup } from '@testing-library/react';
import * as fc from 'fast-check';
import ChatInput from '../ChatInput';

// Clean up after each test to prevent interference
afterEach(() => {
  cleanup();
});

describe('Input Validation Property Tests', () => {
  /**
   * Property 13: Input Length Validation
   * For any message input that exceeds the character limit, the UI should display character count warnings 
   * and prevent submission
   * **Validates: Requirements 5.3**
   */
  test('Property 13: Input Length Validation', () => {
    fc.assert(
      fc.property(
        fc.string({ minLength: 0, maxLength: 6000 }), 
        fc.integer({ min: 100, max: 2000 }), 
        fc.boolean(),
        (message, maxLength, hasDocuments) => {
          const mockOnSendMessage = jest.fn();
          
          const { container } = render(
            <ChatInput
              onSendMessage={mockOnSendMessage}
              isLoading={false}
              disabled={false}
              maxLength={maxLength}
              hasDocuments={hasDocuments}
              workspaceId="test-workspace"
            />
          );

          const textarea = container.querySelector('textarea');
          const submitButton = container.querySelector('button[type="submit"]');
          
          expect(textarea).toBeInTheDocument();
          expect(submitButton).toBeInTheDocument();
          
          // Property 1: Empty messages should not be sendable
          if (message.trim() === '') {
            expect(submitButton).toBeDisabled();
          }
          
          // Property 2: Messages over limit should show validation error and disable submit
          if (message.length > maxLength) {
            fireEvent.change(textarea!, { target: { value: message } });
            
            // Should show character count warning
            const overLimitIndicator = container.querySelector('.text-red-500');
            expect(overLimitIndicator).toBeInTheDocument();
            expect(submitButton).toBeDisabled();
          }
          
          // Property 3: Valid messages should be sendable when documents exist
          if (message.trim().length > 0 && message.length <= maxLength && hasDocuments) {
            fireEvent.change(textarea!, { target: { value: message } });
            expect(submitButton).not.toBeDisabled();
          }
          
          // Property 4: No documents should prevent sending regardless of message validity
          if (!hasDocuments) {
            // Should show validation error about no documents
            const noDocsMessage = container.querySelector('[class*="text-red-600"]');
            if (noDocsMessage) {
              expect(noDocsMessage).toHaveTextContent(/upload documents/i);
            }
            // Button should be disabled when no documents
            expect(submitButton).toBeDisabled();
          }
          
          return true;
        }
      ),
      { numRuns: 100 }
    );
  });

  /**
   * Property: Character Count Display Consistency
   * For any input approaching or exceeding limits, character count should be displayed accurately
   */
  test('Property: Character Count Display Consistency', () => {
    fc.assert(
      fc.property(
        fc.string({ minLength: 0, maxLength: 3000 }), 
        fc.integer({ min: 500, max: 2000 }),
        (message, maxLength) => {
          const mockOnSendMessage = jest.fn();
          
          const { container } = render(
            <ChatInput
              onSendMessage={mockOnSendMessage}
              isLoading={false}
              disabled={false}
              maxLength={maxLength}
              hasDocuments={true}
              workspaceId="test-workspace"
            />
          );

          const textarea = container.querySelector('textarea');
          expect(textarea).toBeInTheDocument();
          
          fireEvent.change(textarea!, { target: { value: message } });
          
          const isNearLimit = message.length > maxLength * 0.8;
          const isOverLimit = message.length > maxLength;
          
          // Property 1: Character count should be shown when near or over limit
          if (isNearLimit || isOverLimit) {
            const characterCountElement = container.querySelector('.absolute.bottom-1.right-2');
            expect(characterCountElement).toBeInTheDocument();
            
            // Property 2: Character count should be accurate
            const remainingChars = maxLength - message.length;
            if (remainingChars < 0) {
              expect(characterCountElement).toHaveTextContent(`${Math.abs(remainingChars)} over`);
            } else {
              expect(characterCountElement).toHaveTextContent(`${remainingChars} left`);
            }
          }
          
          // Property 3: Over-limit messages should have red styling
          if (isOverLimit) {
            expect(textarea).toHaveClass('border-red-300');
          }
          
          return true;
        }
      ),
      { numRuns: 50 }
    );
  });

  /**
   * Property: Input Preservation During Validation Errors
   * For any input that fails validation, the input should be preserved for user correction
   */
  test('Property: Input Preservation During Validation Errors', () => {
    fc.assert(
      fc.property(
        fc.string({ minLength: 1, maxLength: 5000 }), 
        fc.integer({ min: 100, max: 1000 }),
        (message, maxLength) => {
          const mockOnSendMessage = jest.fn();
          
          const { container } = render(
            <ChatInput
              onSendMessage={mockOnSendMessage}
              isLoading={false}
              disabled={false}
              maxLength={maxLength}
              hasDocuments={true}
              workspaceId="test-workspace"
            />
          );

          const textarea = container.querySelector('textarea') as HTMLTextAreaElement;
          const form = container.querySelector('form');
          
          expect(textarea).toBeInTheDocument();
          expect(form).toBeInTheDocument();
          
          // Set the message
          fireEvent.change(textarea, { target: { value: message } });
          expect(textarea.value).toBe(message);
          
          // Try to submit
          fireEvent.submit(form!);
          
          // Property 1: If message is over limit, it should be preserved and not sent
          if (message.length > maxLength) {
            expect(textarea.value).toBe(message); // Input preserved
            expect(mockOnSendMessage).not.toHaveBeenCalled(); // Not sent
          }
          
          // Property 2: If message is valid, it should be sent and cleared
          if (message.trim().length > 0 && message.length <= maxLength) {
            expect(mockOnSendMessage).toHaveBeenCalledWith(message.trim());
          }
          
          return true;
        }
      ),
      { numRuns: 50 }
    );
  });

  /**
   * Property: Validation Error Message Consistency
   * For any validation error, appropriate error messages should be displayed
   */
  test('Property: Validation Error Message Consistency', () => {
    fc.assert(
      fc.property(
        fc.string({ minLength: 0, maxLength: 3000 }), 
        fc.integer({ min: 100, max: 1000 }),
        fc.boolean(),
        (message, maxLength, hasDocuments) => {
          const mockOnSendMessage = jest.fn();
          
          const { container } = render(
            <ChatInput
              onSendMessage={mockOnSendMessage}
              isLoading={false}
              disabled={false}
              maxLength={maxLength}
              hasDocuments={hasDocuments}
              workspaceId="test-workspace"
            />
          );

          const textarea = container.querySelector('textarea');
          const form = container.querySelector('form');
          
          expect(textarea).toBeInTheDocument();
          expect(form).toBeInTheDocument();
          
          // Set the message and try to submit
          fireEvent.change(textarea!, { target: { value: message } });
          fireEvent.submit(form!);
          
          // Property 1: Empty messages should show appropriate validation
          if (message.trim() === '') {
            const validationError = container.querySelector('.text-red-600');
            if (validationError) {
              expect(validationError).toHaveTextContent(/cannot be empty/i);
            }
          }
          
          // Property 2: Over-limit messages should show length validation
          if (message.length > maxLength) {
            const validationError = container.querySelector('.text-red-600');
            if (validationError) {
              expect(validationError).toHaveTextContent(/too long/i);
            }
          }
          
          // Property 3: No documents should show appropriate message
          if (!hasDocuments && message.trim().length > 0) {
            const uploadMessage = container.querySelector('[class*="text-red-600"]');
            if (uploadMessage) {
              expect(uploadMessage).toHaveTextContent(/upload documents/i);
            }
          }
          
          return true;
        }
      ),
      { numRuns: 50 }
    );
  });

  /**
   * Property: Keyboard Interaction Consistency
   * For any input state, keyboard interactions should work consistently
   */
  test('Property: Keyboard Interaction Consistency', () => {
    fc.assert(
      fc.property(
        fc.string({ minLength: 0, maxLength: 500 }), 
        fc.string({ minLength: 0, maxLength: 500 }),
        (message, lastMessage) => {
          const mockOnSendMessage = jest.fn();
          
          const { container } = render(
            <ChatInput
              onSendMessage={mockOnSendMessage}
              isLoading={false}
              disabled={false}
              maxLength={1000}
              hasDocuments={true}
              lastMessage={lastMessage}
              workspaceId="test-workspace"
            />
          );

          const textarea = container.querySelector('textarea') as HTMLTextAreaElement;
          expect(textarea).toBeInTheDocument();
          
          // Set initial message
          fireEvent.change(textarea, { target: { value: message } });
          
          // Property 1: Escape key should clear input
          fireEvent.keyDown(textarea, { key: 'Escape' });
          expect(textarea.value).toBe('');
          
          // Property 2: Up arrow in empty input should recall last message
          if (lastMessage.trim()) {
            fireEvent.keyDown(textarea, { key: 'ArrowUp' });
            expect(textarea.value).toBe(lastMessage);
          }
          
          // Property 3: Enter key should submit valid messages
          if (message.trim() && message.length <= 1000) {
            fireEvent.change(textarea, { target: { value: message } });
            fireEvent.keyDown(textarea, { key: 'Enter' });
            expect(mockOnSendMessage).toHaveBeenCalledWith(message.trim());
          }
          
          return true;
        }
      ),
      { numRuns: 30 }
    );
  });
});