"""
=============================================================================
MoltBot Discord Assistant - Agent Package
=============================================================================

The agent is the "brain" of MoltBot. It:
1. Receives user messages
2. Assembles context from memory and RAG
3. Decides which tools to use
4. Calls the LLM to generate responses

Educational Note:
-----------------
This is an "agentic" system - the LLM doesn't just generate text, it can
take actions through tools. The agent orchestrates the conversation between
the user, the LLM, and the tools.

=============================================================================
"""

from src.agent.core import Agent
from src.agent.context import ContextAssembler

__all__ = [
    "Agent",
    "ContextAssembler",
]
