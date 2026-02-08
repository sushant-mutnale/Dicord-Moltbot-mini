"""
=============================================================================
MoltBot Discord Assistant - Discord Tools
=============================================================================

Tools for interacting with Discord channels and messages.

Available tools:
- get_channel_messages: Retrieve messages from a channel
- summarize_channel: Summarize recent channel activity
- send_message: Send a message to a channel
- draft_reply: Draft a reply based on context

Educational Note:
-----------------
These tools let the agent interact with Discord programmatically.
The agent can decide to use these tools based on user requests like
"summarize what happened in #general today".

=============================================================================
"""

import logging
from datetime import datetime, timedelta
from typing import Optional, TYPE_CHECKING

from src.tools.registry import ToolRegistry

if TYPE_CHECKING:
    import discord


logger = logging.getLogger(__name__)


# Global reference to bot for tool access
# Set during bot initialization
_bot: Optional["discord.Client"] = None


def set_bot(bot: "discord.Client") -> None:
    """Set the bot reference for tool access."""
    global _bot
    _bot = bot


def register_discord_tools(registry: ToolRegistry) -> None:
    """
    Register all Discord tools with the registry.
    
    Educational Note:
    -----------------
    We register tools programmatically rather than with decorators
    because we need to capture the bot reference at registration time.
    
    Args:
        registry: ToolRegistry to register with
    """
    
    # -------------------------------------------------------------------------
    # Tool: get_channel_messages
    # -------------------------------------------------------------------------
    async def get_channel_messages(
        channel_id: str,
        limit: int = 50,
        hours_back: int = 24
    ) -> str:
        """
        Retrieve messages from a Discord channel.
        
        Args:
            channel_id: Discord channel ID
            limit: Maximum messages to retrieve
            hours_back: How many hours back to look
            
        Returns:
            Formatted string of messages
        """
        if not _bot:
            return "Error: Discord bot not initialized"
        
        try:
            channel = _bot.get_channel(int(channel_id))
            if not channel:
                return f"Error: Channel {channel_id} not found"
            
            # Calculate time threshold
            after_time = datetime.utcnow() - timedelta(hours=hours_back)
            
            # Fetch messages
            messages = []
            async for message in channel.history(limit=limit, after=after_time):
                if not message.author.bot:  # Skip bot messages
                    messages.append({
                        "author": message.author.display_name,
                        "content": message.content,
                        "timestamp": message.created_at.strftime("%H:%M"),
                    })
            
            # Reverse to chronological order
            messages.reverse()
            
            if not messages:
                return f"No messages found in the last {hours_back} hours."
            
            # Format output
            output_lines = []
            for msg in messages:
                output_lines.append(
                    f"[{msg['timestamp']}] {msg['author']}: {msg['content']}"
                )
            
            return "\n".join(output_lines)
            
        except Exception as e:
            logger.error(f"Error getting messages: {e}")
            return f"Error retrieving messages: {str(e)}"
    
    registry.register(
        name="get_channel_messages",
        description="Retrieve recent messages from a Discord channel. Use this when asked to look at or summarize channel activity.",
        parameters={
            "type": "object",
            "properties": {
                "channel_id": {
                    "type": "string",
                    "description": "The Discord channel ID to retrieve messages from"
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of messages to retrieve (default 50)",
                    "default": 50
                },
                "hours_back": {
                    "type": "integer",
                    "description": "How many hours back to look for messages (default 24)",
                    "default": 24
                }
            },
            "required": ["channel_id"]
        },
        function=get_channel_messages
    )
    
    # -------------------------------------------------------------------------
    # Tool: send_message
    # -------------------------------------------------------------------------
    async def send_message(
        channel_id: str,
        content: str
    ) -> str:
        """
        Send a message to a Discord channel.
        
        Args:
            channel_id: Discord channel ID
            content: Message content to send
            
        Returns:
            Confirmation or error message
        """
        if not _bot:
            return "Error: Discord bot not initialized"
        
        try:
            channel = _bot.get_channel(int(channel_id))
            if not channel:
                return f"Error: Channel {channel_id} not found"
            
            await channel.send(content)
            return f"Message sent successfully to channel {channel_id}"
            
        except Exception as e:
            logger.error(f"Error sending message: {e}")
            return f"Error sending message: {str(e)}"
    
    registry.register(
        name="send_message",
        description="Send a message to a Discord channel. Use this when asked to send or post a message.",
        parameters={
            "type": "object",
            "properties": {
                "channel_id": {
                    "type": "string",
                    "description": "The Discord channel ID to send the message to"
                },
                "content": {
                    "type": "string",
                    "description": "The message content to send"
                }
            },
            "required": ["channel_id", "content"]
        },
        function=send_message
    )
    
    # -------------------------------------------------------------------------
    # Tool: get_channel_by_name
    # -------------------------------------------------------------------------
    async def get_channel_by_name(channel_name: str) -> str:
        """
        Find a channel by name and return its ID.
        
        Args:
            channel_name: Name of the channel (without #)
            
        Returns:
            Channel ID or error message
        """
        if not _bot:
            return "Error: Discord bot not initialized"
        
        try:
            # Search through all guilds
            for guild in _bot.guilds:
                for channel in guild.text_channels:
                    if channel.name.lower() == channel_name.lower():
                        return f"Channel found: {channel.name} (ID: {channel.id})"
            
            return f"Channel '{channel_name}' not found in any guild"
            
        except Exception as e:
            logger.error(f"Error finding channel: {e}")
            return f"Error: {str(e)}"
    
    registry.register(
        name="get_channel_by_name",
        description="Find a Discord channel by its name and get its ID. Useful when user refers to channel by name instead of ID.",
        parameters={
            "type": "object",
            "properties": {
                "channel_name": {
                    "type": "string",
                    "description": "Name of the channel to find (without the # symbol)"
                }
            },
            "required": ["channel_name"]
        },
        function=get_channel_by_name
    )
    
    # -------------------------------------------------------------------------
    # Tool: list_channels
    # -------------------------------------------------------------------------
    async def list_channels() -> str:
        """
        List all available text channels.
        
        Returns:
            Formatted list of channels
        """
        if not _bot:
            return "Error: Discord bot not initialized"
        
        try:
            channels = []
            for guild in _bot.guilds:
                for channel in guild.text_channels:
                    channels.append(f"- #{channel.name} (ID: {channel.id}) in {guild.name}")
            
            if not channels:
                return "No text channels found"
            
            return "Available channels:\n" + "\n".join(channels)
            
        except Exception as e:
            logger.error(f"Error listing channels: {e}")
            return f"Error: {str(e)}"
    
    registry.register(
        name="list_channels",
        description="List all text channels the bot has access to. Useful to see available channels.",
        parameters={
            "type": "object",
            "properties": {}
        },
        function=list_channels
    )
    
    logger.info("Registered Discord tools")
