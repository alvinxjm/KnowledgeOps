"""
Property-based tests for conversation context maintenance.

Feature: knowledgeops-in-a-box, Property 23: Conversation Context Maintenance
Validates: Requirements 7.8
"""

import pytest
import uuid
import asyncio
from hypothesis import given, strategies as st, assume
from unittest.mock import AsyncMock, MagicMock, patch
from typing import List, Dict, Any

from services.chat_engine import ChatEngine, ChatEngineError, ChatResponse
from services.chroma_service import QueryResult
from services.ollama_service import EmbeddingResult
from config.settings import settings


class TestConversationContextMaintenance:
    """Property-based tests for conversation context maintenance."""
    
    @given(
        workspace_id=st.uuids(),
        query_text=st.text(min_size=1, max_size=100),
        conversation_messages=st.lists(
            st.dictionaries(
                keys=st.sampled_from(["role", "content"]),
                values=st.one_of(
                    st.sampled_from(["user", "assistant"]),
                    st.text(min_size=1, max_size=200)
                ),
                min_size=2,
                max_size=2
            ),
            min_size=1,
            max_size=15
        )
    )
    def test_conversation_history_included_in_context(self, workspace_id, query_text, conversation_messages):
        """
        Property 23: Conversation Context Maintenance
        For any chat session, the system should maintain conversation context across 
        multiple messages within that session.
        **Validates: Requirements 7.8**
        """
        assume(query_text.strip())
        
        # Ensure conversation messages have valid structure
        valid_messages = []
        for msg in conversation_messages:
            if "role" in msg and "content" in msg:
                role = msg["role"]
                content = msg["content"]
                if role in ["user", "assistant"] and isinstance(content, str) and content.strip():
                    valid_messages.append({"role": role, "content": content.strip()})
        
        assume(len(valid_messages) > 0)  # Need at least one valid message
        
        chat_engine = ChatEngine()
        
        # Mock document chunks for context
        mock_chunks = [
            QueryResult(
                id="chunk_1",
                content="Document content about the topic",
                metadata={
                    'document_id': "doc_1",
                    'workspace_id': str(workspace_id),
                    'filename': "document.pdf",
                    'chunk_index': 0,
                    'file_type': 'pdf'
                },
                distance=0.1
            )
        ]
        
        # Mock services
        mock_embedding = EmbeddingResult(
            embedding=[0.1] * 384,
            model="nomic-embed-text",
            prompt_tokens=10
        )
        
        mock_response = "This is a response that considers the conversation history."
        
        with patch.object(chat_engine.ollama_service, 'generate_embedding', new_callable=AsyncMock) as mock_embed, \
             patch.object(chat_engine.chroma_service, 'query_similar_chunks', new_callable=AsyncMock) as mock_query, \
             patch.object(chat_engine.ollama_service, 'generate_chat_response', new_callable=AsyncMock) as mock_chat:
            
            mock_embed.return_value = mock_embedding
            mock_query.return_value = mock_chunks
            mock_chat.return_value = mock_response
            
            # Process query with conversation history
            result = asyncio.run(chat_engine.process_query(
                query=query_text,
                workspace_id=str(workspace_id),
                conversation_history=valid_messages
            ))
            
            # Verify chat response was called
            mock_chat.assert_called_once()
            
            # Extract the messages passed to Ollama
            call_args = mock_chat.call_args[1] if mock_chat.call_args[1] else mock_chat.call_args[0][0]
            if isinstance(call_args, dict) and 'messages' in call_args:
                ollama_messages = call_args['messages']
            else:
                ollama_messages = call_args
            
            # Verify conversation history is included in the messages
            # Should have: system message + conversation history + current query
            assert len(ollama_messages) >= len(valid_messages) + 2, (
                f"Expected at least {len(valid_messages) + 2} messages (system + history + query), "
                f"but got {len(ollama_messages)}"
            )
            
            # Verify system message is first
            assert ollama_messages[0]["role"] == "system", (
                f"First message should be system, got {ollama_messages[0]['role']}"
            )
            
            # Verify conversation history is preserved in order
            history_start_idx = 1
            history_end_idx = history_start_idx + min(len(valid_messages), 10)  # Truncated to 10
            
            included_history = ollama_messages[history_start_idx:history_end_idx]
            
            # Check that conversation history roles and content are preserved
            for i, original_msg in enumerate(valid_messages[-10:]):  # Last 10 messages
                if i < len(included_history):
                    included_msg = included_history[i]
                    assert included_msg["role"] == original_msg["role"], (
                        f"Message {i} role mismatch: expected {original_msg['role']}, got {included_msg['role']}"
                    )
                    assert included_msg["content"] == original_msg["content"], (
                        f"Message {i} content mismatch"
                    )
            
            # Verify current query is last message
            last_message = ollama_messages[-1]
            assert last_message["role"] == "user", (
                f"Last message should be user query, got {last_message['role']}"
            )
            assert query_text in last_message["content"], (
                f"Current query not found in last message: {last_message['content']}"
            )
    
    @given(
        workspace_id=st.uuids(),
        query_text=st.text(min_size=1, max_size=50),
        num_history_messages=st.integers(min_value=12, max_value=25)
    )
    def test_conversation_history_truncation(self, workspace_id, query_text, num_history_messages):
        """
        Property: When conversation history exceeds the limit, the system should truncate
        to the most recent messages while maintaining context structure.
        **Validates: Requirements 7.8**
        """
        assume(query_text.strip())
        
        chat_engine = ChatEngine()
        
        # Generate long conversation history
        conversation_history = []
        for i in range(num_history_messages):
            role = "user" if i % 2 == 0 else "assistant"
            content = f"Message {i} content from {role}"
            conversation_history.append({"role": role, "content": content})
        
        # Mock services
        mock_chunks = [
            QueryResult(
                id="chunk_1",
                content="Test content",
                metadata={
                    'document_id': "doc_1",
                    'workspace_id': str(workspace_id),
                    'filename': "test.pdf",
                    'chunk_index': 0,
                    'file_type': 'pdf'
                },
                distance=0.1
            )
        ]
        
        mock_embedding = EmbeddingResult(
            embedding=[0.2] * 384,
            model="nomic-embed-text",
            prompt_tokens=5
        )
        
        with patch.object(chat_engine.ollama_service, 'generate_embedding', new_callable=AsyncMock) as mock_embed, \
             patch.object(chat_engine.chroma_service, 'query_similar_chunks', new_callable=AsyncMock) as mock_query, \
             patch.object(chat_engine.ollama_service, 'generate_chat_response', new_callable=AsyncMock) as mock_chat:
            
            mock_embed.return_value = mock_embedding
            mock_query.return_value = mock_chunks
            mock_chat.return_value = "Response with truncated history"
            
            # Process query
            result = asyncio.run(chat_engine.process_query(
                query=query_text,
                workspace_id=str(workspace_id),
                conversation_history=conversation_history
            ))
            
            # Extract messages sent to Ollama
            call_args = mock_chat.call_args[1] if mock_chat.call_args[1] else mock_chat.call_args[0][0]
            if isinstance(call_args, dict) and 'messages' in call_args:
                ollama_messages = call_args['messages']
            else:
                ollama_messages = call_args
            
            # Verify truncation: should have system + at most 10 history messages + current query
            max_expected_messages = 1 + 10 + 1  # system + history + query
            assert len(ollama_messages) <= max_expected_messages, (
                f"Too many messages sent to Ollama: {len(ollama_messages)}, expected at most {max_expected_messages}"
            )
            
            # Verify the most recent messages are preserved
            if num_history_messages > 10:
                # Should have exactly 10 history messages (the most recent ones)
                history_messages = ollama_messages[1:-1]  # Exclude system and query
                assert len(history_messages) == 10, (
                    f"Expected 10 history messages after truncation, got {len(history_messages)}"
                )
                
                # Verify these are the most recent messages
                expected_recent = conversation_history[-10:]
                for i, (expected, actual) in enumerate(zip(expected_recent, history_messages)):
                    assert actual["role"] == expected["role"], (
                        f"Truncated message {i} role mismatch"
                    )
                    assert actual["content"] == expected["content"], (
                        f"Truncated message {i} content mismatch"
                    )
    
    @given(
        workspace_id=st.uuids(),
        query_text=st.text(min_size=1, max_size=100),
        invalid_messages=st.lists(
            st.one_of(
                st.dictionaries(
                    keys=st.text(min_size=1, max_size=10),
                    values=st.text(min_size=0, max_size=50),
                    min_size=0,
                    max_size=3
                ),
                st.text(min_size=0, max_size=50),
                st.integers(),
                st.none()
            ),
            min_size=1,
            max_size=5
        )
    )
    def test_invalid_conversation_history_handling(self, workspace_id, query_text, invalid_messages):
        """
        Property: The system should gracefully handle invalid conversation history formats
        while still maintaining valid context for the current query.
        **Validates: Requirements 7.8**
        """
        assume(query_text.strip())
        
        chat_engine = ChatEngine()
        
        # Mock services
        mock_chunks = [
            QueryResult(
                id="chunk_1",
                content="Test document content",
                metadata={
                    'document_id': "doc_1",
                    'workspace_id': str(workspace_id),
                    'filename': "test.pdf",
                    'chunk_index': 0,
                    'file_type': 'pdf'
                },
                distance=0.1
            )
        ]
        
        mock_embedding = EmbeddingResult(
            embedding=[0.3] * 384,
            model="nomic-embed-text",
            prompt_tokens=8
        )
        
        with patch.object(chat_engine.ollama_service, 'generate_embedding', new_callable=AsyncMock) as mock_embed, \
             patch.object(chat_engine.chroma_service, 'query_similar_chunks', new_callable=AsyncMock) as mock_query, \
             patch.object(chat_engine.ollama_service, 'generate_chat_response', new_callable=AsyncMock) as mock_chat:
            
            mock_embed.return_value = mock_embedding
            mock_query.return_value = mock_chunks
            mock_chat.return_value = "Response despite invalid history"
            
            # Process query with invalid conversation history
            result = asyncio.run(chat_engine.process_query(
                query=query_text,
                workspace_id=str(workspace_id),
                conversation_history=invalid_messages
            ))
            
            # Should not raise an exception
            assert isinstance(result, ChatResponse), (
                f"Expected ChatResponse, got {type(result)}"
            )
            
            # Verify chat was still called (system handled invalid history gracefully)
            mock_chat.assert_called_once()
            
            # Extract messages sent to Ollama
            call_args = mock_chat.call_args[1] if mock_chat.call_args[1] else mock_chat.call_args[0][0]
            if isinstance(call_args, dict) and 'messages' in call_args:
                ollama_messages = call_args['messages']
            else:
                ollama_messages = call_args
            
            # Should have at least system message and current query
            assert len(ollama_messages) >= 2, (
                f"Expected at least 2 messages (system + query), got {len(ollama_messages)}"
            )
            
            # Verify system message is present
            assert ollama_messages[0]["role"] == "system", (
                f"First message should be system, got {ollama_messages[0]['role']}"
            )
            
            # Verify current query is present
            last_message = ollama_messages[-1]
            assert last_message["role"] == "user", (
                f"Last message should be user query, got {last_message['role']}"
            )
            assert query_text in last_message["content"], (
                f"Current query not found in last message"
            )
    
    @given(
        workspace_id=st.uuids(),
        queries=st.lists(st.text(min_size=1, max_size=100), min_size=2, max_size=5)
    )
    def test_conversation_context_accumulation(self, workspace_id, queries):
        """
        Property: As conversation progresses, each new query should have access to
        the accumulated conversation history from previous exchanges.
        **Validates: Requirements 7.8**
        """
        # Filter out empty queries
        valid_queries = [q.strip() for q in queries if q.strip()]
        assume(len(valid_queries) >= 2)
        
        chat_engine = ChatEngine()
        
        # Mock services
        mock_chunks = [
            QueryResult(
                id="chunk_1",
                content="Relevant document content",
                metadata={
                    'document_id': "doc_1",
                    'workspace_id': str(workspace_id),
                    'filename': "document.pdf",
                    'chunk_index': 0,
                    'file_type': 'pdf'
                },
                distance=0.1
            )
        ]
        
        mock_embedding = EmbeddingResult(
            embedding=[0.4] * 384,
            model="nomic-embed-text",
            prompt_tokens=10
        )
        
        # Simulate conversation progression
        conversation_history = []
        
        for i, query in enumerate(valid_queries):
            with patch.object(chat_engine.ollama_service, 'generate_embedding', new_callable=AsyncMock) as mock_embed, \
                 patch.object(chat_engine.chroma_service, 'query_similar_chunks', new_callable=AsyncMock) as mock_query, \
                 patch.object(chat_engine.ollama_service, 'generate_chat_response', new_callable=AsyncMock) as mock_chat:
                
                mock_embed.return_value = mock_embedding
                mock_query.return_value = mock_chunks
                mock_response = f"Response {i} to query: {query}"
                mock_chat.return_value = mock_response
                
                # Process query with accumulated history
                result = asyncio.run(chat_engine.process_query(
                    query=query,
                    workspace_id=str(workspace_id),
                    conversation_history=conversation_history.copy()
                ))
                
                # Extract messages sent to Ollama
                call_args = mock_chat.call_args[1] if mock_chat.call_args[1] else mock_chat.call_args[0][0]
                if isinstance(call_args, dict) and 'messages' in call_args:
                    ollama_messages = call_args['messages']
                else:
                    ollama_messages = call_args
                
                # Verify conversation history grows with each exchange
                expected_history_count = min(len(conversation_history), 10)  # Truncated to 10
                expected_total_messages = 1 + expected_history_count + 1  # system + history + query
                
                assert len(ollama_messages) == expected_total_messages, (
                    f"Query {i}: Expected {expected_total_messages} messages, got {len(ollama_messages)}"
                )
                
                # Verify all previous exchanges are in history (up to truncation limit)
                if len(conversation_history) > 0:
                    history_messages = ollama_messages[1:-1]  # Exclude system and current query
                    
                    # Should contain the most recent conversation history
                    recent_history = conversation_history[-10:] if len(conversation_history) > 10 else conversation_history
                    
                    assert len(history_messages) == len(recent_history), (
                        f"Query {i}: History count mismatch"
                    )
                    
                    for j, (expected, actual) in enumerate(zip(recent_history, history_messages)):
                        assert actual["role"] == expected["role"], (
                            f"Query {i}, history message {j}: role mismatch"
                        )
                        assert actual["content"] == expected["content"], (
                            f"Query {i}, history message {j}: content mismatch"
                        )
                
                # Add current exchange to conversation history for next iteration
                conversation_history.append({"role": "user", "content": query})
                conversation_history.append({"role": "assistant", "content": mock_response})
    
    @given(
        workspace_id=st.uuids(),
        query_text=st.text(min_size=1, max_size=50)
    )
    def test_empty_conversation_history_handling(self, workspace_id, query_text):
        """
        Property: When no conversation history is provided, the system should still
        function correctly with just the system message and current query.
        **Validates: Requirements 7.8**
        """
        assume(query_text.strip())
        
        chat_engine = ChatEngine()
        
        # Mock services
        mock_chunks = [
            QueryResult(
                id="chunk_1",
                content="Document content",
                metadata={
                    'document_id': "doc_1",
                    'workspace_id': str(workspace_id),
                    'filename': "doc.pdf",
                    'chunk_index': 0,
                    'file_type': 'pdf'
                },
                distance=0.1
            )
        ]
        
        mock_embedding = EmbeddingResult(
            embedding=[0.5] * 384,
            model="nomic-embed-text",
            prompt_tokens=5
        )
        
        with patch.object(chat_engine.ollama_service, 'generate_embedding', new_callable=AsyncMock) as mock_embed, \
             patch.object(chat_engine.chroma_service, 'query_similar_chunks', new_callable=AsyncMock) as mock_query, \
             patch.object(chat_engine.ollama_service, 'generate_chat_response', new_callable=AsyncMock) as mock_chat:
            
            mock_embed.return_value = mock_embedding
            mock_query.return_value = mock_chunks
            mock_chat.return_value = "Response without conversation history"
            
            # Process query without conversation history
            result = asyncio.run(chat_engine.process_query(
                query=query_text,
                workspace_id=str(workspace_id),
                conversation_history=None
            ))
            
            # Should work without issues
            assert isinstance(result, ChatResponse), (
                f"Expected ChatResponse, got {type(result)}"
            )
            
            # Extract messages sent to Ollama
            call_args = mock_chat.call_args[1] if mock_chat.call_args[1] else mock_chat.call_args[0][0]
            if isinstance(call_args, dict) and 'messages' in call_args:
                ollama_messages = call_args['messages']
            else:
                ollama_messages = call_args
            
            # Should have exactly 2 messages: system + current query
            assert len(ollama_messages) == 2, (
                f"Expected 2 messages (system + query), got {len(ollama_messages)}"
            )
            
            # Verify message structure
            assert ollama_messages[0]["role"] == "system", (
                f"First message should be system, got {ollama_messages[0]['role']}"
            )
            
            assert ollama_messages[1]["role"] == "user", (
                f"Second message should be user, got {ollama_messages[1]['role']}"
            )
            
            assert query_text in ollama_messages[1]["content"], (
                f"Query not found in user message"
            )