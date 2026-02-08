"""
=============================================================================
MoltBot Discord Assistant - Agent Core
=============================================================================

The Agent is the orchestrator of MoltBot. It ties together:
- Context assembly (memory + RAG)
- LLM calls (OpenAI)
- Tool execution
- Conversation management

Design Philosophy:
------------------
1. Single entry point for message processing
2. Agentic loop: ask LLM -> execute tools -> repeat until done
3. Graceful error handling
4. Logging for debugging

Educational Note:
-----------------
This implements the "ReAct" pattern (Reasoning + Acting):
1. LLM reasons about what to do
2. LLM decides to use a tool (action) or respond
3. Tool results are fed back to LLM
4. Repeat until LLM provides final answer

=============================================================================
"""

import json
import logging
from datetime import datetime
from typing import Optional

import openai

from src.config import Config
from src.types import Message, ToolCall, ToolResult, AgentContext
from src.memory.manager import MemoryManager
from src.rag.vectorstore import VectorStore
from src.tools.registry import ToolRegistry
from src.agent.context import ContextAssembler


logger = logging.getLogger(__name__)


class Agent:
    """
    The brain of MoltBot - orchestrates all AI interactions.
    
    Educational Note:
    -----------------
    The agent implements an "agentic loop":
    
    ┌──────────────────────────────────────────────────────────┐
    │                                                          │
    │   User Message                                          │
    │        ↓                                                │
    │   ┌─────────────────┐                                   │
    │   │ Assemble Context│ ← Memory + RAG + History          │
    │   └────────┬────────┘                                   │
    │            ↓                                            │
    │   ┌─────────────────┐                                   │
    │   │    Call LLM     │ ← With tools available            │
    │   └────────┬────────┘                                   │
    │            ↓                                            │
    │   ┌─────────────────┐    Yes    ┌─────────────────┐    │
    │   │ Tool call?      │──────────→│  Execute Tool   │    │
    │   └────────┬────────┘           └────────┬────────┘    │
    │            │ No                          │              │
    │            ↓                             │              │
    │   ┌─────────────────┐                    │              │
    │   │  Return Answer  │←───────────────────┘              │
    │   └─────────────────┘                                   │
    │                                                          │
    └──────────────────────────────────────────────────────────┘
    
    Attributes:
        config: Application configuration
        memory_manager: For memory operations
        vector_store: For RAG searches
        tool_registry: Available tools
        context_assembler: Builds LLM context
        client: OpenAI API client
    """
    
    def __init__(
        self,
        config: Config,
        memory_manager: MemoryManager,
        vector_store: VectorStore,
        tool_registry: ToolRegistry
    ):
        """
        Initialize the agent.
        
        Args:
            config: Application config
            memory_manager: MemoryManager instance
            vector_store: VectorStore instance
            tool_registry: ToolRegistry instance
        """
        self.config = config
        self.memory_manager = memory_manager
        self.vector_store = vector_store
        self.tool_registry = tool_registry
        
        # Create context assembler
        self.context_assembler = ContextAssembler(
            memory_manager=memory_manager,
            vector_store=vector_store
        )
        
        # OpenAI-compatible client (works with OpenRouter too)
        # Educational Note: OpenRouter uses the same API format as OpenAI
        self.client = openai.AsyncOpenAI(
            api_key=config.openai_api_key,
            base_url=config.openai_api_base,  # Allows OpenRouter or other providers
        )
        
        # Track active conversations (for multi-turn)
        self._active_messages: dict[str, list] = {}
        
        logger.debug("Agent initialized")
    
    async def process_message(
        self,
        channel_id: str,
        user_message: str,
        author_id: Optional[str] = None,
        author_name: Optional[str] = None
    ) -> str:
        """
        Process a user message and generate a response.
        
        Educational Note:
        -----------------
        This is the main entry point for message processing.
        It implements the full agentic loop:
        1. Store user message in memory
        2. Determine if RAG is needed
        3. Assemble context
        4. Call LLM (with tool loop)
        5. Store assistant response
        6. Return response
        
        Args:
            channel_id: Discord channel ID
            user_message: User's message content
            author_id: Optional author ID
            author_name: Optional author name
            
        Returns:
            Agent's response string
        """
        logger.info(f"Processing message in {channel_id}: {user_message[:50]}...")
        
        try:
            # Store user message in short-term memory
            self.memory_manager.add_message(channel_id, Message(
                role="user",
                content=user_message,
                author_id=author_id,
                author_name=author_name,
                channel_id=channel_id,
            ))
            
            # Determine if RAG is needed
            use_rag = self.context_assembler.should_use_rag(user_message)
            rag_channel = self.context_assembler.extract_channel_reference(user_message)
            
            logger.debug(f"Use RAG: {use_rag}, RAG channel: {rag_channel}")
            
            # Assemble context
            context = await self.context_assembler.assemble(
                channel_id=channel_id,
                query=user_message,
                tools=list(self.tool_registry.tools.values()),
                use_rag=use_rag,
                rag_channel_id=rag_channel,
            )
            
            # Run the agent loop
            response = await self._run_agent_loop(context, user_message)
            
            # Store assistant response in memory
            self.memory_manager.add_message(channel_id, Message(
                role="assistant",
                content=response,
                channel_id=channel_id,
            ))
            
            # Log to daily log
            await self.memory_manager.log_daily(
                f"Conversation in channel {channel_id}: "
                f"User: {user_message[:100]} | Bot: {response[:100]}"
            )
            
            return response
            
        except Exception as e:
            logger.exception(f"Error processing message: {e}")
            return f"I encountered an error processing your message: {str(e)}"
    
    async def _run_agent_loop(
        self,
        context: AgentContext,
        user_message: str,
        max_iterations: int = 5
    ) -> str:
        """
        Run the agentic loop until completion.
        
        Educational Note:
        -----------------
        The loop continues until either:
        - LLM provides a final response (no tool calls)
        - Maximum iterations reached (safety limit)
        - An error occurs
        
        Each iteration:
        1. Call LLM with current context
        2. If tool calls, execute them and add results
        3. If no tool calls, return the content
        
        Args:
            context: Assembled context
            user_message: The user's original message
            max_iterations: Safety limit for loop iterations
            
        Returns:
            Final response string
        """
        # Build initial messages
        messages = context.to_openai_messages()
        messages.append({"role": "user", "content": user_message})
        
        # Get tools in OpenAI format
        tools = [tool.to_openai_format() for tool in context.available_tools]
        
        for iteration in range(max_iterations):
            logger.debug(f"Agent loop iteration {iteration + 1}")
            
            try:
                # Call OpenAI
                response = await self.client.chat.completions.create(
                    model=self.config.openai_chat_model,
                    messages=messages,
                    tools=tools if tools else None,
                    tool_choice="auto" if tools else None,
                )
                
                assistant_message = response.choices[0].message
                
                # Check for tool calls
                if assistant_message.tool_calls:
                    # Add assistant message to context
                    messages.append({
                        "role": "assistant",
                        "content": assistant_message.content,
                        "tool_calls": [
                            {
                                "id": tc.id,
                                "type": "function",
                                "function": {
                                    "name": tc.function.name,
                                    "arguments": tc.function.arguments,
                                }
                            }
                            for tc in assistant_message.tool_calls
                        ]
                    })
                    
                    # Execute each tool call
                    for tool_call in assistant_message.tool_calls:
                        result = await self._execute_tool(tool_call)
                        messages.append(result.to_openai_format())
                    
                    # Continue loop
                    continue
                
                # No tool calls - return response
                return assistant_message.content or "I'm not sure how to respond to that."
                
            except Exception as e:
                logger.error(f"Error in agent loop: {e}")
                return f"I encountered an error: {str(e)}"
        
        return "I've reached my maximum number of steps. Could you try rephrasing your request?"
    
    async def _execute_tool(self, tool_call) -> ToolResult:
        """
        Execute a single tool call.
        
        Educational Note:
        -----------------
        Tool execution involves:
        1. Parse the tool call (name and arguments)
        2. Look up the tool in the registry
        3. Execute the tool function
        4. Wrap the result for return to LLM
        
        We catch exceptions to provide graceful error handling.
        
        Args:
            tool_call: OpenAI tool call object
            
        Returns:
            ToolResult with success/error status
        """
        parsed = ToolCall.from_openai_format(tool_call)
        
        logger.info(f"Executing tool: {parsed.name} with args: {parsed.arguments}")
        
        try:
            # Get tool from registry
            tool = self.tool_registry.get_tool(parsed.name)
            
            if not tool:
                return ToolResult(
                    call_id=parsed.id,
                    success=False,
                    result=None,
                    error=f"Unknown tool: {parsed.name}"
                )
            
            # Execute the tool
            result = await tool.function(**parsed.arguments)
            
            logger.debug(f"Tool {parsed.name} returned: {str(result)[:100]}")
            
            return ToolResult(
                call_id=parsed.id,
                success=True,
                result=result,
            )
            
        except Exception as e:
            logger.error(f"Tool execution error: {e}")
            return ToolResult(
                call_id=parsed.id,
                success=False,
                result=None,
                error=str(e)
            )
    
    def clear_conversation(self, channel_id: str) -> None:
        """Clear conversation history for a channel."""
        self.memory_manager.clear_conversation(channel_id)
        logger.info(f"Cleared conversation for channel {channel_id}")
    
    async def summarize_and_remember(
        self,
        channel_id: str,
        topic: Optional[str] = None
    ) -> str:
        """
        Summarize recent conversation and optionally save to memory.
        
        Educational Note:
        -----------------
        This is useful for distilling important information from a
        conversation into long-term memory.
        
        Args:
            channel_id: Channel to summarize
            topic: Optional topic for the summary
            
        Returns:
            Summary string
        """
        history = self.memory_manager.get_conversation_history(channel_id)
        
        if not history:
            return "No conversation history to summarize."
        
        # Build summary prompt
        conversation_text = "\n".join([
            f"{msg.role}: {msg.content}" for msg in history
        ])
        
        prompt = f"""Summarize the following conversation concisely:

{conversation_text}

Focus on: {topic if topic else 'key decisions, action items, and important information'}"""
        
        try:
            response = await self.client.chat.completions.create(
                model=self.config.openai_chat_model,
                messages=[
                    {"role": "system", "content": "You are a helpful assistant that summarizes conversations."},
                    {"role": "user", "content": prompt}
                ],
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            logger.error(f"Error summarizing: {e}")
            return f"Error generating summary: {str(e)}"
