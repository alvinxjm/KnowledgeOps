import {
  generateSessionTitle,
  generateMessagePreview,
  sortSessionsByActivity,
  filterSessions,
  findNextSession,
  validateSessionTitle,
  hasMessages,
  getSessionActivityTime,
} from '../sessionUtils';
import { ChatSession, ChatMessage } from '@/types';

describe('sessionUtils', () => {
  const mockSession: ChatSession = {
    id: '1',
    workspace_id: 'ws1',
    user_id: 'user1',
    title: 'Test Session',
    created_at: '2024-01-01T00:00:00Z',
    updated_at: '2024-01-02T00:00:00Z',
  };

  const mockMessage: ChatMessage = {
    id: 'msg1',
    session_id: '1',
    role: 'user',
    content: 'This is a test message',
    created_at: '2024-01-01T00:00:00Z',
  };

  describe('generateSessionTitle', () => {
    it('returns "New Chat" for empty content', () => {
      expect(generateSessionTitle('')).toBe('New Chat');
      expect(generateSessionTitle('   ')).toBe('New Chat');
    });

    it('returns content as-is if within max length', () => {
      const content = 'Short message';
      expect(generateSessionTitle(content)).toBe(content);
    });

    it('truncates long content at word boundary', () => {
      const content = 'This is a very long message that should be truncated at a word boundary';
      const result = generateSessionTitle(content, 30);
      expect(result).toBe('This is a very long message...');
      expect(result.length).toBeLessThanOrEqual(33); // 30 + '...'
    });

    it('truncates at character boundary if no good word boundary', () => {
      const content = 'Verylongwordwithoutspaces';
      const result = generateSessionTitle(content, 20);
      expect(result).toBe('Verylongwordwithouts...');
    });

    it('cleans whitespace and newlines', () => {
      const content = '  This   has\n\nextra   whitespace  ';
      expect(generateSessionTitle(content)).toBe('This has extra whitespace');
    });
  });

  describe('generateMessagePreview', () => {
    it('returns "No messages yet" for empty array', () => {
      expect(generateMessagePreview([])).toBe('No messages yet');
    });

    it('returns latest message content if within max length', () => {
      const messages = [mockMessage];
      expect(generateMessagePreview(messages)).toBe('This is a test message');
    });

    it('truncates long content', () => {
      const longMessage: ChatMessage = {
        ...mockMessage,
        content: 'This is a very long message that should be truncated for preview purposes',
      };
      const result = generateMessagePreview([longMessage], 30);
      expect(result).toBe('This is a very long message...');
    });

    it('uses the latest message from multiple messages', () => {
      const messages = [
        mockMessage,
        { ...mockMessage, id: 'msg2', content: 'Latest message' },
      ];
      expect(generateMessagePreview(messages)).toBe('Latest message');
    });
  });

  describe('sortSessionsByActivity', () => {
    it('sorts sessions by updated_at in descending order', () => {
      const sessions = [
        { ...mockSession, id: '1', updated_at: '2024-01-01T00:00:00Z' },
        { ...mockSession, id: '2', updated_at: '2024-01-03T00:00:00Z' },
        { ...mockSession, id: '3', updated_at: '2024-01-02T00:00:00Z' },
      ];

      const sorted = sortSessionsByActivity(sessions);
      expect(sorted.map(s => s.id)).toEqual(['2', '3', '1']);
    });

    it('does not mutate original array', () => {
      const sessions = [
        { ...mockSession, id: '1', updated_at: '2024-01-01T00:00:00Z' },
        { ...mockSession, id: '2', updated_at: '2024-01-02T00:00:00Z' },
      ];
      const original = [...sessions];

      sortSessionsByActivity(sessions);
      expect(sessions).toEqual(original);
    });
  });

  describe('filterSessions', () => {
    const sessions = [
      { ...mockSession, id: '1', title: 'JavaScript Tutorial' },
      { ...mockSession, id: '2', title: 'Python Guide' },
      { ...mockSession, id: '3', title: 'React Components' },
    ];

    it('returns all sessions for empty query', () => {
      expect(filterSessions(sessions, '')).toEqual(sessions);
      expect(filterSessions(sessions, '   ')).toEqual(sessions);
    });

    it('filters by session title (case insensitive)', () => {
      const result = filterSessions(sessions, 'javascript');
      expect(result).toHaveLength(1);
      expect(result[0].id).toBe('1');
    });

    it('filters by partial title match', () => {
      const result = filterSessions(sessions, 'guide');
      expect(result).toHaveLength(1);
      expect(result[0].id).toBe('2');
    });

    it('filters by message content when provided', () => {
      const messages = new Map([
        ['1', [{ ...mockMessage, content: 'Learning JavaScript basics' }]],
        ['2', [{ ...mockMessage, content: 'Python syntax examples' }]],
      ]);

      const result = filterSessions(sessions, 'syntax', messages);
      expect(result).toHaveLength(1);
      expect(result[0].id).toBe('2');
    });

    it('returns empty array when no matches', () => {
      const result = filterSessions(sessions, 'nonexistent');
      expect(result).toHaveLength(0);
    });
  });

  describe('findNextSession', () => {
    const sessions = [
      { ...mockSession, id: '1' },
      { ...mockSession, id: '2' },
      { ...mockSession, id: '3' },
    ];

    it('returns null for empty sessions array', () => {
      expect(findNextSession([], '1', '1')).toBeNull();
    });

    it('returns current session if it was not deleted', () => {
      const result = findNextSession(sessions, '2', '1');
      expect(result?.id).toBe('1');
    });

    it('returns first session when deleted session was current', () => {
      const result = findNextSession(sessions, '1', '1');
      expect(result?.id).toBe('1'); // First in array
    });

    it('returns first session when current session is null', () => {
      const result = findNextSession(sessions, '2', null);
      expect(result?.id).toBe('1');
    });

    it('returns first session when current session not found', () => {
      const result = findNextSession(sessions, '2', 'nonexistent');
      expect(result?.id).toBe('1');
    });
  });

  describe('validateSessionTitle', () => {
    it('validates correct titles', () => {
      const result = validateSessionTitle('Valid Title');
      expect(result.isValid).toBe(true);
      expect(result.error).toBeUndefined();
    });

    it('rejects empty titles', () => {
      expect(validateSessionTitle('').isValid).toBe(false);
      expect(validateSessionTitle('   ').isValid).toBe(false);
    });

    it('rejects titles that are too long', () => {
      const longTitle = 'a'.repeat(101);
      const result = validateSessionTitle(longTitle);
      expect(result.isValid).toBe(false);
      expect(result.error).toContain('100 characters');
    });

    it('accepts titles at the limit', () => {
      const limitTitle = 'a'.repeat(100);
      expect(validateSessionTitle(limitTitle).isValid).toBe(true);
    });
  });

  describe('hasMessages', () => {
    it('returns true for non-empty message array', () => {
      expect(hasMessages([mockMessage])).toBe(true);
    });

    it('returns false for empty message array', () => {
      expect(hasMessages([])).toBe(false);
    });

    it('handles null/undefined gracefully', () => {
      expect(hasMessages(null as any)).toBe(false);
      expect(hasMessages(undefined as any)).toBe(false);
    });
  });

  describe('getSessionActivityTime', () => {
    it('returns timestamp for session activity', () => {
      const session = { ...mockSession, updated_at: '2024-01-01T12:00:00Z' };
      const result = getSessionActivityTime(session);
      expect(result).toBe(new Date('2024-01-01T12:00:00Z').getTime());
    });

    it('handles different date formats', () => {
      const session = { ...mockSession, updated_at: '2024-01-01T00:00:00.000Z' };
      const result = getSessionActivityTime(session);
      expect(typeof result).toBe('number');
      expect(result).toBeGreaterThan(0);
    });
  });
});