"""
=============================================================================
MoltBot Discord Assistant - Source Package
=============================================================================

This package contains all MoltBot source code, organized by responsibility:

    src/
    ├── config.py      - Configuration management
    ├── types.py       - Type definitions (dataclasses)
    │
    ├── agent/         - Agent orchestration (brain of the bot)
    ├── memory/        - Multi-layer memory system
    ├── rag/           - RAG (Retrieval-Augmented Generation) system
    ├── tools/         - Tool implementations (Discord, GitHub, Notion, etc.)
    └── discord/       - Discord bot integration

Educational Note:
-----------------
Each subpackage is designed to be relatively independent. This makes it
easier to understand, test, and modify individual components without
affecting others.

=============================================================================
"""

__version__ = "1.0.0"
__author__ = "MoltBot Team"
