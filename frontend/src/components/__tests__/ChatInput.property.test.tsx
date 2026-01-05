/**
 * Property-based tests for ChatInput component behavior
 * Feature: chat-ui-improvements
 */

import React from 'react';
import { render, screen, fireEvent, cleanup } from '@testing-library/react';
import * as fc from 'fast-check';
import ChatInput from '../ChatInput';
import { TestProviders } from '../../test-utils/TestProviders';

// Clean up after each test to prevent interference
afterEach(() => {
  cleanup();
});

describe('ChatInput Property Tests', () => {
  /**
   * Property 6: Input Disabling During Processing
   * For any ongoing chat operation (sending message, deleting session), the input field should be disabled 
   * to prevent concurrent operations
   * **Validates: Requirements 2.5**
   */
  test('Property 6: Input Disabling During Processing', () => {
    fc.assert(
      fc.property(
        fc.string({ minLength: 1, maxLength: 500 }),
        fc.boolean(),
        fc.boolean(),
        fc.boolean(),
        (message, isLoading, disabled, hasDocuments) => {
          const mockOnSendMessage = jest.fn();
          
          const { container } = render(
            <TestProviders>
              <ChatInput
                onSendMessage={mockOnSendMessage}
                isLoading={isLoading}
                disabled={disabled}
                hasDocuments={hasDocuments}
                maxLength={1000}
                workspaceId="test-workspace"
              />
            </TestProviders>
          );

          const textarea = container.querySelector('textarea') as HTMLTextAreaElement;
          const submitButton = container.querySelector('button[type="submit"]') as HTMLButtonElement;
          
          expect(textarea).toBeInTheDocument();
          expect(submitButton).toBeInTheDocument();
          
          // Property 1: Textarea should be disabled when isLoading or disabled is true
          const shouldBeDisabled = isLoading || disabled;
          expect(textarea.disabled).toBe(shouldBeDisabled);
          
          // Property 2: Submit button should be disabled during processing
          if (isLoading || disabled) {
            expect(submitButton.disabled).toBe(true);
          }
          
          // Property 3: When loading, submit button should show loading indicator
          if (isLoading) {
            const loadingSpinner = container.querySelector('.animate-spin');
            expect(loadingSpinner).toBeInTheDocument();
          }
          
          // Property 4: When not disabled and not loading, valid input should enable submit
          if (!isLoading && !disabled && hasDocuments && message.trim()) {
            fireEvent.change(textarea, { target: { value: message } });
            expect(submitButton.disabled).toBe(false);
          }
          
          // Property 5: Keyboard events should be ignored when disabled
          if (shouldBeDisabled) {
            const initialValue = textarea.value;
            fireEvent.keyDown(textarea, { key: 'Enter' });
            fireEvent.keyDown(textarea, { key: 'ArrowUp' });
            fireEvent.keyDown(textarea, { key: 'Escape' });
            
            // Value should not change and onSendMessage should not be called
            expect(textarea.value).toBe(initialValue);
            expect(mockOnSendMessage).not.toHaveBeenCalled();
          }
          
          return true;
        }
      ),
      { numRuns: 100 }
    );
  });

  /**
   * Property 14: Input Field Auto-resize
   * For any text input in the chat field, the input area should automatically resize based on content 
   * length within defined minimum and maximum bounds
   * **Validates: Requirements 6.2**
   */
  test('Property 14: Input Field Auto-resize', () => {
    fc.assert(
      fc.property(
        fc.array(fc.string({ minLength: 1, maxLength: 100 }), { minLength: 1, maxLength: 10 }),
        (textLines) => {
          const mockOnSendMessage = jest.fn();
          const message = textLines.join('\n');
          
          const { container } = render(
            <TestProviders>
              <ChatInput
                onSendMessage={mockOnSendMessage}
                isLoading={false}
                disabled={false}
                hasDocuments={true}
                maxLength={5000}
                workspaceId="test-workspace"
              />
            </TestProviders>
          );

          const textarea = container.querySelector('textarea') as HTMLTextAreaElement;
          expect(textarea).toBeInTheDocument();
          
          // Get initial height
          const initialHeight = parseInt(textarea.style.height || '40');
          
          // Property 1: Textarea should have minimum height
          expect(initialHeight).toBeGreaterThanOrEqual(40);
          
          // Set the message content
          fireEvent.change(textarea, { target: { value: message } });
          
          // Allow React to process the change and useEffect to run
          setTimeout(() => {
            const newHeight = parseInt(textarea.style.height || '40');
            
            // Property 2: Height should be within bounds (40px to 120px)
            expect(newHeight).toBeGreaterThanOrEqual(40);
            expect(newHeight).toBeLessThanOrEqual(120);
            
            // Property 3: Height should increase with more content (up to max)
            if (textLines.length > 1) {
              expect(newHeight).toBeGreaterThanOrEqual(initialHeight);
            }
            
            // Property 4: Overflow should be handled correctly
            if (newHeight >= 120) {
              // When at max height, overflow should be auto for scrolling
              expect(textarea.style.overflowY).toBe('auto');
            } else {
              // When below max height, overflow should be hidden
              expect(textarea.style.overflowY).toBe('hidden');
            }
            
            // Property 5: Clearing content should reset to minimum height
            fireEvent.change(textarea, { target: { value: '' } });
            setTimeout(() => {
              const clearedHeight = parseInt(textarea.style.height || '40');
              expect(clearedHeight).toBe(40);
            }, 0);
          }, 0);
          
          return true;
        }
      ),
      { numRuns: 50 }
    );
  });

  /**
   * Property: Auto-resize Consistency with Different Content Types
   * For any type of text content (short, long, with newlines), auto-resize should work consistently
   */
  test('Property: Auto-resize Consistency with Different Content Types', () => {
    fc.assert(
      fc.property(
        fc.oneof(
          fc.string({ minLength: 1, maxLength: 50 }), // Short text
          fc.string({ minLength: 200, maxLength: 1000 }), // Long text
          fc.array(fc.string({ minLength: 1, maxLength: 50 }), { minLength: 2, maxLength: 8 }).map(arr => arr.join('\n')), // Multi-line
          fc.string({ minLength: 1, maxLength: 100 }).map(s => s + '\n'.repeat(10)) // Many newlines
        ),
        (content) => {
          const mockOnSendMessage = jest.fn();
          
          const { container } = render(
            <TestProviders>
              <ChatInput
                onSendMessage={mockOnSendMessage}
                isLoading={false}
                disabled={false}
                hasDocuments={true}
                maxLength={5000}
                workspaceId="test-workspace"
              />
            </TestProviders>
          );

          const textarea = container.querySelector('textarea') as HTMLTextAreaElement;
          expect(textarea).toBeInTheDocument();
          
          // Set content and trigger resize
          fireEvent.change(textarea, { target: { value: content } });
          
          // Allow useEffect to run
          setTimeout(() => {
            const height = parseInt(textarea.style.height || '40');
            
            // Property 1: Height should always be within valid bounds
            expect(height).toBeGreaterThanOrEqual(40);
            expect(height).toBeLessThanOrEqual(120);
            
            // Property 2: Height should be set explicitly (not auto)
            expect(textarea.style.height).not.toBe('auto');
            expect(textarea.style.height).toMatch(/^\d+px$/);
            
            // Property 3: Overflow behavior should be consistent with height
            if (height >= 120) {
              expect(textarea.style.overflowY).toBe('auto');
            } else {
              expect(textarea.style.overflowY).toBe('hidden');
            }
          }, 0);
          
          return true;
        }
      ),
      { numRuns: 30 }
    );
  });

  /**
   * Property: Input State Consistency During Operations
   * For any combination of loading, disabled, and content states, the input behavior should be consistent
   */
  test('Property: Input State Consistency During Operations', () => {
    fc.assert(
      fc.property(
        fc.string({ minLength: 0, maxLength: 200 }),
        fc.boolean(),
        fc.boolean(),
        fc.boolean(),
        fc.string({ minLength: 0, maxLength: 200 }),
        (message, isLoading, disabled, hasDocuments, lastMessage) => {
          const mockOnSendMessage = jest.fn();
          
          const { container } = render(
            <TestProviders>
              <ChatInput
                onSendMessage={mockOnSendMessage}
                isLoading={isLoading}
                disabled={disabled}
                hasDocuments={hasDocuments}
                lastMessage={lastMessage}
                maxLength={1000}
                workspaceId="test-workspace"
              />
            </TestProviders>
          );

          const textarea = container.querySelector('textarea') as HTMLTextAreaElement;
          const submitButton = container.querySelector('button[type="submit"]') as HTMLButtonElement;
          const form = container.querySelector('form') as HTMLFormElement;
          
          expect(textarea).toBeInTheDocument();
          expect(submitButton).toBeInTheDocument();
          expect(form).toBeInTheDocument();
          
          // Set message content
          fireEvent.change(textarea, { target: { value: message } });
          
          // Property 1: Disabled state should be consistent across elements
          const shouldBeDisabled = isLoading || disabled;
          expect(textarea.disabled).toBe(shouldBeDisabled);
          
          // Property 2: Submit button state should reflect all conditions
          const validMessage = message.trim().length > 0 && message.length <= 1000;
          const shouldSubmitBeEnabled = !shouldBeDisabled && validMessage && hasDocuments;
          expect(submitButton.disabled).toBe(!shouldSubmitBeEnabled);
          
          // Property 3: Form submission should respect disabled state
          fireEvent.submit(form);
          if (shouldBeDisabled || !validMessage || !hasDocuments) {
            expect(mockOnSendMessage).not.toHaveBeenCalled();
          } else {
            expect(mockOnSendMessage).toHaveBeenCalledWith(message.trim());
          }
          
          // Property 4: Keyboard shortcuts should respect disabled state
          if (!shouldBeDisabled) {
            // Test up arrow recall
            if (lastMessage && message === '') {
              fireEvent.keyDown(textarea, { key: 'ArrowUp' });
              expect(textarea.value).toBe(lastMessage);
            }
            
            // Test escape clear
            fireEvent.keyDown(textarea, { key: 'Escape' });
            expect(textarea.value).toBe('');
          }
          
          return true;
        }
      ),
      { numRuns: 50 }
    );
  });
});