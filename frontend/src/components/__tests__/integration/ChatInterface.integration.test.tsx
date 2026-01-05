import React from 'react';
import { render, screen, fireEvent, waitFor, act } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import ChatInterface from '../../ChatInterface';
import { WorkspaceProvider } from '../../../contexts/WorkspaceContext';
import { ToastProvider } from '../../../contexts/ToastContext';
import { cachedChatService } from '../../../services/cachedChatService';
import { documentService } from '../../../services/documentService';
import { ChatSession, ChatMessage, Workspace } from '../../../types';

// Mock services
jest.mock('../../../services/cachedChatService');
jest.mock('../../../services/documentService');
jest.mock('../../../hooks/useAuth', () => ({
  useAuth: () => ({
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
    title: 'Test Session 1',
    created_at: '2024-01-01T00:00:00Z',
    updated_at: '2024-01-01T00:00:00Z',
    message_preview: 'Hello, how can I help?',
    message_count: 2,
    last_activity: '2024-01-01T00:00:00Z',
  },
  {
    id: 'session-2',
    workspace_id: 'workspace-1',
    user_id: '1',
    title: 'Test Session 2',
    created_at: '2024-01-01T01:00:00Z',
    updated_at: '2024-01-01T01:00:00Z',
    message_preview: 'What is the weather?',
    message_count: 4,
    last_activity: '2024-01-01T01:00:00Z',
  },
];

const mockMessages: ChatMessage[] = [
  {
    id: 'msg-1',
    session_id: 'session-1',
    role: 'user',
    content: 'Hello, how can I help?',
    created_at: '2024-01-01T00:00:00Z',
  },
  {
    id: 'msg-2',
    session_id: 'session-1',
    role: 'assistant',
    content: 'I can help you with questions about your documents.',
    created_at: '2024-01-01T00:01:00Z',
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

describe('ChatInterface Integration Tests', () => {
  beforeEach(() => {
    jest.clearAllMocks();
    
    // Setup default mock responses
    mockCachedChatService.getChatSessions.mockResolvedValue({
      data: mockSessions,
      success: true,
    });
    
    mockCachedChatService.getChatMessages.mockResolvedValue({
      data: mockMessages,
      success: true,
    });
    
    mockDocumentService.getDocuments.mockResolvedValue({
      data: [{ id: 'doc-1', name: 'test.pdf' }],
      success: true,
    });
  });

  describe('Complete User Workflows', () => {
    test('should handle complete chat session creation and messaging workflow', async () => {
      const user = userEvent.setup();
      
      // Mock workspace context
      const mockSetCurrentWorkspace = jest.fn();
      jest.spyOn(require('../../../contexts/WorkspaceContext'), 'useWorkspaceContext').mockReturnValue({
        workspaces: [mockWorkspace],
        currentWorkspace: mockWorkspace,
        isLoading: false,
        setCurrentWorkspace: mockSetCurrentWorkspace,
        refreshWorkspaces: jest.fn(),
        createWorkspace: jest.fn(),
        updateWorkspace: jest.fn(),
        deleteWorkspace: jest.fn(),
      });

      // Mock successful session creation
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

      // Mock successful message sending
      const userMessage: ChatMessage = {
        id: 'msg-new-1',
        session_id: 'session-new',
        role: 'user',
        content: 'Hello, this is a test message',
        created_at: '2024-01-01T02:01:00Z',
      };

      const assistantMessage: ChatMessage = {
        id: 'msg-new-2',
        session_id: 'session-new',
        role: 'assistant',
        content: 'Hello! I can help you with your documents.',
        created_at: '2024-01-01T02:02:00Z',
      };

      mockCachedChatService.sendMessage.mockResolvedValue({
        data: {
          user_message: userMessage,
          assistant_message: assistantMessage,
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
        expect(screen.getByText('Test Session 1')).toBeInTheDocument();
      });

      // Step 1: Create new session
      const newSessionButton = screen.getByRole('button', { name: /new chat/i });
      await user.click(newSessionButton);

      await waitFor(() => {
        expect(mockCachedChatService.createChatSession).toHaveBeenCalledWith('workspace-1');
      });

      // Step 2: Send a message
      const messageInput = screen.getByRole('textbox', { name: /type your message/i });
      await user.type(messageInput, 'Hello, this is a test message');

      const sendButton = screen.getByRole('button', { name: /send message/i });
      await user.click(sendButton);

      // Verify optimistic update
      expect(screen.getByText('Hello, this is a test message')).toBeInTheDocument();

      // Wait for API call and response
      await waitFor(() => {
        expect(mockCachedChatService.sendMessage).toHaveBeenCalledWith(
          'workspace-1',
          'Hello, this is a test message'
        );
      });

      // Verify assistant response appears
      await waitFor(() => {
        expect(screen.getByText('Hello! I can help you with your documents.')).toBeInTheDocument();
      });

      // Verify input is cleared
      expect(messageInput).toHaveValue('');
    });

    test('should handle session deletion workflow', async () => {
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

      mockCachedChatService.deleteSession.mockResolvedValue({
        data: undefined,
        success: true,
      });

      render(
        <TestWrapper>
          <ChatInterface />
        </TestWrapper>
      );

      // Wait for sessions to load
      await waitFor(() => {
        expect(screen.getByText('Test Session 1')).toBeInTheDocument();
      });

      // Hover over session to show delete button
      const sessionItem = screen.getByText('Test Session 1').closest('div');
      expect(sessionItem).toBeInTheDocument();

      await user.hover(sessionItem!);

      // Find and click delete button
      const deleteButton = screen.getByRole('button', { name: /delete session/i });
      await user.click(deleteButton);

      // Confirm deletion in dialog
      const confirmButton = screen.getByRole('button', { name: /delete/i });
      await user.click(confirmButton);

      // Verify API call
      await waitFor(() => {
        expect(mockCachedChatService.deleteSession).toHaveBeenCalledWith('session-1');
      });

      // Verify session is removed from UI
      await waitFor(() => {
        expect(screen.queryByText('Test Session 1')).not.toBeInTheDocument();
      });
    });

    test('should handle session renaming workflow', async () => {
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

      const updatedSession = {
        ...mockSessions[0],
        title: 'Renamed Session',
        updated_at: '2024-01-01T03:00:00Z',
      };

      mockCachedChatService.updateSessionTitle.mockResolvedValue({
        data: updatedSession,
        success: true,
      });

      render(
        <TestWrapper>
          <ChatInterface />
        </TestWrapper>
      );

      // Wait for sessions to load
      await waitFor(() => {
        expect(screen.getByText('Test Session 1')).toBeInTheDocument();
      });

      // Double-click to start editing
      const sessionTitle = screen.getByText('Test Session 1');
      await user.dblClick(sessionTitle);

      // Find the input field and change the title
      const editInput = screen.getByDisplayValue('Test Session 1');
      await user.clear(editInput);
      await user.type(editInput, 'Renamed Session');

      // Press Enter to save
      await user.keyboard('{Enter}');

      // Verify API call
      await waitFor(() => {
        expect(mockCachedChatService.updateSessionTitle).toHaveBeenCalledWith(
          'session-1',
          'Renamed Session'
        );
      });

      // Verify title is updated in UI
      await waitFor(() => {
        expect(screen.getByText('Renamed Session')).toBeInTheDocument();
        expect(screen.queryByText('Test Session 1')).not.toBeInTheDocument();
      });
    });
  });

  describe('Error Scenarios and Recovery', () => {
    test('should handle network errors with retry functionality', async () => {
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

      // Mock network error first, then success
      mockCachedChatService.sendMessage
        .mockRejectedValueOnce(new Error('Network error'))
        .mockResolvedValueOnce({
          data: {
            user_message: mockMessages[0],
            assistant_message: mockMessages[1],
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
        expect(screen.getByText('Test Session 1')).toBeInTheDocument();
      });

      // Send a message that will fail
      const messageInput = screen.getByRole('textbox', { name: /type your message/i });
      await user.type(messageInput, 'Test message');

      const sendButton = screen.getByRole('button', { name: /send message/i });
      await user.click(sendButton);

      // Wait for error to appear
      await waitFor(() => {
        expect(screen.getByText(/error/i)).toBeInTheDocument();
      });

      // Click retry button
      const retryButton = screen.getByRole('button', { name: /retry/i });
      await user.click(retryButton);

      // Verify retry was successful
      await waitFor(() => {
        expect(mockCachedChatService.sendMessage).toHaveBeenCalledTimes(2);
      });
    });

    test('should handle empty workspace scenario', async () => {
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

      // Mock empty documents response
      mockDocumentService.getDocuments.mockResolvedValue({
        data: [],
        success: true,
      });

      render(
        <TestWrapper>
          <ChatInterface />
        </TestWrapper>
      );

      // Wait for load and verify empty workspace guide is shown
      await waitFor(() => {
        expect(screen.getByText(/no documents found/i)).toBeInTheDocument();
      });

      // Verify input is disabled or shows appropriate message
      const messageInput = screen.getByRole('textbox', { name: /type your message/i });
      expect(messageInput).toHaveAttribute('placeholder', expect.stringMatching(/upload documents/i));
    });
  });

  describe('Keyboard Navigation and Accessibility', () => {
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
        expect(screen.getByText('Test Session 1')).toBeInTheDocument();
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

      // Test Up arrow to recall last message
      await user.type(messageInput, 'Previous message');
      await user.keyboard('{Enter}');
      
      // Wait for message to be sent and input cleared
      await waitFor(() => {
        expect(messageInput).toHaveValue('');
      });

      // Press up arrow to recall
      await user.keyboard('{ArrowUp}');
      expect(messageInput).toHaveValue('Previous message');
    });

    test('should have proper ARIA labels and screen reader support', async () => {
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

      // Check main container has proper role and label
      const chatInterface = screen.getByRole('main');
      expect(chatInterface).toHaveAttribute('aria-label', 'Chat interface');

      // Check input has proper label
      const messageInput = screen.getByRole('textbox', { name: /type your message/i });
      expect(messageInput).toBeInTheDocument();

      // Check buttons have proper labels
      const sendButton = screen.getByRole('button', { name: /send message/i });
      expect(sendButton).toBeInTheDocument();

      const newChatButton = screen.getByRole('button', { name: /new chat/i });
      expect(newChatButton).toBeInTheDocument();
    });

    test('should handle focus management correctly', async () => {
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

      // Test tab navigation
      await user.tab();
      
      // Should focus on the first interactive element
      const firstFocusable = document.activeElement;
      expect(firstFocusable).toBeInTheDocument();

      // Continue tabbing through elements
      await user.tab();
      await user.tab();
      
      // Should eventually reach the message input
      const messageInput = screen.getByRole('textbox', { name: /type your message/i });
      await user.click(messageInput);
      expect(document.activeElement).toBe(messageInput);
    });
  });
});