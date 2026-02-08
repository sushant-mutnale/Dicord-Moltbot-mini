"""
=============================================================================
MoltBot Discord Assistant - Discord Package
=============================================================================

The Discord package handles the Discord.py bot integration:
- Bot setup and lifecycle
- Message handling
- Command processing
- Event routing

Educational Note:
-----------------
Discord.py is an async library. All event handlers and commands
are async functions that run in the event loop.

Note: Imports are lazy to avoid circular imports.
Import directly from submodules:
    from src.bot_discord.bot import MoltBot
    from src.bot_discord.handlers import MessageHandler

=============================================================================
"""

# Import directly from submodules
from src.bot_discord.bot import MoltBot
from src.bot_discord.handlers import MessageHandler

__all__ = [
    "MoltBot",
    "MessageHandler",
]
