"""
=============================================================================
MoltBot Discord Assistant - Long-Term Memory
=============================================================================

Long-term memory is file-backed and persists across restarts. It includes:

1. MEMORY.md - Curated important facts, decisions, and preferences
2. daily/YYYY-MM-DD.md - Raw daily logs (events, conversations)
3. USER.md - User profile and preferences
4. SOUL.md - Bot personality and behavior guidelines
5. TOOLS.md - Environment-specific configuration

Design Philosophy:
------------------
1. File-based for transparency (you can read the files!)
2. Markdown format for human readability
3. Separate files for different purposes
4. Heartbeat state in JSON for machine use

Educational Note:
-----------------
Using files instead of a database means:
- Easy to inspect and debug
- Version control friendly (git history)
- Simple backup/restore
- No database setup needed

The trade-off is performance - for large amounts of data, a database
would be faster. But for a personal assistant, files work great.

=============================================================================
"""

import logging
from datetime import datetime, date
from pathlib import Path
from typing import Optional
import json

import aiofiles

from src.types import MemoryEntry, MemoryLayer


logger = logging.getLogger(__name__)


class LongTermMemory:
    """
    File-backed persistent memory.
    
    Educational Note:
    -----------------
    This class manages all the persistent memory files. It provides:
    1. Async file I/O for non-blocking operations
    2. Automatic file creation with templates
    3. Consistent formatting
    4. Heartbeat state persistence
    
    Attributes:
        memory_dir: Path to the memory directory
    """
    
    def __init__(self, memory_dir: Path):
        """
        Initialize long-term memory.
        
        Args:
            memory_dir: Path to the memory directory
        """
        self.memory_dir = Path(memory_dir)
        self.daily_dir = self.memory_dir / "daily"
        
        # Individual file paths
        self.memory_file = self.memory_dir / "MEMORY.md"
        self.user_file = self.memory_dir / "USER.md"
        self.soul_file = self.memory_dir / "SOUL.md"
        self.tools_file = self.memory_dir / "TOOLS.md"
        self.heartbeat_file = self.memory_dir.parent / "data" / "heartbeat-state.json"
        
        logger.debug(f"Long-term memory initialized at {memory_dir}")
    
    async def initialize(self) -> None:
        """
        Initialize memory directory and default files.
        
        Educational Note:
        -----------------
        We create template files if they don't exist. This makes it
        easy for users to understand the expected format and content.
        """
        # Create directories
        self.memory_dir.mkdir(parents=True, exist_ok=True)
        self.daily_dir.mkdir(parents=True, exist_ok=True)
        
        # Create heartbeat directory
        self.heartbeat_file.parent.mkdir(parents=True, exist_ok=True)
        
        # Create template files if they don't exist
        await self._ensure_file(self.memory_file, self._memory_template())
        await self._ensure_file(self.user_file, self._user_template())
        await self._ensure_file(self.soul_file, self._soul_template())
        await self._ensure_file(self.tools_file, self._tools_template())
        
        logger.info("Long-term memory initialized with template files")
    
    async def _ensure_file(self, path: Path, template: str) -> None:
        """Create file with template if it doesn't exist."""
        if not path.exists():
            async with aiofiles.open(path, "w", encoding="utf-8") as f:
                await f.write(template)
            logger.debug(f"Created template file: {path.name}")
    
    # =========================================================================
    # Profile Files (USER.md, SOUL.md, TOOLS.md)
    # =========================================================================
    
    async def read_user_profile(self) -> str:
        """Read USER.md content."""
        return await self._read_file(self.user_file)
    
    async def read_soul(self) -> str:
        """Read SOUL.md content (bot personality)."""
        return await self._read_file(self.soul_file)
    
    async def read_tools(self) -> str:
        """Read TOOLS.md content (environment config)."""
        return await self._read_file(self.tools_file)
    
    async def update_user_profile(self, content: str) -> None:
        """Update USER.md content."""
        await self._write_file(self.user_file, content)
    
    # =========================================================================
    # Main Memory File (MEMORY.md)
    # =========================================================================
    
    async def read_memory(self) -> str:
        """
        Read the main MEMORY.md file.
        
        Returns:
            Content of MEMORY.md
        """
        return await self._read_file(self.memory_file)
    
    async def append_to_memory(self, content: str, section: Optional[str] = None) -> None:
        """
        Append content to MEMORY.md.
        
        Educational Note:
        -----------------
        We append to the end of the file or a specific section.
        This preserves the existing content while adding new information.
        
        Args:
            content: Content to append
            section: Optional section header to append under
        """
        current = await self.read_memory()
        
        if section:
            # Find section and append after it
            lines = current.split("\n")
            new_lines = []
            section_found = False
            
            for line in lines:
                new_lines.append(line)
                if line.strip() == f"## {section}" or line.strip() == f"# {section}":
                    section_found = True
                    new_lines.append("")
                    new_lines.append(f"- {content}")
            
            if not section_found:
                # Create section at end
                new_lines.append("")
                new_lines.append(f"## {section}")
                new_lines.append("")
                new_lines.append(f"- {content}")
            
            await self._write_file(self.memory_file, "\n".join(new_lines))
        else:
            # Append to end
            timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
            new_content = f"{current}\n\n---\n\n*{timestamp}*: {content}"
            await self._write_file(self.memory_file, new_content)
        
        logger.debug(f"Appended to MEMORY.md: {content[:50]}...")
    
    # =========================================================================
    # Daily Logs
    # =========================================================================
    
    def _get_daily_file_path(self, log_date: Optional[date] = None) -> Path:
        """Get path to daily log file."""
        if log_date is None:
            log_date = date.today()
        return self.daily_dir / f"{log_date.isoformat()}.md"
    
    async def read_daily_log(self, log_date: Optional[date] = None) -> str:
        """
        Read a daily log file.
        
        Args:
            log_date: Date to read (defaults to today)
            
        Returns:
            Content of daily log, or empty string if not found
        """
        path = self._get_daily_file_path(log_date)
        if path.exists():
            return await self._read_file(path)
        return ""
    
    async def append_to_daily_log(
        self,
        content: str,
        log_date: Optional[date] = None
    ) -> None:
        """
        Append to today's daily log.
        
        Educational Note:
        -----------------
        Daily logs capture raw events and notes. They're meant to be
        reviewed later and distilled into MEMORY.md if important.
        
        Args:
            content: Content to append
            log_date: Date to log to (defaults to today)
        """
        path = self._get_daily_file_path(log_date)
        timestamp = datetime.now().strftime("%H:%M")
        
        if path.exists():
            current = await self._read_file(path)
            new_content = f"{current}\n\n**{timestamp}**: {content}"
        else:
            # Create new daily log with header
            date_str = (log_date or date.today()).isoformat()
            new_content = f"# Daily Log - {date_str}\n\n**{timestamp}**: {content}"
        
        await self._write_file(path, new_content)
        logger.debug(f"Appended to daily log: {content[:50]}...")
    
    async def list_daily_logs(self, limit: int = 7) -> list[date]:
        """
        List available daily log dates.
        
        Args:
            limit: Maximum number of dates to return
            
        Returns:
            List of dates with logs, most recent first
        """
        dates = []
        for path in sorted(self.daily_dir.glob("*.md"), reverse=True):
            try:
                log_date = date.fromisoformat(path.stem)
                dates.append(log_date)
                if len(dates) >= limit:
                    break
            except ValueError:
                continue
        return dates
    
    # =========================================================================
    # Heartbeat State
    # =========================================================================
    
    async def read_heartbeat_state(self) -> dict:
        """
        Read heartbeat state from JSON file.
        
        Educational Note:
        -----------------
        Heartbeat state tracks periodic checks and reminders.
        It's JSON because it's machine-readable, not for humans.
        
        Returns:
            Heartbeat state dict
        """
        if self.heartbeat_file.exists():
            async with aiofiles.open(self.heartbeat_file, "r", encoding="utf-8") as f:
                content = await f.read()
                return json.loads(content) if content else {}
        return {}
    
    async def update_heartbeat_state(self, state: dict) -> None:
        """
        Update heartbeat state.
        
        Args:
            state: New state dict to save
        """
        async with aiofiles.open(self.heartbeat_file, "w", encoding="utf-8") as f:
            await f.write(json.dumps(state, indent=2, default=str))
        logger.debug("Heartbeat state updated")
    
    async def update_heartbeat_timestamp(self, key: str) -> None:
        """
        Update a specific timestamp in heartbeat state.
        
        Args:
            key: Key to update (e.g., "last_rag_index")
        """
        state = await self.read_heartbeat_state()
        state[key] = datetime.now().isoformat()
        await self.update_heartbeat_state(state)
    
    # =========================================================================
    # Helper Methods
    # =========================================================================
    
    async def _read_file(self, path: Path) -> str:
        """Read file content asynchronously."""
        if path.exists():
            async with aiofiles.open(path, "r", encoding="utf-8") as f:
                return await f.read()
        return ""
    
    async def _write_file(self, path: Path, content: str) -> None:
        """Write file content asynchronously."""
        async with aiofiles.open(path, "w", encoding="utf-8") as f:
            await f.write(content)
    
    async def get_all_memory_entries(self) -> list[MemoryEntry]:
        """
        Get all memory content as MemoryEntry objects.
        
        Educational Note:
        -----------------
        This is used by the recall system to search across all memory.
        Each file content becomes a MemoryEntry with appropriate layer tag.
        
        Returns:
            List of MemoryEntry objects
        """
        entries = []
        
        # MEMORY.md
        memory_content = await self.read_memory()
        if memory_content:
            entries.append(MemoryEntry(
                content=memory_content,
                layer=MemoryLayer.LONG_TERM,
                source_file=str(self.memory_file),
            ))
        
        # Profile files
        for file_path, layer in [
            (self.user_file, MemoryLayer.PROFILE),
            (self.soul_file, MemoryLayer.PROFILE),
            (self.tools_file, MemoryLayer.PROFILE),
        ]:
            content = await self._read_file(file_path)
            if content:
                entries.append(MemoryEntry(
                    content=content,
                    layer=layer,
                    source_file=str(file_path),
                ))
        
        # Recent daily logs
        for log_date in await self.list_daily_logs(limit=3):
            content = await self.read_daily_log(log_date)
            if content:
                entries.append(MemoryEntry(
                    content=content,
                    layer=MemoryLayer.DAILY,
                    timestamp=datetime.combine(log_date, datetime.min.time()),
                    source_file=str(self._get_daily_file_path(log_date)),
                ))
        
        return entries
    
    # =========================================================================
    # File Templates
    # =========================================================================
    
    def _memory_template(self) -> str:
        return """# MoltBot Memory

This file contains curated memories - important facts, decisions, and preferences.
The agent reads this file before responding to understand prior context.

## About the User
<!-- Add information about the user here -->

## Recurring Preferences
<!-- Add recurring user preferences here -->

## Important Decisions
<!-- Add important decisions and commitments here -->

## Project Notes
<!-- Add notes about ongoing projects here -->
"""
    
    def _user_template(self) -> str:
        return """# User Profile

This file contains information about you that helps MoltBot personalize responses.

## Identity
- **Name**: 
- **Pronouns**: 

## Communication Preferences
- **Preferred tone**: Professional / Casual / Friendly
- **Response length**: Short / Detailed
- **Time zone**: 

## Important Channels
<!-- List Discord channels the bot should pay special attention to -->

## Contacts
<!-- Key contacts the bot should know about -->
"""
    
    def _soul_template(self) -> str:
        return """# MoltBot Soul (Personality)

This file defines how MoltBot behaves and communicates.

## Core Personality
- Helpful and knowledgeable
- Concise but thorough when needed
- Proactive about offering relevant information
- Respectful of privacy and boundaries

## Response Style
- Use clear, direct language
- Ask clarifying questions when uncertain
- Acknowledge limitations honestly
- Offer alternatives when requests can't be fulfilled

## Boundaries
- Don't share information between users without permission
- Don't make commitments without explicit approval
- Always ask before taking actions with side effects
- Keep sensitive information private

## Signature Behaviors
- Summarize key points at the end of long responses
- Use bullet points for lists
- Include relevant context without over-explaining
"""
    
    def _tools_template(self) -> str:
        return """# Environment & Tools

This file contains environment-specific configuration and notes.

## API Endpoints
<!-- Custom API endpoints if any -->

## Connected Services
- **Discord**: Connected ✓
- **GitHub**: <!-- Connected / Not configured -->
- **Notion**: <!-- Connected / Not configured -->

## Device/Setup Notes
<!-- Notes about specific setup, TTS voice, etc. -->

## Integration Configuration
<!-- Custom configuration for integrations -->
"""
