import React from 'react';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import MessageStatus from '../MessageStatus';

describe('MessageStatus', () => {
  it('renders sending status correctly', () => {
    const { container } = render(<MessageStatus status="sending" />);
    
    const icon = container.querySelector('svg');
    expect(icon).toHaveClass('text-gray-400', 'animate-pulse');
  });

  it('renders delivered status correctly', () => {
    const { container } = render(<MessageStatus status="delivered" />);
    
    const icon = container.querySelector('svg');
    expect(icon).toHaveClass('text-green-500');
    expect(icon).not.toHaveClass('animate-pulse');
  });

  it('renders error status correctly', () => {
    const { container } = render(<MessageStatus status="error" />);
    
    const icon = container.querySelector('svg');
    expect(icon).toHaveClass('text-red-500');
  });

  it('renders retrying status correctly', () => {
    const { container } = render(<MessageStatus status="retrying" />);
    
    const icon = container.querySelector('svg');
    expect(icon).toHaveClass('text-blue-500', 'animate-spin');
  });

  it('shows text when showText is true', () => {
    render(<MessageStatus status="sending" showText={true} />);
    
    expect(screen.getByText('Sending...')).toBeInTheDocument();
  });

  it('does not show text when showText is false', () => {
    render(<MessageStatus status="sending" showText={false} />);
    
    expect(screen.queryByText('Sending...')).not.toBeInTheDocument();
  });

  it('shows retry button for error status', () => {
    const onRetry = jest.fn();
    render(<MessageStatus status="error" onRetry={onRetry} />);
    
    expect(screen.getByRole('button', { name: /retry/i })).toBeInTheDocument();
  });

  it('does not show retry button for non-error status', () => {
    const onRetry = jest.fn();
    render(<MessageStatus status="delivered" onRetry={onRetry} />);
    
    expect(screen.queryByRole('button', { name: /retry/i })).not.toBeInTheDocument();
  });

  it('calls onRetry when retry button is clicked', async () => {
    const user = userEvent.setup();
    const onRetry = jest.fn();
    render(<MessageStatus status="error" onRetry={onRetry} />);
    
    await user.click(screen.getByRole('button', { name: /retry/i }));
    
    expect(onRetry).toHaveBeenCalledTimes(1);
  });

  it('applies custom className', () => {
    const { container } = render(
      <MessageStatus status="delivered" className="custom-class" />
    );
    
    expect(container.firstChild).toHaveClass('custom-class');
  });

  it('has proper accessibility attributes', () => {
    const onRetry = jest.fn();
    render(<MessageStatus status="error" onRetry={onRetry} />);
    
    const retryButton = screen.getByRole('button', { name: /retry/i });
    expect(retryButton).toHaveAttribute('aria-label', 'Retry sending message');
  });

  it('shows correct text for each status', () => {
    const { rerender } = render(<MessageStatus status="sending" showText={true} />);
    expect(screen.getByText('Sending...')).toBeInTheDocument();
    
    rerender(<MessageStatus status="delivered" showText={true} />);
    expect(screen.getByText('Delivered')).toBeInTheDocument();
    
    rerender(<MessageStatus status="error" showText={true} />);
    expect(screen.getByText('Failed to send')).toBeInTheDocument();
    
    rerender(<MessageStatus status="retrying" showText={true} />);
    expect(screen.getByText('Retrying...')).toBeInTheDocument();
  });

  it('handles unknown status gracefully', () => {
    // @ts-ignore - Testing unknown status
    const { container } = render(<MessageStatus status="unknown" showText={true} />);
    
    const icon = container.querySelector('svg');
    expect(icon).toHaveClass('text-gray-400');
    expect(screen.queryByText('Sending...')).not.toBeInTheDocument();
  });

  it('has proper icon types for each status', () => {
    const { rerender, container } = render(<MessageStatus status="sending" />);
    let icon = container.querySelector('svg');
    expect(icon).toBeInTheDocument(); // ClockIcon
    
    rerender(<MessageStatus status="delivered" />);
    icon = container.querySelector('svg');
    expect(icon).toBeInTheDocument(); // CheckIcon
    
    rerender(<MessageStatus status="error" />);
    icon = container.querySelector('svg');
    expect(icon).toBeInTheDocument(); // ExclamationTriangleIcon
    
    rerender(<MessageStatus status="retrying" />);
    icon = container.querySelector('svg');
    expect(icon).toBeInTheDocument(); // ArrowPathIcon
  });
});