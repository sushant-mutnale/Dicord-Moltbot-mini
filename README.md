# 🤖 MoltBot Discord Assistant

A comprehensive, educational Discord bot with an intelligent agent system, multi-layer memory, RAG (Retrieval-Augmented Generation), and integrations with external services like GitHub and Notion.

## 📖 Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Getting Started](#getting-started)
- [Memory System](#memory-system)
- [RAG System](#rag-system)
- [Agent System](#agent-system)
- [Tools & MCP](#tools--mcp)
- [Configuration](#configuration)
- [Development](#development)

---

## Overview

MoltBot is a Discord bot that acts as an intelligent assistant. Unlike simple command bots, MoltBot:

- **Remembers** conversations and important information
- **Searches** channel history to answer questions
- **Takes actions** like creating GitHub issues or Notion pages
- **Schedules** reminders and recurring messages

### Key Features

| Feature | Description |
|---------|-------------|
| 🧠 **Agent System** | LLM-powered reasoning with tool use |
| 💾 **Multi-Layer Memory** | Short-term, working, and long-term memory |
| 🔍 **RAG** | Semantic search over channel history |
| 📅 **Scheduler** | Reminders and recurring messages |
| 🐙 **GitHub MCP** | Create issues, search code |
| 📝 **Notion MCP** | Create pages, append content |

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                           MoltBot Architecture                           │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐                 │
│  │   Discord   │───▶│   Handler   │───▶│    Agent    │                 │
│  │   Message   │    │             │    │   (Brain)   │                 │
│  └─────────────┘    └─────────────┘    └──────┬──────┘                 │
│                                               │                          │
│                          ┌────────────────────┼────────────────────┐    │
│                          ▼                    ▼                    ▼    │
│                   ┌─────────────┐      ┌─────────────┐      ┌─────────┐│
│                   │   Memory    │      │     RAG     │      │  Tools  ││
│                   │   Manager   │      │   Search    │      │         ││
│                   └─────────────┘      └─────────────┘      └─────────┘│
│                          │                    │                    │    │
│            ┌─────────────┼─────────────┐     │           ┌────────┴────┤
│            ▼             ▼             ▼     ▼           ▼             │
│     ┌───────────┐ ┌───────────┐ ┌───────────┐ ┌───────────┐ ┌─────────┐│
│     │Short-Term │ │  Working  │ │ Long-Term │ │  Vector   │ │ Discord ││
│     │  Memory   │ │  Memory   │ │  Memory   │ │   Store   │ │ GitHub  ││
│     │(per-chan) │ │ (session) │ │ (files)   │ │ (embed)   │ │ Notion  ││
│     └───────────┘ └───────────┘ └───────────┘ └───────────┘ │Scheduler││
│                                                              └─────────┘│
└─────────────────────────────────────────────────────────────────────────┘
```

---

## Getting Started

### Prerequisites

- Python 3.10+
- Discord Bot Token ([Discord Developer Portal](https://discord.com/developers/applications))
- OpenAI API Key ([OpenAI Platform](https://platform.openai.com))
- (Optional) GitHub Token for GitHub tools
- (Optional) Notion Token for Notion tools

### Installation

1. **Clone the repository**
   ```bash
   git clone <your-repo-url>
   cd DiscordBot
   ```

2. **Create virtual environment**
   ```bash
   python -m venv venv
   # Windows
   venv\Scripts\activate
   # Linux/Mac
   source venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure environment**
   ```bash
   cp .env.example .env
   # Edit .env with your tokens
   ```

5. **Run the bot**
   ```bash
   python main.py
   ```

### Discord Bot Setup

1. Go to [Discord Developer Portal](https://discord.com/developers/applications)
2. Create a New Application
3. Go to "Bot" section and create a bot
4. Enable these Privileged Gateway Intents:
   - **Message Content Intent** (Required!)
   - **Server Members Intent**
5. Copy the bot token to your `.env` file
6. Go to "OAuth2" > "URL Generator"
7. Select scopes: `bot`, `applications.commands`
8. Select permissions: `Send Messages`, `Read Message History`, `Read Messages`
9. Copy the generated URL and invite the bot to your server

---

## Memory System

MoltBot has a sophisticated multi-layer memory system:

### Memory Layers

| Layer | Purpose | Storage | Lifetime |
|-------|---------|---------|----------|
| **Short-Term** | Conversation context | In-memory | Session |
| **Working** | Session notes/scratchpad | In-memory | Session |
| **Long-Term** | Persistent knowledge | Files | Permanent |

### Memory Files

Located in the `memory/` directory:

```
memory/
├── MEMORY.md      # Curated important facts
├── USER.md        # User profile and preferences
├── SOUL.md        # Bot personality guidelines
├── TOOLS.md       # Environment-specific config
└── daily/
    └── 2025-02-10.md  # Daily activity logs
```

### How Memory Works

1. **Every message** is stored in short-term memory (per channel)
2. **Important information** is extracted and saved to MEMORY.md
3. **Before responding**, the agent searches memory for relevant context
4. **Daily logs** capture conversation summaries for later reference

---

## RAG System

Retrieval-Augmented Generation enables semantic search over channel history.

### How RAG Works

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Message   │────▶│   Embed     │────▶│   Vector    │
│   History   │     │   (OpenAI)  │     │   Store     │
└─────────────┘     └─────────────┘     └─────────────┘
                                              │
                                              ▼
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Similar   │◀────│   Search    │◀────│   Query     │
│   Messages  │     │   (cosine)  │     │   Embed     │
└─────────────┘     └─────────────┘     └─────────────┘
```

1. Messages are indexed periodically (embeddings generated)
2. When user asks about channel history, query is embedded
3. Cosine similarity finds most relevant messages
4. Context is added to LLM prompt for accurate answers

### RAG Storage

Located in `data/vectorstore/`:
- `documents.json` - Message metadata
- `embeddings.npy` - Embedding vectors

---

## Agent System

The agent is the "brain" of MoltBot, implementing the ReAct pattern (Reasoning + Acting).

### Agent Loop

```
┌───────────────────────────────────────────────────┐
│                    Agent Loop                      │
├───────────────────────────────────────────────────┤
│                                                    │
│  1. Receive message ─────────────────────────────▶│
│                                                    │
│  2. Assemble context (memory + RAG + history) ──▶│
│                                                    │
│  3. Call LLM with tools available ──────────────▶│
│                                                    │
│  4. Tool call? ─────┬─── Yes ─── Execute tool ────│
│                     │                    │        │
│                     │                    ▼        │
│                     └─── No ──── Return response ─│
│                              ▲           │        │
│                              └───────────┘        │
│                           (loop if tools used)    │
└───────────────────────────────────────────────────┘
```

### Context Assembly

Before each LLM call, the agent assembles:

1. **System prompt** (from SOUL.md)
2. **User profile** (from USER.md)
3. **Relevant memories** (searched by query)
4. **RAG context** (if asking about channel history)
5. **Conversation history** (recent messages)

---

## Tools & MCP

MoltBot can take actions through tools. MCP (Model Context Protocol) is used for external service integrations.

### Available Tools

| Tool | Description |
|------|-------------|
| `get_channel_messages` | Retrieve messages from a channel |
| `send_message` | Send a message to a channel |
| `list_channels` | List available channels |
| `set_reminder` | Set a one-time reminder |
| `schedule_recurring` | Schedule recurring messages |
| `create_github_issue` | Create a GitHub issue |
| `search_github_code` | Search code in repositories |
| `create_notion_page` | Create a Notion page |
| `search_notion` | Search Notion workspace |

### Adding New Tools

```python
from src.tools.registry import ToolRegistry

registry = ToolRegistry()

registry.register(
    name="my_tool",
    description="What the tool does (for LLM)",
    parameters={
        "type": "object",
        "properties": {
            "param1": {"type": "string", "description": "..."}
        },
        "required": ["param1"]
    },
    function=my_async_function
)
```

---

## Configuration

All configuration is via environment variables (`.env` file).

### Required Settings

| Variable | Description |
|----------|-------------|
| `DISCORD_BOT_TOKEN` | Your Discord bot token |
| `OPENAI_API_KEY` | Your OpenAI API key |

### Optional Settings

| Variable | Default | Description |
|----------|---------|-------------|
| `DISCORD_COMMAND_PREFIX` | `!` | Prefix for commands |
| `OPENAI_CHAT_MODEL` | `gpt-4o-mini` | LLM model to use |
| `OPENAI_EMBEDDING_MODEL` | `text-embedding-3-small` | Embedding model |
| `GITHUB_TOKEN` | None | GitHub personal access token |
| `NOTION_TOKEN` | None | Notion integration token |
| `LOG_LEVEL` | `INFO` | Logging level |

See `.env.example` for all options.

---

## Development

### Project Structure

```
DiscordBot/
├── main.py              # Entry point
├── requirements.txt     # Dependencies
├── .env.example         # Config template
├── .gitignore           # Git ignore rules
├── README.md            # This file
│
├── src/                 # Source code
│   ├── config.py        # Configuration
│   ├── types.py         # Data types
│   │
│   ├── agent/           # Agent system
│   │   ├── core.py      # Agent orchestration
│   │   └── context.py   # Context assembly
│   │
│   ├── memory/          # Memory system
│   │   ├── manager.py   # Memory facade
│   │   ├── short_term.py
│   │   ├── working.py
│   │   ├── long_term.py
│   │   └── recall.py    # Memory search
│   │
│   ├── rag/             # RAG system
│   │   ├── embeddings.py
│   │   ├── vectorstore.py
│   │   └── indexer.py   # Channel indexer
│   │
│   ├── tools/           # Tools/MCP
│   │   ├── registry.py
│   │   ├── discord_tools.py
│   │   ├── scheduler.py
│   │   ├── github_mcp.py
│   │   └── notion_mcp.py
│   │
│   └── discord/         # Discord integration
│       ├── bot.py       # Bot class
│       └── handlers.py  # Message handling
│
├── memory/              # Memory files (git-ignored)
│   ├── MEMORY.md
│   ├── USER.md
│   ├── SOUL.md
│   ├── TOOLS.md
│   └── daily/
│
└── data/                # Runtime data (git-ignored)
    ├── vectorstore/
    └── scheduled_tasks.json
```

### Running Tests

```bash
pytest tests/
```

### Debugging

Set `LOG_LEVEL=DEBUG` in `.env` for verbose logging.

---

## Educational Notes

This project is designed as a tutorial for building AI-powered Discord bots. Key concepts:

1. **Agent Pattern**: LLM decides what actions to take
2. **Tool Calling**: LLM can call functions to take actions
3. **RAG**: Enhance LLM knowledge with external data
4. **Memory Systems**: Give LLM context and persistence
5. **MCP Pattern**: Standardized external service integration

Each source file contains detailed comments explaining the code and design decisions.

---

## License

MIT License - feel free to use and modify.

---

## Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Make your changes with tests
4. Submit a pull request

---

*Built with ❤️ for learning and experimentation*
