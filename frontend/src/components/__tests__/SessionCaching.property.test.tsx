/**
 * Property-based tests for session caching behavior
 * Feature: chat-ui-improvements, Property 15: Session Caching Behavior
 * **Validates: Requirements 8.2**
 */

import fc from 'fast-check';
import { sessionCache } from '@/utils/sessionCache';
import { ChatSession, ChatMessage } from '@/types';

describe('Session Caching Property Tests', () => {
  beforeEach(() => {
    // Clear cache before each test
    sessionCache.clear();
  });

  afterEach(() => {
    // Clean up after each test
    sessionCache.clear();
  });

  /**
   * Property 15: Session Caching Behavior
   * For any session switch operation, if the session data is already cached, 
   * it should be displayed immediately without additional API calls
   */
  it('should cache and retrieve session data consistently', async () => {
    await fc.assert(
      fc.asyncProperty(
        // Generate test data
        fc.record({
          workspaceId: fc.string({ minLength: 1, maxLength: 50 }),
          sessions: fc.array(
            fc.record({
              id: fc.string({ minLength: 1, maxLength: 50 }),
              workspace_id: fc.string({ minLength: 1, maxLength: 50 }),
              user_id: fc.string({ minLength: 1, maxLength: 50 }),
              title: fc.string({ minLength: 1, maxLength: 100 }),
              created_at: fc.date().map(d => d.toISOString()),
              updated_at: fc.date().map(d => d.toISOString()),
              message_preview: fc.option(fc.string({ minLength: 1, maxLength: 200 }), { nil: undefined }),
              message_count: fc.option(fc.integer({ min: 0, max: 1000 }), { nil: undefined }),
            }),
            { minLength: 1, maxLength: 10 }
          ),
          messages: fc.array(
            fc.record({
              id: fc.string({ minLength: 1, maxLength: 50 }),
              session_id: fc.string({ minLength: 1, maxLength: 50 }),
              role: fc.constantFrom('user', 'assistant'),
              content: fc.string({ minLength: 1, maxLength: 1000 }),
              created_at: fc.date().map(d => d.toISOString()),
              citations: fc.option(fc.array(fc.record({
                document_id: fc.string({ minLength: 1, maxLength: 50 }),
                document_name: fc.string({ minLength: 1, maxLength: 100 }),
                chunk_index: fc.integer({ min: 0, max: 100 }),
                relevance_score: fc.float({ min: 0, max: 1 }),
              })), { nil: undefined }),
            }),
            { minLength: 0, maxLength: 20 }
          )
        }),
        async ({ workspaceId, sessions, messages }) => {
          // Ensure session IDs match workspace ID and message session IDs
          const normalizedSessions = sessions.map(s => ({ ...s, workspace_id: workspaceId }));
          const sessionId = normalizedSessions[0]?.id;
          const normalizedMessages = messages.map(m => ({ ...m, session_id: sessionId }));

          // Cache session list
          sessionCache.cacheSessionList(workspaceId, normalizedSessions);

          // Retrieve cached session list
          const cachedSessions = sessionCache.getSessionList(workspaceId);
          expect(cachedSessions).toEqual(normalizedSessions);

          // Cache individual session with messages if we have a session
          if (sessionId) {
            sessionCache.cacheSession(sessionId, normalizedSessions[0], normalizedMessages);

            // Retrieve cached session
            const cachedSession = sessionCache.getSession(sessionId);
            expect(cachedSession).toBeTruthy();
            expect(cachedSession?.session).toEqual(normalizedSessions[0]);
            expect(cachedSession?.messages).toEqual(normalizedMessages);

            // Verify cache hit statistics
            const stats = sessionCache.getStats();
            expect(stats.hits).toBeGreaterThan(0);
          }
        }
      ),
      { numRuns: 50 }
    );
  });

  it('should update cached sessions when modifications occur', async () => {
    await fc.assert(
      fc.asyncProperty(
        fc.record({
          workspaceId: fc.string({ minLength: 1, maxLength: 50 }),
          sessionId: fc.string({ minLength: 1, maxLength: 50 }),
          originalTitle: fc.string({ minLength: 1, maxLength: 100 }),
          newTitle: fc.string({ minLength: 1, maxLength: 100 }),
        }),
        async ({ workspaceId, sessionId, originalTitle, newTitle }) => {
          const originalSession: ChatSession = {
            id: sessionId,
            workspace_id: workspaceId,
            user_id: 'test-user',
            title: originalTitle,
            created_at: new Date().toISOString(),
            updated_at: new Date().toISOString(),
          };

          // Cache initial session
          sessionCache.cacheSession(sessionId, originalSession, []);
          sessionCache.cacheSessionList(workspaceId, [originalSession]);

          // Update session in cache
          sessionCache.updateSession(sessionId, { 
            title: newTitle, 
            updated_at: new Date().toISOString() 
          });

          // Verify cache was updated
          const cachedSession = sessionCache.getSession(sessionId);
          expect(cachedSession?.session.title).toBe(newTitle);

          // Verify session list was also updated
          const cachedSessions = sessionCache.getSessionList(workspaceId);
          expect(cachedSessions?.[0]?.title).toBe(newTitle);
        }
      ),
      { numRuns: 30 }
    );
  });

  it('should handle cache eviction correctly when cache is full', async () => {
    await fc.assert(
      fc.asyncProperty(
        fc.array(
          fc.record({
            workspace_id: fc.string({ minLength: 1, maxLength: 50 }),
            user_id: fc.string({ minLength: 1, maxLength: 50 }),
            title: fc.string({ minLength: 1, maxLength: 100 }),
            created_at: fc.date().map(d => d.toISOString()),
            updated_at: fc.date().map(d => d.toISOString()),
          }),
          { minLength: 55, maxLength: 60 } // More than MAX_SESSIONS (50)
        ),
        async (sessions) => {
          // Ensure unique IDs by using index
          const uniqueSessions = sessions.map((session, index) => ({
            ...session,
            id: `session-${index}-${Math.random().toString(36).substring(2, 9)}`, // Ensure truly unique IDs
          }));

          // Cache all sessions individually
          for (const session of uniqueSessions) {
            sessionCache.cacheSession(session.id, session, []);
          }

          // Verify cache size doesn't exceed maximum
          const stats = sessionCache.getStats();
          expect(stats.size).toBeLessThanOrEqual(50); // MAX_SESSIONS

          // Verify evictions occurred
          expect(stats.evictions).toBeGreaterThan(0);

          // Verify cache still works for some remaining sessions
          // Check the last few sessions which should still be cached
          const lastSessions = uniqueSessions.slice(-10);
          let foundCachedSessions = 0;
          
          for (const session of lastSessions) {
            const cachedSession = sessionCache.getSession(session.id);
            if (cachedSession) {
              foundCachedSessions++;
            }
          }
          
          // At least some of the recent sessions should still be cached
          expect(foundCachedSessions).toBeGreaterThan(0);
        }
      ),
      { numRuns: 10 } // Fewer runs due to computational cost
    );
  });

  it('should expire cache entries after TTL', async () => {
    await fc.assert(
      fc.asyncProperty(
        fc.record({
          sessionId: fc.string({ minLength: 1, maxLength: 50 }),
          workspaceId: fc.string({ minLength: 1, maxLength: 50 }),
          title: fc.string({ minLength: 1, maxLength: 100 }),
        }),
        async ({ sessionId, workspaceId, title }) => {
          const session: ChatSession = {
            id: sessionId,
            workspace_id: workspaceId,
            user_id: 'test-user',
            title,
            created_at: new Date().toISOString(),
            updated_at: new Date().toISOString(),
          };

          // Cache the session
          sessionCache.cacheSession(sessionId, session, []);

          // Verify it's cached
          let cachedSession = sessionCache.getSession(sessionId);
          expect(cachedSession).toBeTruthy();
          expect(cachedSession?.session.title).toBe(title);

          // Mock time passage beyond TTL (5 minutes = 300000ms)
          const originalNow = Date.now;
          Date.now = jest.fn(() => originalNow() + 400000); // 6.67 minutes later

          try {
            // Should return null due to expiration
            cachedSession = sessionCache.getSession(sessionId);
            expect(cachedSession).toBeNull();
          } finally {
            // Restore original Date.now
            Date.now = originalNow;
          }
        }
      ),
      { numRuns: 20 }
    );
  });

  it('should maintain cache consistency when adding messages', async () => {
    await fc.assert(
      fc.asyncProperty(
        fc.record({
          workspaceId: fc.string({ minLength: 1, maxLength: 50 }),
          sessionId: fc.string({ minLength: 1, maxLength: 50 }),
          initialMessages: fc.array(
            fc.record({
              id: fc.string({ minLength: 1, maxLength: 50 }),
              role: fc.constantFrom('user', 'assistant'),
              content: fc.string({ minLength: 1, maxLength: 500 }),
            }),
            { minLength: 0, maxLength: 5 }
          ),
          newMessage: fc.record({
            id: fc.string({ minLength: 1, maxLength: 50 }),
            role: fc.constantFrom('user', 'assistant'),
            content: fc.string({ minLength: 1, maxLength: 500 }),
          })
        }),
        async ({ workspaceId, sessionId, initialMessages, newMessage }) => {
          const session: ChatSession = {
            id: sessionId,
            workspace_id: workspaceId,
            user_id: 'test-user',
            title: 'Test Session',
            created_at: new Date().toISOString(),
            updated_at: new Date().toISOString(),
          };

          // Normalize messages
          const normalizedInitialMessages = initialMessages.map(m => ({
            ...m,
            session_id: sessionId,
            created_at: new Date().toISOString(),
          }));

          const normalizedNewMessage: ChatMessage = {
            ...newMessage,
            session_id: sessionId,
            created_at: new Date().toISOString(),
          };

          // Cache initial session with messages
          sessionCache.cacheSession(sessionId, session, normalizedInitialMessages);

          // Add new message to cache
          sessionCache.addMessage(sessionId, normalizedNewMessage);

          // Verify cache was updated with new message
          const cachedSession = sessionCache.getSession(sessionId);
          expect(cachedSession?.messages).toHaveLength(normalizedInitialMessages.length + 1);
          
          const lastMessage = cachedSession?.messages[cachedSession.messages.length - 1];
          expect(lastMessage?.content).toBe(normalizedNewMessage.content);
          expect(lastMessage?.role).toBe(normalizedNewMessage.role);
        }
      ),
      { numRuns: 30 }
    );
  });
});