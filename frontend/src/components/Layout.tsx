import React from 'react';
import Head from 'next/head';
import { useAuth } from '@/hooks/useAuth';
import Navigation from './Navigation';
import { LoadingOverlay } from './LoadingSpinner';

interface LayoutProps {
  children: React.ReactNode;
  title?: string;
  description?: string;
}

export default function Layout({ 
  children, 
  title = 'KnowledgeOps in a Box',
  description = 'Local document management and chat system'
}: LayoutProps) {
  const { user, isLoading } = useAuth();

  if (isLoading) {
    return (
      <>
        <Head>
          <title>{title}</title>
          <meta name="description" content={description} />
          <meta name="viewport" content="width=device-width, initial-scale=1" />
          <link rel="icon" href="/favicon.ico" />
        </Head>
        <div className="min-h-screen bg-gray-50">
          <LoadingOverlay message="Loading application..." className="min-h-screen" />
        </div>
      </>
    );
  }

  return (
    <>
      <Head>
        <title>{title}</title>
        <meta name="description" content={description} />
        <meta name="viewport" content="width=device-width, initial-scale=1" />
        <link rel="icon" href="/favicon.ico" />
      </Head>
      
      <div className="min-h-screen bg-gray-50">
        {user && <Navigation />}
        <main className={user ? "pt-16" : ""}>
          {children}
        </main>
      </div>
    </>
  );
}