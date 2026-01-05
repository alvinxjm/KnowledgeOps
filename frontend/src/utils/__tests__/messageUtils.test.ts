import {
  formatCitation,
  formatMessageTimestamp,
  generateTempMessageId,
  isTempMessage,
  validateMessageContent,
  createOptimisticMessage,
  deduplicateCitations,
  getMessageStatusInfo,
  isWhitespaceOnly,
  truncateMessageContent,
} from '../messageUtils';
import { Citation, ChatMessage } from '@/types';

describe('messageUtils', () => {
  const mockCitation: Citation = {
    document_id: 'doc1',
    filename: 'test.pdf',
    file_type: 'pdf',
    formatted: 'test.pdf, page 1',
  };

  describe('formatCitation', () => {
    it('formats citation with page number', () => {
      const citation = { ...mockCitation, page_number: 5 };
      expect(formatCitation(citation)).toBe('test.pdf, page 5');
    });

    it('formats citation with section path', () => {
      const citation = { ...mockCitation, section_path: 'Chapter 1' };
      expect(formatCitation(citation)).toBe('test.pdf, Chapter 1');
    });

    it('formats citation with filename only', () => {
      expect(formatCitation(mockCitation)).toBe('test.pdf');
    });

    it('prefers page number over section path', () => {
      const citation = { 
        ...mockCitation, 
        page_number: 3, 
        section_path: 'Chapter 1' 
      };
      expect(formatCitation(citation)).toBe('test.pdf, page 3');
    });
  });

  describe('formatMessageTimestamp', () => {
    const timestamp = '2024-01-01T12:30:45Z';

    it('formats time by default', () => {
      const result = formatMessageTimestamp(timestamp);
      expect(result).toMatch(/\d{1,2}:\d{2}/); // HH:MM format
    });

    it('formats time when specified', () => {
      const result = formatMessageTimestamp(timestamp, 'time');
      expect(result).toMatch(/\d{1,2}:\d{2}/);
    });

    it('formats date when specified', () => {
      const result = formatMessageTimestamp(timestamp, 'date');
      expect(result).toMatch(/\d{1,2}\/\d{1,2}\/\d{4}/); // MM/DD/YYYY format
    });

    it('formats full datetime when specified', () => {
      const result = formatMessageTimestamp(timestamp, 'full');
      expect(result).toContain('2024');
      expect(result).toMatch(/\d{1,2}:\d{2}/);
    });
  });

  describe('generateTempMessageId', () => {
    it('generates ID with temp prefix', () => {
      const id = generateTempMessageId();
      expect(id).toMatch(/^temp-\d+-[a-z0-9]+$/);
    });

    it('generates unique IDs', () => {
      const id1 = generateTempMessageId();
      const id2 = generateTempMessageId();
      expect(id1).not.toBe(id2);
    });
  });

  describe('isTempMessage', () => {
    it('returns true for temp message IDs', () => {
      expect(isTempMessage('temp-123-abc')).toBe(true);
      expect(isTempMessage('temp-456')).toBe(true);
    });

    it('returns false for regular message IDs', () => {
      expect(isTempMessage('msg-123')).toBe(false);
      expect(isTempMessage('123')).toBe(false);
      expect(isTempMessage('regular-id')).toBe(false);
    });
  });

  describe('validateMessageContent', () => {
    it('validates correct content', () => {
      const result = validateMessageContent('Valid message');
      expect(result.isValid).toBe(true);
      expect(result.charCount).toBe(13);
      expect(result.error).toBeUndefined();
    });

    it('rejects empty content', () => {
      expect(validateMessageContent('').isValid).toBe(false);
      expect(validateMessageContent('   ').isValid).toBe(false);
    });

    it('rejects content exceeding max length', () => {
      const longContent = 'a'.repeat(4001);
      const result = validateMessageContent(longContent);
      expect(result.isValid).toBe(false);
      expect(result.error).toContain('4000 character limit');
    });

    it('accepts content at the limit', () => {
      const limitContent = 'a'.repeat(4000);
      const result = validateMessageContent(limitContent);
      expect(result.isValid).toBe(true);
    });

    it('uses custom max length', () => {
      const result = validateMessageContent('test', 3);
      expect(result.isValid).toBe(false);
      expect(result.error).toContain('3 character limit');
    });

    it('returns correct character count', () => {
      const result = validateMessageContent('Hello');
      expect(result.charCount).toBe(5);
    });
  });

  describe('createOptimisticMessage', () => {
    it('creates optimistic message with correct properties', () => {
      const message = createOptimisticMessage('Test content', 'session1');
      
      expect(message.content).toBe('Test content');
      expect(message.session_id).toBe('session1');
      expect(message.role).toBe('user');
      expect(isTempMessage(message.id)).toBe(true);
      expect(new Date(message.created_at)).toBeInstanceOf(Date);
    });

    it('trims content', () => {
      const message = createOptimisticMessage('  Test content  ', 'session1');
      expect(message.content).toBe('Test content');
    });
  });

  describe('deduplicateCitations', () => {
    it('removes duplicate citations', () => {
      const citations = [
        { ...mockCitation, document_id: 'doc1', page_number: 1 },
        { ...mockCitation, document_id: 'doc1', page_number: 1 },
        { ...mockCitation, document_id: 'doc2', page_number: 1 },
      ];

      const result = deduplicateCitations(citations);
      expect(result).toHaveLength(2);
    });

    it('handles citations with section paths', () => {
      const citations = [
        { ...mockCitation, document_id: 'doc1', section_path: 'Chapter 1' },
        { ...mockCitation, document_id: 'doc1', section_path: 'Chapter 1' },
        { ...mockCitation, document_id: 'doc1', section_path: 'Chapter 2' },
      ];

      const result = deduplicateCitations(citations);
      expect(result).toHaveLength(2);
    });

    it('handles empty array', () => {
      expect(deduplicateCitations([])).toEqual([]);
    });

    it('handles null/undefined', () => {
      expect(deduplicateCitations(null as any)).toEqual([]);
      expect(deduplicateCitations(undefined as any)).toEqual([]);
    });
  });

  describe('getMessageStatusInfo', () => {
    it('returns correct info for sending status', () => {
      const info = getMessageStatusInfo('sending');
      expect(info.text).toBe('Sending...');
      expect(info.color).toBe('text-gray-400');
      expect(info.showRetry).toBe(false);
    });

    it('returns correct info for delivered status', () => {
      const info = getMessageStatusInfo('delivered');
      expect(info.text).toBe('Delivered');
      expect(info.color).toBe('text-green-500');
      expect(info.showRetry).toBe(false);
    });

    it('returns correct info for error status', () => {
      const info = getMessageStatusInfo('error');
      expect(info.text).toBe('Failed to send');
      expect(info.color).toBe('text-red-500');
      expect(info.showRetry).toBe(true);
    });

    it('returns correct info for retrying status', () => {
      const info = getMessageStatusInfo('retrying');
      expect(info.text).toBe('Retrying...');
      expect(info.color).toBe('text-blue-500');
      expect(info.showRetry).toBe(false);
    });

    it('handles unknown status', () => {
      // @ts-ignore - Testing unknown status
      const info = getMessageStatusInfo('unknown');
      expect(info.text).toBe('');
      expect(info.color).toBe('text-gray-400');
      expect(info.showRetry).toBe(false);
    });
  });

  describe('isWhitespaceOnly', () => {
    it('returns true for empty string', () => {
      expect(isWhitespaceOnly('')).toBe(true);
    });

    it('returns true for whitespace only', () => {
      expect(isWhitespaceOnly('   ')).toBe(true);
      expect(isWhitespaceOnly('\n\t  ')).toBe(true);
    });

    it('returns false for content with text', () => {
      expect(isWhitespaceOnly('Hello')).toBe(false);
      expect(isWhitespaceOnly('  Hello  ')).toBe(false);
    });

    it('handles null/undefined', () => {
      expect(isWhitespaceOnly(null as any)).toBe(true);
      expect(isWhitespaceOnly(undefined as any)).toBe(true);
    });
  });

  describe('truncateMessageContent', () => {
    it('returns content as-is if within limit', () => {
      const content = 'Short message';
      expect(truncateMessageContent(content)).toBe(content);
    });

    it('truncates long content at word boundary', () => {
      const content = 'This is a very long message that should be truncated at a word boundary';
      const result = truncateMessageContent(content, 30);
      expect(result).toBe('This is a very long message...');
    });

    it('truncates at character boundary if no good word boundary', () => {
      const content = 'Verylongwordwithoutspaces';
      const result = truncateMessageContent(content, 20);
      expect(result).toBe('Verylongwordwithouts...');
    });

    it('handles empty content', () => {
      expect(truncateMessageContent('')).toBe('');
      expect(truncateMessageContent(null as any)).toBe(null);
    });

    it('uses default max length', () => {
      const longContent = 'a'.repeat(150);
      const result = truncateMessageContent(longContent);
      expect(result.length).toBeLessThanOrEqual(103); // 100 + '...'
    });
  });
});