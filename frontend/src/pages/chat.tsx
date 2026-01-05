import React from 'react';
import Layout from '@/components/Layout';
import ProtectedRoute from '@/components/ProtectedRoute';
import ChatInterface from '@/components/ChatInterface';

export default function Chat() {
  return (
    <Layout title="Chat - KnowledgeOps in a Box">
      <ProtectedRoute>
        <div className="container mx-auto px-4 py-8 h-full">
          <div className="mb-6">
            <h1 className="text-3xl font-bold text-gray-900">Chat</h1>
            <p className="mt-2 text-gray-600">
              Ask questions about your documents and get AI-powered responses with citations.
            </p>
          </div>
          
          <div className="h-[calc(100vh-200px)]">
            <ChatInterface />
          </div>
        </div>
      </ProtectedRoute>
    </Layout>
  );
}