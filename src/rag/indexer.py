"""
=============================================================================
MoltBot Discord Assistant - Channel Indexer
=============================================================================

The indexer is responsible for fetching messages from Discord channels
and adding them to the vector store.

Design Philosophy:
------------------
1. Background indexing (doesn't block user interactions)
2. Incremental updates (only index new messages)
3. Configurable frequency and depth
4. Graceful handling of Discord rate limits

Educational Note:
-----------------
Indexing is what makes RAG work. Without indexed content, there's nothing
to retrieve! The indexer runs periodically to keep the knowledge base
up to date with recent channel activity.

=============================================================================
"""

import logging
import uuid
from datetime import datetime, timedelta
from typing import Optional, TYPE_CHECKING

from src.types import RAGDocument
from src.rag.vectorstore import VectorStore

# Avoid circular imports
if TYPE_CHECKING:
    import discord


logger = logging.getLogger(__name__)


class ChannelIndexer:
    """
    Indexes Discord channel messages for RAG.
    
    Educational Note:
    -----------------
    The indexer:
    1. Fetches recent messages from Discord channels
    2. Converts them to RAGDocument format
    3. Generates embeddings via the vector store
    4. Tracks last index time to avoid re-indexing
    
    Background scheduling is handled by the Django Discord bot,
    but this class contains all the indexing logic.
    
    Attributes:
        vector_store: Where to store indexed documents
        messages_to_index: How many messages to index per channel
        index_frequency_hours: How often to re-index
        _last_indexed: Tracks last index time per channel
    """
    
    def __init__(
        self,
        vector_store: VectorStore,
        messages_to_index: int = 200,
        index_frequency_hours: int = 6
    ):
        """
        Initialize the indexer.
        
        Args:
            vector_store: VectorStore instance
            messages_to_index: Max messages per channel
            index_frequency_hours: Re-index frequency
        """
        self.vector_store = vector_store
        self.messages_to_index = messages_to_index
        self.index_frequency_hours = index_frequency_hours
        
        # Track last index time per channel
        # Format: {channel_id: datetime}
        self._last_indexed: dict[str, datetime] = {}
        
        logger.debug(f"ChannelIndexer initialized (max {messages_to_index} msgs)")
    
    async def index_channel(
        self,
        channel: "discord.TextChannel",
        force: bool = False
    ) -> int:
        """
        Index messages from a Discord channel.
        
        Educational Note:
        -----------------
        Indexing process:
        1. Check if re-indexing is needed (based on frequency)
        2. Fetch messages from Discord
        3. Convert to RAGDocument format
        4. Add to vector store (generates embeddings)
        5. Update last indexed timestamp
        
        Args:
            channel: Discord channel to index
            force: Force re-index even if recently indexed
            
        Returns:
            Number of messages indexed
        """
        channel_id = str(channel.id)
        
        # Check if indexing is needed
        if not force and not self._needs_indexing(channel_id):
            logger.debug(f"Channel {channel.name} recently indexed, skipping")
            return 0
        
        logger.info(f"Indexing channel: {channel.name} ({channel_id})")
        
        try:
            # Delete existing documents for this channel
            # (Fresh index is simpler than tracking individual messages)
            deleted = await self.vector_store.delete_by_channel(channel_id)
            if deleted:
                logger.debug(f"Deleted {deleted} old documents from {channel.name}")
            
            # Fetch messages
            messages = []
            async for message in channel.history(limit=self.messages_to_index):
                # Skip bot messages and empty messages
                if message.author.bot or not message.content.strip():
                    continue
                
                messages.append(message)
            
            if not messages:
                logger.info(f"No messages to index in {channel.name}")
                return 0
            
            # Convert to RAGDocuments
            documents = []
            for msg in messages:
                doc = self._message_to_document(msg, channel)
                documents.append(doc)
            
            # Add to vector store (this generates embeddings)
            await self.vector_store.add_documents(documents)
            
            # Save to disk
            await self.vector_store.save()
            
            # Update last indexed time
            self._last_indexed[channel_id] = datetime.now()
            
            logger.info(f"Indexed {len(documents)} messages from {channel.name}")
            return len(documents)
            
        except Exception as e:
            logger.error(f"Error indexing channel {channel.name}: {e}")
            return 0
    
    def _message_to_document(
        self,
        message: "discord.Message",
        channel: "discord.TextChannel"
    ) -> RAGDocument:
        """
        Convert a Discord message to a RAGDocument.
        
        Educational Note:
        -----------------
        We include metadata like author and timestamp so that:
        1. Search results can show context
        2. We can filter by time if needed
        3. The LLM knows who said what
        
        Args:
            message: Discord message
            channel: Channel the message is from
            
        Returns:
            RAGDocument ready for indexing
        """
        return RAGDocument(
            id=str(message.id),
            content=message.content,
            channel_id=str(channel.id),
            channel_name=channel.name,
            timestamp=message.created_at,
            author_name=message.author.display_name,
        )
    
    def _needs_indexing(self, channel_id: str) -> bool:
        """
        Check if a channel needs re-indexing.
        
        Args:
            channel_id: Channel ID
            
        Returns:
            True if indexing is needed
        """
        if channel_id not in self._last_indexed:
            return True
        
        last_time = self._last_indexed[channel_id]
        threshold = timedelta(hours=self.index_frequency_hours)
        
        return datetime.now() - last_time > threshold
    
    async def index_multiple_channels(
        self,
        channels: list["discord.TextChannel"],
        force: bool = False
    ) -> dict[str, int]:
        """
        Index multiple channels.
        
        Args:
            channels: List of channels to index
            force: Force re-index
            
        Returns:
            Dict of channel_name -> messages indexed
        """
        results = {}
        for channel in channels:
            count = await self.index_channel(channel, force=force)
            results[channel.name] = count
        return results
    
    async def search(
        self,
        query: str,
        channel_id: Optional[str] = None,
        top_k: int = 5
    ):
        """
        Search indexed content.
        
        This is a convenience wrapper around vector_store.search().
        
        Args:
            query: Search query
            channel_id: Optional channel filter
            top_k: Number of results
            
        Returns:
            List of search results
        """
        return await self.vector_store.search(
            query=query,
            channel_id=channel_id,
            top_k=top_k
        )
    
    def get_indexed_channels(self) -> list[str]:
        """Get list of channel IDs that have been indexed."""
        return self.vector_store.get_channels()
    
    def get_stats(self) -> dict:
        """
        Get indexer statistics.
        
        Returns:
            Dict with indexing stats
        """
        return {
            "total_documents": self.vector_store.document_count(),
            "indexed_channels": len(self.get_indexed_channels()),
            "channel_stats": self.vector_store.get_channel_stats(),
            "last_indexed": {
                channel_id: last_time.isoformat()
                for channel_id, last_time in self._last_indexed.items()
            },
        }
