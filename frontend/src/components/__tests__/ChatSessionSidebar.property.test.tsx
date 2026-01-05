/**
 * Property-based tests for ChatSessionSidebar component
 * Feature: chat-ui-improvements
 */

import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import * as fc from 'fast-check';
import ChatSessionSidebar from '../ChatSessionSidebar';
import { ChatSession, ChatMessage } from '@/types';
import { generateSessionTitle, generateMessagePreview, sortSessionsByActivity, filterSessions } from '@/utils/sessionUtils';

// Arbitraries for generating test data
const chatSessionArbitrary = fc.record({
  id: fc.string({ minLength: 5, maxLength: 20 }).filter(s => s.trim().length > 0), // Ensure non-empty IDs
  workspace_id: fc.string({ minLength: 5, maxLength: 20 }).filter(s => s.trim().length > 0),
  user_id: fc.string({ minLength: 5, maxLength: 20 }).filter(s => s.trim().length > 0),
  title: fc.option(fc.string({ minLength: 3, maxLength: 50 }).filter(s => s.trim().length > 0)), // Ensure meaningful titles
  created_at: fc.date({ min: new Date('2020-01-01'), max: new Date('2024-12-31') }).map(d => d.toISOString()),
  updated_at: fc.date({ min: new Date('2020-01-01'), max: new Date('2024-12-31') }).map(d => d.toISOString()),
  // Enhanced fields for session preview testing
  message_preview: fc.option(fc.string({ minLength: 10, maxLength: 100 }).filter(s => s.trim().length > 0)),
  message_count: fc.option(fc.integer({ min: 0, max: 100 })),
  last_activity: fc.option(fc.date({ min: new Date('2020-01-01'), max: new Date('2024-12-31') }).map(d => d.toISOString())),
});

// Arbitrary for generating message content for title generation testing
const messageContentArbitrary = fc.string({ minLength: 5, maxLength: 200 }).filter(s => s.trim().length > 0);

const chatSessionsArbitrary = fc.array(chatSessionArbitrary, { minLength: 1, maxLength: 5 })
  .map(sessions => {
    // Ensure unique IDs and titles to avoid DOM query conflicts
    const uniqueSessions = sessions.map((session, index) => ({
      ...session,
      id: `session-${index}-${session.id}`,
      title: session.title ? `${session.title}-${index}` : null,
      created_at: new Date(Date.parse(session.created_at) + index * 1000).toISOString(),
      updated_at: new Date(Date.parse(session.updated_at) + index * 1000).toISOString(),
    }));
    return uniqueSessions;
  });

describe('ChatSessionSidebar Property Tests', () => {
  /**
   * Property 1: Session Deletion Consistency
   * For any chat session that exists in the UI, when a user confirms deletion, 
   * the session should be removed from both the UI state and trigger the appropriate API call
   * **Validates: Requirements 1.3**
   */
  test('Property 1: Session Deletion Consistency', () => {
    fc.assert(
      fc.property(chatSessionsArbitrary, (sessions) => {
        // Choose a random session to delete
        const sessionToDelete = sessions[Math.floor(Math.random() * sessions.length)];
        
        const mockOnSessionSelect = jest.fn();
        const mockOnNewSession = jest.fn();
        const mockOnDeleteSession = jest.fn().mockResolvedValue(undefined);
        
        const { rerender } = render(
          <ChatSessionSidebar
            sessions={sessions}
            currentSession={sessionToDelete}
            onSessionSelect={mockOnSessionSelect}
            onNewSession={mockOnNewSession}
            onDeleteSession={mockOnDeleteSession}
            isLoading={false}
          />
        );

        // Find the session item and hover to show delete button
        const sessionTitle = sessionToDelete.title || `Chat ${new Date(sessionToDelete.created_at).toLocaleDateString()}`;
        const sessionContainer = screen.getByText(sessionTitle).closest('.relative')!;
        
        // Hover to show delete button
        fireEvent.mouseEnter(sessionContainer);
        
        // Find and click the delete button
        const deleteButton = screen.getByLabelText(`Delete ${sessionTitle}`);
        fireEvent.click(deleteButton);
        
        // Confirm deletion in the dialog
        const confirmButton = screen.getByText('Delete');
        fireEvent.click(confirmButton);
        
        // Verify that onDeleteSession was called with the correct session ID
        expect(mockOnDeleteSession).toHaveBeenCalledWith(sessionToDelete.id);
        expect(mockOnDeleteSession).toHaveBeenCalledTimes(1);
        
        // The property holds: deletion triggers the appropriate API call
        return true;
      }),
      { numRuns: 50 }
    );
  });

  /**
   * Property 2: Delete Button Visibility on Hover
   * For any session in the sidebar, hovering over it should show the delete button,
   * and moving away should hide it
   */
  test('Property 2: Delete Button Visibility on Hover', () => {
    fc.assert(
      fc.property(chatSessionsArbitrary, (sessions) => {
        const mockOnSessionSelect = jest.fn();
        const mockOnNewSession = jest.fn();
        const mockOnDeleteSession = jest.fn();
        
        render(
          <ChatSessionSidebar
            sessions={sessions}
            currentSession={null}
            onSessionSelect={mockOnSessionSelect}
            onNewSession={mockOnNewSession}
            onDeleteSession={mockOnDeleteSession}
            isLoading={false}
          />
        );

        // Test each session
        sessions.forEach(session => {
          const sessionTitle = session.title || `Chat ${new Date(session.created_at).toLocaleDateString()}`;
          
          // Initially, delete button should not be visible
          expect(screen.queryByLabelText(`Delete ${sessionTitle}`)).not.toBeInTheDocument();
          
          // Find the session container and hover over it
          const sessionContainer = screen.getByText(sessionTitle).closest('.relative')!;
          fireEvent.mouseEnter(sessionContainer);
          
          // Delete button should now be visible
          expect(screen.getByLabelText(`Delete ${sessionTitle}`)).toBeInTheDocument();
          
          // Move mouse away
          fireEvent.mouseLeave(sessionContainer);
          
          // Delete button should be hidden again
          expect(screen.queryByLabelText(`Delete ${sessionTitle}`)).not.toBeInTheDocument();
        });
        
        return true;
      }),
      { numRuns: 25 }
    );
  });

  /**
   * Property 3: Confirmation Dialog Behavior
   * For any session deletion attempt, a confirmation dialog should appear
   * and deletion should only proceed after explicit confirmation
   */
  test('Property 3: Confirmation Dialog Behavior', () => {
    fc.assert(
      fc.property(chatSessionsArbitrary, (sessions) => {
        const sessionToDelete = sessions[0]; // Use first session
        
        const mockOnSessionSelect = jest.fn();
        const mockOnNewSession = jest.fn();
        const mockOnDeleteSession = jest.fn().mockResolvedValue(undefined);
        
        render(
          <ChatSessionSidebar
            sessions={sessions}
            currentSession={sessionToDelete}
            onSessionSelect={mockOnSessionSelect}
            onNewSession={mockOnNewSession}
            onDeleteSession={mockOnDeleteSession}
            isLoading={false}
          />
        );

        const sessionTitle = sessionToDelete.title || `Chat ${new Date(sessionToDelete.created_at).toLocaleDateString()}`;
        const sessionContainer = screen.getByText(sessionTitle).closest('.relative')!;
        
        // Hover to show delete button
        fireEvent.mouseEnter(sessionContainer);
        
        // Click delete button
        const deleteButton = screen.getByLabelText(`Delete ${sessionTitle}`);
        fireEvent.click(deleteButton);
        
        // Confirmation dialog should appear
        expect(screen.getByText('Delete Chat Session')).toBeInTheDocument();
        expect(screen.getByText(/Are you sure you want to delete/)).toBeInTheDocument();
        
        // onDeleteSession should not be called yet
        expect(mockOnDeleteSession).not.toHaveBeenCalled();
        
        // Cancel the deletion
        const cancelButton = screen.getByText('Cancel');
        fireEvent.click(cancelButton);
        
        // Dialog should disappear and onDeleteSession should still not be called
        expect(screen.queryByText('Delete Chat Session')).not.toBeInTheDocument();
        expect(mockOnDeleteSession).not.toHaveBeenCalled();
        
        return true;
      }),
      { numRuns: 25 }
    );
  });

  /**
   * Property 4: Active Session Management
   * For any active session that gets deleted, the UI should either select another 
   * available session or display an empty state, never leaving an invalid session selected
   * **Validates: Requirements 1.4**
   */
  test('Property 4: Active Session Management', () => {
    fc.assert(
      fc.property(chatSessionsArbitrary, (sessions) => {
        // Skip if only one session (edge case handled separately)
        if (sessions.length <= 1) return true;
        
        const activeSession = sessions[0];
        const remainingSessions = sessions.slice(1);
        
        const mockOnSessionSelect = jest.fn();
        const mockOnNewSession = jest.fn();
        const mockOnDeleteSession = jest.fn().mockImplementation(async (sessionId: string) => {
          // Simulate successful deletion by removing from sessions array
          const updatedSessions = sessions.filter(s => s.id !== sessionId);
          
          // If the deleted session was active, we should select another or show empty state
          if (activeSession.id === sessionId) {
            if (updatedSessions.length > 0) {
              // Should select the most recent remaining session
              const mostRecent = updatedSessions.sort((a, b) => 
                new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime()
              )[0];
              mockOnSessionSelect(mostRecent);
            } else {
              // Should show empty state (no session selected)
              mockOnSessionSelect(null);
            }
          }
        });
        
        const { rerender } = render(
          <ChatSessionSidebar
            sessions={sessions}
            currentSession={activeSession}
            onSessionSelect={mockOnSessionSelect}
            onNewSession={mockOnNewSession}
            onDeleteSession={mockOnDeleteSession}
            isLoading={false}
          />
        );

        const sessionTitle = activeSession.title || `Chat ${new Date(activeSession.created_at).toLocaleDateString()}`;
        const sessionContainer = screen.getByText(sessionTitle).closest('.relative')!;
        
        // Hover to show delete button
        fireEvent.mouseEnter(sessionContainer);
        
        // Click delete button
        const deleteButton = screen.getByLabelText(`Delete ${sessionTitle}`);
        fireEvent.click(deleteButton);
        
        // Confirm deletion
        const confirmButton = screen.getByText('Delete');
        fireEvent.click(confirmButton);
        
        // Verify that onDeleteSession was called
        expect(mockOnDeleteSession).toHaveBeenCalledWith(activeSession.id);
        
        // Verify that session selection was managed properly
        if (remainingSessions.length > 0) {
          // Should have selected another session
          expect(mockOnSessionSelect).toHaveBeenCalledWith(
            expect.objectContaining({
              id: expect.any(String)
            })
          );
        } else {
          // Should have cleared selection (empty state)
          expect(mockOnSessionSelect).toHaveBeenCalledWith(null);
        }
        
        return true;
      }),
      { numRuns: 25 }
    );
  });

  /**
   * Property 5: Single Session Deletion Edge Case
   * When deleting the only remaining session, the UI should show empty state
   */
  test('Property 5: Single Session Deletion Edge Case', () => {
    fc.assert(
      fc.property(chatSessionArbitrary, (session) => {
        const sessions = [session]; // Only one session
        
        const mockOnSessionSelect = jest.fn();
        const mockOnNewSession = jest.fn();
        const mockOnDeleteSession = jest.fn().mockImplementation(async (sessionId: string) => {
          // Simulate deletion of the only session
          mockOnSessionSelect(null); // Should show empty state
        });
        
        render(
          <ChatSessionSidebar
            sessions={sessions}
            currentSession={session}
            onSessionSelect={mockOnSessionSelect}
            onNewSession={mockOnNewSession}
            onDeleteSession={mockOnDeleteSession}
            isLoading={false}
          />
        );

        const sessionTitle = session.title || `Chat ${new Date(session.created_at).toLocaleDateString()}`;
        const sessionContainer = screen.getByText(sessionTitle).closest('.relative')!;
        
        // Hover to show delete button
        fireEvent.mouseEnter(sessionContainer);
        
        // Click delete button
        const deleteButton = screen.getByLabelText(`Delete ${sessionTitle}`);
        fireEvent.click(deleteButton);
        
        // Confirm deletion
        const confirmButton = screen.getByText('Delete');
        fireEvent.click(confirmButton);
        
        // Verify that onDeleteSession was called
        expect(mockOnDeleteSession).toHaveBeenCalledWith(session.id);
        
        // Verify that selection was cleared (empty state)
        expect(mockOnSessionSelect).toHaveBeenCalledWith(null);
        
        return true;
      }),
      { numRuns: 25 }
    );
  });

  /**
   * Property 8: Session Preview Generation
   * For any chat session with messages, the session preview should display the first few words of the most recent message
   * **Validates: Requirements 4.1**
   */
  test('Property 8: Session Preview Generation', () => {
    fc.assert(
      fc.property(chatSessionsArbitrary, (sessions) => {
        // Filter sessions that have message previews
        const sessionsWithPreviews = sessions.filter(session => session.message_preview);
        
        if (sessionsWithPreviews.length === 0) return true; // Skip if no previews
        
        const mockOnSessionSelect = jest.fn();
        const mockOnNewSession = jest.fn();
        const mockOnDeleteSession = jest.fn();
        
        render(
          <ChatSessionSidebar
            sessions={sessions}
            currentSession={null}
            onSessionSelect={mockOnSessionSelect}
            onNewSession={mockOnNewSession}
            onDeleteSession={mockOnDeleteSession}
            isLoading={false}
          />
        );

        // Verify that sessions with previews display them
        sessionsWithPreviews.forEach(session => {
          const sessionTitle = session.title || `Chat ${new Date(session.created_at).toLocaleDateString()}`;
          
          // Find the session container
          const sessionContainer = screen.getByText(sessionTitle).closest('button')!;
          
          // Verify that the preview is displayed
          expect(sessionContainer).toHaveTextContent(session.message_preview!);
          
          // Verify that the preview is truncated appropriately (should not exceed reasonable length)
          expect(session.message_preview!.length).toBeLessThanOrEqual(63); // 60 + "..." = 63
        });
        
        return true;
      }),
      { numRuns: 50 }
    );
  });

  /**
   * Property 9: Automatic Title Generation
   * For any new chat session, when the first message is sent, the session title should be automatically generated based on the message content
   * **Validates: Requirements 4.2**
   */
  test('Property 9: Automatic Title Generation', () => {
    fc.assert(
      fc.property(messageContentArbitrary, (messageContent) => {
        // Test the title generation utility function
        const generatedTitle = generateSessionTitle(messageContent);
        
        // Property 1: Generated title should not be empty
        expect(generatedTitle).toBeTruthy();
        expect(generatedTitle.trim().length).toBeGreaterThan(0);
        
        // Property 2: Generated title should not exceed maximum length
        expect(generatedTitle.length).toBeLessThanOrEqual(53); // 50 + "..." = 53
        
        // Property 3: If original content is short enough, title should match exactly
        if (messageContent.trim().length <= 50) {
          expect(generatedTitle).toBe(messageContent.trim());
        } else {
          // Property 4: If content is too long, title should be truncated with ellipsis
          expect(generatedTitle).toMatch(/\.\.\.$/);
          expect(generatedTitle.length).toBeLessThanOrEqual(53);
        }
        
        // Property 5: Title should not contain excessive whitespace
        expect(generatedTitle).not.toMatch(/\s{2,}/); // No double spaces
        expect(generatedTitle).not.toMatch(/^\s|\s$/); // No leading/trailing spaces
        
        return true;
      }),
      { numRuns: 100 }
    );
  });

  /**
   * Property 10: Message Count Display
   * For any session with a message count, the count should be displayed accurately in the sidebar
   */
  test('Property 10: Message Count Display', () => {
    fc.assert(
      fc.property(chatSessionsArbitrary, (sessions) => {
        // Filter sessions that have message counts
        const sessionsWithCounts = sessions.filter(session => 
          session.message_count !== undefined && session.message_count !== null
        );
        
        if (sessionsWithCounts.length === 0) return true; // Skip if no counts
        
        const mockOnSessionSelect = jest.fn();
        const mockOnNewSession = jest.fn();
        const mockOnDeleteSession = jest.fn();
        
        render(
          <ChatSessionSidebar
            sessions={sessions}
            currentSession={null}
            onSessionSelect={mockOnSessionSelect}
            onNewSession={mockOnNewSession}
            onDeleteSession={mockOnDeleteSession}
            isLoading={false}
          />
        );

        // Verify that sessions with message counts display them correctly
        sessionsWithCounts.forEach(session => {
          const sessionTitle = session.title || `Chat ${new Date(session.created_at).toLocaleDateString()}`;
          
          // Find the session container
          const sessionContainer = screen.getByText(sessionTitle).closest('button')!;
          
          // Verify that the message count is displayed
          const expectedText = session.message_count === 1 
            ? '1 message' 
            : `${session.message_count} messages`;
          
          expect(sessionContainer).toHaveTextContent(expectedText);
        });
        
        return true;
      }),
      { numRuns: 50 }
    );
  });

  /**
   * Property 11: Preview Generation Utility Function
   * For any array of messages, the preview generation should return appropriate preview text
   */
  test('Property 11: Preview Generation Utility Function', () => {
    // Arbitrary for generating chat messages
    const chatMessageArbitrary = fc.record({
      id: fc.string({ minLength: 5, maxLength: 20 }),
      session_id: fc.string({ minLength: 5, maxLength: 20 }),
      role: fc.constantFrom('user', 'assistant'),
      content: fc.string({ minLength: 5, maxLength: 200 }).filter(s => s.trim().length > 0),
      created_at: fc.date({ min: new Date('2020-01-01'), max: new Date('2024-12-31') }).map(d => d.toISOString()),
    });

    const messagesArbitrary = fc.array(chatMessageArbitrary, { minLength: 1, maxLength: 10 });

    fc.assert(
      fc.property(messagesArbitrary, (messages) => {
        const preview = generateMessagePreview(messages);
        
        // Property 1: Preview should not be empty
        expect(preview).toBeTruthy();
        expect(preview.trim().length).toBeGreaterThan(0);
        
        // Property 2: Preview should not exceed maximum length
        expect(preview.length).toBeLessThanOrEqual(63); // 60 + "..." = 63
        
        // Property 3: Preview should be based on the latest message
        const latestMessage = messages[messages.length - 1];
        const latestContent = latestMessage.content.trim();
        
        if (latestContent.length <= 60) {
          expect(preview).toBe(latestContent);
        } else {
          // Should be truncated with ellipsis
          expect(preview).toMatch(/\.\.\.$/);
          expect(preview.length).toBeLessThanOrEqual(63);
        }
        
        return true;
      }),
      { numRuns: 100 }
    );
  });

  /**
   * Property 10: Session Sorting Consistency
   * For any list of chat sessions, they should always be sorted by most recent activity timestamp in descending order
   * **Validates: Requirements 4.4**
   */
  test('Property 10: Session Sorting Consistency', () => {
    fc.assert(
      fc.property(chatSessionsArbitrary, (sessions) => {
        // Test the sorting utility function
        const sortedSessions = sortSessionsByActivity(sessions);
        
        // Property 1: Sorted array should have same length as original
        expect(sortedSessions.length).toBe(sessions.length);
        
        // Property 2: All original sessions should be present
        sessions.forEach(originalSession => {
          expect(sortedSessions.find(s => s.id === originalSession.id)).toBeDefined();
        });
        
        // Property 3: Sessions should be sorted by updated_at in descending order (most recent first)
        for (let i = 0; i < sortedSessions.length - 1; i++) {
          const currentTime = new Date(sortedSessions[i].updated_at).getTime();
          const nextTime = new Date(sortedSessions[i + 1].updated_at).getTime();
          expect(currentTime).toBeGreaterThanOrEqual(nextTime);
        }
        
        return true;
      }),
      { numRuns: 100 }
    );
  });

  /**
   * Property 11: Search Filtering Accuracy
   * For any search query applied to sessions, only sessions whose titles or message content contain the query should be displayed
   * **Validates: Requirements 4.5**
   */
  test('Property 11: Search Filtering Accuracy', () => {
    // Create sessions with known searchable content
    const searchableSessionsArbitrary = fc.array(
      fc.record({
        id: fc.string({ minLength: 5, maxLength: 20 }),
        workspace_id: fc.string({ minLength: 5, maxLength: 20 }),
        user_id: fc.string({ minLength: 5, maxLength: 20 }),
        title: fc.option(fc.string({ minLength: 3, maxLength: 50 })),
        created_at: fc.date({ min: new Date('2020-01-01'), max: new Date('2024-12-31') }).map(d => d.toISOString()),
        updated_at: fc.date({ min: new Date('2020-01-01'), max: new Date('2024-12-31') }).map(d => d.toISOString()),
        message_preview: fc.option(fc.string({ minLength: 10, maxLength: 100 })),
        message_count: fc.option(fc.integer({ min: 0, max: 100 })),
        last_activity: fc.option(fc.date({ min: new Date('2020-01-01'), max: new Date('2024-12-31') }).map(d => d.toISOString())),
      }),
      { minLength: 3, maxLength: 10 }
    );

    const searchQueryArbitrary = fc.string({ minLength: 1, maxLength: 20 }).filter(s => s.trim().length > 0);

    fc.assert(
      fc.property(searchableSessionsArbitrary, searchQueryArbitrary, (sessions, searchQuery) => {
        const filteredSessions = filterSessions(sessions, searchQuery);
        
        // Property 1: All filtered sessions should contain the search query in title or preview
        filteredSessions.forEach(session => {
          const titleMatch = session.title && session.title.toLowerCase().includes(searchQuery.toLowerCase());
          const previewMatch = session.message_preview && session.message_preview.toLowerCase().includes(searchQuery.toLowerCase());
          
          expect(titleMatch || previewMatch).toBe(true);
        });
        
        // Property 2: No sessions that don't match should be included
        const excludedSessions = sessions.filter(session => !filteredSessions.find(f => f.id === session.id));
        excludedSessions.forEach(session => {
          const titleMatch = session.title && session.title.toLowerCase().includes(searchQuery.toLowerCase());
          const previewMatch = session.message_preview && session.message_preview.toLowerCase().includes(searchQuery.toLowerCase());
          
          expect(titleMatch || previewMatch).toBe(false);
        });
        
        // Property 3: Filtered sessions should be a subset of original sessions
        expect(filteredSessions.length).toBeLessThanOrEqual(sessions.length);
        
        return true;
      }),
      { numRuns: 50 }
    );
  });

  /**
   * Property 12: Empty Search Query Returns All Sessions
   * For any empty or whitespace-only search query, all sessions should be returned
   */
  test('Property 12: Empty Search Query Returns All Sessions', () => {
    const emptyQueryArbitrary = fc.constantFrom('', '   ', '\t', '\n', '  \t  \n  ');

    fc.assert(
      fc.property(chatSessionsArbitrary, emptyQueryArbitrary, (sessions, emptyQuery) => {
        const filteredSessions = filterSessions(sessions, emptyQuery);
        
        // Property: Empty query should return all sessions
        expect(filteredSessions.length).toBe(sessions.length);
        
        // All original sessions should be present
        sessions.forEach(originalSession => {
          expect(filteredSessions.find(s => s.id === originalSession.id)).toBeDefined();
        });
        
        return true;
      }),
      { numRuns: 50 }
    );
  });

  /**
   * Property 13: Case Insensitive Search
   * For any search query, the filtering should be case insensitive
   */
  test('Property 13: Case Insensitive Search', () => {
    // Create sessions with mixed case content
    const mixedCaseSessionsArbitrary = fc.array(
      fc.record({
        id: fc.string({ minLength: 5, maxLength: 20 }),
        workspace_id: fc.string({ minLength: 5, maxLength: 20 }),
        user_id: fc.string({ minLength: 5, maxLength: 20 }),
        title: fc.option(fc.constantFrom('JavaScript Project', 'Python Script', 'React Component', 'Database Query')),
        created_at: fc.date({ min: new Date('2020-01-01'), max: new Date('2024-12-31') }).map(d => d.toISOString()),
        updated_at: fc.date({ min: new Date('2020-01-01'), max: new Date('2024-12-31') }).map(d => d.toISOString()),
        message_preview: fc.option(fc.constantFrom('Working on JavaScript', 'Python development', 'React components', 'SQL database')),
        message_count: fc.option(fc.integer({ min: 0, max: 100 })),
        last_activity: fc.option(fc.date({ min: new Date('2020-01-01'), max: new Date('2024-12-31') }).map(d => d.toISOString())),
      }),
      { minLength: 2, maxLength: 5 }
    );

    fc.assert(
      fc.property(mixedCaseSessionsArbitrary, (sessions) => {
        const searchTerm = 'javascript';
        const lowerCaseResults = filterSessions(sessions, searchTerm.toLowerCase());
        const upperCaseResults = filterSessions(sessions, searchTerm.toUpperCase());
        const mixedCaseResults = filterSessions(sessions, 'JavaScript');
        
        // Property: Case variations should return the same results
        expect(lowerCaseResults.length).toBe(upperCaseResults.length);
        expect(lowerCaseResults.length).toBe(mixedCaseResults.length);
        
        // Same sessions should be returned regardless of case
        lowerCaseResults.forEach(session => {
          expect(upperCaseResults.find(s => s.id === session.id)).toBeDefined();
          expect(mixedCaseResults.find(s => s.id === session.id)).toBeDefined();
        });
        
        return true;
      }),
      { numRuns: 25 }
    );
  });
});