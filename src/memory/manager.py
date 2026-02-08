"""
=============================================================================
MoltBot Discord Assistant - Memory Manager
=============================================================================

The MemoryManager coordinates all memory layers and provides a unified
interface for the agent to interact with memory.

Design Philosophy:
------------------
1. Single point of access for all memory operations
2. Automatic routing to appropriate layer
3. Consistent save/load semantics
4. Context assembly for LLM calls

Educational Note:
-----------------
This is the Facade Pattern - a single interface that simplifies access
to a complex subsystem (the various memory layers).

=============================================================================
"""

import logging
from datetime import datetime
from pathlib import Path
from typing import Optional

from src.types import Message, MemoryEntry, MemoryLayer
from src.memory.short_term import ShortTermMemory
from src.memory.working import WorkingMemory
from src.memory.long_term import LongTermMemory
from src.memory.recall import MemoryRecall


logger = logging.getLogger(__name__)


class MemoryManager:
    """
    Unified interface for all memory operations.
    
    Educational Note:
    -----------------
    The MemoryManager is the "single source of truth" for memory.
    The agent only talks to this class, which delegates to the
    appropriate layer:
    
    ┌─────────────────────────────────────────────────────────┐
    │                     MemoryManager                        │
    ├─────────────────────────────────────────────────────────┤
    │  ┌───────────┐  ┌───────────┐  ┌───────────────────┐   │
    │  │Short-term │  │  Working  │  │    Long-term      │   │
    │  │(in-memory)│  │(in-memory)│  │  (file-backed)    │   │
    │  └───────────┘  └───────────┘  └───────────────────┘   │
    │                       ↓                                  │
    │               ┌─────────────┐                           │
    │               │   Recall    │                           │
    │               │  (search)   │                           │
    │               └─────────────┘                           │
    └─────────────────────────────────────────────────────────┘
    
    Attributes:
        short_term: Conversation context memory
        working: Session scratchpad
        long_term: Persistent file-backed memory
        recall: Search functionality
    """
    
    def __init__(
        self,
        memory_dir: Path,
        max_conversation_history: int = 20
    ):
        """
        Initialize the memory manager.
        
        Args:
            memory_dir: Path to memory files directory
            max_conversation_history: Max messages in short-term memory
        """
        self.memory_dir = Path(memory_dir)
        
        # Initialize all memory layers
        self.short_term = ShortTermMemory(max_messages=max_conversation_history)
        self.working = WorkingMemory()
        self.long_term = LongTermMemory(memory_dir=self.memory_dir)
        self.recall = MemoryRecall()
        
        logger.debug("MemoryManager initialized")
    
    async def initialize(self) -> None:
        """
        Initialize all memory systems.
        
        Should be called at startup to ensure directories and files exist.
        """
        await self.long_term.initialize()
        logger.info("Memory systems initialized")
    
    # =========================================================================
    # Short-term Memory (Conversation)
    # =========================================================================
    
    def add_message(self, channel_id: str, message: Message) -> None:
        """
        Add a message to conversation history.
        
        Args:
            channel_id: Discord channel ID
            message: Message to add
        """
        self.short_term.add_message(channel_id, message)
    
    def get_conversation_history(
        self,
        channel_id: str,
        limit: Optional[int] = None
    ) -> list[Message]:
        """
        Get conversation history for a channel.
        
        Args:
            channel_id: Discord channel ID
            limit: Optional limit on messages
            
        Returns:
            List of messages
        """
        return self.short_term.get_history(channel_id, limit)
    
    def clear_conversation(self, channel_id: str) -> None:
        """Clear conversation history for a channel."""
        self.short_term.clear_channel(channel_id)
    
    # =========================================================================
    # Working Memory (Session Notes)
    # =========================================================================
    
    def set_note(self, key: str, value: str) -> None:
        """
        Set a session note.
        
        Args:
            key: Note identifier
            value: Note content
        """
        self.working.set(key, value)
    
    def get_note(self, key: str, default: str = "") -> str:
        """
        Get a session note.
        
        Args:
            key: Note identifier
            default: Default if not found
            
        Returns:
            Note value
        """
        return self.working.get(key, default)
    
    def get_all_notes(self) -> dict[str, str]:
        """Get all session notes."""
        return self.working.get_all()
    
    # =========================================================================
    # Long-term Memory (Persistent)
    # =========================================================================
    
    async def remember(self, content: str, section: Optional[str] = None) -> None:
        """
        Add something to long-term memory (MEMORY.md).
        
        Educational Note:
        -----------------
        This is for important facts that should persist across sessions.
        Use sparingly - MEMORY.md should stay curated.
        
        Args:
            content: Content to remember
            section: Optional section header
        """
        await self.long_term.append_to_memory(content, section)
        logger.info(f"Remembered: {content[:50]}...")
    
    async def log_daily(self, content: str) -> None:
        """
        Log something to today's daily log.
        
        Educational Note:
        -----------------
        Daily logs are for raw events and notes. They're reviewed later
        and important items are distilled into MEMORY.md.
        
        Args:
            content: Content to log
        """
        await self.long_term.append_to_daily_log(content)
    
    async def get_user_profile(self) -> str:
        """Get USER.md content."""
        return await self.long_term.read_user_profile()
    
    async def get_soul(self) -> str:
        """Get SOUL.md content (bot personality)."""
        return await self.long_term.read_soul()
    
    async def get_tools_config(self) -> str:
        """Get TOOLS.md content."""
        return await self.long_term.read_tools()
    
    # =========================================================================
    # Heartbeat State
    # =========================================================================
    
    async def get_heartbeat_state(self) -> dict:
        """Get heartbeat state."""
        return await self.long_term.read_heartbeat_state()
    
    async def update_heartbeat(self, key: str) -> None:
        """Update a heartbeat timestamp."""
        await self.long_term.update_heartbeat_timestamp(key)
    
    # =========================================================================
    # Memory Search / Recall
    # =========================================================================
    
    async def search_memory(
        self,
        query: str,
        max_results: int = 5,
        layers: Optional[list[MemoryLayer]] = None
    ) -> list[MemoryEntry]:
        """
        Search across all memory layers.
        
        Educational Note:
        -----------------
        This is the "mandatory recall step" mentioned in the architecture.
        Before answering questions about prior work/preferences/todos,
        the agent should search memory first.
        
        Args:
            query: Search query
            max_results: Maximum results
            layers: Optional layers to search
            
        Returns:
            Relevant memory entries, scored and sorted
        """
        # Gather all memory entries
        entries = []
        
        # Add working memory
        entries.extend(self.working.to_memory_entries())
        
        # Add long-term memory
        entries.extend(await self.long_term.get_all_memory_entries())
        
        # Search
        return self.recall.search(
            entries=entries,
            query=query,
            max_results=max_results,
            layers=layers,
        )
    
    # =========================================================================
    # Context Assembly
    # =========================================================================
    
    async def get_context_for_agent(
        self,
        channel_id: str,
        query: str
    ) -> dict:
        """
        Assemble all relevant context for an agent call.
        
        Educational Note:
        -----------------
        This method gathers everything the agent needs to respond:
        1. System prompt (from SOUL.md)
        2. User profile (from USER.md)
        3. Relevant memories (from search)
        4. Working notes (current session)
        5. Conversation history (recent messages)
        
        Args:
            channel_id: Discord channel for conversation history
            query: User's query for memory search
            
        Returns:
            Dict with all context components
        """
        context = {}
        
        # Get personality
        context["soul"] = await self.get_soul()
        
        # Get user profile
        context["user_profile"] = await self.get_user_profile()
        
        # Get relevant memories
        context["memories"] = await self.search_memory(query, max_results=5)
        
        # Get working notes
        context["working_notes"] = self.get_all_notes()
        
        # Get conversation history
        context["conversation"] = self.get_conversation_history(channel_id)
        
        return context
    
    # =========================================================================
    # Save / Persist
    # =========================================================================
    
    async def save_all(self) -> None:
        """
        Save any pending changes.
        
        Educational Note:
        -----------------
        Called during graceful shutdown to ensure nothing is lost.
        Long-term memory is already file-based, but we might have
        pending writes buffered.
        """
        # Currently, long-term memory writes immediately,
        # but this hook is here for future optimization
        logger.info("Memory state saved")
    
    # =========================================================================
    # Statistics
    # =========================================================================
    
    def get_stats(self) -> dict:
        """
        Get memory system statistics.
        
        Returns:
            Dict with statistics about each layer
        """
        return {
            "short_term": {
                "channels": len(self.short_term.get_all_channels()),
                "total_messages": self.short_term.total_message_count(),
            },
            "working": {
                "notes": self.working.size(),
            },
            "long_term": {
                "memory_dir": str(self.memory_dir),
            },
        }
