"""
=============================================================================
MoltBot Discord Assistant - Memory Recall
=============================================================================

The recall module provides search functionality across all memory layers.
When the agent needs to remember something, it uses this module to find
relevant memories.

Design Philosophy:
------------------
1. Keyword-based search for speed and simplicity
2. Relevance scoring to rank results
3. Search across all layers simultaneously
4. Return only the most relevant chunks, not everything

Educational Note:
-----------------
Memory recall is like searching your brain for relevant information.
We use simple keyword matching here, but you could extend this with:
- Semantic search using embeddings
- Fuzzy matching for typos
- Category filtering

=============================================================================
"""

import logging
import re
from datetime import datetime
from typing import Optional

from src.types import MemoryEntry, MemoryLayer


logger = logging.getLogger(__name__)


class MemoryRecall:
    """
    Search functionality across memory layers.
    
    Educational Note:
    -----------------
    This class provides three main search strategies:
    1. Keyword search: Find memories containing specific words
    2. Relevance ranking: Score and sort by relevance
    3. Layer filtering: Search only specific memory layers
    
    The search is intentionally simple for transparency and debugging.
    For production, consider adding semantic search using embeddings.
    """
    
    def __init__(self):
        """Initialize memory recall."""
        logger.debug("Memory recall initialized")
    
    def search(
        self,
        entries: list[MemoryEntry],
        query: str,
        max_results: int = 5,
        min_score: float = 0.1,
        layers: Optional[list[MemoryLayer]] = None
    ) -> list[MemoryEntry]:
        """
        Search memory entries for relevant content.
        
        Educational Note:
        -----------------
        The search process:
        1. Split query into keywords
        2. Score each entry based on keyword matches
        3. Filter by minimum score and layer
        4. Sort by score (highest first)
        5. Return top results
        
        Args:
            entries: List of MemoryEntry objects to search
            query: Search query string
            max_results: Maximum results to return
            min_score: Minimum relevance score (0-1)
            layers: Optional list of layers to search
            
        Returns:
            List of relevant MemoryEntry objects, scored and sorted
        """
        if not query or not entries:
            return []
        
        # Extract keywords from query
        keywords = self._extract_keywords(query)
        if not keywords:
            return []
        
        # Score each entry
        scored_entries = []
        for entry in entries:
            # Filter by layer if specified
            if layers and entry.layer not in layers:
                continue
            
            # Calculate relevance score
            score = self._calculate_score(entry.content, keywords)
            
            if score >= min_score:
                # Create a copy with the score
                scored_entry = MemoryEntry(
                    content=entry.content,
                    layer=entry.layer,
                    timestamp=entry.timestamp,
                    relevance_score=score,
                    source_file=entry.source_file,
                )
                scored_entries.append(scored_entry)
        
        # Sort by score (highest first)
        scored_entries.sort(key=lambda e: e.relevance_score, reverse=True)
        
        # Return top results
        return scored_entries[:max_results]
    
    def _extract_keywords(self, query: str) -> list[str]:
        """
        Extract meaningful keywords from query.
        
        Educational Note:
        -----------------
        We remove common stop words (the, a, is, etc.) because they
        appear in almost every text and don't help with relevance.
        We also lowercase everything for case-insensitive matching.
        
        Args:
            query: Search query
            
        Returns:
            List of keywords
        """
        # Common stop words to ignore
        stop_words = {
            "the", "a", "an", "is", "are", "was", "were", "be", "been",
            "being", "have", "has", "had", "do", "does", "did", "will",
            "would", "could", "should", "may", "might", "must", "shall",
            "can", "to", "of", "in", "for", "on", "with", "at", "by",
            "from", "as", "into", "through", "during", "before", "after",
            "above", "below", "between", "under", "again", "further",
            "then", "once", "here", "there", "when", "where", "why",
            "how", "all", "each", "few", "more", "most", "other", "some",
            "such", "no", "nor", "not", "only", "own", "same", "so",
            "than", "too", "very", "just", "and", "but", "if", "or",
            "because", "until", "while", "about", "against", "what",
            "which", "who", "whom", "this", "that", "these", "those",
            "am", "i", "you", "he", "she", "it", "we", "they", "me",
            "him", "her", "us", "them", "my", "your", "his", "its",
            "our", "their", "myself", "yourself", "himself", "herself",
        }
        
        # Tokenize and filter
        words = re.findall(r'\b\w+\b', query.lower())
        keywords = [w for w in words if w not in stop_words and len(w) > 2]
        
        return keywords
    
    def _calculate_score(self, content: str, keywords: list[str]) -> float:
        """
        Calculate relevance score for content.
        
        Educational Note:
        -----------------
        Simple scoring algorithm:
        - Each keyword found = +1 to score
        - Normalize by total keywords and content length
        - Returns 0-1 score
        
        More sophisticated approaches could use:
        - TF-IDF weighting
        - Word embeddings for semantic similarity
        - Position weighting (matches in headers score higher)
        
        Args:
            content: Content to score
            keywords: Keywords to search for
            
        Returns:
            Relevance score (0-1)
        """
        if not keywords:
            return 0.0
        
        content_lower = content.lower()
        
        # Count keyword matches
        matches = 0
        for keyword in keywords:
            # Count occurrences (with word boundaries)
            pattern = r'\b' + re.escape(keyword) + r'\b'
            count = len(re.findall(pattern, content_lower))
            if count > 0:
                # Diminishing returns for multiple matches
                matches += min(count, 3)
        
        # Normalize score
        if matches == 0:
            return 0.0
        
        # Score based on keyword coverage and density
        keyword_coverage = matches / len(keywords)
        
        # Bonus for shorter content (more focused)
        length_factor = min(1.0, 500 / len(content_lower))
        
        # Combined score
        score = min(1.0, keyword_coverage * (0.7 + 0.3 * length_factor))
        
        return score
    
    def find_by_layer(
        self,
        entries: list[MemoryEntry],
        layer: MemoryLayer,
        limit: int = 10
    ) -> list[MemoryEntry]:
        """
        Get all entries from a specific layer.
        
        Args:
            entries: List of all entries
            layer: Layer to filter by
            limit: Maximum entries to return
            
        Returns:
            List of entries from the specified layer
        """
        return [e for e in entries if e.layer == layer][:limit]
    
    def find_recent(
        self,
        entries: list[MemoryEntry],
        hours: int = 24,
        limit: int = 10
    ) -> list[MemoryEntry]:
        """
        Find recent memory entries.
        
        Args:
            entries: List of all entries
            hours: How far back to look
            limit: Maximum entries to return
            
        Returns:
            List of recent entries, newest first
        """
        cutoff = datetime.now().timestamp() - (hours * 3600)
        recent = [e for e in entries if e.timestamp.timestamp() > cutoff]
        recent.sort(key=lambda e: e.timestamp, reverse=True)
        return recent[:limit]
    
    def extract_relevant_chunks(
        self,
        content: str,
        keywords: list[str],
        max_chunks: int = 3,
        chunk_size: int = 200
    ) -> list[str]:
        """
        Extract relevant chunks from a longer content.
        
        Educational Note:
        -----------------
        When content is too long to include entirely, we extract
        just the parts containing keywords. This gives the LLM
        focused context without overwhelming its context window.
        
        Args:
            content: Full content to extract from
            keywords: Keywords to search for
            max_chunks: Maximum chunks to return
            chunk_size: Characters per chunk
            
        Returns:
            List of relevant text chunks
        """
        if not keywords or not content:
            return []
        
        chunks = []
        content_lower = content.lower()
        
        for keyword in keywords:
            # Find all positions of this keyword
            pattern = r'\b' + re.escape(keyword) + r'\b'
            for match in re.finditer(pattern, content_lower):
                # Extract chunk around the match
                start = max(0, match.start() - chunk_size // 2)
                end = min(len(content), match.end() + chunk_size // 2)
                
                # Extend to word boundaries
                while start > 0 and content[start] not in ' \n':
                    start -= 1
                while end < len(content) and content[end] not in ' \n':
                    end += 1
                
                chunk = content[start:end].strip()
                
                # Add ellipsis if truncated
                if start > 0:
                    chunk = "..." + chunk
                if end < len(content):
                    chunk = chunk + "..."
                
                if chunk not in chunks:
                    chunks.append(chunk)
                
                if len(chunks) >= max_chunks:
                    return chunks
        
        return chunks
