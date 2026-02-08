"""
=============================================================================
MoltBot Discord Assistant - Tool Registry
=============================================================================

The tool registry is a central repository for all available tools.
It provides:
- Registration of tools with metadata
- Tool lookup by name
- OpenAI-compatible tool definitions

Design Philosophy:
------------------
1. Decorator-based registration for clean syntax
2. Automatic JSON schema generation for parameters
3. Type-safe tool definitions
4. Easy to add new tools

Educational Note:
-----------------
The registry pattern centralizes tool management. Each tool registers
itself with a name, description, and function. The agent can then
look up tools by name to execute them.

=============================================================================
"""

import logging
from typing import Callable, Any, Optional
from dataclasses import dataclass

from src.types import ToolDefinition, ToolFunction


logger = logging.getLogger(__name__)


class ToolRegistry:
    """
    Central registry for all MoltBot tools.
    
    Educational Note:
    -----------------
    Usage pattern:
    
    ```python
    registry = ToolRegistry()
    
    # Register a tool
    registry.register(
        name="greet",
        description="Greet a user",
        parameters={
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Name to greet"}
            },
            "required": ["name"]
        },
        function=greet_function
    )
    
    # Get a tool
    tool = registry.get_tool("greet")
    
    # Execute it
    result = await tool.function(name="Alice")
    ```
    
    Attributes:
        tools: Dict mapping tool names to ToolDefinition objects
    """
    
    def __init__(self):
        """Initialize an empty tool registry."""
        self.tools: dict[str, ToolDefinition] = {}
        logger.debug("ToolRegistry initialized")
    
    def register(
        self,
        name: str,
        description: str,
        parameters: dict,
        function: ToolFunction
    ) -> None:
        """
        Register a new tool.
        
        Args:
            name: Unique tool name (used by LLM to call it)
            description: What the tool does (helps LLM decide when to use)
            parameters: JSON Schema for parameters
            function: Async function to execute
        """
        if name in self.tools:
            logger.warning(f"Tool '{name}' already registered, overwriting")
        
        self.tools[name] = ToolDefinition(
            name=name,
            description=description,
            parameters=parameters,
            function=function,
        )
        
        logger.debug(f"Registered tool: {name}")
    
    def get_tool(self, name: str) -> Optional[ToolDefinition]:
        """
        Get a tool by name.
        
        Args:
            name: Tool name
            
        Returns:
            ToolDefinition if found, None otherwise
        """
        return self.tools.get(name)
    
    def get_all_tools(self) -> list[ToolDefinition]:
        """Get all registered tools."""
        return list(self.tools.values())
    
    def get_openai_tools(self) -> list[dict]:
        """
        Get all tools in OpenAI format.
        
        Returns:
            List of tool definitions for OpenAI API
        """
        return [tool.to_openai_format() for tool in self.tools.values()]
    
    def list_tool_names(self) -> list[str]:
        """Get list of all tool names."""
        return list(self.tools.keys())
    
    def remove_tool(self, name: str) -> bool:
        """
        Remove a tool from the registry.
        
        Returns:
            True if removed, False if not found
        """
        if name in self.tools:
            del self.tools[name]
            logger.debug(f"Removed tool: {name}")
            return True
        return False
    
    def clear(self) -> int:
        """
        Remove all tools.
        
        Returns:
            Number of tools removed
        """
        count = len(self.tools)
        self.tools.clear()
        return count


def tool(
    registry: ToolRegistry,
    name: str,
    description: str,
    parameters: dict
):
    """
    Decorator for registering tools.
    
    Educational Note:
    -----------------
    Decorators provide a clean way to register tools:
    
    ```python
    @tool(
        registry=my_registry,
        name="greet",
        description="Greet a user",
        parameters={"type": "object", ...}
    )
    async def greet_user(name: str):
        return f"Hello, {name}!"
    ```
    
    Args:
        registry: ToolRegistry to register with
        name: Tool name
        description: Tool description
        parameters: JSON Schema for parameters
    """
    def decorator(func: ToolFunction):
        registry.register(
            name=name,
            description=description,
            parameters=parameters,
            function=func,
        )
        return func
    return decorator
