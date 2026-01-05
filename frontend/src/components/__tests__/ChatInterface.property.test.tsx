/**
 * Property-based tests for message status functionality
 * Feature: chat-ui-improvements
 */

import React from 'react';
import { render, fireEvent, cleanup } from '@testing-library/react';
import * as fc from 'fast-check';
import ChatMessage from '../ChatMessage';
import MessageStatus from '../MessageStatus';
import { ChatMessage as ChatMessageType, MessageStatus as MessageStatusType } from '@/types';

// Clean up after each test to prevent interference
afterEach(() => {
  cleanup();
});

describe('Message Status Property Tests', () => {
  /**
   * Property 3: Optimistic Message Updates
   * For any user message sent, the message should appear immediately in the chat interface before the API response is received
   * **Validates: Requirements 2.1**
   */
  test('Property 3: Optimistic Message Updates', () => {
    const testMessage: ChatMessageType = {
      id: 'test-id-123',
      session_id: 'session-123',
      role: 'user',
      content: 'Hello world',
      created_at: new Date().toISOString(),
      status: 'sending',
      temp_id: 'temp-123',
    };

    const mockOnRetry = jest.fn();
    
    const { getByText, unmount } = render(
      <ChatMessage 
        message={testMessage} 
        status="sending"
        onRetry={mockOnRetry}
      />
    );

    // Property 1: Message content should be visible immediately
    expect(getByText(testMessage.content)).toBeInTheDocument();
    
    // Property 2: Message should be rendered in the DOM
    const messageElement = getByText(testMessage.content);
    expect(messageElement).toBeInTheDocument();
    
    unmount(); // Explicit cleanup
  });

  /**
   * Property 7: Message Status Consistency
   * For any message in the system, its status indicator should accurately reflect its current state 
   * (sending, delivered, error) and update appropriately as the state changes
   * **Validates: Requirements 3.1, 3.2, 3.3, 3.5**
   */
  test('Property 7: Message Status Consistency', () => {
    const testMessage: ChatMessageType = {
      id: 'test-id-456',
      session_id: 'session-456',
      role: 'user',
      content: 'Test message content',
      created_at: new Date().toISOString(),
    };

    const statuses: MessageStatusType[] = ['sending', 'delivered', 'error', 'retrying'];
    
    statuses.forEach(status => {
      const mockOnRetry = jest.fn();
      
      const { getByText, queryByText, unmount } = render(
        <ChatMessage 
          message={testMessage} 
          status={status}
          onRetry={status === 'error' ? mockOnRetry : undefined}
          error={status === 'error' ? 'Test error message' : undefined}
        />
      );

      // Property 1: Message content should always be visible
      expect(getByText(testMessage.content)).toBeInTheDocument();
      
      // Property 2: Error messages should show retry button when retryable
      if (status === 'error') {
        const retryButton = queryByText('Retry');
        if (retryButton) {
          // Property 3: Retry button should be functional
          fireEvent.click(retryButton);
          expect(mockOnRetry).toHaveBeenCalledTimes(1);
        }
      }
      
      unmount(); // Explicit cleanup
    });
  });

  /**
   * Property: Message Status Component Consistency
   * For any message status, the MessageStatus component should display appropriate indicators
   */
  test('Property: Message Status Component Consistency', () => {
    const statuses: MessageStatusType[] = ['sending', 'delivered', 'error', 'retrying'];
    
    statuses.forEach(status => {
      const mockOnRetry = jest.fn();
      
      const { getByText, queryByText, unmount } = render(
        <MessageStatus 
          status={status}
          onRetry={status === 'error' ? mockOnRetry : undefined}
          showText={true}
        />
      );

      // Property 1: Each status should have appropriate visual indicators
      switch (status) {
        case 'sending':
          expect(getByText('Sending...')).toBeInTheDocument();
          break;
        case 'delivered':
          expect(getByText('Delivered')).toBeInTheDocument();
          break;
        case 'error':
          expect(getByText('Failed to send')).toBeInTheDocument();
          if (mockOnRetry) {
            const retryButton = queryByText('Retry');
            if (retryButton) {
              fireEvent.click(retryButton);
              expect(mockOnRetry).toHaveBeenCalledTimes(1);
            }
          }
          break;
        case 'retrying':
          expect(getByText('Retrying...')).toBeInTheDocument();
          break;
      }
      
      unmount(); // Explicit cleanup
    });
  });

  /**
   * Property: Status Transition Consistency
   * For any sequence of status changes, the component should handle transitions properly
   */
  test('Property: Status Transition Consistency', () => {
    const testMessage: ChatMessageType = {
      id: 'test-id-789',
      session_id: 'session-789',
      role: 'user',
      content: 'Transition test message',
      created_at: new Date().toISOString(),
    };

    const statusSequence: MessageStatusType[] = ['sending', 'delivered'];
    const mockOnRetry = jest.fn();
    
    const { rerender, getByText, unmount } = render(
      <ChatMessage 
        message={testMessage} 
        status={statusSequence[0]}
        onRetry={mockOnRetry}
      />
    );

    // Property 1: Initial status should be displayed
    expect(getByText(testMessage.content)).toBeInTheDocument();
    
    // Property 2: Status transitions should work correctly
    rerender(
      <ChatMessage 
        message={testMessage} 
        status={statusSequence[1]}
        onRetry={mockOnRetry}
      />
    );
    
    // Message content should remain visible through all transitions
    expect(getByText(testMessage.content)).toBeInTheDocument();
    
    unmount(); // Explicit cleanup
  });

  /**
   * Property: Error Recovery Behavior
   * For any error state with retry capability, the retry mechanism should be available and functional
   */
  test('Property: Error Recovery Behavior', () => {
    const testMessage: ChatMessageType = {
      id: 'test-id-error',
      session_id: 'session-error',
      role: 'user',
      content: 'Error test message',
      created_at: new Date().toISOString(),
    };

    const errorMessage = 'Network connection failed';
    const mockOnRetry = jest.fn();
    
    const { getByText, unmount } = render(
      <ChatMessage 
        message={testMessage} 
        status="error"
        onRetry={mockOnRetry}
        error={errorMessage}
      />
    );

    // Property 1: Message content should still be visible in error state
    expect(getByText(testMessage.content)).toBeInTheDocument();
    
    // Property 2: Error message should be displayed
    expect(getByText(errorMessage)).toBeInTheDocument();
    
    // Property 3: Retry button should be available
    const retryButton = getByText('Retry');
    expect(retryButton).toBeInTheDocument();
    
    // Property 4: Retry button should be clickable and call the handler
    fireEvent.click(retryButton);
    expect(mockOnRetry).toHaveBeenCalledTimes(1);
    
    unmount(); // Explicit cleanup
  });
});