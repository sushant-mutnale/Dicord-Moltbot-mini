"""
=============================================================================
MoltBot Discord Assistant - Tools Package
=============================================================================

Tools are the actions MoltBot can take. Each tool is a function that the
LLM can decide to call based on the user's request.

Available tools:
- Discord tools: Channel operations, messaging
- Scheduler: Reminders, scheduled messages, recurring messages
- GitHub MCP: Create issues, search code
- Notion MCP: Create pages, append content

Educational Note:
-----------------
In the "function calling" paradigm, we:
1. Define tools with names, descriptions, and parameter schemas
2. Tell the LLM what tools are available
3. LLM decides which tool to call and with what arguments
4. We execute the tool and return results to the LLM

This package provides the tool definitions and implementations.

=============================================================================
"""

from src.tools.registry import ToolRegistry

__all__ = [
    "ToolRegistry",
]
