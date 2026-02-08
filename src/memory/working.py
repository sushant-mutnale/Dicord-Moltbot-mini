"""
=============================================================================
MoltBot Discord Assistant - Working Memory
=============================================================================

Working memory holds ad-hoc notes for the current session. Unlike short-term
memory (which is messages), working memory stores key-value pairs - things
the agent has "figured out" during this session.

Design Philosophy:
------------------
1. Key-value storage for structured notes
2. Session-scoped (cleared on restart)
3. Can be persisted to files if requested
4. Useful for: user preferences learned mid-chat, temporary facts, etc.

Educational Note:
-----------------
Working memory is like a scratchpad. The agent can jot down notes during
a conversation, like "user prefers short responses" or "working on project X".
These notes are lost on restart unless explicitly saved to long-term memory.

=============================================================================
"""

import logging
from datetime import datetime
from typing import Any, Optional

from src.types import MemoryEntry, MemoryLayer


logger = logging.getLogger(__name__)


class WorkingMemory:
    """
    Session-scoped scratchpad for the agent.
    
    Educational Note:
    -----------------
    Working memory serves as a place for the agent to:
    1. Store temporary facts discovered during conversation
    2. Keep track of current task/context
    3. Hold information that might become long-term memory
    
    Key-value format makes it easy to update specific items.
    
    Attributes:
        _notes: Dict mapping keys to (value, timestamp) tuples
    """
    
    def __init__(self):
        """Initialize working memory."""
        # Each note is stored with a timestamp
        self._notes: dict[str, tuple[Any, datetime]] = {}
        logger.debug("Working memory initialized")
    
    def set(self, key: str, value: Any) -> None:
        """
        Set a note in working memory.
        
        Educational Note:
        -----------------
        If the key already exists, it will be overwritten.
        We always store the timestamp so we know when notes were set.
        
        Args:
            key: Note identifier (e.g., "current_project", "user_tone")
            value: Note content (can be any type)
        """
        self._notes[key] = (value, datetime.now())
        logger.debug(f"Working memory set: {key}")
    
    def get(self, key: str, default: Any = None) -> Any:
        """
        Get a note from working memory.
        
        Args:
            key: Note identifier
            default: Default value if key not found
            
        Returns:
            Note value, or default if not found
        """
        if key in self._notes:
            return self._notes[key][0]
        return default
    
    def has(self, key: str) -> bool:
        """
        Check if a key exists in working memory.
        
        Args:
            key: Note identifier
            
        Returns:
            True if key exists
        """
        return key in self._notes
    
    def remove(self, key: str) -> Optional[Any]:
        """
        Remove a note from working memory.
        
        Args:
            key: Note identifier
            
        Returns:
            Removed value, or None if not found
        """
        if key in self._notes:
            value, _ = self._notes.pop(key)
            logger.debug(f"Working memory removed: {key}")
            return value
        return None
    
    def get_all(self) -> dict[str, Any]:
        """
        Get all notes (without timestamps).
        
        Returns:
            Dict of all notes
        """
        return {key: value for key, (value, _) in self._notes.items()}
    
    def get_all_with_timestamps(self) -> dict[str, tuple[Any, datetime]]:
        """
        Get all notes with their timestamps.
        
        Returns:
            Dict of all notes with timestamps
        """
        return self._notes.copy()
    
    def clear(self) -> int:
        """
        Clear all working memory.
        
        Returns:
            Number of notes cleared
        """
        count = len(self._notes)
        self._notes.clear()
        logger.debug(f"Working memory cleared ({count} notes)")
        return count
    
    def to_memory_entries(self) -> list[MemoryEntry]:
        """
        Convert all notes to MemoryEntry format.
        
        Educational Note:
        -----------------
        This is used when building context for the agent.
        Each note becomes a MemoryEntry with the WORKING layer tag.
        
        Returns:
            List of MemoryEntry objects
        """
        entries = []
        for key, (value, timestamp) in self._notes.items():
            entries.append(MemoryEntry(
                content=f"{key}: {value}",
                layer=MemoryLayer.WORKING,
                timestamp=timestamp,
            ))
        return entries
    
    def to_markdown(self) -> str:
        """
        Format working memory as markdown.
        
        Useful for saving to a file or displaying.
        
        Returns:
            Markdown-formatted string
        """
        if not self._notes:
            return "No working memory notes."
        
        lines = ["## Working Memory", ""]
        for key, (value, timestamp) in sorted(self._notes.items()):
            lines.append(f"- **{key}**: {value}")
            lines.append(f"  - *Set: {timestamp.strftime('%Y-%m-%d %H:%M:%S')}*")
        
        return "\n".join(lines)
    
    def size(self) -> int:
        """
        Get number of notes in working memory.
        
        Returns:
            Number of notes
        """
        return len(self._notes)
