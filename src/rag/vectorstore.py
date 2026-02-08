"""
=============================================================================
MoltBot Discord Assistant - FAISS Vector Store
=============================================================================

This module provides a local vector store using FAISS for fast similarity
search. Documents are stored with their embeddings and can be searched
semantically.

Design Philosophy:
------------------
1. Local-first: FAISS runs entirely locally
2. Fast: Optimized C++ with Python bindings
3. Persistent: Save/load index from disk
4. Memory-efficient: Only load what's needed

Educational Note:
-----------------
FAISS (Facebook AI Similarity Search) is a library for efficient
similarity search. Key concepts:

- Index: The data structure holding vectors
- L2: Euclidean distance (we use cosine via normalization)
- IndexFlatIP: Inner product (dot product) for cosine similarity

=============================================================================
"""

import json
import logging
from pathlib import Path
from typing import Optional
from datetime import datetime
import numpy as np

from src.types import RAGDocument

logger = logging.getLogger(__name__)


class RAGSearchResult:
    """Result from a RAG search."""
    
    def __init__(self, document: RAGDocument, similarity_score: float):
        self.document = document
        self.similarity_score = similarity_score


class VectorStore:
    """
    FAISS-based vector store for semantic search.
    
    Educational Note:
    -----------------
    How it works:
    
    1. Documents are embedded using SentenceTransformers
    2. Embeddings are normalized (for cosine similarity)
    3. FAISS builds an index for fast search
    4. Query is embedded and compared to all documents
    
    Storage:
    - index.faiss: The FAISS index (vectors)
    - documents.json: Document metadata
    
    Attributes:
        storage_dir: Directory for persistence
        embedding_generator: For creating embeddings
        index: FAISS index
        documents: Mapping of ID to document
    """
    
    def __init__(
        self,
        storage_dir: Path,
        embedding_generator=None  # Injected
    ):
        """
        Initialize the vector store.
        
        Args:
            storage_dir: Directory for persistent storage
            embedding_generator: EmbeddingGenerator instance
        """
        self.storage_dir = Path(storage_dir)
        self.embedding_generator = embedding_generator
        
        # FAISS index (initialized in initialize())
        self.index = None
        self.dimension = 384  # Updated from embedding generator
        
        # Document storage (id -> RAGDocument)
        self._documents: dict[str, RAGDocument] = {}
        
        # ID to index mapping (for FAISS internal indexing)
        self._id_to_idx: dict[str, int] = {}
        self._idx_to_id: dict[int, str] = {}
        
        logger.debug(f"VectorStore created: {storage_dir}")
    
    async def initialize(self) -> None:
        """
        Initialize the vector store.
        
        Educational Note:
        -----------------
        Initialization involves:
        1. Creating storage directory
        2. Loading existing index (if any)
        3. Setting up FAISS index structure
        """
        # Ensure storage directory exists
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        
        # Get dimension from embedding generator
        if self.embedding_generator:
            self.dimension = self.embedding_generator.dimension
        
        # Try to load existing data
        await self._load()
        
        logger.info(f"VectorStore initialized with {len(self._documents)} documents")
    
    async def add_document(self, document: RAGDocument) -> None:
        """
        Add a document to the vector store.
        
        Args:
            document: RAGDocument to add
        """
        if self.embedding_generator is None:
            raise RuntimeError("Embedding generator not set")
        
        # Generate embedding if not present
        if document.embedding is None:
            embedding = self.embedding_generator.embed(document.content)
            document.embedding = embedding.tolist()
        
        # Store document
        self._documents[document.id] = document
        
        # Rebuild index (simple approach - could optimize for large stores)
        await self._rebuild_index()
        
        logger.debug(f"Added document {document.id}")
    
    async def add_documents(self, documents: list[RAGDocument]) -> int:
        """
        Add multiple documents efficiently.
        
        Educational Note:
        -----------------
        Batch adding is more efficient because:
        1. Batch embedding is faster
        2. Index is rebuilt only once
        
        Args:
            documents: List of documents to add
            
        Returns:
            Number of documents added
        """
        if not documents:
            return 0
        
        if self.embedding_generator is None:
            raise RuntimeError("Embedding generator not set")
        
        # Get documents needing embeddings
        texts_to_embed = []
        docs_needing_embeddings = []
        
        for doc in documents:
            if doc.embedding is None:
                texts_to_embed.append(doc.content)
                docs_needing_embeddings.append(doc)
        
        # Batch embed
        if texts_to_embed:
            embeddings = self.embedding_generator.embed_batch(texts_to_embed)
            for doc, embedding in zip(docs_needing_embeddings, embeddings):
                doc.embedding = embedding.tolist()
        
        # Store all documents
        for doc in documents:
            self._documents[doc.id] = doc
        
        # Rebuild index once
        await self._rebuild_index()
        
        logger.info(f"Added {len(documents)} documents in batch")
        return len(documents)
    
    async def search(
        self,
        query: str,
        top_k: int = 5,
        channel_id: Optional[str] = None,
        min_similarity: float = 0.3
    ) -> list[RAGSearchResult]:
        """
        Search for similar documents.
        
        Educational Note:
        -----------------
        Search steps:
        1. Embed the query
        2. Normalize for cosine similarity
        3. Search FAISS index
        4. Filter by channel if specified
        5. Return top K results
        
        Args:
            query: Search query text
            top_k: Number of results to return
            channel_id: Optional channel filter
            min_similarity: Minimum similarity threshold
            
        Returns:
            List of RAGSearchResult
        """
        if self.index is None or self.index.ntotal == 0:
            return []
        
        if self.embedding_generator is None:
            return []
        
        # Embed query
        query_embedding = self.embedding_generator.embed(query)
        query_embedding = query_embedding / np.linalg.norm(query_embedding)
        query_embedding = query_embedding.reshape(1, -1).astype('float32')
        
        # Search (get more than top_k to allow filtering)
        search_k = min(top_k * 3, self.index.ntotal)
        distances, indices = self.index.search(query_embedding, search_k)
        
        # Build results
        results = []
        for dist, idx in zip(distances[0], indices[0]):
            if idx < 0:  # Invalid index
                continue
            
            doc_id = self._idx_to_id.get(idx)
            if doc_id is None:
                continue
            
            doc = self._documents.get(doc_id)
            if doc is None:
                continue
            
            # Filter by channel if specified
            if channel_id and doc.channel_id != channel_id:
                continue
            
            # FAISS inner product returns similarity directly (after normalization)
            similarity = float(dist)
            
            if similarity >= min_similarity:
                results.append(RAGSearchResult(
                    document=doc,
                    similarity_score=similarity
                ))
        
        # Sort by similarity and return top_k
        results.sort(key=lambda r: r.similarity_score, reverse=True)
        return results[:top_k]
    
    async def delete_document(self, doc_id: str) -> bool:
        """
        Delete a document by ID.
        
        Args:
            doc_id: Document ID to delete
            
        Returns:
            True if deleted, False if not found
        """
        if doc_id in self._documents:
            del self._documents[doc_id]
            await self._rebuild_index()
            logger.debug(f"Deleted document {doc_id}")
            return True
        return False
    
    async def delete_by_channel(self, channel_id: str) -> int:
        """
        Delete all documents from a channel.
        
        Args:
            channel_id: Channel ID
            
        Returns:
            Number of documents deleted
        """
        to_delete = [
            doc_id for doc_id, doc in self._documents.items()
            if doc.channel_id == channel_id
        ]
        
        for doc_id in to_delete:
            del self._documents[doc_id]
        
        if to_delete:
            await self._rebuild_index()
            logger.info(f"Deleted {len(to_delete)} documents from channel {channel_id}")
        
        return len(to_delete)
    
    async def _rebuild_index(self) -> None:
        """
        Rebuild the FAISS index from stored documents.
        
        Educational Note:
        -----------------
        We use IndexFlatIP (inner product) which is equivalent to
        cosine similarity when vectors are normalized. This is a
        brute-force index that's fine for <100K documents.
        
        For larger stores, consider IndexIVFFlat or IndexHNSW.
        """
        import faiss
        
        if not self._documents:
            self.index = faiss.IndexFlatIP(self.dimension)
            self._id_to_idx = {}
            self._idx_to_id = {}
            return
        
        # Build embeddings matrix
        ids = list(self._documents.keys())
        embeddings = []
        
        for doc_id in ids:
            doc = self._documents[doc_id]
            if doc.embedding:
                # Normalize for cosine similarity
                emb = np.array(doc.embedding, dtype='float32')
                emb = emb / np.linalg.norm(emb)
                embeddings.append(emb)
        
        if not embeddings:
            self.index = faiss.IndexFlatIP(self.dimension)
            self._id_to_idx = {}
            self._idx_to_id = {}
            return
        
        # Stack into matrix
        embeddings = np.vstack(embeddings).astype('float32')
        
        # Build ID mappings
        self._id_to_idx = {doc_id: idx for idx, doc_id in enumerate(ids[:len(embeddings)])}
        self._idx_to_id = {idx: doc_id for doc_id, idx in self._id_to_idx.items()}
        
        # Create and populate index
        self.index = faiss.IndexFlatIP(self.dimension)
        self.index.add(embeddings)
        
        logger.debug(f"Rebuilt FAISS index with {len(embeddings)} vectors")
    
    async def _load(self) -> None:
        """Load existing documents from disk."""
        docs_file = self.storage_dir / "documents.json"
        
        if docs_file.exists():
            try:
                with open(docs_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                
                # Reconstruct documents
                for doc_data in data.get('documents', []):
                    doc = RAGDocument(
                        id=doc_data['id'],
                        channel_id=doc_data.get('channel_id', ''),
                        content=doc_data.get('content', ''),
                        author=doc_data.get('author', ''),
                        timestamp=doc_data.get('timestamp', ''),
                        embedding=doc_data.get('embedding'),
                        metadata=doc_data.get('metadata', {})
                    )
                    self._documents[doc.id] = doc
                
                # Rebuild index
                await self._rebuild_index()
                
                logger.info(f"Loaded {len(self._documents)} documents from disk")
                
            except Exception as e:
                logger.warning(f"Failed to load documents: {e}")
    
    async def save(self) -> None:
        """Save documents to disk."""
        docs_file = self.storage_dir / "documents.json"
        
        try:
            data = {
                'version': 1,
                'saved_at': datetime.now().isoformat(),
                'documents': [
                    {
                        'id': doc.id,
                        'channel_id': doc.channel_id,
                        'content': doc.content,
                        'author': doc.author,
                        'timestamp': doc.timestamp,
                        'embedding': doc.embedding,
                        'metadata': doc.metadata or {}
                    }
                    for doc in self._documents.values()
                ]
            }
            
            with open(docs_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)
            
            logger.debug(f"Saved {len(self._documents)} documents to disk")
            
        except Exception as e:
            logger.error(f"Failed to save documents: {e}")
    
    def get_stats(self) -> dict:
        """Get statistics about the vector store."""
        return {
            'total_documents': len(self._documents),
            'index_size': self.index.ntotal if self.index else 0,
            'dimension': self.dimension,
            'storage_dir': str(self.storage_dir)
        }
