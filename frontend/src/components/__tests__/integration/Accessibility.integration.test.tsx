import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { axe, toHaveNoViolations } from 'jest-axe';
import ChatInterface from '../../ChatInterface';
import ChatSessionSidebar from '../../ChatSessionSidebar';
import { WorkspaceProvider } from '../../../contexts/WorkspaceContext';
import { ToastProvider } from '../../../contexts/ToastContext';
import { cachedChatService } from '../../../services/cachedChatService';
import { documentService } from '../../../services/documentService';
import { ChatSession, Workspace } from '../../../types';

// Extend Jest matchers
expect.extend(toHaveNoViolations);

// Mock services
jest.mock('../../../services/cachedChatService');
jest.mock('../../../services/documentService');
jest.mock('../../../hooks/useAuth', () => ({
  useAuth: () => ({
    user: { id: '1', username: 'testuser' },
    isAuthenticated: true,
    login: jest.fn(),
    logout: jest.fn(),
  }),
}));

const mockCachedChatService = cachedChatService as jest.Mocked<typeof cachedChatService>;
const mockDocumentService = documentService as jest.Mocked<typeof documentService>;

// Mock data
const mockWorkspace: Workspace = {
  id: 'workspace-1',
  name: 'Test Workspace',
  description: 'Test workspace description',
  user_id: '1',
  created_at: '2024-01-01T00:00:00Z',
  updated_at: '2024-01-01T00:00:00Z',
};

const mockSessions: ChatSession[] = [
  {
    id: 'session-1',
    workspace_id: 'workspace-1',
    user_id: '1',
    title: 'First Session',
    created_at: '2024-01-01T00:00:00Z',
    updated_at: '2024-01-01T02:00:00Z',
    message_preview: 'Hello, how can I help?',
    message_count: 2,
    last_activity: '2024-01-01T02:00:00Z',
  },
  {
    id: 'session-2',
    workspace_id: 'workspace-1',
    user_id: '1',
    title: 'Second Session',
    created_at: '2024-01-01T01:00:00Z',
    updated_at: '2024-01-01T01:30:00Z',
    message_preview: 'What is the weather?',
    message_count: 4,
    last_activity: '2024-01-01T01:30:00Z',
  },
];

// Test wrapper component
const TestWrapper: React.FC<{ children: React.ReactNode }> = ({ children }) => (
  <ToastProvider>
    <WorkspaceProvider>
      {children}
    </WorkspaceProvider>
  </ToastProvider>
);

describe('Accessibility Integration Tests', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    
    // Setup default mock responses
    mockCachedChatService.getChatSessions.mockResolvedValue({
      data: mockSessions,
      success: true,
    });
    
    mockCachedChatService.getChatMessages.mockResolvedValue({
      data: [],
      success: true,
    });
    
    mockDocumentService.getDocuments.mockResolvedValue({
      data: [{ id: 'doc-1', name: 'test.pdf' }],
      success: true,
    });
  });

  describe('ARIA Labels and Semantic HTML', () => {
    test('should have proper ARIA labels and roles', async () => {
      // Mock workspace context
      jest.spyOn(require('../../../contexts/WorkspaceContext'), 'useWorkspaceContext').mockReturnValue({
        workspaces: [mockWorkspace],
        currentWorkspace: mockWorkspace,
        isLoading: false,
        setCurrentWorkspace: jest.fn(),
        refreshWorkspaces: jest.fn(),
        createWorkspace: jest.fn(),
        updateWorkspace: jest.fn(),
        deleteWorkspace: jest.fn(),
      });

      render(
        <TestWrapper>
          <ChatInterface />
        </TestWrapper>
      );

      // Wait for initial load
      await waitFor(() => {
        expect(screen.getByText('First Session')).toBeInTheDocument();
      });

      // Check main container has proper role and label
      const chatInterface = screen.getByRole('main');
      expect(chatInterface).toHaveAttribute('aria-label', 'Chat interface');

      // Check input has proper label
      const messageInput = screen.getByRole('textbox', { name: /type your message/i });
      expect(messageInput).toBeInTheDocument();
      expect(messageInput).toHaveAttribute('aria-describedby');

      // Check buttons have proper labels
      const sendButton = screen.getByRole('button', { name: /send message/i });
      expect(sendButton).toBeInTheDocument();

      const newChatButton = screen.getByRole('button', { name: /new chat/i });
      expect(newChatButton).toBeInTheDocument();

      // Check session list has proper structure
      const sessionList = screen.getByRole('list');
      expect(sessionList).toBeInTheDocument();

      const sessionItems = screen.getAllByRole('listitem');
      expect(sessionItems.length).toBeGreaterThan(0);
    });

    test('should have proper heading hierarchy', async () => {
      // Mock workspace context
      jest.spyOn(require('../../../contexts/WorkspaceContext'), 'useWorkspaceContext').mockReturnValue({
        workspaces: [mockWorkspace],
        currentWorkspace: mockWorkspace,
        isLoading: false,
        setCurrentWorkspace: jest.fn(),
        refreshWorkspaces: jest.fn(),
        createWorkspace: jest.fn(),
        updateWorkspace: jest.fn(),
        deleteWorkspace: jest.fn(),
      });

      render(
        <TestWrapper>
          <ChatInterface />
        </TestWrapper>
      );

      // Wait for initial load
      await waitFor(() => {
        expect(screen.getByText('First Session')).toBeInTheDocument();
      });

      // Check for proper heading structure
      const headings = screen.getAllByRole('heading');
      expect(headings.length).toBeGreaterThan(0);

      // Verify heading levels are logical (h1, h2, h3, etc.)
      headings.forEach((heading, index) => {
        const level = parseInt(heading.tagName.charAt(1));
        expect(level).toBeGreaterThan(0);
        expect(level).toBeLessThan(7);
      });
    });

    test('should have proper form labels and descriptions', async () => {
      // Mock workspace context
      jest.spyOn(require('../../../contexts/WorkspaceContext'), 'useWorkspaceContext').mockReturnValue({
        workspaces: [mockWorkspace],
        currentWorkspace: mockWorkspace,
        isLoading: false,
        setCurrentWorkspace: jest.fn(),
        refreshWorkspaces: jest.fn(),
        createWorkspace: jest.fn(),
        updateWorkspace: jest.fn(),
        deleteWorkspace: jest.fn(),
      });

      render(
        <TestWrapper>
          <ChatInterface />
        </TestWrapper>
      );

      // Wait for initial load
      await waitFor(() => {
        expect(screen.getByText('First Session')).toBeInTheDocument();
      });

      // Check message input has proper labeling
      const messageInput = screen.getByRole('textbox', { name: /type your message/i });
      expect(messageInput).toHaveAttribute('id');
      
      const inputId = messageInput.getAttribute('id');
      const label = screen.getByLabelText(/type your message/i);
      expect(label).toBe(messageInput);

      // Check for help text
      const helpText = screen.getByText(/press enter to send/i);
      expect(helpText).toBeInTheDocument();
      expect(messageInput).toHaveAttribute('aria-describedby', expect.stringContaining('input-help'));
    });
  });

  describe('Keyboard Navigation', () => {
    test('should support tab navigation through all interactive elements', async () => {
      const user = userEvent.setup();
      
      // Mock workspace context
      jest.spyOn(require('../../../contexts/WorkspaceContext'), 'useWorkspaceContext').mockReturnValue({
        workspaces: [mockWorkspace],
        currentWorkspace: mockWorkspace,
        isLoading: false,
        setCurrentWorkspace: jest.fn(),
        refreshWorkspaces: jest.fn(),
        createWorkspace: jest.fn(),
        updateWorkspace: jest.fn(),
        deleteWorkspace: jest.fn(),
      });

      render(
        <TestWrapper>
          <ChatInterface />
        </TestWrapper>
      );

      // Wait for initial load
      await waitFor(() => {
        expect(screen.getByText('First Session')).toBeInTheDocument();
      });

      // Start tabbing through elements
      await user.tab();
      
      let focusedElement = document.activeElement;
      expect(focusedElement).toBeInTheDocument();
      expect(focusedElement).toBeVisible();

      // Continue tabbing and verify each focused element is interactive
      for (let i = 0; i < 10; i++) {
        await user.tab();
        focusedElement = document.activeElement;
        
        if (focusedElement && focusedElement !== document.body) {
          expect(focusedElement).toBeVisible();
          
          // Check if element is interactive
          const tagName = focusedElement.tagName.toLowerCase();
          const role = focusedElement.getAttribute('role');
          const tabIndex = focusedElement.getAttribute('tabindex');
          
          const isInteractive = 
            tagName === 'button' ||
            tagName === 'input' ||
            tagName === 'textarea' ||
            tagName === 'select' ||
            tagName === 'a' ||
            role === 'button' ||
            role === 'link' ||
            role === 'textbox' ||
            tabIndex === '0';
            
          expect(isInteractive).toBe(true);
        }
      }
    });

    test('should support keyboard shortcuts', async () => {
      const user = userEvent.setup();
      
      // Mock workspace context
      jest.spyOn(require('../../../contexts/WorkspaceContext'), 'useWorkspaceContext').mockReturnValue({
        workspaces: [mockWorkspace],
        currentWorkspace: mockWorkspace,
        isLoading: false,
        setCurrentWorkspace: jest.fn(),
        refreshWorkspaces: jest.fn(),
        createWorkspace: jest.fn(),
        updateWorkspace: jest.fn(),
        deleteWorkspace: jest.fn(),
      });

      const newSession: ChatSession = {
        id: 'session-new',
        workspace_id: 'workspace-1',
        user_id: '1',
        title: 'New Session',
        created_at: '2024-01-01T02:00:00Z',
        updated_at: '2024-01-01T02:00:00Z',
        message_preview: '',
        message_count: 0,
        last_activity: '2024-01-01T02:00:00Z',
      };

      mockCachedChatService.createChatSession.mockResolvedValue({
        data: newSession,
        success: true,
      });

      render(
        <TestWrapper>
          <ChatInterface />
        </TestWrapper>
      );

      // Wait for initial load
      await waitFor(() => {
        expect(screen.getByText('First Session')).toBeInTheDocument();
      });

      // Test Ctrl+N for new session
      await user.keyboard('{Control>}n{/Control}');

      await waitFor(() => {
        expect(mockCachedChatService.createChatSession).toHaveBeenCalled();
      });

      // Test Escape to clear input
      const messageInput = screen.getByRole('textbox', { name: /type your message/i });
      await user.type(messageInput, 'Test message');
      expect(messageInput).toHaveValue('Test message');

      await user.keyboard('{Escape}');
      expect(messageInput).toHaveValue('');

      // Test Enter to send message
      await user.type(messageInput, 'Another test');
      await user.keyboard('{Enter}');

      // Should attempt to send message
      await waitFor(() => {
        expect(mockCachedChatService.sendMessage).toHaveBeenCalled();
      });

      // Test Shift+Enter for new line
      await user.type(messageInput, 'Line 1');
      await user.keyboard('{Shift>}{Enter}{/Shift}');
      await user.type(messageInput, 'Line 2');
      
      expect(messageInput).toHaveValue('Line 1\nLine 2');
    });

    test('should handle focus management in modals and dialogs', async () => {
      const user = userEvent.setup();
      
      const defaultProps = {
        sessions: mockSessions,
        currentSession: mockSessions[0],
        onSessionSelect: jest.fn(),
        onNewSession: jest.fn(),
        onDeleteSession: jest.fn().mockResolvedValue(undefined),
        onRenameSession: jest.fn(),
        isLoading: false,
        searchQuery: '',
        onSearchChange: jest.fn(),
      };

      render(<ChatSessionSidebar {...defaultProps} />);

      // Hover over session to show delete button
      const sessionItem = screen.getByText('First Session').closest('[data-testid="session-item"]');
      await user.hover(sessionItem!);

      // Click delete button to open dialog
      const deleteButton = screen.getByRole('button', { name: /delete session/i });
      await user.click(deleteButton);

      // Dialog should be open and focused
      const dialog = screen.getByRole('dialog');
      expect(dialog).toBeInTheDocument();

      // Focus should be on the dialog or first focusable element within
      const focusedElement = document.activeElement;
      expect(dialog.contains(focusedElement)).toBe(true);

      // Tab should cycle within the dialog
      await user.tab();
      const secondFocused = document.activeElement;
      expect(dialog.contains(secondFocused)).toBe(true);

      // Escape should close dialog
      await user.keyboard('{Escape}');
      
      await waitFor(() => {
        expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
      });
    });
  });

  describe('Screen Reader Support', () => {
    test('should announce status changes to screen readers', async () => {
      const user = userEvent.setup();
      
      // Mock workspace context
      jest.spyOn(require('../../../contexts/WorkspaceContext'), 'useWorkspaceContext').mockReturnValue({
        workspaces: [mockWorkspace],
        currentWorkspace: mockWorkspace,
        isLoading: false,
        setCurrentWorkspace: jest.fn(),
        refreshWorkspaces: jest.fn(),
        createWorkspace: jest.fn(),
        updateWorkspace: jest.fn(),
        deleteWorkspace: jest.fn(),
      });

      mockCachedChatService.sendMessage.mockResolvedValue({
        data: {
          user_message: {
            id: 'msg-1',
            session_id: 'session-1',
            role: 'user',
            content: 'Test message',
            created_at: '2024-01-01T00:00:00Z',
          },
          assistant_message: {
            id: 'msg-2',
            session_id: 'session-1',
            role: 'assistant',
            content: 'Test response',
            created_at: '2024-01-01T00:01:00Z',
          },
        },
        success: true,
      });

      render(
        <TestWrapper>
          <ChatInterface />
        </TestWrapper>
      );

      // Wait for initial load
      await waitFor(() => {
        expect(screen.getByText('First Session')).toBeInTheDocument();
      });

      // Send a message
      const messageInput = screen.getByRole('textbox', { name: /type your message/i });
      await user.type(messageInput, 'Test message');

      const sendButton = screen.getByRole('button', { name: /send message/i });
      await user.click(sendButton);

      // Check for screen reader announcements (aria-live regions)
      const liveRegions = screen.getAllByRole('status', { hidden: true });
      expect(liveRegions.length).toBeGreaterThan(0);
    });

    test('should have proper error announcements', async () => {
      const user = userEvent.setup();
      
      // Mock workspace context
      jest.spyOn(require('../../../contexts/WorkspaceContext'), 'useWorkspaceContext').mockReturnValue({
        workspaces: [mockWorkspace],
        currentWorkspace: mockWorkspace,
        isLoading: false,
        setCurrentWorkspace: jest.fn(),
        refreshWorkspaces: jest.fn(),
        createWorkspace: jest.fn(),
        updateWorkspace: jest.fn(),
        deleteWorkspace: jest.fn(),
      });

      // Mock error response
      mockCachedChatService.sendMessage.mockRejectedValue(new Error('Network error'));

      render(
        <TestWrapper>
          <ChatInterface />
        </TestWrapper>
      );

      // Wait for initial load
      await waitFor(() => {
        expect(screen.getByText('First Session')).toBeInTheDocument();
      });

      // Send a message that will fail
      const messageInput = screen.getByRole('textbox', { name: /type your message/i });
      await user.type(messageInput, 'Test message');

      const sendButton = screen.getByRole('button', { name: /send message/i });
      await user.click(sendButton);

      // Error should be announced
      await waitFor(() => {
        const errorElement = screen.getByRole('alert');
        expect(errorElement).toBeInTheDocument();
        expect(errorElement).toHaveTextContent(/error/i);
      });
    });

    test('should have proper loading state announcements', async () => {
      // Mock workspace context
      jest.spyOn(require('../../../contexts/WorkspaceContext'), 'useWorkspaceContext').mockReturnValue({
        workspaces: [mockWorkspace],
        currentWorkspace: mockWorkspace,
        isLoading: true, // Start with loading state
        setCurrentWorkspace: jest.fn(),
        refreshWorkspaces: jest.fn(),
        createWorkspace: jest.fn(),
        updateWorkspace: jest.fn(),
        deleteWorkspace: jest.fn(),
      });

      render(
        <TestWrapper>
          <ChatInterface />
        </TestWrapper>
      );

      // Should have loading announcement
      const loadingElement = screen.getByText(/loading/i);
      expect(loadingElement).toBeInTheDocument();
      
      // Loading element should be announced to screen readers
      expect(loadingElement).toHaveAttribute('aria-live', 'polite');
    });
  });

  describe('Color Contrast and Visual Accessibility', () => {
    test('should have sufficient color contrast', async () => {
      // Mock workspace context
      jest.spyOn(require('../../../contexts/WorkspaceContext'), 'useWorkspaceContext').mockReturnValue({
        workspaces: [mockWorkspace],
        currentWorkspace: mockWorkspace,
        isLoading: false,
        setCurrentWorkspace: jest.fn(),
        refreshWorkspaces: jest.fn(),
        createWorkspace: jest.fn(),
        updateWorkspace: jest.fn(),
        deleteWorkspace: jest.fn(),
      });

      const { container } = render(
        <TestWrapper>
          <ChatInterface />
        </TestWrapper>
      );

      // Wait for initial load
      await waitFor(() => {
        expect(screen.getByText('First Session')).toBeInTheDocument();
      });

      // Run axe accessibility tests
      const results = await axe(container);
      expect(results).toHaveNoViolations();
    });

    test('should have proper focus indicators', async () => {
      const user = userEvent.setup();
      
      // Mock workspace context
      jest.spyOn(require('../../../contexts/WorkspaceContext'), 'useWorkspaceContext').mockReturnValue({
        workspaces: [mockWorkspace],
        currentWorkspace: mockWorkspace,
        isLoading: false,
        setCurrentWorkspace: jest.fn(),
        refreshWorkspaces: jest.fn(),
        createWorkspace: jest.fn(),
        updateWorkspace: jest.fn(),
        deleteWorkspace: jest.fn(),
      });

      render(
        <TestWrapper>
          <ChatInterface />
        </TestWrapper>
      );

      // Wait for initial load
      await waitFor(() => {
        expect(screen.getByText('First Session')).toBeInTheDocument();
      });

      // Tab to focusable elements and check for focus indicators
      await user.tab();
      
      const focusedElement = document.activeElement;
      if (focusedElement) {
        const computedStyle = window.getComputedStyle(focusedElement);
        
        // Check for focus ring or outline
        const hasOutline = computedStyle.outline !== 'none' && computedStyle.outline !== '';
        const hasBoxShadow = computedStyle.boxShadow !== 'none' && computedStyle.boxShadow !== '';
        const hasBorder = computedStyle.border !== 'none' && computedStyle.border !== '';
        
        // Should have some form of focus indicator
        expect(hasOutline || hasBoxShadow || hasBorder).toBe(true);
      }
    });
  });

  describe('Responsive Design and Mobile Accessibility', () => {
    test('should be accessible on mobile viewports', async () => {
      // Mock mobile viewport
      Object.defineProperty(window, 'innerWidth', {
        writable: true,
        configurable: true,
        value: 375,
      });
      Object.defineProperty(window, 'innerHeight', {
        writable: true,
        configurable: true,
        value: 667,
      });

      // Mock workspace context
      jest.spyOn(require('../../../contexts/WorkspaceContext'), 'useWorkspaceContext').mockReturnValue({
        workspaces: [mockWorkspace],
        currentWorkspace: mockWorkspace,
        isLoading: false,
        setCurrentWorkspace: jest.fn(),
        refreshWorkspaces: jest.fn(),
        createWorkspace: jest.fn(),
        updateWorkspace: jest.fn(),
        deleteWorkspace: jest.fn(),
      });

      const { container } = render(
        <TestWrapper>
          <ChatInterface />
        </TestWrapper>
      );

      // Wait for initial load
      await waitFor(() => {
        expect(screen.getByText('First Session')).toBeInTheDocument();
      });

      // Run axe tests on mobile viewport
      const results = await axe(container);
      expect(results).toHaveNoViolations();

      // Check that interactive elements are large enough for touch
      const buttons = screen.getAllByRole('button');
      buttons.forEach(button => {
        const rect = button.getBoundingClientRect();
        // Minimum touch target size should be 44x44px
        expect(rect.width).toBeGreaterThanOrEqual(44);
        expect(rect.height).toBeGreaterThanOrEqual(44);
      });
    });

    test('should handle touch interactions properly', async () => {
      const user = userEvent.setup();
      
      // Mock workspace context
      jest.spyOn(require('../../../contexts/WorkspaceContext'), 'useWorkspaceContext').mockReturnValue({
        workspaces: [mockWorkspace],
        currentWorkspace: mockWorkspace,
        isLoading: false,
        setCurrentWorkspace: jest.fn(),
        refreshWorkspaces: jest.fn(),
        createWorkspace: jest.fn(),
        updateWorkspace: jest.fn(),
        deleteWorkspace: jest.fn(),
      });

      render(
        <TestWrapper>
          <ChatInterface />
        </TestWrapper>
      );

      // Wait for initial load
      await waitFor(() => {
        expect(screen.getByText('First Session')).toBeInTheDocument();
      });

      // Test touch interactions
      const newChatButton = screen.getByRole('button', { name: /new chat/i });
      
      // Simulate touch events
      fireEvent.touchStart(newChatButton);
      fireEvent.touchEnd(newChatButton);
      fireEvent.click(newChatButton);

      // Should handle touch events without issues
      expect(mockCachedChatService.createChatSession).toHaveBeenCalled();
    });
  });
});