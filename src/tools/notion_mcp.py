"""
=============================================================================
MoltBot Discord Assistant - Notion MCP Tools
=============================================================================

Tools for interacting with Notion via MCP (Model Context Protocol) pattern.

Available tools:
- create_page: Create a Notion page
- append_content: Append content to a page
- search_workspace: Search the Notion workspace

Educational Note:
-----------------
Notion's API uses blocks to represent page content. Each block is a
piece of content (paragraph, heading, list item, etc.). We create
pages with blocks to add rich content.

=============================================================================
"""

import logging
from typing import Optional

from notion_client import AsyncClient
from notion_client.errors import APIResponseError

from src.config import Config
from src.tools.registry import ToolRegistry


logger = logging.getLogger(__name__)


# Global Notion client
_notion: Optional[AsyncClient] = None
_config: Optional[Config] = None


def register_notion_tools(registry: ToolRegistry, config: Config) -> None:
    """
    Register all Notion MCP tools with the registry.
    
    Args:
        registry: ToolRegistry to register with
        config: Application config
    """
    global _notion, _config
    _config = config
    
    # Initialize Notion client if configured
    if config.notion_token:
        _notion = AsyncClient(auth=config.notion_token)
        logger.info("Notion client initialized")
    else:
        logger.warning("Notion not configured - tools will be limited")
    
    # -------------------------------------------------------------------------
    # Tool: create_page
    # -------------------------------------------------------------------------
    async def create_page(
        title: str,
        content: str,
        parent_page_id: Optional[str] = None
    ) -> str:
        """
        Create a new Notion page.
        
        Args:
            title: Page title
            content: Page content (will be added as paragraphs)
            parent_page_id: Parent page ID (uses default if not specified)
            
        Returns:
            Confirmation with page URL or error message
        """
        if not _notion:
            return "Notion not configured. Set NOTION_TOKEN in your .env file."
        
        try:
            # Use default parent if not specified
            parent_id = parent_page_id or _config.notion_default_parent_page_id
            if not parent_id:
                return "No parent page specified and no default configured."
            
            # Split content into paragraphs
            paragraphs = content.split("\n\n")
            
            # Build blocks
            blocks = []
            for para in paragraphs:
                if para.strip():
                    blocks.append({
                        "object": "block",
                        "type": "paragraph",
                        "paragraph": {
                            "rich_text": [
                                {
                                    "type": "text",
                                    "text": {"content": para.strip()}
                                }
                            ]
                        }
                    })
            
            # Create page
            page = await _notion.pages.create(
                parent={"page_id": parent_id},
                properties={
                    "title": {
                        "title": [
                            {
                                "type": "text",
                                "text": {"content": title}
                            }
                        ]
                    }
                },
                children=blocks
            )
            
            page_url = page.get("url", "URL not available")
            logger.info(f"Created Notion page: {page_url}")
            return f"✅ Notion page created: [{title}]({page_url})"
            
        except APIResponseError as e:
            logger.error(f"Notion API error: {e}")
            return f"Notion error: {e.body.get('message', str(e))}"
        except Exception as e:
            logger.error(f"Error creating page: {e}")
            return f"Error creating page: {str(e)}"
    
    registry.register(
        name="create_notion_page",
        description="Create a new Notion page. Use when asked to create a Notion page or document.",
        parameters={
            "type": "object",
            "properties": {
                "title": {
                    "type": "string",
                    "description": "Title of the page"
                },
                "content": {
                    "type": "string",
                    "description": "Content to add to the page (separate paragraphs with double newlines)"
                },
                "parent_page_id": {
                    "type": "string",
                    "description": "Parent page ID. Uses default if not specified."
                }
            },
            "required": ["title", "content"]
        },
        function=create_page
    )
    
    # -------------------------------------------------------------------------
    # Tool: append_content
    # -------------------------------------------------------------------------
    async def append_content(
        page_id: str,
        content: str
    ) -> str:
        """
        Append content to an existing Notion page.
        
        Args:
            page_id: Page ID to append to
            content: Content to append
            
        Returns:
            Confirmation or error message
        """
        if not _notion:
            return "Notion not configured. Set NOTION_TOKEN in your .env file."
        
        try:
            # Split content into paragraphs
            paragraphs = content.split("\n\n")
            
            # Build blocks
            blocks = []
            for para in paragraphs:
                if para.strip():
                    blocks.append({
                        "object": "block",
                        "type": "paragraph",
                        "paragraph": {
                            "rich_text": [
                                {
                                    "type": "text",
                                    "text": {"content": para.strip()}
                                }
                            ]
                        }
                    })
            
            # Append blocks
            await _notion.blocks.children.append(
                block_id=page_id,
                children=blocks
            )
            
            logger.info(f"Appended content to Notion page: {page_id}")
            return f"✅ Content appended to page {page_id}"
            
        except APIResponseError as e:
            logger.error(f"Notion API error: {e}")
            return f"Notion error: {e.body.get('message', str(e))}"
        except Exception as e:
            logger.error(f"Error appending content: {e}")
            return f"Error: {str(e)}"
    
    registry.register(
        name="append_notion_content",
        description="Append content to an existing Notion page.",
        parameters={
            "type": "object",
            "properties": {
                "page_id": {
                    "type": "string",
                    "description": "ID of the Notion page to append to"
                },
                "content": {
                    "type": "string",
                    "description": "Content to append (separate paragraphs with double newlines)"
                }
            },
            "required": ["page_id", "content"]
        },
        function=append_content
    )
    
    # -------------------------------------------------------------------------
    # Tool: search_workspace
    # -------------------------------------------------------------------------
    async def search_workspace(
        query: str,
        limit: int = 5
    ) -> str:
        """
        Search the Notion workspace.
        
        Args:
            query: Search query
            limit: Maximum results to return
            
        Returns:
            Formatted search results
        """
        if not _notion:
            return "Notion not configured. Set NOTION_TOKEN in your .env file."
        
        try:
            results = await _notion.search(
                query=query,
                page_size=limit
            )
            
            output = []
            for result in results.get("results", []):
                if result["object"] == "page":
                    # Extract title
                    title_prop = result.get("properties", {}).get("title", {})
                    if title_prop:
                        title_arr = title_prop.get("title", [])
                        title = title_arr[0]["plain_text"] if title_arr else "Untitled"
                    else:
                        title = "Untitled"
                    
                    url = result.get("url", "#")
                    output.append(f"- [{title}]({url})")
            
            if not output:
                return f"No results found for: {query}"
            
            return f"🔍 **Notion Search Results for '{query}':**\n" + "\n".join(output)
            
        except APIResponseError as e:
            logger.error(f"Notion API error: {e}")
            return f"Notion error: {e.body.get('message', str(e))}"
        except Exception as e:
            logger.error(f"Error searching: {e}")
            return f"Error: {str(e)}"
    
    registry.register(
        name="search_notion",
        description="Search the Notion workspace for pages and content.",
        parameters={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search query"
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum results to return",
                    "default": 5
                }
            },
            "required": ["query"]
        },
        function=search_workspace
    )
    
    logger.info("Registered Notion MCP tools")
