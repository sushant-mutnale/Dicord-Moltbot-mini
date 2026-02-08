"""
=============================================================================
MoltBot Discord Assistant - Short-Term Memory
=============================================================================

Short-term memory holds the current conversation context. It's fast (in-memory)
but volatile (lost on restart).

Design Philosophy:
------------------
1. Simple list of messages
2. Configurable maximum size (to fit in LLM context)
3. Per-channel isolation (different conversations don't mix)
4. FIFO eviction when full

Educational Note:
-----------------
Short-term memory is like RAM - fast access but cleared on restart.
We keep it separate per channel so conversations don't get confused.

=============================================================================
"""

import logging
from collections import defaultdict
from datetime import datetime
from typing import Optional

from src.types import Message


logger = logging.getLogger(__name__)


class ShortTermMemory:
    """
    In-memory storage for current conversation context.
    
    Educational Note:
    -----------------
    This is the simplest memory layer. It just stores recent messages
    in a list per channel. When the list gets too long, we remove
    the oldest messages (FIFO - First In, First Out).
    
    Attributes:
        max_messages: Maximum messages to keep per channel
        _conversations: Dict mapping channel_id to list of messages
    """
    
    def __init__(self, max_messages: int = 20):
        """
        Initialize short-term memory.
        
        Args:
            max_messages: Maximum messages to keep per channel
        """
        self.max_messages = max_messages
        
        # defaultdict creates empty list automatically for new channels
        self._conversations: dict[str, list[Message]] = defaultdict(list)
        
        logger.debug(f"Short-term memory initialized (max {max_messages} messages)")
    
    def add_message(self, channel_id: str, message: Message) -> None:
        """
        Add a message to the conversation.
        
        Educational Note:
        -----------------
        We append to the end and trim from the front. This keeps
        the most recent messages while respecting the size limit.
        
        Args:
            channel_id: Discord channel ID
            message: Message to add
        """
        self._conversations[channel_id].append(message)
        
        # Trim if over limit
        if len(self._conversations[channel_id]) > self.max_messages:
            # Remove oldest message
            removed = self._conversations[channel_id].pop(0)
            logger.debug(f"Trimmed old message from channel {channel_id}")
    
    def get_history(
        self,
        channel_id: str,
        limit: Optional[int] = None
    ) -> list[Message]:
        """
        Get conversation history for a channel.
        
        Args:
            channel_id: Discord channel ID
            limit: Optional limit on number of messages
            
        Returns:
            List of messages, oldest first
        """
        messages = self._conversations[channel_id]
        
        if limit:
            messages = messages[-limit:]
        
        return messages
    
    def get_last_message(self, channel_id: str) -> Optional[Message]:
        """
        Get the most recent message in a channel.
        
        Args:
            channel_id: Discord channel ID
            
        Returns:
            Most recent message, or None if no messages
        """
        messages = self._conversations[channel_id]
        return messages[-1] if messages else None
    
    def clear_channel(self, channel_id: str) -> int:
        """
        Clear all messages from a channel.
        
        Args:
            channel_id: Discord channel ID
            
        Returns:
            Number of messages cleared
        """
        count = len(self._conversations[channel_id])
        self._conversations[channel_id] = []
        logger.debug(f"Cleared {count} messages from channel {channel_id}")
        return count
    
    def clear_all(self) -> int:
        """
        Clear all conversation history.
        
        Returns:
            Total number of messages cleared
        """
        total = sum(len(msgs) for msgs in self._conversations.values())
        self._conversations.clear()
        logger.debug(f"Cleared all short-term memory ({total} messages)")
        return total
    
    def get_all_channels(self) -> list[str]:
        """
        Get list of all channels with conversation history.
        
        Returns:
            List of channel IDs
        """
        return list(self._conversations.keys())
    
    def message_count(self, channel_id: str) -> int:
        """
        Get number of messages in a channel.
        
        Args:
            channel_id: Discord channel ID
            
        Returns:
            Number of messages
        """
        return len(self._conversations[channel_id])
    
    def total_message_count(self) -> int:
        """
        Get total messages across all channels.
        
        Returns:
            Total message count
        """
        return sum(len(msgs) for msgs in self._conversations.values())
