# Product Overview

## KnowledgeOps in a Box

A fully local document management and chat system that enables users to upload, process, and query documents using local LLM capabilities. The system provides a complete knowledge management solution without external dependencies, designed for privacy-conscious organizations requiring local-only deployment.

## Core Value Proposition

- **Privacy-First**: All processing occurs locally - no external API calls or cloud dependencies
- **Complete RAG Pipeline**: Upload documents → Process with local LLM → Query via chat interface
- **Enterprise-Ready**: Multi-user workspaces with authentication and data isolation
- **Self-Contained**: Single deployment with SQLite, ChromaDB, and Ollama integration

## Target Users

- Privacy-conscious organizations
- Enterprises requiring local-only deployment
- Teams needing secure document knowledge management
- Organizations with sensitive data that cannot leave their infrastructure

## Key Features

- **Document Processing**: PDF, DOCX, HTML support with intelligent chunking
- **Local LLM Integration**: Powered by Ollama (llama3.1:8b for chat, nomic-embed-text for embeddings)
- **Workspace Management**: Isolated environments for different teams/projects
- **Real-time Progress**: Live updates during document processing
- **Citation Support**: Responses include source document references