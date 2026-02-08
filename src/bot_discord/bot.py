"""
=============================================================================
MoltBot Discord Assistant - Discord Bot
=============================================================================

The main Discord bot class that handles connection, events, and lifecycle.

Design Philosophy:
------------------
1. Clean separation between Discord and agent logic
2. Graceful startup and shutdown
3. Comprehensive event logging
4. Background task management (RAG indexing)

Educational Note:
-----------------
Discord.py's Bot class extends Client with commands support.
We use it even without commands because it provides useful
lifecycle management features.

=============================================================================
"""

import logging
from typing import TYPE_CHECKING

import discord
from discord.ext import commands, tasks

from src.config import Config
from src.bot_discord.handlers import MessageHandler
from src.tools.discord_tools import set_bot
from src.tools.scheduler import set_bot_for_scheduler

if TYPE_CHECKING:
    from src.agent.core import Agent
    from src.rag.indexer import ChannelIndexer


logger = logging.getLogger(__name__)


class MoltBot(commands.Bot):
    """
    The main Discord bot class for MoltBot.
    
    Educational Note:
    -----------------
    Key features:
    
    1. **Intents**: Discord requires declaring what events we want.
       We need:
       - message_content: To read message text
       - messages: To receive message events
       - guilds: To see server info
    
    2. **Events**: We handle:
       - on_ready: Bot connected
       - on_message: New messages
       - on_error: Error handling
    
    3. **Background Tasks**: We run:
       - RAG indexing (periodic re-index of channels)
    
    Attributes:
        config: Application configuration
        agent: Agent instance for processing messages
        channel_indexer: For RAG indexing
        message_handler: For processing messages
    """
    
    def __init__(
        self,
        config: Config,
        agent: "Agent",
        channel_indexer: "ChannelIndexer" = None  # Optional, None when RAG disabled
    ):
        """
        Initialize the bot.
        
        Args:
            config: Application config
            agent: Agent instance
            channel_indexer: ChannelIndexer instance
        """
        # Configure intents
        # Educational Note: Intents control what events Discord sends us
        intents = discord.Intents.default()
        intents.message_content = True  # REQUIRED: Read message text
        intents.messages = True         # Receive message events
        intents.guilds = True           # Server/guild information
        
        # Initialize the base Bot
        super().__init__(
            command_prefix=config.discord_command_prefix,
            intents=intents,
            help_command=None,  # We'll use the agent instead of built-in help
        )
        
        self.config = config
        self.agent = agent
        self.channel_indexer = channel_indexer
        
        # Create message handler
        self.message_handler = MessageHandler(
            bot=self,
            agent=agent,
        )
        
        logger.debug("MoltBot initialized")
    
    async def setup_hook(self) -> None:
        """
        Async setup performed when the bot starts.
        
        Educational Note:
        -----------------
        setup_hook is called after __init__ but before on_ready.
        It's the right place for:
        - Starting background tasks
        - Loading cogs (command modules)
        - Registering slash commands
        """
        # Set bot reference for tools
        set_bot(self)
        set_bot_for_scheduler(self)
        
        # Start background tasks (only if RAG is enabled)
        if self.channel_indexer:
            self.index_task.start()
        
        logger.info("Bot setup complete")
    
    async def on_ready(self) -> None:
        """
        Called when the bot is connected and ready.
        
        Educational Note:
        -----------------
        on_ready fires when:
        - Initial connection succeeds
        - After reconnecting from disconnection
        
        It may fire multiple times, so don't put one-time setup here.
        """
        logger.info("=" * 60)
        logger.info(f"MoltBot is ready!")
        logger.info(f"Logged in as: {self.user.name} ({self.user.id})")
        logger.info(f"Connected to {len(self.guilds)} guild(s)")
        
        for guild in self.guilds:
            logger.info(f"  - {guild.name} ({guild.id})")
        
        logger.info("=" * 60)
        
        # Set status
        await self.change_presence(
            activity=discord.Activity(
                type=discord.ActivityType.listening,
                name="for mentions"
            )
        )
    
    async def on_message(self, message: discord.Message) -> None:
        """
        Handle incoming messages.
        
        Educational Note:
        -----------------
        This is the main entry point for all messages.
        We delegate to MessageHandler for processing.
        
        Args:
            message: Discord message object
        """
        # Ignore messages from the bot itself
        if message.author == self.user:
            return
        
        # Process the message
        await self.message_handler.handle_message(message)
        
        # Also process commands (if any are registered)
        await self.process_commands(message)
    
    async def on_error(self, event: str, *args, **kwargs) -> None:
        """
        Handle errors in event handlers.
        
        Args:
            event: Name of the event that failed
            args: Event arguments
            kwargs: Event keyword arguments
        """
        logger.exception(f"Error in event {event}")
    
    async def on_guild_join(self, guild: discord.Guild) -> None:
        """
        Called when the bot joins a new server.
        
        Args:
            guild: The guild that was joined
        """
        logger.info(f"Joined new guild: {guild.name} ({guild.id})")
        
        # Index the new guild's channels (only if RAG enabled)
        if self.channel_indexer:
            text_channels = [c for c in guild.text_channels if c.permissions_for(guild.me).read_messages]
            if text_channels:
                logger.info(f"Indexing {len(text_channels)} channels from {guild.name}")
                await self.channel_indexer.index_multiple_channels(text_channels)
    
    async def on_guild_remove(self, guild: discord.Guild) -> None:
        """
        Called when the bot is removed from a server.
        
        Args:
            guild: The guild that was left
        """
        logger.info(f"Removed from guild: {guild.name} ({guild.id})")
    
    @tasks.loop(hours=6)
    async def index_task(self) -> None:
        """
        Background task to periodically re-index channels.
        
        Educational Note:
        -----------------
        This runs every 6 hours (configurable) to keep the RAG
        knowledge base up to date. It only indexes channels that
        haven't been indexed recently.
        """
        # Skip if RAG is disabled
        if not self.channel_indexer:
            return
        
        logger.info("Starting periodic channel indexing...")
        
        for guild in self.guilds:
            text_channels = [
                c for c in guild.text_channels
                if c.permissions_for(guild.me).read_messages
            ]
            
            if text_channels:
                results = await self.channel_indexer.index_multiple_channels(text_channels)
                indexed = sum(v for v in results.values())
                if indexed > 0:
                    logger.info(f"Indexed {indexed} messages from {guild.name}")
        
        logger.info("Periodic indexing complete")
    
    @index_task.before_loop
    async def before_index_task(self) -> None:
        """Wait for bot to be ready before starting index task."""
        await self.wait_until_ready()
    
    async def close(self) -> None:
        """
        Gracefully close the bot.
        
        Educational Note:
        -----------------
        Called during shutdown. We:
        1. Stop background tasks
        2. Save any pending state
        3. Close the Discord connection
        """
        logger.info("Shutting down MoltBot...")
        
        # Stop background tasks
        if self.channel_indexer:
            self.index_task.cancel()
        
        # Call parent close
        await super().close()
        
        logger.info("MoltBot shutdown complete")
