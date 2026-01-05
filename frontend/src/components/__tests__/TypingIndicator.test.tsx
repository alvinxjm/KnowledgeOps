import React from 'react';
import { render, screen } from '@testing-library/react';
import TypingIndicator from '../TypingIndicator';

describe('TypingIndicator', () => {
  it('renders when visible', () => {
    render(<TypingIndicator isVisible={true} />);
    
    expect(screen.getByText('AI is thinking...')).toBeInTheDocument();
    const icon = document.querySelector('svg'); // ComputerDesktopIcon
    expect(icon).toBeInTheDocument();
  });

  it('does not render when not visible', () => {
    render(<TypingIndicator isVisible={false} />);
    
    expect(screen.queryByText('AI is thinking...')).not.toBeInTheDocument();
  });

  it('renders custom message', () => {
    render(<TypingIndicator isVisible={true} message="Custom typing message" />);
    
    expect(screen.getByText('Custom typing message')).toBeInTheDocument();
  });

  it('applies custom className', () => {
    const { container } = render(
      <TypingIndicator isVisible={true} className="custom-class" />
    );
    
    expect(container.firstChild).toHaveClass('custom-class');
  });

  it('has animated dots', () => {
    render(<TypingIndicator isVisible={true} />);
    
    const dots = document.querySelectorAll('.animate-bounce');
    expect(dots).toHaveLength(3);
    
    // Check that dots have different animation delays
    expect(dots[0]).toHaveStyle('animation-delay: 0ms');
    expect(dots[1]).toHaveStyle('animation-delay: 150ms');
    expect(dots[2]).toHaveStyle('animation-delay: 300ms');
  });

  it('has proper structure and styling', () => {
    render(<TypingIndicator isVisible={true} />);
    
    // Check for avatar circle
    const avatar = document.querySelector('.w-8.h-8.rounded-full.bg-gray-500');
    expect(avatar).toBeInTheDocument();
    
    // Check for message bubble
    const bubble = document.querySelector('.px-4.py-2.rounded-lg.bg-gray-100');
    expect(bubble).toBeInTheDocument();
    
    // Check for proper layout classes - the outermost container
    const container = document.querySelector('.flex.justify-start.mb-4');
    expect(container).toBeInTheDocument();
  });

  it('matches chat message layout structure', () => {
    render(<TypingIndicator isVisible={true} />);
    
    // Should have similar structure to ChatMessage component
    const container = document.querySelector('.flex.justify-start.mb-4');
    expect(container).toBeInTheDocument();
    
    // Should have avatar on the left side
    const avatar = container?.querySelector('.flex-shrink-0.mr-3');
    expect(avatar).toBeInTheDocument();
    
    // Should have message content area
    const messageArea = container?.querySelector('.flex.flex-col.items-start');
    expect(messageArea).toBeInTheDocument();
  });

  it('renders with default message when no message prop provided', () => {
    render(<TypingIndicator isVisible={true} />);
    
    expect(screen.getByText('AI is thinking...')).toBeInTheDocument();
  });

  it('handles empty message prop', () => {
    render(<TypingIndicator isVisible={true} message="" />);
    
    // Should render the span but with empty content
    const messageSpan = document.querySelector('.text-sm.text-gray-600');
    expect(messageSpan).toBeInTheDocument();
    expect(messageSpan).toHaveTextContent('');
  });
});