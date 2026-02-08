"""
=============================================================================
MoltBot Discord Assistant - Configuration Management
=============================================================================

This module handles all configuration for MoltBot. Configuration is loaded
from environment variables (typically set in a .env file).

Design Philosophy:
------------------
1. All configuration in one place for easy discovery
2. Sensible defaults so the bot works with minimal setup
3. Clear documentation of each setting
4. Validation to catch errors early

Usage:
    from src.config import Config
    
    config = Config.from_environment()
    print(config.discord_bot_token)

=============================================================================
"""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv


# Load .env file from project root
# find_dotenv() searches up the directory tree for .env
load_dotenv()


@dataclass
class Config:
    """
    Central configuration for all MoltBot systems.
    
    Educational Note:
    -----------------
    We use a dataclass for configuration because:
    1. Automatic __init__, __repr__, and __eq__ methods
    2. Type hints for IDE support and documentation
    3. Immutable-ish design (though not strictly enforced)
    4. Easy to serialize/deserialize if needed
    
    Attributes are grouped by subsystem for clarity.
    """
    
    # -------------------------------------------------------------------------
    # Discord Configuration
    # -------------------------------------------------------------------------
    discord_bot_token: str = ""
    discord_command_prefix: str = "!"
    
    # -------------------------------------------------------------------------
    # LLM Provider Configuration (OpenRouter / OpenAI compatible)
    # -------------------------------------------------------------------------
    # Supports OpenRouter (recommended for free/cheap models) or OpenAI directly
    # OpenRouter API: https://openrouter.ai/api/v1
    # OpenAI API: https://api.openai.com/v1
    openai_api_key: str = ""
    openai_api_base: str = "https://openrouter.ai/api/v1"  # OpenRouter by default
    openai_chat_model: str = "deepseek/deepseek-r1-0528:free"  # Free model
    openai_embedding_model: str = "text-embedding-3-small"
    
    # -------------------------------------------------------------------------
    # GitHub Configuration (MCP)
    # -------------------------------------------------------------------------
    github_token: str = ""
    github_default_repo: str = ""
    
    # -------------------------------------------------------------------------
    # Notion Configuration (MCP)
    # -------------------------------------------------------------------------
    notion_token: str = ""
    notion_default_parent_page_id: str = ""
    
    # -------------------------------------------------------------------------
    # RAG Configuration
    # -------------------------------------------------------------------------
    rag_messages_to_index: int = 200
    rag_index_frequency_hours: int = 6
    rag_top_k: int = 5
    
    # -------------------------------------------------------------------------
    # Memory Configuration
    # -------------------------------------------------------------------------
    memory_dir: Path = field(default_factory=lambda: Path("memory"))
    max_conversation_history: int = 20
    
    # -------------------------------------------------------------------------
    # Data Directories
    # -------------------------------------------------------------------------
    vectorstore_dir: Path = field(default_factory=lambda: Path("data/vectorstore"))
    data_dir: Path = field(default_factory=lambda: Path("data"))
    
    # -------------------------------------------------------------------------
    # Logging
    # -------------------------------------------------------------------------
    log_level: str = "INFO"
    
    @classmethod
    def from_environment(cls) -> "Config":
        """
        Create a Config instance from environment variables.
        
        Educational Note:
        -----------------
        This is the Factory Pattern - a class method that creates and returns
        an instance of the class. It encapsulates the logic for loading
        configuration from the environment.
        
        We use os.getenv() with defaults so the bot can start even if
        some optional settings are missing.
        
        Returns:
            Configured Config instance
        """
        # Get project root (where main.py is located)
        project_root = Path(__file__).parent.parent
        
        return cls(
            # Discord
            discord_bot_token=os.getenv("DISCORD_BOT_TOKEN", ""),
            discord_command_prefix=os.getenv("DISCORD_COMMAND_PREFIX", "!"),
            
            # LLM Provider (OpenRouter / OpenAI)
            openai_api_key=os.getenv("OPENAI_API_KEY", ""),
            openai_api_base=os.getenv("OPENAI_API_BASE", "https://openrouter.ai/api/v1"),
            openai_chat_model=os.getenv("OPENAI_CHAT_MODEL", "deepseek/deepseek-r1-0528:free"),
            openai_embedding_model=os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"),
            
            # GitHub
            github_token=os.getenv("GITHUB_TOKEN", ""),
            github_default_repo=os.getenv("GITHUB_DEFAULT_REPO", ""),
            
            # Notion
            notion_token=os.getenv("NOTION_TOKEN", ""),
            notion_default_parent_page_id=os.getenv("NOTION_DEFAULT_PARENT_PAGE_ID", ""),
            
            # RAG
            rag_messages_to_index=int(os.getenv("RAG_MESSAGES_TO_INDEX", "200")),
            rag_index_frequency_hours=int(os.getenv("RAG_INDEX_FREQUENCY_HOURS", "6")),
            rag_top_k=int(os.getenv("RAG_TOP_K", "5")),
            
            # Memory
            memory_dir=project_root / os.getenv("MEMORY_DIR", "memory"),
            max_conversation_history=int(os.getenv("MAX_CONVERSATION_HISTORY", "20")),
            
            # Data directories
            vectorstore_dir=project_root / "data" / "vectorstore",
            data_dir=project_root / "data",
            
            # Logging
            log_level=os.getenv("LOG_LEVEL", "INFO"),
        )
    
    def validate(self) -> list[str]:
        """
        Validate configuration and return list of errors.
        
        Educational Note:
        -----------------
        Rather than raising exceptions immediately, we collect all errors.
        This gives the user a complete picture of what's wrong rather than
        fixing issues one at a time.
        
        Returns:
            List of error messages (empty if valid)
        """
        errors = []
        
        # Required for bot to function
        if not self.discord_bot_token:
            errors.append("DISCORD_BOT_TOKEN is required")
        
        if not self.openai_api_key:
            errors.append("OPENAI_API_KEY is required")
        
        # Optional but warn if using features that need them
        # (We don't error here, just log warnings at startup)
        
        return errors
    
    def ensure_directories(self) -> None:
        """
        Create required directories if they don't exist.
        
        Educational Note:
        -----------------
        We create directories at startup rather than on-demand because:
        1. Fail-fast: Catch permission issues early
        2. Predictability: Directories always exist when accessed
        3. Clarity: All directory creation in one place
        """
        directories = [
            self.memory_dir,
            self.memory_dir / "daily",
            self.vectorstore_dir,
            self.data_dir,
        ]
        
        for directory in directories:
            directory.mkdir(parents=True, exist_ok=True)
