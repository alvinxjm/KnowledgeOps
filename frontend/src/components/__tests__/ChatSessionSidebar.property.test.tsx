/**
 * Property-based tests for ChatSessionSidebar utility functions
 * Feature: chat-ui-improvements
 * 
 * These tests focus on the utility functions used by ChatSessionSidebar
 * rather than complex DOM interactions to ensure reliable testing.
 */

import * as fc from 'fast-check';
import { ChatSession, ChatMessage } from '@/types';
import { generateSessionTitle, generateMessagePreview, sortSessionsByActivity, filterSessions } from '@/utils/sessionUtils';

// Arbitraries for generating test data
const chatSessionArbitrary = fc.record({
  id: fc.string({ minLength: 5, maxLength: 20 }).filter(s => s.trim().length > 0),
  workspace_id: fc.string({ minLength: 5, maxLength: 20 }).filter(s => s.trim().length > 0),
  user_id: fc.string({ minLength: 5, maxLength: 20 }).filter(s => s.trim().length > 0),
  title: fc.option(fc.string({ minLength: 3, maxLength: 50 }).filter(s => s.trim().length > 0 && !/[<>&"']/.test(s))),
  created_at: fc.date({ min: new Date('2020-01-01'), max: new Date('2024-12-31') }).map(d => {
    const timestamp = d.getTime();
    if (isNaN(timestamp)) {
      return new Date('2020-01-01').toISOString();
    }
    return d.toISOString();
  }),
  updated_at: fc.date({ min: new Date('2020-01-01'), max: new Date('2024-12-31') }).map(d => {
    const timestamp = d.getTime();
    if (isNaN(timestamp)) {
      return new Date('2020-01-01').toISOString();
    }
    return d.toISOString();
  }),
  message_preview: fc.option(fc.string({ minLength: 10, maxLength: 100 }).filter(s => s.trim().length > 0 && !/[<>&"']/.test(s))),
  message_count: fc.option(fc.integer({ min: 0, max: 100 })),
  last_activity: fc.option(fc.date({ min: new Date('2020-01-01'), max: new Date('2024-12-31') }).map(d => {
    const timestamp = d.getTime();
    if (isNaN(timestamp)) {
      return new Date('2020-01-01').toISOString();
    }
    return d.toISOString();
  })),
});

const messageContentArbitrary = fc.string({ minLength: 5, maxLength: 200 }).filter(s => s.trim().length > 0 && !/[<>&"']/.test(s));

const chatSessionsArbitrary = fc.array(chatSessionArbitrary, { minLength: 1, maxLength: 5 })
  .map(sessions => {
    // Ensure unique IDs to avoid conflicts
    return sessions.map((session, index) => ({
      ...session,
      id: `session-${index}-${session.id}`,
      created_at: new Date(Date.parse(session.created_at) + index * 1000).toISOString(),
      updated_at: new Date(Date.parse(session.updated_at) + index * 1000).toISOString(),
    }));
  });

describe('ChatSessionSidebar Utility Function Property Tests', () => {
  /**
   * Property 1: Automatic Title Generation
   * For any message content, the session title should be automatically generated based on the message content
   * **Validates: Requirements 4.2**
   */
  test('Property 1: Automatic Title Generation', () => {
    fc.assert(
      fc.property(messageContentArbitrary, (messageContent) => {
        // Test the title generation utility function
        const generatedTitle = generateSessionTitle(messageContent);
        
        // Property 1: Generated title should not be empty
        expect(generatedTitle).toBeTruthy();
        expect(generatedTitle.trim().length).toBeGreaterThan(0);
        
        // Property 2: Generated title should not exceed maximum length
        expect(generatedTitle.length).toBeLessThanOrEqual(53); // 50 + "..." = 53
        
        // Property 3: If original content is short enough, title should match the cleaned version
        const cleanedContent = messageContent.trim().replace(/\s+/g, ' ');
        if (cleanedContent.length <= 50) {
          expect(generatedTitle).toBe(cleanedContent);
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
   * Property 2: Message Preview Generation
   * For any array of messages, the preview generation should return appropriate preview text
   */
  test('Property 2: Message Preview Generation', () => {
    // Arbitrary for generating chat messages
    const chatMessageArbitrary = fc.record({
      id: fc.string({ minLength: 5, maxLength: 20 }),
      session_id: fc.string({ minLength: 5, maxLength: 20 }),
      role: fc.constantFrom('user', 'assistant'),
      content: fc.string({ minLength: 5, maxLength: 200 }).filter(s => s.trim().length > 0),
      created_at: fc.date({ min: new Date('2020-01-01'), max: new Date('2024-12-31') }).map(d => {
        const timestamp = d.getTime();
        if (isNaN(timestamp)) {
          return new Date('2020-01-01').toISOString();
        }
        return d.toISOString();
      }),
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
   * Property 3: Session Sorting Consistency
   * For any list of chat sessions, they should always be sorted by most recent activity timestamp in descending order
   * **Validates: Requirements 4.4**
   */
  test('Property 3: Session Sorting Consistency', () => {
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
   * Property 4: Search Filtering Accuracy
   * For any search query applied to sessions, only sessions whose titles contain the query should be displayed
   * **Validates: Requirements 4.5**
   */
  test('Property 4: Search Filtering Accuracy', () => {
    // Create sessions with known searchable content
    const searchableSessionsArbitrary = fc.array(
      fc.record({
        id: fc.string({ minLength: 5, maxLength: 20 }),
        workspace_id: fc.string({ minLength: 5, maxLength: 20 }),
        user_id: fc.string({ minLength: 5, maxLength: 20 }),
        title: fc.option(fc.constantFrom('JavaScript Project', 'Python Script', 'React Component', 'Database Query', 'API Development')),
        created_at: fc.date({ min: new Date('2020-01-01'), max: new Date('2024-12-31') }).map(d => {
          const timestamp = d.getTime();
          if (isNaN(timestamp)) {
            return new Date('2020-01-01').toISOString();
          }
          return d.toISOString();
        }),
        updated_at: fc.date({ min: new Date('2020-01-01'), max: new Date('2024-12-31') }).map(d => {
          const timestamp = d.getTime();
          if (isNaN(timestamp)) {
            return new Date('2020-01-01').toISOString();
          }
          return d.toISOString();
        }),
        message_preview: fc.option(fc.string({ minLength: 10, maxLength: 100 })),
        message_count: fc.option(fc.integer({ min: 0, max: 100 })),
        last_activity: fc.option(fc.date({ min: new Date('2020-01-01'), max: new Date('2024-12-31') }).map(d => {
          const timestamp = d.getTime();
          if (isNaN(timestamp)) {
            return new Date('2020-01-01').toISOString();
          }
          return d.toISOString();
        })),
      }),
      { minLength: 3, maxLength: 10 }
    );

    const searchQueryArbitrary = fc.constantFrom('javascript', 'python', 'react', 'database', 'api');

    fc.assert(
      fc.property(searchableSessionsArbitrary, searchQueryArbitrary, (sessions, searchQuery) => {
        const filteredSessions = filterSessions(sessions, searchQuery);
        
        // Property 1: All filtered sessions should contain the search query in title (case insensitive)
        filteredSessions.forEach(session => {
          const titleMatch = session.title && session.title.toLowerCase().includes(searchQuery.toLowerCase());
          expect(titleMatch).toBe(true);
        });
        
        // Property 2: Filtered sessions should be a subset of original sessions
        expect(filteredSessions.length).toBeLessThanOrEqual(sessions.length);
        
        return true;
      }),
      { numRuns: 50 }
    );
  });

  /**
   * Property 5: Empty Search Query Returns All Sessions
   * For any empty or whitespace-only search query, all sessions should be returned
   */
  test('Property 5: Empty Search Query Returns All Sessions', () => {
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
   * Property 6: Case Insensitive Search
   * For any search query, the filtering should be case insensitive
   */
  test('Property 6: Case Insensitive Search', () => {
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
        expect(upperCaseResults.length).toBe(mixedCaseResults.length);
        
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