"""
=============================================================================
MoltBot Discord Assistant - Local Embeddings with SentenceTransformers
=============================================================================

This module handles text embedding generation using SentenceTransformers.
The model runs locally (FREE!) and is loaded once at startup for fast
inference without API calls.

Design Philosophy:
------------------
1. Local-first: No API dependencies for embeddings
2. Load once: Model loaded at startup, reused for all embeddings
3. Fast: SentenceTransformers is optimized for speed
4. Free: No API costs!

Educational Note:
-----------------
SentenceTransformers is a Python library for computing embeddings.
Popular models include:
- all-MiniLM-L6-v2: Fast, good quality (default)
- all-mpnet-base-v2: Higher quality, slower
- paraphrase-multilingual-MiniLM-L12-v2: Multilingual

=============================================================================
"""

import logging
from typing import Optional
import numpy as np

logger = logging.getLogger(__name__)


class EmbeddingGenerator:
    """
    Generates embeddings using SentenceTransformers (local, free).
    
    Educational Note:
    -----------------
    Unlike API-based embeddings (OpenAI), this runs locally:
    
    Advantages:
    - No API costs
    - No rate limits
    - Works offline
    - Fast after initial model load
    
    Disadvantages:
    - Initial model download (~90MB for MiniLM)
    - Uses local GPU/CPU
    
    Attributes:
        model_name: Name of the SentenceTransformers model
        model: The loaded model instance
        dimension: Output embedding dimension
    """
    
    def __init__(
        self,
        model_name: str = "all-MiniLM-L6-v2"
    ):
        """
        Initialize the embedding generator.
        
        Args:
            model_name: SentenceTransformers model to use
                       Default: all-MiniLM-L6-v2 (fast, 384 dimensions)
        """
        self.model_name = model_name
        self.model = None
        self.dimension = 384  # Updated when model loads
        
        logger.debug(f"EmbeddingGenerator created with model: {model_name}")
    
    async def initialize(self) -> None:
        """
        Load the embedding model.
        
        Educational Note:
        -----------------
        We load the model asynchronously at startup so:
        1. The model is ready when we need it
        2. First embedding doesn't have startup delay
        3. Model download happens once
        
        The model is cached locally after first download.
        """
        logger.info(f"Loading embedding model: {self.model_name}...")
        
        try:
            # Import here to avoid slow startup if not using RAG
            from sentence_transformers import SentenceTransformer
            
            # Load model (downloads if not cached)
            self.model = SentenceTransformer(self.model_name)
            
            # Get embedding dimension from model
            self.dimension = self.model.get_sentence_embedding_dimension()
            
            logger.info(f"Embedding model loaded: {self.model_name} ({self.dimension}D)")
            
        except Exception as e:
            logger.error(f"Failed to load embedding model: {e}")
            raise
    
    def embed(self, text: str) -> np.ndarray:
        """
        Generate embedding for a single text.
        
        Educational Note:
        -----------------
        This is synchronous because SentenceTransformers is sync.
        For batch processing, use embed_batch() which is more efficient.
        
        Args:
            text: Text to embed
            
        Returns:
            Numpy array of shape (dimension,)
        """
        if self.model is None:
            raise RuntimeError("Model not loaded. Call initialize() first.")
        
        # Generate embedding
        embedding = self.model.encode(text, convert_to_numpy=True)
        
        return embedding
    
    def embed_batch(self, texts: list[str]) -> np.ndarray:
        """
        Generate embeddings for multiple texts efficiently.
        
        Educational Note:
        -----------------
        Batch embedding is more efficient than individual calls because:
        1. GPU/CPU parallelization
        2. Reduced Python overhead
        3. Optimized tensor operations
        
        Args:
            texts: List of texts to embed
            
        Returns:
            Numpy array of shape (num_texts, dimension)
        """
        if self.model is None:
            raise RuntimeError("Model not loaded. Call initialize() first.")
        
        if not texts:
            return np.array([])
        
        # Generate embeddings in batch
        embeddings = self.model.encode(
            texts,
            convert_to_numpy=True,
            show_progress_bar=len(texts) > 100  # Show progress for large batches
        )
        
        return embeddings
    
    async def embed_async(self, text: str) -> np.ndarray:
        """
        Async wrapper for embedding generation.
        
        Educational Note:
        -----------------
        SentenceTransformers is sync, but we wrap it for async code.
        For CPU-bound work like this, we could use run_in_executor,
        but the overhead often isn't worth it for quick operations.
        
        Args:
            text: Text to embed
            
        Returns:
            Numpy array of embedding
        """
        return self.embed(text)
    
    async def embed_batch_async(self, texts: list[str]) -> np.ndarray:
        """Async wrapper for batch embedding."""
        return self.embed_batch(texts)
