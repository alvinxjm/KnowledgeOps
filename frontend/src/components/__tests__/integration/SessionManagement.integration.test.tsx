import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import ChatSessionSidebar from '../../ChatSessionSidebar';
import { ChatSession } from '../../../types';

// Mock data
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
  {
    id: 'session-3',
    workspace_id: 'workspace-1',
    user_id: '1',
    title: 'Third Session',
    created_at: '2024-01-01T00:30:00Z',
    updated_at: '2024-01-01T00:45:00Z',
    message_preview: 'Can you help me with documents?',
    message_count: 6,
    last_activity: '2024-01-01T00:45:00Z',
  },
];

describe('Session Management Integration Tests', () => {
  const defaultProps = {
    sessions: mockSessions,
    currentSession: mockSessions[0],
    onSessionSelect: jest.fn(),
    onNewSession: jest.fn(),
    onDeleteSession: jest.fn(),
    onRenameSession: jest.fn(),
    isLoading: false,
    searchQuery: '',
    onSearchChange: jest.fn(),
  };

  beforeEach(() => {
    jest.clearAllMocks();
  });

  describe('Session Sorting and Organization', () => {
    test('should display sessions sorted by most recent activity', () => {
      render(<ChatSessionSidebar {...defaultProps} />);

      const sessionElements = screen.getAllByText(/Session/);
      
      // Should be sorted by last_activity (most recent first)
      expect(sessionElements[0]).toHaveTextContent('First Session'); // 2024-01-01T02:00:00Z
      expect(sessionElements[1]).toHaveTextContent('Second Session'); // 2024-01-01T01:30:00Z
      expect(sessionElements[2]).toHaveTextContent('Third Session'); // 2024-01-01T00:45:00Z
    });

    test('should show message previews and counts', () => {
      render(<ChatSessionSidebar {...defaultProps} />);

      expect(screen.getByText('Hello, how can I help?')).toBeInTheDocument();
      expect(screen.getByText('What is the weather?')).toBeInTheDocument();
      expect(screen.getByText('Can you help me with documents?')).toBeInTheDocument();

      // Check message counts are displayed
      expect(screen.getByText('2')).toBeInTheDocument();
      expect(screen.getByText('4')).toBeInTheDocument();
      expect(screen.getByText('6')).toBeInTheDocument();
    });
  });

  describe('Search and Filtering', () => {
    test('should filter sessions based on search query', async () => {
      const user = userEvent.setup();
      const mockOnSearchChange = jest.fn();

      render(
        <ChatSessionSidebar 
          {...defaultProps} 
          onSearchChange={mockOnSearchChange}
        />
      );

      const searchInput = screen.getByPlaceholderText(/search sessions/i);
      await user.type(searchInput, 'weather');

      expect(mockOnSearchChange).toHaveBeenCalledWith('weather');
    });

    test('should clear search when clear button is clicked', async () => {
      const user = userEvent.setup();
      const mockOnSearchChange = jest.fn();

      render(
        <ChatSessionSidebar 
          {...defaultProps} 
          searchQuery="weather"
          onSearchChange={mockOnSearchChange}
        />
      );

      const clearButton = screen.getByRole('button', { name: /clear search/i });
      await user.click(clearButton);

      expect(mockOnSearchChange).toHaveBeenCalledWith('');
    });

    test('should show no results message when search yields no matches', () => {
      const filteredSessions = mockSessions.filter(session => 
        session.title.toLowerCase().includes('nonexistent')
      );

      render(
        <ChatSessionSidebar 
          {...defaultProps} 
          sessions={filteredSessions}
          searchQuery="nonexistent"
        />
      );

      expect(screen.getByText(/no sessions found/i)).toBeInTheDocument();
    });
  });

  describe('Session Deletion Workflow', () => {
    test('should show delete button on hover and handle deletion', async () => {
      const user = userEvent.setup();
      const mockOnDeleteSession = jest.fn().mockResolvedValue(undefined);

      render(
        <ChatSessionSidebar 
          {...defaultProps} 
          onDeleteSession={mockOnDeleteSession}
        />
      );

      // Hover over a session
      const sessionItem = screen.getByText('First Session').closest('[data-testid="session-item"]');
      expect(sessionItem).toBeInTheDocument();

      await user.hover(sessionItem!);

      // Delete button should appear
      const deleteButton = screen.getByRole('button', { name: /delete session/i });
      expect(deleteButton).toBeInTheDocument();

      // Click delete button
      await user.click(deleteButton);

      // Confirmation dialog should appear
      expect(screen.getByText(/are you sure you want to delete/i)).toBeInTheDocument();

      // Confirm deletion
      const confirmButton = screen.getByRole('button', { name: /delete/i });
      await user.click(confirmButton);

      // Should call onDeleteSession
      await waitFor(() => {
        expect(mockOnDeleteSession).toHaveBeenCalledWith('session-1');
      });
    });

    test('should handle deletion cancellation', async () => {
      const user = userEvent.setup();
      const mockOnDeleteSession = jest.fn();

      render(
        <ChatSessionSidebar 
          {...defaultProps} 
          onDeleteSession={mockOnDeleteSession}
        />
      );

      // Hover and click delete
      const sessionItem = screen.getByText('First Session').closest('[data-testid="session-item"]');
      await user.hover(sessionItem!);

      const deleteButton = screen.getByRole('button', { name: /delete session/i });
      await user.click(deleteButton);

      // Cancel deletion
      const cancelButton = screen.getByRole('button', { name: /cancel/i });
      await user.click(cancelButton);

      // Should not call onDeleteSession
      expect(mockOnDeleteSession).not.toHaveBeenCalled();

      // Dialog should be closed
      expect(screen.queryByText(/are you sure you want to delete/i)).not.toBeInTheDocument();
    });

    test('should show loading state during deletion', async () => {
      const user = userEvent.setup();
      let resolveDelete: () => void;
      const deletePromise = new Promise<void>((resolve) => {
        resolveDelete = resolve;
      });
      const mockOnDeleteSession = jest.fn().mockReturnValue(deletePromise);

      render(
        <ChatSessionSidebar 
          {...defaultProps} 
          onDeleteSession={mockOnDeleteSession}
        />
      );

      // Start deletion process
      const sessionItem = screen.getByText('First Session').closest('[data-testid="session-item"]');
      await user.hover(sessionItem!);

      const deleteButton = screen.getByRole('button', { name: /delete session/i });
      await user.click(deleteButton);

      const confirmButton = screen.getByRole('button', { name: /delete/i });
      await user.click(confirmButton);

      // Should show loading state
      expect(screen.getByText(/deleting/i)).toBeInTheDocument();

      // Resolve the promise
      resolveDelete!();
      await waitFor(() => {
        expect(screen.queryByText(/deleting/i)).not.toBeInTheDocument();
      });
    });
  });

  describe('Session Renaming Workflow', () => {
    test('should handle inline session renaming', async () => {
      const user = userEvent.setup();
      const mockOnRenameSession = jest.fn().mockResolvedValue(undefined);

      render(
        <ChatSessionSidebar 
          {...defaultProps} 
          onRenameSession={mockOnRenameSession}
        />
      );

      // Double-click to start editing
      const sessionTitle = screen.getByText('First Session');
      await user.dblClick(sessionTitle);

      // Input field should appear
      const editInput = screen.getByDisplayValue('First Session');
      expect(editInput).toBeInTheDocument();

      // Change the title
      await user.clear(editInput);
      await user.type(editInput, 'Renamed Session');

      // Press Enter to save
      await user.keyboard('{Enter}');

      // Should call onRenameSession
      await waitFor(() => {
        expect(mockOnRenameSession).toHaveBeenCalledWith('session-1', 'Renamed Session');
      });
    });

    test('should cancel renaming on Escape', async () => {
      const user = userEvent.setup();
      const mockOnRenameSession = jest.fn();

      render(
        <ChatSessionSidebar 
          {...defaultProps} 
          onRenameSession={mockOnRenameSession}
        />
      );

      // Start editing
      const sessionTitle = screen.getByText('First Session');
      await user.dblClick(sessionTitle);

      const editInput = screen.getByDisplayValue('First Session');
      await user.clear(editInput);
      await user.type(editInput, 'New Name');

      // Press Escape to cancel
      await user.keyboard('{Escape}');

      // Should not call onRenameSession
      expect(mockOnRenameSession).not.toHaveBeenCalled();

      // Should show original title
      expect(screen.getByText('First Session')).toBeInTheDocument();
    });

    test('should validate session title and show errors', async () => {
      const user = userEvent.setup();
      const mockOnRenameSession = jest.fn();

      render(
        <ChatSessionSidebar 
          {...defaultProps} 
          onRenameSession={mockOnRenameSession}
        />
      );

      // Start editing
      const sessionTitle = screen.getByText('First Session');
      await user.dblClick(sessionTitle);

      const editInput = screen.getByDisplayValue('First Session');
      
      // Try to save empty title
      await user.clear(editInput);
      await user.keyboard('{Enter}');

      // Should show validation error
      expect(screen.getByText(/title cannot be empty/i)).toBeInTheDocument();

      // Should not call onRenameSession
      expect(mockOnRenameSession).not.toHaveBeenCalled();
    });

    test('should show loading state during renaming', async () => {
      const user = userEvent.setup();
      let resolveRename: () => void;
      const renamePromise = new Promise<void>((resolve) => {
        resolveRename = resolve;
      });
      const mockOnRenameSession = jest.fn().mockReturnValue(renamePromise);

      render(
        <ChatSessionSidebar 
          {...defaultProps} 
          onRenameSession={mockOnRenameSession}
        />
      );

      // Start renaming
      const sessionTitle = screen.getByText('First Session');
      await user.dblClick(sessionTitle);

      const editInput = screen.getByDisplayValue('First Session');
      await user.clear(editInput);
      await user.type(editInput, 'New Name');
      await user.keyboard('{Enter}');

      // Should show loading state
      expect(screen.getByText(/saving/i)).toBeInTheDocument();

      // Resolve the promise
      resolveRename!();
      await waitFor(() => {
        expect(screen.queryByText(/saving/i)).not.toBeInTheDocument();
      });
    });
  });

  describe('Session Selection', () => {
    test('should highlight current session', () => {
      render(<ChatSessionSidebar {...defaultProps} />);

      const currentSessionItem = screen.getByText('First Session').closest('[data-testid="session-item"]');
      expect(currentSessionItem).toHaveClass('bg-blue-50'); // or whatever class indicates selection
    });

    test('should call onSessionSelect when session is clicked', async () => {
      const user = userEvent.setup();
      const mockOnSessionSelect = jest.fn();

      render(
        <ChatSessionSidebar 
          {...defaultProps} 
          onSessionSelect={mockOnSessionSelect}
        />
      );

      const sessionItem = screen.getByText('Second Session');
      await user.click(sessionItem);

      expect(mockOnSessionSelect).toHaveBeenCalledWith(mockSessions[1]);
    });

    test('should not call onSessionSelect when clicking on current session', async () => {
      const user = userEvent.setup();
      const mockOnSessionSelect = jest.fn();

      render(
        <ChatSessionSidebar 
          {...defaultProps} 
          onSessionSelect={mockOnSessionSelect}
        />
      );

      const currentSessionItem = screen.getByText('First Session');
      await user.click(currentSessionItem);

      // Should not call onSessionSelect for already selected session
      expect(mockOnSessionSelect).not.toHaveBeenCalled();
    });
  });

  describe('New Session Creation', () => {
    test('should call onNewSession when new session button is clicked', async () => {
      const user = userEvent.setup();
      const mockOnNewSession = jest.fn();

      render(
        <ChatSessionSidebar 
          {...defaultProps} 
          onNewSession={mockOnNewSession}
        />
      );

      const newSessionButton = screen.getByRole('button', { name: /new chat/i });
      await user.click(newSessionButton);

      expect(mockOnNewSession).toHaveBeenCalled();
    });

    test('should disable new session button when loading', () => {
      render(
        <ChatSessionSidebar 
          {...defaultProps} 
          isLoading={true}
        />
      );

      const newSessionButton = screen.getByRole('button', { name: /new chat/i });
      expect(newSessionButton).toBeDisabled();
    });
  });

  describe('Empty State', () => {
    test('should show empty state when no sessions exist', () => {
      render(
        <ChatSessionSidebar 
          {...defaultProps} 
          sessions={[]}
          currentSession={null}
        />
      );

      expect(screen.getByText(/no chat sessions yet/i)).toBeInTheDocument();
      expect(screen.getByText(/create your first chat/i)).toBeInTheDocument();
    });

    test('should show loading state', () => {
      render(
        <ChatSessionSidebar 
          {...defaultProps} 
          isLoading={true}
        />
      );

      expect(screen.getByText(/loading sessions/i)).toBeInTheDocument();
    });
  });
});