# Design Document

## Overview

This design document outlines the technical approach for improving the chat user interface in KnowledgeOps in a Box. The improvements focus on enhancing user experience through better session management, loading states, error handling, and overall responsiveness while maintaining the existing architecture and API structure.

## Architecture

The chat UI improvements will build upon the existing React component architecture:

- **ChatInterface**: Main container component orchestrating all chat functionality
- **ChatSessionSidebar**: Enhanced with delete functionality and better session management
- **ChatMessage**: Improved with status indicators and better citation handling
- **ChatInput**: Enhanced with better state management and validation
- **New Components**: TypingIndicator, MessageStatus, ConfirmDialog, SessionSearch

The design maintains the current service layer architecture with the existing `chatService` and backend APIs, adding new endpoints as needed.

## Components and Interfaces

### Enhanced ChatSessionSidebar Component

```typescript
interface ChatSessionSidebarProps {
  sessions: ChatSession[];
  currentSession: ChatSession | null;
  onSessionSelect: (session: ChatSession) => void;
  onNewSession: () => void;
  onDeleteSession: (sessionId: string) => void;
  onRenameSession: (sessionId: string, newTitle: string) => void;
  isLoading: boolean;
  searchQuery: string;
  onSearchChange: (query: string) => void;
}
```

**Key Features:**
- Hover-based delete button with confirmation dialog
- Inline title editing capability
- Search/filter functionality for sessions
- Message preview showing first few words of latest message
- Loading states for all operations

### Enhanced ChatMessage Component

```typescript
interface ChatMessageProps {
  message: ChatMessage;
  status?: 'sending' | 'delivered' | 'error';
  onRetry?: () => void;
  onCitationClick?: (citation: Citation) => void;
}
```

**Key Features:**
- Message status indicators (sending, delivered, error)
- Retry functionality for failed messages
- Clickable citations that highlight source documents
- Better timestamp formatting and display

### New TypingIndicator Component

```typescript
interface TypingIndicatorProps {
  isVisible: boolean;
  message?: string;
}
```

**Key Features:**
- Animated dots indicating AI is typing
- Customizable message (e.g., "AI is thinking...")
- Smooth fade in/out transitions

### Enhanced ChatInput Component

```typescript
interface ChatInputProps {
  onSendMessage: (message: string) => void;
  isLoading: boolean;
  disabled?: boolean;
  maxLength?: number;
  placeholder?: string;
  lastMessage?: string; // For up-arrow recall
}
```

**Key Features:**
- Character count and limit warnings
- Message recall with up arrow key
- Better validation and error states
- Auto-resize with smooth animations

### New ConfirmDialog Component

```typescript
interface ConfirmDialogProps {
  isOpen: boolean;
  title: string;
  message: string;
  confirmText?: string;
  cancelText?: string;
  onConfirm: () => void;
  onCancel: () => void;
  isLoading?: boolean;
}
```

**Key Features:**
- Reusable confirmation dialog
- Loading state during operations
- Keyboard navigation support
- Accessible design

## Data Models

### Enhanced ChatSession Model

```typescript
interface ChatSession {
  id: string;
  workspace_id: string;
  user_id: string;
  title: string;
  created_at: string;
  updated_at: string;
  // New fields
  message_preview?: string; // First few words of latest message
  message_count?: number;   // Total messages in session
  last_activity?: string;   // ISO timestamp of last activity
}
```

### Enhanced ChatMessage Model

```typescript
interface ChatMessage {
  id: string;
  session_id: string;
  role: 'user' | 'assistant';
  content: string;
  citations?: Citation[];
  created_at: string;
  // New fields
  status?: 'sending' | 'delivered' | 'error';
  retry_count?: number;
  temp_id?: string; // For optimistic updates
}
```

### New MessageStatus Type

```typescript
type MessageStatus = 'sending' | 'delivered' | 'error' | 'retrying';

interface MessageStatusInfo {
  status: MessageStatus;
  error?: string;
  retryCount: number;
  canRetry: boolean;
}
```

## State Management

### Enhanced ChatInterface State

```typescript
interface ChatInterfaceState {
  // Existing state
  sessions: ChatSession[];
  currentSession: ChatSession | null;
  messages: ChatMessage[];
  isLoading: boolean;
  isSending: boolean;
  error: string;
  
  // New state
  messageStatuses: Map<string, MessageStatusInfo>;
  isTyping: boolean;
  searchQuery: string;
  filteredSessions: ChatSession[];
  pendingDeletion: string | null;
  showDeleteConfirm: boolean;
  editingSessionId: string | null;
  lastUserMessage: string;
}
```

### State Management Patterns

**Optimistic Updates:**
- User messages appear immediately with "sending" status
- Status updates to "delivered" when confirmed by server
- Failed messages show "error" status with retry option

**Session Management:**
- Sessions cached in component state
- Real-time updates when sessions are modified
- Automatic cleanup of deleted sessions

**Error Recovery:**
- Failed operations preserve user input
- Retry mechanisms for network failures
- Graceful degradation when services unavailable

## User Experience Enhancements

### Loading States and Feedback

1. **Message Sending Flow:**
   ```
   User types → Clicks send → Message appears with "sending" status → 
   AI typing indicator appears → Response streams in → Status updates to "delivered"
   ```

2. **Session Operations:**
   - Delete: Confirmation dialog → Loading spinner → Success/Error feedback
   - Rename: Inline editing → Auto-save → Visual confirmation
   - Create: Immediate UI update → Background API call → Error handling

3. **Error States:**
   - Network errors: Retry button with exponential backoff
   - Service unavailable: Clear message with suggested actions
   - Validation errors: Inline feedback with correction hints

### Keyboard Shortcuts

- `Ctrl/Cmd + N`: New chat session
- `Escape`: Cancel current input/close dialogs
- `Up Arrow` (in empty input): Recall last message
- `Ctrl/Cmd + F`: Focus search (when implemented)
- `Enter`: Send message
- `Shift + Enter`: New line

### Accessibility Features

- ARIA labels for all interactive elements
- Screen reader announcements for status changes
- High contrast mode support
- Keyboard navigation for all functionality
- Focus management for modal dialogs

## API Enhancements

### New Backend Endpoints

The existing backend already provides most needed endpoints. We'll enhance the frontend service layer:

```typescript
// Enhanced chatService methods
class ChatService {
  // Existing methods...
  
  async deleteSession(sessionId: string): Promise<ApiResponse<void>>;
  async updateSessionTitle(sessionId: string, title: string): Promise<ApiResponse<ChatSession>>;
  async getSessionPreview(sessionId: string): Promise<ApiResponse<string>>;
}
```

### Real-time Updates

Leverage existing Server-Sent Events (SSE) infrastructure for:
- Session updates (title changes, deletions)
- Message status updates
- Typing indicators (future enhancement)

## Error Handling Strategy

### Client-Side Error Handling

1. **Network Errors:**
   - Automatic retry with exponential backoff
   - User notification with manual retry option
   - Offline state detection and messaging

2. **Validation Errors:**
   - Real-time input validation
   - Clear error messages with correction guidance
   - Prevention of invalid submissions

3. **Service Errors:**
   - Graceful degradation when AI unavailable
   - Clear messaging about service status
   - Alternative actions when possible

### Error Recovery Patterns

```typescript
interface ErrorRecoveryState {
  lastError: Error | null;
  retryCount: number;
  canRetry: boolean;
  userInput: string; // Preserved for retry
  recoveryActions: RecoveryAction[];
}

interface RecoveryAction {
  label: string;
  action: () => void;
  primary?: boolean;
}
```

## Performance Optimizations

### Message Virtualization

For sessions with many messages (>100), implement virtual scrolling:
- Only render visible messages
- Maintain scroll position during updates
- Lazy load message history on scroll

### Caching Strategy

- Session list cached with TTL
- Message history cached per session
- Optimistic updates for immediate feedback
- Background refresh for data consistency

### Bundle Optimization

- Lazy load confirmation dialogs
- Code splitting for large components
- Optimize re-renders with React.memo
- Debounce search and input operations

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Session Deletion Consistency
*For any* chat session that exists in the UI, when a user confirms deletion, the session should be removed from both the UI state and trigger the appropriate API call
**Validates: Requirements 1.3**

### Property 2: Active Session Management
*For any* active session that gets deleted, the UI should either select another available session or display an empty state, never leaving an invalid session selected
**Validates: Requirements 1.4**

### Property 3: Optimistic Message Updates
*For any* user message sent, the message should appear immediately in the chat interface before the API response is received
**Validates: Requirements 2.1**

### Property 4: Streaming Response Display
*For any* AI response being streamed, partial content should be displayed incrementally as it arrives, maintaining message order
**Validates: Requirements 2.3**

### Property 5: Error State Recovery
*For any* failed message send operation, the UI should display an error state with retry functionality and preserve the original user input
**Validates: Requirements 2.4, 5.5**

### Property 6: Input Disabling During Processing
*For any* ongoing chat operation (sending message, deleting session), the input field should be disabled to prevent concurrent operations
**Validates: Requirements 2.5**

### Property 7: Message Status Consistency
*For any* message in the system, its status indicator should accurately reflect its current state (sending, delivered, error) and update appropriately as the state changes
**Validates: Requirements 3.1, 3.2, 3.3, 3.5**

### Property 8: Session Preview Generation
*For any* chat session with messages, the session preview should display the first few words of the most recent message
**Validates: Requirements 4.1**

### Property 9: Automatic Title Generation
*For any* new chat session, when the first message is sent, the session title should be automatically generated based on the message content
**Validates: Requirements 4.2**

### Property 10: Session Sorting Consistency
*For any* list of chat sessions, they should always be sorted by most recent activity timestamp in descending order
**Validates: Requirements 4.4**

### Property 11: Search Filtering Accuracy
*For any* search query applied to sessions, only sessions whose titles or message content contain the query should be displayed
**Validates: Requirements 4.5**

### Property 12: Network Error Handling
*For any* network error that occurs during chat operations, the UI should display a clear error message with retry functionality
**Validates: Requirements 5.1**

### Property 13: Input Length Validation
*For any* message input that exceeds the character limit, the UI should display character count warnings and prevent submission
**Validates: Requirements 5.3**

### Property 14: Input Field Auto-resize
*For any* text input in the chat field, the input area should automatically resize based on content length within defined minimum and maximum bounds
**Validates: Requirements 6.2**

### Property 15: Session Caching Behavior
*For any* session switch operation, if the session data is already cached, it should be displayed immediately without additional API calls
**Validates: Requirements 8.2**

### Property 16: Real-time Response Streaming
*For any* AI response being generated, the content should be displayed incrementally as it streams from the server, maintaining proper message formatting
**Validates: Requirements 8.3**

## Testing Strategy

### Unit Tests

- Component rendering with various props and states
- State management logic and transitions
- Error handling scenarios and recovery
- Keyboard shortcut functionality
- Accessibility compliance and ARIA attributes
- Message status indicator behavior
- Session management operations

### Integration Tests

- Complete user flows (send message, delete session, rename session)
- API integration with mock responses and error scenarios
- Error recovery and retry mechanisms
- Real-time update handling via SSE
- Session switching and caching behavior
- Search and filtering functionality

### Property-Based Tests

Each correctness property will be implemented as a property-based test using a suitable testing framework (e.g., fast-check for TypeScript). Tests will:

- Generate random chat sessions, messages, and user interactions
- Verify universal properties hold across all generated inputs
- Test edge cases like empty sessions, long messages, network failures
- Validate state consistency during concurrent operations
- Ensure UI behavior matches specifications under all conditions

**Testing Configuration:**
- Minimum 100 iterations per property test
- Each test tagged with: **Feature: chat-ui-improvements, Property {number}: {property_text}**
- Mock external dependencies (API calls, timers, DOM events)
- Use React Testing Library for component interaction testing