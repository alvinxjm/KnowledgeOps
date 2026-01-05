/**
 * Test utilities for providing React context in tests
 */

import React from 'react';
import { WorkspaceProvider } from '@/contexts/WorkspaceContext';
import { Workspace } from '@/types';

interface TestProvidersProps {
  children: React.ReactNode;
  workspace?: Workspace;
}

const mockWorkspace: Workspace = {
  id: 'test-workspace-id',
  name: 'Test Workspace',
  description: 'Test workspace for testing',
  user_id: 'test-user-id',
  created_at: '2024-01-01T00:00:00Z',
  updated_at: '2024-01-01T00:00:00Z',
};

export const TestProviders: React.FC<TestProvidersProps> = ({ 
  children, 
  workspace = mockWorkspace 
}) => {
  return (
    <WorkspaceProvider initialWorkspace={workspace}>
      {children}
    </WorkspaceProvider>
  );
};

export const renderWithProviders = (ui: React.ReactElement, options?: { workspace?: Workspace }) => {
  const { render } = require('@testing-library/react');
  
  return render(
    <TestProviders workspace={options?.workspace}>
      {ui}
    </TestProviders>
  );
};

export { mockWorkspace };