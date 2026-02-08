"""
=============================================================================
MoltBot Discord Assistant - Message Handlers
=============================================================================

Handles incoming messages and routes them to the agent.

Design Philosophy:
------------------
1. Filter out irrelevant messages early
2. Only respond to mentions (not all messages)
3. Provide typing indicator for responsive feel
4. Handle errors gracefully with user feedback

Educational Note:
-----------------
The handler acts as a bridge between Discord and the agent.
It translates Discord messages to agent queries and agent
responses back to Discord messages.

=============================================================================
"""

import logging
from typing import TYPE_CHECKING

import discord

if TYPE_CHECKING:
    from discord.ext.commands import Bot
    from src.agent.core import Agent


logger = logging.getLogger(__name__)


class MessageHandler:
    """
    Handles Discord message events.
    
    Educational Note:
    -----------------
    Message processing flow:
    
    ┌───────────────────────────────────────────────────────┐
    │                  Discord Message                       │
    │                        ↓                              │
    │  ┌─────────────────────────────────────────────────┐ │
    │  │           Filter (bots, no mention)             │ │
    │  └─────────────────────────────────────────────────┘ │
    │                        ↓ (if bot mentioned)           │
    │  ┌─────────────────────────────────────────────────┐ │
    │  │         Clean message (remove mention)          │ │
    │  └─────────────────────────────────────────────────┘ │
    │                        ↓                              │
    │  ┌─────────────────────────────────────────────────┐ │
    │  │           Show typing indicator                 │ │
    │  └─────────────────────────────────────────────────┘ │
    │                        ↓                              │
    │  ┌─────────────────────────────────────────────────┐ │
    │  │         Process with Agent                      │ │
    │  └─────────────────────────────────────────────────┘ │
    │                        ↓                              │
    │  ┌─────────────────────────────────────────────────┐ │
    │  │         Send response (split if > 2000)         │ │
    │  └─────────────────────────────────────────────────┘ │
    └───────────────────────────────────────────────────────┘
    
    Attributes:
        bot: Discord bot instance
        agent: Agent for processing messages
    """
    
    def __init__(self, bot: "Bot", agent: "Agent"):
        """
        Initialize the message handler.
        
        Args:
            bot: Discord bot instance
            agent: Agent instance
        """
        self.bot = bot
        self.agent = agent
        
        logger.debug("MessageHandler initialized")
    
    async def handle_message(self, message: discord.Message) -> None:
        """
        Handle an incoming message.
        
        Educational Note:
        -----------------
        We only respond if:
        1. The message mentions the bot (@BotName)
        2. The message is a DM to the bot
        
        This prevents the bot from responding to every message
        and cluttering channels.
        
        Args:
            message: Discord message to process
        """
        # Check if we should respond
        if not await self._should_respond(message):
            return
        
        # Clean the message content
        content = self._clean_message(message)
        
        if not content.strip():
            # Empty message after cleaning (just a mention)
            await message.reply("Hi! How can I help you?")
            return
        
        logger.info(f"Processing: {content[:50]}... from {message.author.display_name}")
        
        try:
            # Show typing indicator while processing
            async with message.channel.typing():
                # Process with agent
                response = await self.agent.process_message(
                    channel_id=str(message.channel.id),
                    user_message=content,
                    author_id=str(message.author.id),
                    author_name=message.author.display_name,
                )
            
            # Send response
            await self._send_response(message, response)
            
        except Exception as e:
            logger.exception(f"Error handling message: {e}")
            await message.reply(
                f"I encountered an error: {str(e)}\n"
                "Please try again or contact the bot administrator."
            )
    
    async def _should_respond(self, message: discord.Message) -> bool:
        """
        Determine if the bot should respond to this message.
        
        Educational Note:
        -----------------
        Respond if:
        - Bot is mentioned (@BotName message)
        - Message is a DM (direct message)
        - Message replies to one of our messages
        
        Args:
            message: Message to check
            
        Returns:
            True if should respond
        """
        # Direct message to bot
        if isinstance(message.channel, discord.DMChannel):
            return True
        
        # Bot is mentioned
        if self.bot.user in message.mentions:
            return True
        
        # Reply to bot's message
        if message.reference and message.reference.resolved:
            resolved = message.reference.resolved
            if hasattr(resolved, 'author') and resolved.author == self.bot.user:
                return True
        
        return False
    
    def _clean_message(self, message: discord.Message) -> str:
        """
        Clean the message content.
        
        Educational Note:
        -----------------
        We remove:
        - Bot mention (e.g., <@123456789>)
        - Extra whitespace
        
        But keep:
        - Channel mentions (needed for context)
        - Other user mentions
        
        Args:
            message: Message to clean
            
        Returns:
            Cleaned message content
        """
        content = message.content
        
        # Remove bot mention
        if self.bot.user:
            mention_patterns = [
                f"<@{self.bot.user.id}>",
                f"<@!{self.bot.user.id}>",
            ]
            for pattern in mention_patterns:
                content = content.replace(pattern, "")
        
        # Clean extra whitespace
        content = " ".join(content.split())
        
        return content.strip()
    
    async def _send_response(
        self,
        original_message: discord.Message,
        response: str
    ) -> None:
        """
        Send a response, handling Discord's message length limit.
        
        Educational Note:
        -----------------
        Discord has a 2000 character limit per message.
        If response is longer, we split it into multiple messages.
        
        Args:
            original_message: Message we're replying to
            response: Response content
        """
        MAX_LENGTH = 2000
        
        if len(response) <= MAX_LENGTH:
            await original_message.reply(response)
            return
        
        # Split response into chunks
        chunks = self._split_response(response, MAX_LENGTH)
        
        # Send first chunk as reply
        await original_message.reply(chunks[0])
        
        # Send remaining chunks as follow-ups
        for chunk in chunks[1:]:
            await original_message.channel.send(chunk)
    
    def _split_response(self, response: str, max_length: int) -> list[str]:
        """
        Split a long response into chunks.
        
        Educational Note:
        -----------------
        We try to split at natural boundaries:
        1. Paragraph breaks (double newline)
        2. Single newlines
        3. Sentence endings
        4. Word boundaries
        
        Args:
            response: Response to split
            max_length: Maximum chunk length
            
        Returns:
            List of chunks
        """
        if len(response) <= max_length:
            return [response]
        
        chunks = []
        remaining = response
        
        while remaining:
            if len(remaining) <= max_length:
                chunks.append(remaining)
                break
            
            # Find a good split point
            split_point = max_length
            
            # Try paragraph break
            paragraph_break = remaining.rfind("\n\n", 0, max_length)
            if paragraph_break > max_length // 2:
                split_point = paragraph_break + 2
            else:
                # Try single newline
                newline = remaining.rfind("\n", 0, max_length)
                if newline > max_length // 2:
                    split_point = newline + 1
                else:
                    # Try sentence ending
                    for ending in [". ", "! ", "? "]:
                        idx = remaining.rfind(ending, 0, max_length)
                        if idx > max_length // 2:
                            split_point = idx + len(ending)
                            break
                    else:
                        # Fall back to space
                        space = remaining.rfind(" ", 0, max_length)
                        if space > max_length // 2:
                            split_point = space + 1
            
            chunks.append(remaining[:split_point])
            remaining = remaining[split_point:].lstrip()
        
        return chunks
