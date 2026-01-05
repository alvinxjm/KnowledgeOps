import React from 'react';
import { 
  ChatBubbleLeftRightIcon, 
  DocumentTextIcon, 
  MagnifyingGlassIcon,
  LightBulbIcon,
  QuestionMarkCircleIcon
} from '@heroicons/react/24/outline';

interface EmptyStateExamplesProps {
  onExampleClick?: (example: string) => void;
  className?: string;
}

const EXAMPLE_QUESTIONS = [
  {
    category: "Document Analysis",
    icon: DocumentTextIcon,
    questions: [
      "What are the main topics covered in my documents?",
      "Summarize the key findings from the research papers",
      "What are the common themes across all documents?"
    ]
  },
  {
    category: "Search & Discovery",
    icon: MagnifyingGlassIcon,
    questions: [
      "Find information about [specific topic]",
      "What documents mention [keyword or phrase]?",
      "Show me references to [person, company, or concept]"
    ]
  },
  {
    category: "Insights & Analysis",
    icon: LightBulbIcon,
    questions: [
      "What are the pros and cons mentioned about [topic]?",
      "Compare different approaches discussed in the documents",
      "What recommendations are made in the documents?"
    ]
  }
];

export default function EmptyStateExamples({ 
  onExampleClick, 
  className = '' 
}: EmptyStateExamplesProps) {
  const handleExampleClick = (question: string) => {
    if (onExampleClick) {
      onExampleClick(question);
    }
  };

  return (
    <div className={`text-center max-w-4xl mx-auto ${className}`}>
      <ChatBubbleLeftRightIcon className="mx-auto h-16 w-16 text-gray-400 mb-6" />
      
      <h3 className="text-xl font-semibold text-gray-900 mb-2">
        Start a conversation with your documents
      </h3>
      
      <p className="text-gray-600 mb-8 max-w-2xl mx-auto">
        Ask questions about your uploaded documents and get AI-powered responses with citations. 
        Here are some examples to get you started:
      </p>

      <div className="grid md:grid-cols-3 gap-6 mb-8">
        {EXAMPLE_QUESTIONS.map((category, categoryIndex) => (
          <div key={categoryIndex} className="bg-gray-50 rounded-lg p-6">
            <div className="flex items-center justify-center mb-4">
              <category.icon className="h-8 w-8 text-blue-600" />
            </div>
            
            <h4 className="font-medium text-gray-900 mb-4">
              {category.category}
            </h4>
            
            <div className="space-y-2">
              {category.questions.map((question, questionIndex) => (
                <button
                  key={questionIndex}
                  onClick={() => handleExampleClick(question)}
                  className="block w-full text-left p-3 text-sm text-gray-700 bg-white rounded border border-gray-200 hover:border-blue-300 hover:bg-blue-50 hover:text-blue-800 transition-colors duration-150 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-1"
                >
                  "{question}"
                </button>
              ))}
            </div>
          </div>
        ))}
      </div>

      <div className="bg-blue-50 border border-blue-200 rounded-lg p-4 max-w-2xl mx-auto">
        <div className="flex items-start">
          <QuestionMarkCircleIcon className="w-5 h-5 text-blue-600 mr-2 mt-0.5 flex-shrink-0" />
          <div className="text-left">
            <h5 className="text-sm font-medium text-blue-900 mb-1">
              Tips for better results:
            </h5>
            <ul className="text-sm text-blue-800 space-y-1">
              <li>• Be specific about what you're looking for</li>
              <li>• Ask follow-up questions to dive deeper</li>
              <li>• Use keywords that might appear in your documents</li>
              <li>• Click on citations to see the source content</li>
            </ul>
          </div>
        </div>
      </div>
    </div>
  );
}