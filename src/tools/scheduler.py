"""
=============================================================================
MoltBot Discord Assistant - Scheduler Tools
=============================================================================

Tools for scheduling reminders and messages.

Available tools:
- set_reminder: Set a one-time reminder
- schedule_message: Schedule a one-time message
- schedule_recurring: Schedule recurring messages (daily, weekly)
- list_scheduled: List upcoming scheduled tasks
- cancel_scheduled: Cancel a scheduled task

Educational Note:
-----------------
We use APScheduler for scheduling. It provides:
- Cron-style scheduling for recurring tasks
- Date-based scheduling for one-time tasks
- Persistent job store (optional)
- Background execution

=============================================================================
"""

import logging
import json
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, TYPE_CHECKING

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger

from src.config import Config
from src.tools.registry import ToolRegistry
from src.types import ScheduledTask, ScheduleType

if TYPE_CHECKING:
    import discord


logger = logging.getLogger(__name__)


# Global scheduler instance
_scheduler: Optional[AsyncIOScheduler] = None
_config: Optional[Config] = None
_bot: Optional["discord.Client"] = None

# Store tasks in memory (could be persisted to file)
_tasks: dict[str, ScheduledTask] = {}


def set_bot_for_scheduler(bot: "discord.Client") -> None:
    """Set the bot reference for sending scheduled messages."""
    global _bot
    _bot = bot


def _get_tasks_file() -> Path:
    """Get path to tasks storage file."""
    if _config:
        return _config.data_dir / "scheduled_tasks.json"
    return Path("data/scheduled_tasks.json")


async def _load_tasks() -> None:
    """Load tasks from disk."""
    global _tasks
    tasks_file = _get_tasks_file()
    
    if tasks_file.exists():
        try:
            with open(tasks_file, "r") as f:
                data = json.load(f)
            _tasks = {
                task_id: ScheduledTask.from_dict(task_data)
                for task_id, task_data in data.items()
            }
            logger.info(f"Loaded {len(_tasks)} scheduled tasks")
        except Exception as e:
            logger.error(f"Error loading tasks: {e}")


async def _save_tasks() -> None:
    """Save tasks to disk."""
    tasks_file = _get_tasks_file()
    tasks_file.parent.mkdir(parents=True, exist_ok=True)
    
    try:
        data = {
            task_id: task.to_dict()
            for task_id, task in _tasks.items()
        }
        with open(tasks_file, "w") as f:
            json.dump(data, f, indent=2, default=str)
    except Exception as e:
        logger.error(f"Error saving tasks: {e}")


async def _execute_reminder(task_id: str) -> None:
    """Execute a reminder task."""
    if task_id not in _tasks:
        return
    
    task = _tasks[task_id]
    
    if not _bot:
        logger.error("Bot not available for reminder")
        return
    
    try:
        channel = _bot.get_channel(int(task.channel_id))
        if channel:
            await channel.send(f"⏰ **Reminder**: {task.content}")
            logger.info(f"Sent reminder: {task.content[:50]}")
        
        # Remove one-time tasks after execution
        if task.type in [ScheduleType.REMINDER, ScheduleType.SCHEDULED_MESSAGE]:
            del _tasks[task_id]
            await _save_tasks()
            
    except Exception as e:
        logger.error(f"Error executing reminder: {e}")


async def _execute_scheduled_message(task_id: str) -> None:
    """Execute a scheduled message task."""
    if task_id not in _tasks:
        return
    
    task = _tasks[task_id]
    
    if not _bot:
        logger.error("Bot not available for scheduled message")
        return
    
    try:
        channel = _bot.get_channel(int(task.channel_id))
        if channel:
            await channel.send(task.content)
            logger.info(f"Sent scheduled message: {task.content[:50]}")
        
        # Remove one-time tasks after execution
        if task.type == ScheduleType.SCHEDULED_MESSAGE:
            del _tasks[task_id]
            await _save_tasks()
            
    except Exception as e:
        logger.error(f"Error executing scheduled message: {e}")


def register_scheduler_tools(registry: ToolRegistry, config: Config) -> None:
    """
    Register all scheduler tools with the registry.
    
    Args:
        registry: ToolRegistry to register with
        config: Application config
    """
    global _scheduler, _config
    _config = config
    
    # Initialize scheduler
    _scheduler = AsyncIOScheduler()
    _scheduler.start()
    
    logger.info("Scheduler started")
    
    # -------------------------------------------------------------------------
    # Tool: set_reminder
    # -------------------------------------------------------------------------
    async def set_reminder(
        channel_id: str,
        message: str,
        minutes: int = 5
    ) -> str:
        """
        Set a reminder for the future.
        
        Args:
            channel_id: Channel to send reminder to
            message: Reminder message
            minutes: Minutes from now
            
        Returns:
            Confirmation message
        """
        try:
            task_id = str(uuid.uuid4())[:8]
            scheduled_time = datetime.now() + timedelta(minutes=minutes)
            
            # Create task
            task = ScheduledTask(
                id=task_id,
                type=ScheduleType.REMINDER,
                channel_id=channel_id,
                content=message,
                scheduled_time=scheduled_time,
            )
            _tasks[task_id] = task
            await _save_tasks()
            
            # Schedule execution
            _scheduler.add_job(
                _execute_reminder,
                trigger=DateTrigger(run_date=scheduled_time),
                args=[task_id],
                id=task_id,
            )
            
            time_str = scheduled_time.strftime("%H:%M")
            return f"✅ Reminder set for {time_str} ({minutes} minutes from now): {message}"
            
        except Exception as e:
            logger.error(f"Error setting reminder: {e}")
            return f"Error setting reminder: {str(e)}"
    
    registry.register(
        name="set_reminder",
        description="Set a reminder that will be sent after a specified number of minutes. Use for reminders like 'remind me to send an email in 5 minutes'.",
        parameters={
            "type": "object",
            "properties": {
                "channel_id": {
                    "type": "string",
                    "description": "Discord channel ID to send the reminder to"
                },
                "message": {
                    "type": "string",
                    "description": "The reminder message"
                },
                "minutes": {
                    "type": "integer",
                    "description": "Number of minutes from now to send the reminder",
                    "default": 5
                }
            },
            "required": ["channel_id", "message"]
        },
        function=set_reminder
    )
    
    # -------------------------------------------------------------------------
    # Tool: schedule_message
    # -------------------------------------------------------------------------
    async def schedule_message(
        channel_id: str,
        message: str,
        hour: int,
        minute: int = 0
    ) -> str:
        """
        Schedule a one-time message for a specific time.
        
        Args:
            channel_id: Channel to send message to
            message: Message content
            hour: Hour (24-hour format)
            minute: Minute
            
        Returns:
            Confirmation message
        """
        try:
            task_id = str(uuid.uuid4())[:8]
            
            # Calculate next occurrence of this time
            now = datetime.now()
            scheduled_time = now.replace(hour=hour, minute=minute, second=0)
            if scheduled_time <= now:
                scheduled_time += timedelta(days=1)
            
            # Create task
            task = ScheduledTask(
                id=task_id,
                type=ScheduleType.SCHEDULED_MESSAGE,
                channel_id=channel_id,
                content=message,
                scheduled_time=scheduled_time,
            )
            _tasks[task_id] = task
            await _save_tasks()
            
            # Schedule execution
            _scheduler.add_job(
                _execute_scheduled_message,
                trigger=DateTrigger(run_date=scheduled_time),
                args=[task_id],
                id=task_id,
            )
            
            time_str = scheduled_time.strftime("%Y-%m-%d %H:%M")
            return f"✅ Message scheduled for {time_str}: {message}"
            
        except Exception as e:
            logger.error(f"Error scheduling message: {e}")
            return f"Error scheduling message: {str(e)}"
    
    registry.register(
        name="schedule_message",
        description="Schedule a one-time message for a specific time today or tomorrow.",
        parameters={
            "type": "object",
            "properties": {
                "channel_id": {
                    "type": "string",
                    "description": "Discord channel ID to send the message to"
                },
                "message": {
                    "type": "string",
                    "description": "The message content"
                },
                "hour": {
                    "type": "integer",
                    "description": "Hour to send (24-hour format, 0-23)"
                },
                "minute": {
                    "type": "integer",
                    "description": "Minute to send (0-59)",
                    "default": 0
                }
            },
            "required": ["channel_id", "message", "hour"]
        },
        function=schedule_message
    )
    
    # -------------------------------------------------------------------------
    # Tool: schedule_recurring
    # -------------------------------------------------------------------------
    async def schedule_recurring(
        channel_id: str,
        message: str,
        hour: int,
        minute: int = 0,
        days: str = "mon,tue,wed,thu,fri"
    ) -> str:
        """
        Schedule a recurring message.
        
        Args:
            channel_id: Channel to send message to
            message: Message content
            hour: Hour (24-hour format)
            minute: Minute
            days: Comma-separated days (mon,tue,wed,thu,fri,sat,sun)
            
        Returns:
            Confirmation message
        """
        try:
            task_id = str(uuid.uuid4())[:8]
            
            # Create cron expression
            cron_expr = f"{minute} {hour} * * {days}"
            
            # Create task
            task = ScheduledTask(
                id=task_id,
                type=ScheduleType.RECURRING,
                channel_id=channel_id,
                content=message,
                scheduled_time=datetime.now(),  # Next occurrence calculated by cron
                cron_expression=cron_expr,
            )
            _tasks[task_id] = task
            await _save_tasks()
            
            # Schedule execution
            _scheduler.add_job(
                _execute_scheduled_message,
                trigger=CronTrigger(hour=hour, minute=minute, day_of_week=days),
                args=[task_id],
                id=task_id,
            )
            
            return f"✅ Recurring message scheduled for {hour:02d}:{minute:02d} on {days}: {message}"
            
        except Exception as e:
            logger.error(f"Error scheduling recurring message: {e}")
            return f"Error scheduling recurring message: {str(e)}"
    
    registry.register(
        name="schedule_recurring",
        description="Schedule a recurring message (daily, specific days of week). Use for things like 'welcome message every morning at 10am'.",
        parameters={
            "type": "object",
            "properties": {
                "channel_id": {
                    "type": "string",
                    "description": "Discord channel ID to send the message to"
                },
                "message": {
                    "type": "string",
                    "description": "The message content"
                },
                "hour": {
                    "type": "integer",
                    "description": "Hour to send (24-hour format, 0-23)"
                },
                "minute": {
                    "type": "integer",
                    "description": "Minute to send (0-59)",
                    "default": 0
                },
                "days": {
                    "type": "string",
                    "description": "Days of week (comma-separated: mon,tue,wed,thu,fri,sat,sun). Use '*' for every day.",
                    "default": "mon,tue,wed,thu,fri"
                }
            },
            "required": ["channel_id", "message", "hour"]
        },
        function=schedule_recurring
    )
    
    # -------------------------------------------------------------------------
    # Tool: list_scheduled
    # -------------------------------------------------------------------------
    async def list_scheduled() -> str:
        """
        List all scheduled tasks.
        
        Returns:
            Formatted list of scheduled tasks
        """
        if not _tasks:
            return "No scheduled tasks."
        
        lines = ["📅 **Scheduled Tasks:**"]
        for task_id, task in _tasks.items():
            type_emoji = {
                ScheduleType.REMINDER: "⏰",
                ScheduleType.SCHEDULED_MESSAGE: "📨",
                ScheduleType.RECURRING: "🔁",
            }.get(task.type, "📌")
            
            if task.type == ScheduleType.RECURRING:
                time_str = f"Recurring: {task.cron_expression}"
            else:
                time_str = task.scheduled_time.strftime("%Y-%m-%d %H:%M")
            
            lines.append(f"- {type_emoji} [{task_id}] {time_str}: {task.content[:50]}...")
        
        return "\n".join(lines)
    
    registry.register(
        name="list_scheduled",
        description="List all scheduled reminders and messages.",
        parameters={
            "type": "object",
            "properties": {}
        },
        function=list_scheduled
    )
    
    # -------------------------------------------------------------------------
    # Tool: cancel_scheduled
    # -------------------------------------------------------------------------
    async def cancel_scheduled(task_id: str) -> str:
        """
        Cancel a scheduled task.
        
        Args:
            task_id: Task ID to cancel
            
        Returns:
            Confirmation message
        """
        try:
            if task_id not in _tasks:
                return f"Task {task_id} not found"
            
            task = _tasks.pop(task_id)
            await _save_tasks()
            
            # Remove from scheduler
            try:
                _scheduler.remove_job(task_id)
            except Exception:
                pass  # Job might already be removed
            
            return f"✅ Cancelled task: {task.content[:50]}..."
            
        except Exception as e:
            logger.error(f"Error cancelling task: {e}")
            return f"Error cancelling task: {str(e)}"
    
    registry.register(
        name="cancel_scheduled",
        description="Cancel a scheduled reminder or message by its ID.",
        parameters={
            "type": "object",
            "properties": {
                "task_id": {
                    "type": "string",
                    "description": "The task ID to cancel (from list_scheduled)"
                }
            },
            "required": ["task_id"]
        },
        function=cancel_scheduled
    )
    
    logger.info("Registered scheduler tools")
