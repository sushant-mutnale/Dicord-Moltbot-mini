"""
=============================================================================
MoltBot Discord Assistant - Type Definitions
=============================================================================

This module contains all the type definitions (dataclasses) used throughout
MoltBot. Having types in one place makes it easier to understand the data
structures and maintain consistency.

Educational Note:
-----------------
Using dataclasses for types provides:
1. Clear documentation of what data each structure holds
2. Type hints for IDE autocompletion and error checking
3. Automatic __init__, __repr__, __eq__ methods
4. Easy conversion to/from dictionaries

=============================================================================
"""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Callable, Coroutine, Optional


# =============================================================================
# Message Types
# =============================================================================

@dataclass
class Message:
    """
    Represents a message in a conversation.
    
    This is used for:
    - Short-term memory (conversation history)
    - RAG document content
    - Discord message representation
    """
    role: str  # "user", "assistant", or "system"
    content: str
    timestamp: datetime = field(default_factory=datetime.now)
    
    # Optional metadata
    author_id: Optional[str] = None
    author_name: Optional[str] = None
    channel_id: Optional[str] = None
    channel_name: Optional[str] = None
    message_id: Optional[str] = None
    
    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "role": self.role,
            "content": self.content,
            "timestamp": self.timestamp.isoformat(),
            "author_id": self.author_id,
            "author_name": self.author_name,
            "channel_id": self.channel_id,
            "channel_name": self.channel_name,
            "message_id": self.message_id,
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "Message":
        """Create from dictionary."""
        data = data.copy()
        if isinstance(data.get("timestamp"), str):
            data["timestamp"] = datetime.fromisoformat(data["timestamp"])
        return cls(**data)
    
    def to_openai_format(self) -> dict:
        """
        Convert to OpenAI chat format.
        
        Educational Note:
        -----------------
        OpenAI's chat API expects messages in a specific format:
        {"role": "user|assistant|system", "content": "..."}
        
        This method ensures our messages work with OpenAI.
        """
        return {"role": self.role, "content": self.content}


# =============================================================================
# Tool Types
# =============================================================================

# Type alias for async tool functions
ToolFunction = Callable[..., Coroutine[Any, Any, Any]]


@dataclass
class ToolDefinition:
    """
    Defines a tool that the agent can use.
    
    Educational Note:
    -----------------
    This structure mirrors OpenAI's function calling format.
    The LLM uses the name and description to decide when to call the tool,
    and the parameters schema to understand what arguments to provide.
    """
    name: str
    description: str
    parameters: dict  # JSON Schema format
    function: ToolFunction
    
    def to_openai_format(self) -> dict:
        """
        Convert to OpenAI function format.
        
        This is what we send to the API so the LLM knows about the tool.
        """
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": self.parameters,
            }
        }


@dataclass
class ToolCall:
    """
    Represents the LLM's request to call a tool.
    
    When the LLM decides to use a tool, it returns a ToolCall.
    We then execute the tool and provide the result back to the LLM.
    """
    id: str  # Unique ID for this call (from OpenAI)
    name: str  # Tool name to call
    arguments: dict  # Arguments to pass to the tool
    
    @classmethod
    def from_openai_format(cls, tool_call: Any) -> "ToolCall":
        """Parse an OpenAI tool call response."""
        import json
        return cls(
            id=tool_call.id,
            name=tool_call.function.name,
            arguments=json.loads(tool_call.function.arguments),
        )


@dataclass
class ToolResult:
    """
    The result of executing a tool.
    
    Educational Note:
    -----------------
    We include both success/error states and the original call ID.
    The ID is needed to match results with calls when sending back to OpenAI.
    """
    call_id: str  # Matches ToolCall.id
    success: bool
    result: Any  # The actual return value
    error: Optional[str] = None  # Error message if failed
    
    def to_openai_format(self) -> dict:
        """Convert to OpenAI tool result format."""
        content = str(self.result) if self.success else f"Error: {self.error}"
        return {
            "role": "tool",
            "tool_call_id": self.call_id,
            "content": content,
        }


# =============================================================================
# Memory Types
# =============================================================================

class MemoryLayer(Enum):
    """
    The different layers of the memory system.
    
    Educational Note:
    -----------------
    This enum helps us track where memories come from when assembling context.
    Different layers have different priorities and lifespans.
    """
    SHORT_TERM = "short_term"      # Current conversation
    WORKING = "working"            # Session notes (ephemeral)
    LONG_TERM = "long_term"        # MEMORY.md (curated)
    DAILY = "daily"                # Daily logs (raw)
    PROFILE = "profile"            # USER.md, SOUL.md, TOOLS.md


@dataclass
class MemoryEntry:
    """
    A single memory entry with metadata.
    
    Used when searching across memory layers.
    """
    content: str
    layer: MemoryLayer
    timestamp: datetime = field(default_factory=datetime.now)
    relevance_score: float = 0.0  # Set during search
    source_file: Optional[str] = None  # Which file this came from
    
    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "content": self.content,
            "layer": self.layer.value,
            "timestamp": self.timestamp.isoformat(),
            "relevance_score": self.relevance_score,
            "source_file": self.source_file,
        }


# =============================================================================
# RAG Types
# =============================================================================

@dataclass
class RAGDocument:
    """
    A document in the RAG vector store.
    
    Educational Note:
    -----------------
    Each document has:
    - content: The actual text
    - embedding: Vector representation for similarity search
    - metadata: Additional info for filtering and context
    """
    id: str
    content: str
    embedding: list[float] = field(default_factory=list)
    
    # Metadata for filtering and context
    channel_id: Optional[str] = None
    channel_name: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.now)
    author_name: Optional[str] = None
    
    def to_dict(self) -> dict:
        """Convert to dictionary for storage."""
        return {
            "id": self.id,
            "content": self.content,
            "embedding": self.embedding,
            "channel_id": self.channel_id,
            "channel_name": self.channel_name,
            "timestamp": self.timestamp.isoformat(),
            "author_name": self.author_name,
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "RAGDocument":
        """Create from dictionary."""
        data = data.copy()
        if isinstance(data.get("timestamp"), str):
            data["timestamp"] = datetime.fromisoformat(data["timestamp"])
        return cls(**data)


@dataclass
class RAGSearchResult:
    """
    A search result from the RAG system.
    
    Includes the document and its similarity score.
    """
    document: RAGDocument
    similarity_score: float
    
    def to_context_string(self) -> str:
        """Format as a string for LLM context."""
        return (
            f"[{self.document.channel_name or 'Unknown Channel'}] "
            f"{self.document.author_name or 'Unknown'}: "
            f"{self.document.content}"
        )


# =============================================================================
# Agent Types
# =============================================================================

@dataclass
class AgentContext:
    """
    The assembled context for an agent interaction.
    
    Educational Note:
    -----------------
    This is what we build before calling the LLM. It combines:
    - System prompt (personality, instructions)
    - Memory context (relevant memories)
    - RAG context (relevant channel history)
    - Conversation history (recent messages)
    - Available tools
    """
    system_prompt: str
    memory_context: list[MemoryEntry] = field(default_factory=list)
    rag_context: list[RAGSearchResult] = field(default_factory=list)
    conversation_history: list[Message] = field(default_factory=list)
    available_tools: list[ToolDefinition] = field(default_factory=list)
    
    def to_openai_messages(self) -> list[dict]:
        """
        Convert to OpenAI chat messages format.
        
        Educational Note:
        -----------------
        We carefully structure messages to give the LLM the right context:
        1. System message with personality and instructions
        2. Memory context as a system message (if any)
        3. RAG context as a system message (if any)
        4. Conversation history
        """
        messages = []
        
        # System prompt
        messages.append({"role": "system", "content": self.system_prompt})
        
        # Memory context
        if self.memory_context:
            memory_str = "\n".join([
                f"- {entry.content}" for entry in self.memory_context
            ])
            messages.append({
                "role": "system",
                "content": f"Relevant memories:\n{memory_str}"
            })
        
        # RAG context
        if self.rag_context:
            rag_str = "\n".join([
                result.to_context_string() for result in self.rag_context
            ])
            messages.append({
                "role": "system",
                "content": f"Relevant channel history:\n{rag_str}"
            })
        
        # Conversation history
        for message in self.conversation_history:
            messages.append(message.to_openai_format())
        
        return messages


# =============================================================================
# Scheduling Types
# =============================================================================

class ScheduleType(Enum):
    """Types of scheduled tasks."""
    REMINDER = "reminder"              # One-time reminder
    SCHEDULED_MESSAGE = "scheduled"    # One-time scheduled message
    RECURRING = "recurring"            # Recurring message


@dataclass
class ScheduledTask:
    """
    A scheduled task (reminder, message, etc.)
    """
    id: str
    type: ScheduleType
    channel_id: str
    content: str
    scheduled_time: datetime
    
    # For recurring tasks
    cron_expression: Optional[str] = None  # e.g., "0 10 * * *" for 10am daily
    
    # Metadata
    created_by: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> dict:
        """Convert to dictionary for storage."""
        return {
            "id": self.id,
            "type": self.type.value,
            "channel_id": self.channel_id,
            "content": self.content,
            "scheduled_time": self.scheduled_time.isoformat(),
            "cron_expression": self.cron_expression,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat(),
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> "ScheduledTask":
        """Create from dictionary."""
        data = data.copy()
        data["type"] = ScheduleType(data["type"])
        if isinstance(data.get("scheduled_time"), str):
            data["scheduled_time"] = datetime.fromisoformat(data["scheduled_time"])
        if isinstance(data.get("created_at"), str):
            data["created_at"] = datetime.fromisoformat(data["created_at"])
        return cls(**data)
