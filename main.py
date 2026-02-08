"""
=============================================================================
MoltBot Discord Assistant - Main Entry Point
=============================================================================

This is the main entry point for MoltBot. It initializes all systems and
starts the Discord bot.

Architecture Overview:
    1. Load configuration from environment
    2. Initialize memory system (multi-layer)
    3. Initialize RAG system (vector store + indexer)
    4. Initialize tool registry (Discord, GitHub, Notion, Scheduler)
    5. Create agent with all dependencies
    6. Start Discord bot and connect

Usage:
    python main.py

=============================================================================
"""

import asyncio
import logging
import signal
import sys
from pathlib import Path

# Add src to path for imports
sys.path.insert(0, str(Path(__file__).parent / "src"))

from src.config import Config
from src.bot_discord.bot import MoltBot
from src.agent.core import Agent
from src.memory.manager import MemoryManager
from src.rag.vectorstore import VectorStore
from src.rag.indexer import ChannelIndexer
from src.tools.registry import ToolRegistry


# =============================================================================
# Logging Setup
# =============================================================================

def setup_logging(log_level: str) -> logging.Logger:
    """
    Configure logging for the entire application.
    
    Educational Note:
    -----------------
    We use a structured logging format that includes:
    - Timestamp for debugging timing issues
    - Logger name to identify which component logged
    - Level to filter by severity
    - Message for the actual log content
    
    Args:
        log_level: String log level (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        
    Returns:
        Configured root logger
    """
    logging.basicConfig(
        level=getattr(logging, log_level.upper(), logging.INFO),
        format="%(asctime)s | %(name)-20s | %(levelname)-8s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.StreamHandler(sys.stdout),
        ]
    )
    
    # Reduce noise from libraries
    logging.getLogger("discord").setLevel(logging.WARNING)
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("openai").setLevel(logging.WARNING)
    
    return logging.getLogger("moltbot")


# =============================================================================
# Application Initialization
# =============================================================================

async def initialize_systems(config: Config, logger: logging.Logger) -> dict:
    """
    Initialize all MoltBot subsystems in the correct order.
    
    Educational Note:
    -----------------
    The initialization order matters because of dependencies:
    1. Memory first (no dependencies)
    2. RAG second (no dependencies, but may use memory for context)
    3. Tools third (may need memory and RAG)
    4. Agent last (depends on all above)
    
    Args:
        config: Application configuration
        logger: Logger instance
        
    Returns:
        Dictionary containing all initialized systems
    """
    logger.info("=" * 60)
    logger.info("Initializing MoltBot Systems")
    logger.info("=" * 60)
    
    # -------------------------------------------------------------------------
    # Step 1: Memory System
    # -------------------------------------------------------------------------
    logger.info("[1/4] Initializing Memory System...")
    memory_manager = MemoryManager(
        memory_dir=config.memory_dir,
        max_conversation_history=config.max_conversation_history
    )
    await memory_manager.initialize()
    logger.info("       Memory system ready")
    
    # -------------------------------------------------------------------------
    # Step 2: RAG System (Local Embeddings with SentenceTransformers + FAISS)
    # -------------------------------------------------------------------------
    # Using local embeddings - no API calls needed, model loaded once!
    logger.info("[2/4] Initializing RAG System (Local)...")
    
    from src.rag.embeddings import EmbeddingGenerator
    
    try:
        # Initialize embedding generator (loads model once)
        embedding_generator = EmbeddingGenerator(
            model_name="all-MiniLM-L6-v2"  # Fast, good quality, ~90MB
        )
        await embedding_generator.initialize()
        
        # Initialize vector store with local embeddings
        vector_store = VectorStore(
            storage_dir=config.vectorstore_dir,
            embedding_generator=embedding_generator
        )
        await vector_store.initialize()
        
        # Initialize channel indexer
        channel_indexer = ChannelIndexer(
            vector_store=vector_store,
            messages_to_index=config.rag_messages_to_index,
            index_frequency_hours=config.rag_index_frequency_hours
        )
        logger.info("       RAG system ready (local embeddings)")
        
    except Exception as e:
        logger.warning(f"       RAG initialization failed: {e}")
        logger.warning("       Bot will work without RAG features")
        vector_store = None
        channel_indexer = None
    
    # -------------------------------------------------------------------------
    # Step 3: Tool Registry
    # -------------------------------------------------------------------------
    logger.info("[3/4] Initializing Tool Registry...")
    tool_registry = ToolRegistry()
    
    # Register all tools (imports done here to avoid circular dependencies)
    from src.tools.discord_tools import register_discord_tools
    from src.tools.scheduler import register_scheduler_tools
    from src.tools.github_mcp import register_github_tools
    from src.tools.notion_mcp import register_notion_tools
    
    register_discord_tools(tool_registry)
    register_scheduler_tools(tool_registry, config)
    register_github_tools(tool_registry, config)
    register_notion_tools(tool_registry, config)
    
    logger.info(f"       Registered {len(tool_registry.tools)} tools")
    
    # -------------------------------------------------------------------------
    # Step 4: Agent
    # -------------------------------------------------------------------------
    logger.info("[4/4] Initializing Agent...")
    agent = Agent(
        config=config,
        memory_manager=memory_manager,
        vector_store=vector_store,
        tool_registry=tool_registry
    )
    logger.info("       Agent ready")
    
    logger.info("=" * 60)
    logger.info("All systems initialized successfully!")
    logger.info("=" * 60)
    
    return {
        "memory_manager": memory_manager,
        "vector_store": vector_store,
        "channel_indexer": channel_indexer,
        "tool_registry": tool_registry,
        "agent": agent
    }


# =============================================================================
# Graceful Shutdown
# =============================================================================

async def shutdown(bot: MoltBot, systems: dict, logger: logging.Logger):
    """
    Gracefully shutdown all systems.
    
    Educational Note:
    -----------------
    Graceful shutdown is important because:
    1. It allows pending operations to complete
    2. It saves state that might be lost otherwise
    3. It closes connections properly to avoid resource leaks
    
    Args:
        bot: The Discord bot instance
        systems: Dictionary of initialized systems
        logger: Logger instance
    """
    logger.info("Initiating graceful shutdown...")
    
    # Save any pending memory
    if "memory_manager" in systems:
        await systems["memory_manager"].save_all()
        logger.info("Memory saved")
    
    # Close the bot connection
    if bot and not bot.is_closed():
        await bot.close()
        logger.info("Discord connection closed")
    
    logger.info("Shutdown complete")


# =============================================================================
# Main Entry Point
# =============================================================================

async def main():
    """
    Main async entry point for MoltBot.
    
    Educational Note:
    -----------------
    We use async/await throughout because Discord.py is async.
    This allows the bot to handle multiple events concurrently
    without blocking.
    """
    # Load configuration
    config = Config.from_environment()
    
    # Setup logging
    logger = setup_logging(config.log_level)
    logger.info("MoltBot Discord Assistant Starting...")
    
    # Validate required configuration
    if not config.discord_bot_token:
        logger.error("DISCORD_BOT_TOKEN is required. Set it in your .env file.")
        sys.exit(1)
    
    if not config.openai_api_key:
        logger.error("OPENAI_API_KEY is required. Set it in your .env file.")
        sys.exit(1)
    
    # Initialize all systems
    systems = await initialize_systems(config, logger)
    
    # Create the Discord bot
    bot = MoltBot(
        config=config,
        agent=systems["agent"],
        channel_indexer=systems["channel_indexer"]
    )
    
    # Setup signal handlers for graceful shutdown
    # Note: This works differently on Windows vs Unix
    def signal_handler():
        logger.info("Received shutdown signal")
        asyncio.create_task(shutdown(bot, systems, logger))
    
    # Try to setup signal handlers (may not work on all platforms)
    try:
        loop = asyncio.get_event_loop()
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, signal_handler)
    except NotImplementedError:
        # Windows doesn't support add_signal_handler
        logger.debug("Signal handlers not supported on this platform")
    
    # Start the bot
    try:
        logger.info("Connecting to Discord...")
        await bot.start(config.discord_bot_token)
    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt")
    except Exception as e:
        logger.exception(f"Fatal error: {e}")
    finally:
        await shutdown(bot, systems, logger)


if __name__ == "__main__":
    # Run the async main function
    # asyncio.run() handles creating and closing the event loop
    asyncio.run(main())
