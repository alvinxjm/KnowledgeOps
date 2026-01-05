import type { AppProps } from 'next/app';
import { AuthProvider } from '@/contexts/AuthContext';
import { WorkspaceProvider } from '@/contexts/WorkspaceContext';
import { ToastProvider } from '@/contexts/ToastContext';
import ErrorBoundary from '@/components/ErrorBoundary';
import ToastContainer from '@/components/ToastContainer';
import '../styles/globals.css';

export default function App({ Component, pageProps }: AppProps) {
  return (
    <ErrorBoundary>
      <AuthProvider>
        <WorkspaceProvider>
          <ToastProvider>
            <Component {...pageProps} />
            <ToastContainer />
          </ToastProvider>
        </WorkspaceProvider>
      </AuthProvider>
    </ErrorBoundary>
  );
}