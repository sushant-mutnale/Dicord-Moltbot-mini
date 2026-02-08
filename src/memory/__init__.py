"""
=============================================================================
MoltBot Discord Assistant - Memory Package
=============================================================================

The memory system is the "mind" of MoltBot. It provides multiple layers of
memory with different characteristics:

Layers (in order of recency/volatility):
1. Short-term: Current conversation (in-memory, lost on restart)
2. Working: Session notes (in-memory, not persisted unless written)
3. Long-term: MEMORY.md (curated, persisted)
4. Daily logs: memory/daily/YYYY-MM-DD.md (raw, persisted)
5. Profiles: USER.md, SOUL.md, TOOLS.md (configuration, persisted)

Educational Note:
-----------------
This multi-layer approach mirrors how human memory works:
- Working memory for immediate context
- Short-term for recent conversations
- Long-term for important facts and decisions
- Profiles for identity and preferences

The MemoryManager coordinates all layers, and the recall module handles
searching across them.

=============================================================================
"""

from src.memory.manager import MemoryManager
from src.memory.short_term import ShortTermMemory
from src.memory.working import WorkingMemory
from src.memory.long_term import LongTermMemory
from src.memory.recall import MemoryRecall

__all__ = [
    "MemoryManager",
    "ShortTermMemory",
    "WorkingMemory",
    "LongTermMemory",
    "MemoryRecall",
]
