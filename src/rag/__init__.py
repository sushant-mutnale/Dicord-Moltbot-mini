"""
=============================================================================
MoltBot Discord Assistant - RAG Package
=============================================================================

RAG (Retrieval-Augmented Generation) provides the knowledge base for MoltBot.
It indexes Discord channel messages and enables semantic search.

How it works:
1. Messages are converted to embeddings (vector representations)
2. Embeddings are stored in a vector store
3. When asked about channel history, we find similar embeddings
4. Relevant messages are included in the LLM context

Educational Note:
-----------------
RAG helps the LLM answer questions about things it hasn't seen before
by retrieving relevant information at query time. It's like giving the
LLM an open-book test instead of a closed-book one.

=============================================================================
"""

from src.rag.embeddings import EmbeddingGenerator
from src.rag.vectorstore import VectorStore
from src.rag.indexer import ChannelIndexer

__all__ = [
    "EmbeddingGenerator",
    "VectorStore",
    "ChannelIndexer",
]
