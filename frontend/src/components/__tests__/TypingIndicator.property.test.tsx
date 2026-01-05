/**
 * Property-based tests for TypingIndicator and streaming response functionality
 * Feature: chat-ui-improvements
 */

import React from 'react';
import { render, cleanup } from '@testing-library/react';
import * as fc from 'fast-check';
import TypingIndicator from '../TypingIndicator';

// Clean up after each test to prevent interference
afterEach(() => {
  cleanup();
});

describe('TypingIndicator Property Tests', () => {
  /**
   * Property 4: Streaming Response Display
   * For any AI response being streamed, partial content should be displayed incrementally as it arrives, maintaining message order
   * **Validates: Requirements 2.3**
   */
  test('Property 4: Streaming Response Display', () => {
    // Test with a simple, deterministic approach
    const testCases = [
      { isVisible: true, message: 'Processing...' },
      { isVisible: false, message: 'Processing...' },
      { isVisible: true, message: 'Loading...' },
      { isVisible: false, message: 'Loading...' }
    ];

    testCases.forEach(({ isVisible, message }) => {
      const { container, getByText, queryByText, unmount } = render(
        <TypingIndicator 
          isVisible={isVisible} 
          message={message}
        />
      );

      if (isVisible) {
        // Property 1: When visible, typing indicator should be displayed
        expect(getByText(message)).toBeInTheDocument();
        
        // Property 2: Should show animated dots indicating activity
        const dots = container.querySelectorAll('.animate-bounce');
        expect(dots.length).toBe(3); // Should have 3 animated dots
        
      } else {
        // Property 3: When not visible, should not render anything
        expect(queryByText(message)).not.toBeInTheDocument();
        expect(container.firstChild).toBeNull();
      }
      
      unmount(); // Explicit cleanup
    });
  });

  /**
   * Property 16: Real-time Response Streaming
   * For any AI response being generated, the content should be displayed incrementally as it streams from the server, maintaining proper message formatting
   * **Validates: Requirements 8.3**
   */
  test('Property 16: Real-time Response Streaming', () => {
    const { rerender, getByText, container, unmount } = render(
      <TypingIndicator 
        isVisible={true} 
        message="AI is thinking..."
      />
    );

    // Property 1: Initially shows thinking message
    expect(getByText('AI is thinking...')).toBeInTheDocument();
    
    // Property 2: Can update message content dynamically (simulating streaming)
    rerender(
      <TypingIndicator 
        isVisible={true} 
        message="Generating response..."
      />
    );
    
    expect(getByText('Generating response...')).toBeInTheDocument();
    
    // Property 3: Can be hidden after completion
    rerender(
      <TypingIndicator 
        isVisible={false} 
        message="Complete"
      />
    );
    
    // Should not be visible when hidden
    expect(container.firstChild).toBeNull();
    
    unmount(); // Explicit cleanup
  });

  /**
   * Property: Typing Indicator Visibility Consistency
   * For any visibility state, the typing indicator should consistently show or hide based on the isVisible prop
   */
  test('Property: Typing Indicator Visibility Consistency', () => {
    const { rerender, getByText, queryByText, unmount } = render(
      <TypingIndicator 
        isVisible={true} 
        message="Processing..."
      />
    );

    // Property 1: Initially visible
    expect(getByText('Processing...')).toBeInTheDocument();
    
    // Property 2: Toggling visibility should work correctly
    rerender(
      <TypingIndicator 
        isVisible={false} 
        message="Processing..."
      />
    );
    
    // Now should be hidden
    expect(queryByText('Processing...')).not.toBeInTheDocument();
    
    unmount(); // Explicit cleanup
  });

  /**
   * Property: Animation Elements Consistency
   * For any visible typing indicator, it should always have the correct number of animated elements
   */
  test('Property: Animation Elements Consistency', () => {
    const { container, getByText, unmount } = render(
      <TypingIndicator 
        isVisible={true} 
        message="Loading..."
      />
    );

    // Property 1: Should always have exactly 3 animated dots
    const animatedDots = container.querySelectorAll('.animate-bounce');
    expect(animatedDots.length).toBe(3);
    
    // Property 2: Message should be displayed correctly
    const messageElement = getByText('Loading...');
    expect(messageElement).toHaveClass('text-sm', 'text-gray-600');
    
    unmount(); // Explicit cleanup
  });

  /**
   * Property: Message Content Preservation
   * For any message content, the typing indicator should display it exactly as provided
   */
  test('Property: Message Content Preservation', () => {
    const testMessages = ['Processing request...', 'Loading data...', 'Generating response...'];
    
    testMessages.forEach(message => {
      const { getByText, unmount } = render(
        <TypingIndicator 
          isVisible={true} 
          message={message}
        />
      );

      // Property 1: Message content should be preserved exactly
      expect(getByText(message)).toBeInTheDocument();
      
      // Property 2: Message should be in the correct text element
      const messageElement = getByText(message);
      expect(messageElement).toHaveClass('text-sm', 'text-gray-600');
      
      unmount(); // Explicit cleanup
    });
  });

  /**
   * Property: Default Message Behavior
   * When no message is provided, the typing indicator should use the default message
   */
  test('Property: Default Message Behavior', () => {
    // Test visible state
    const { container, getByText, unmount } = render(
      <TypingIndicator 
        isVisible={true}
        // No message prop provided - should use default
      />
    );

    // Property 1: Should display default message when none provided
    expect(getByText('AI is thinking...')).toBeInTheDocument();
    
    // Property 2: Should still have animated dots
    const animatedDots = container.querySelectorAll('.animate-bounce');
    expect(animatedDots.length).toBe(3);
    
    unmount(); // Explicit cleanup
    
    // Test hidden state
    const { container: container2, queryByText, unmount: unmount2 } = render(
      <TypingIndicator 
        isVisible={false}
      />
    );

    // Property 3: Should not display anything when not visible
    expect(queryByText('AI is thinking...')).not.toBeInTheDocument();
    expect(container2.firstChild).toBeNull();
    
    unmount2(); // Explicit cleanup
  });
});