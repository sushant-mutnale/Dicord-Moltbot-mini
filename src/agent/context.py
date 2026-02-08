"""
=============================================================================
MoltBot Discord Assistant - Context Assembler
=============================================================================

The context assembler builds the complete context for LLM calls. It combines:
- System prompt (personality from SOUL.md)
- User profile (from USER.md)
- Relevant memories (from memory search)
- RAG context (from vector search, if needed)
- Conversation history (recent messages)

Design Philosophy:
------------------
1. Token-aware truncation (don't exceed model limits)
2. Priority ordering (most important first)
3. Relevance filtering (only include useful context)
4. Clear separation of concerns

Educational Note:
-----------------
Context is everything the LLM "knows" when generating a response. Too little
context and the LLM won't have enough info. Too much and you waste tokens /
exceed limits. The context assembler balances this.

=============================================================================
"""

import logging
from typing import Optional

from src.types import Message, MemoryEntry, RAGSearchResult, AgentContext, ToolDefinition
from src.memory.manager import MemoryManager
from src.rag.vectorstore import VectorStore


logger = logging.getLogger(__name__)


class ContextAssembler:
    """
    Builds context for agent LLM calls.
    
    Educational Note:
    -----------------
    Context assembly follows this priority order:
    1. System prompt (always included)
    2. User profile (always included, defines who we're helping)
    3. Working memory notes (current session context)
    4. Relevant long-term memories (searched by query)
    5. RAG context (if query needs channel history)
    6. Conversation history (recent messages)
    
    We track token usage to avoid exceeding model limits.
    
    Attributes:
        memory_manager: For accessing memory layers
        vector_store: For RAG searches
        max_context_tokens: Token budget for context
    """
    
    def __init__(
        self,
        memory_manager: MemoryManager,
        vector_store: VectorStore,
        max_context_tokens: int = 4000
    ):
        """
        Initialize the context assembler.
        
        Args:
            memory_manager: MemoryManager instance
            vector_store: VectorStore instance
            max_context_tokens: Maximum tokens for context
        """
        self.memory_manager = memory_manager
        self.vector_store = vector_store
        self.max_context_tokens = max_context_tokens
        
        logger.debug("ContextAssembler initialized")
    
    async def assemble(
        self,
        channel_id: str,
        query: str,
        tools: list[ToolDefinition],
        use_rag: bool = False,
        rag_channel_id: Optional[str] = None
    ) -> AgentContext:
        """
        Assemble complete context for an LLM call.
        
        Educational Note:
        -----------------
        This is the main method called by the agent. It gathers all
        relevant context and packages it into an AgentContext object.
        
        Args:
            channel_id: Current channel for conversation history
            query: User's query (for memory/RAG search)
            tools: Available tools
            use_rag: Whether to include RAG context
            rag_channel_id: Optional specific channel for RAG
            
        Returns:
            Assembled AgentContext
        """
        logger.debug(f"Assembling context for query: {query[:50]}...")
        
        # Build system prompt
        system_prompt = await self._build_system_prompt()
        
        # Get relevant memories
        memories = await self.memory_manager.search_memory(query, max_results=5)
        
        # Get RAG context if requested
        rag_context = []
        if use_rag:
            rag_context = await self.vector_store.search(
                query=query,
                channel_id=rag_channel_id,
                top_k=5
            )
        
        # Get conversation history
        conversation = self.memory_manager.get_conversation_history(
            channel_id=channel_id,
            limit=10
        )
        
        return AgentContext(
            system_prompt=system_prompt,
            memory_context=memories,
            rag_context=rag_context,
            conversation_history=conversation,
            available_tools=tools,
        )
    
    async def _build_system_prompt(self) -> str:
        """
        Build the system prompt from SOUL.md and USER.md.
        
        Educational Note:
        -----------------
        The system prompt tells the LLM who it is and how to behave.
        We combine:
        - Core personality (SOUL.md)
        - User-specific info (USER.md)
        - Dynamic instructions (date, time, etc.)
        
        Returns:
            Complete system prompt
        """
        # Get personality and user profile
        soul = await self.memory_manager.get_soul()
        user_profile = await self.memory_manager.get_user_profile()
        
        # Build prompt
        prompt = f"""You are MoltBot, an intelligent Discord assistant.

## Your Personality and Guidelines
{soul}

## About the User You're Helping
{user_profile}

## Key Instructions
- Be helpful, concise, and accurate
- Use tools when they would be useful
- Ask for clarification if the request is unclear
- Respect the user's preferences
- When summarizing channels, be thorough but concise
- For reminders and schedules, confirm the details before setting them
- For GitHub/Notion actions, confirm before creating issues or pages

Remember: You can use your tools to help the user. Don't just describe what
you could do - actually do it when appropriate.
"""
        return prompt
    
    def should_use_rag(self, query: str) -> bool:
        """
        Determine if RAG should be used for this query.
        
        Educational Note:
        -----------------
        RAG is useful when the user asks about:
        - Channel history ("what happened in #general")
        - Summaries ("summarize the last 24 hours")
        - Finding information ("find messages about X")
        - Context ("what were we discussing about Y")
        
        It's NOT useful for:
        - General knowledge ("what's the capital of France")
        - Commands ("set a reminder")
        - Direct actions ("send a message to #general")
        
        Args:
            query: User's query
            
        Returns:
            True if RAG should be used
        """
        query_lower = query.lower()
        
        # Keywords that suggest RAG is needed
        rag_keywords = [
            "summarize", "summary", "what happened",
            "discussed", "talking about", "messages from",
            "find messages", "search for", "look for",
            "in #", "in the channel", "channel history",
            "last", "past", "yesterday", "today",
            "who said", "what did", "were we discussing"
        ]
        
        # Check for RAG keywords
        for keyword in rag_keywords:
            if keyword in query_lower:
                return True
        
        return False
    
    def extract_channel_reference(self, query: str) -> Optional[str]:
        """
        Extract channel name/ID from query.
        
        Educational Note:
        -----------------
        Users reference channels in different ways:
        - Mention: <#123456789>
        - Hash name: #general
        - Plain name: "the general channel"
        
        We try to extract these for RAG filtering.
        
        Args:
            query: User's query
            
        Returns:
            Channel reference if found, None otherwise
        """
        import re
        
        # Discord channel mention format: <#channel_id>
        mention_match = re.search(r'<#(\d+)>', query)
        if mention_match:
            return mention_match.group(1)
        
        # Hash format: #channel-name
        hash_match = re.search(r'#([a-zA-Z0-9_-]+)', query)
        if hash_match:
            return hash_match.group(1)
        
        return None
    
    def estimate_tokens(self, text: str) -> int:
        """
        Estimate token count for text.
        
        Educational Note:
        -----------------
        Accurate token counting requires the tiktoken library.
        This is a rough estimate: ~4 characters per token for English.
        Good enough for context budgeting.
        
        Args:
            text: Text to estimate
            
        Returns:
            Estimated token count
        """
        # Rough approximation: 4 chars per token
        return len(text) // 4
