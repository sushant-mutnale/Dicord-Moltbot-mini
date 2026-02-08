"""
=============================================================================
MoltBot Discord Assistant - GitHub MCP Tools
=============================================================================

Tools for interacting with GitHub via MCP (Model Context Protocol) pattern.

Available tools:
- create_issue: Create a GitHub issue
- list_repos: List accessible repositories
- search_code: Search code across repositories

Educational Note:
-----------------
MCP (Model Context Protocol) is a pattern where external services are
exposed as tool endpoints. The LLM can call these tools to interact
with external systems.

For GitHub, we use the PyGithub library to interact with the GitHub API.

=============================================================================
"""

import logging
from typing import Optional

from github import Github, GithubException

from src.config import Config
from src.tools.registry import ToolRegistry


logger = logging.getLogger(__name__)


# Global GitHub client
_github: Optional[Github] = None
_config: Optional[Config] = None


def register_github_tools(registry: ToolRegistry, config: Config) -> None:
    """
    Register all GitHub MCP tools with the registry.
    
    Educational Note:
    -----------------
    We check if GitHub is configured before registering tools.
    If not configured, we register stub tools that explain the issue.
    
    Args:
        registry: ToolRegistry to register with
        config: Application config
    """
    global _github, _config
    _config = config
    
    # Initialize GitHub client if configured
    if config.github_token:
        _github = Github(config.github_token)
        logger.info("GitHub client initialized")
    else:
        logger.warning("GitHub not configured - tools will be limited")
    
    # -------------------------------------------------------------------------
    # Tool: create_issue
    # -------------------------------------------------------------------------
    async def create_issue(
        title: str,
        body: str,
        repo: Optional[str] = None,
        labels: Optional[str] = None
    ) -> str:
        """
        Create a GitHub issue.
        
        Args:
            title: Issue title
            body: Issue body/description
            repo: Repository in format 'owner/repo' (uses default if not specified)
            labels: Comma-separated list of labels
            
        Returns:
            Confirmation with issue URL or error message
        """
        if not _github:
            return "GitHub not configured. Set GITHUB_TOKEN in your .env file."
        
        try:
            # Use default repo if not specified
            repo_name = repo or _config.github_default_repo
            if not repo_name:
                return "No repository specified and no default configured."
            
            # Get repository
            repository = _github.get_repo(repo_name)
            
            # Parse labels
            label_list = []
            if labels:
                label_list = [l.strip() for l in labels.split(",")]
            
            # Create issue
            issue = repository.create_issue(
                title=title,
                body=body,
                labels=label_list if label_list else None
            )
            
            logger.info(f"Created GitHub issue: {issue.html_url}")
            return f"✅ Issue created: [{issue.title}]({issue.html_url})"
            
        except GithubException as e:
            logger.error(f"GitHub API error: {e}")
            return f"GitHub error: {e.data.get('message', str(e))}"
        except Exception as e:
            logger.error(f"Error creating issue: {e}")
            return f"Error creating issue: {str(e)}"
    
    registry.register(
        name="create_github_issue",
        description="Create a GitHub issue. Use when asked to create an issue, report a bug, or track a task on GitHub.",
        parameters={
            "type": "object",
            "properties": {
                "title": {
                    "type": "string",
                    "description": "Title of the issue"
                },
                "body": {
                    "type": "string",
                    "description": "Body/description of the issue (supports Markdown)"
                },
                "repo": {
                    "type": "string",
                    "description": "Repository in format 'owner/repo'. Uses default if not specified."
                },
                "labels": {
                    "type": "string",
                    "description": "Comma-separated list of labels (e.g., 'bug,high-priority')"
                }
            },
            "required": ["title", "body"]
        },
        function=create_issue
    )
    
    # -------------------------------------------------------------------------
    # Tool: list_repos
    # -------------------------------------------------------------------------
    async def list_repos(limit: int = 10) -> str:
        """
        List repositories accessible to the authenticated user.
        
        Args:
            limit: Maximum repositories to list
            
        Returns:
            Formatted list of repositories
        """
        if not _github:
            return "GitHub not configured. Set GITHUB_TOKEN in your .env file."
        
        try:
            user = _github.get_user()
            repos = []
            
            for repo in user.get_repos(sort='updated')[:limit]:
                repos.append(f"- [{repo.full_name}]({repo.html_url})")
            
            if not repos:
                return "No repositories found."
            
            return "📚 **Your Repositories:**\n" + "\n".join(repos)
            
        except GithubException as e:
            logger.error(f"GitHub API error: {e}")
            return f"GitHub error: {e.data.get('message', str(e))}"
        except Exception as e:
            logger.error(f"Error listing repos: {e}")
            return f"Error: {str(e)}"
    
    registry.register(
        name="list_github_repos",
        description="List GitHub repositories accessible to the bot.",
        parameters={
            "type": "object",
            "properties": {
                "limit": {
                    "type": "integer",
                    "description": "Maximum number of repositories to list",
                    "default": 10
                }
            }
        },
        function=list_repos
    )
    
    # -------------------------------------------------------------------------
    # Tool: search_code
    # -------------------------------------------------------------------------
    async def search_code(
        query: str,
        repo: Optional[str] = None,
        limit: int = 5
    ) -> str:
        """
        Search for code across repositories.
        
        Args:
            query: Search query
            repo: Optional repository to search in
            limit: Maximum results to return
            
        Returns:
            Formatted search results
        """
        if not _github:
            return "GitHub not configured. Set GITHUB_TOKEN in your .env file."
        
        try:
            # Build search query
            search_query = query
            if repo:
                search_query += f" repo:{repo}"
            elif _config.github_default_repo:
                search_query += f" repo:{_config.github_default_repo}"
            
            # Search
            results = _github.search_code(search_query)
            
            # Format results
            output = []
            for i, result in enumerate(results[:limit]):
                file_path = result.path
                repo_name = result.repository.full_name
                html_url = result.html_url
                output.append(f"- [{repo_name}/{file_path}]({html_url})")
            
            if not output:
                return f"No results found for: {query}"
            
            return f"🔍 **Code Search Results for '{query}':**\n" + "\n".join(output)
            
        except GithubException as e:
            logger.error(f"GitHub API error: {e}")
            return f"GitHub error: {e.data.get('message', str(e))}"
        except Exception as e:
            logger.error(f"Error searching code: {e}")
            return f"Error: {str(e)}"
    
    registry.register(
        name="search_github_code",
        description="Search for code across GitHub repositories.",
        parameters={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Search query for code"
                },
                "repo": {
                    "type": "string",
                    "description": "Optional specific repository to search in (format: owner/repo)"
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum results to return",
                    "default": 5
                }
            },
            "required": ["query"]
        },
        function=search_code
    )
    
    # -------------------------------------------------------------------------
    # Tool: get_repo_issues
    # -------------------------------------------------------------------------
    async def get_repo_issues(
        repo: Optional[str] = None,
        state: str = "open",
        limit: int = 10
    ) -> str:
        """
        Get issues from a repository.
        
        Args:
            repo: Repository in format 'owner/repo'
            state: Issue state ('open', 'closed', 'all')
            limit: Maximum issues to return
            
        Returns:
            Formatted list of issues
        """
        if not _github:
            return "GitHub not configured. Set GITHUB_TOKEN in your .env file."
        
        try:
            repo_name = repo or _config.github_default_repo
            if not repo_name:
                return "No repository specified and no default configured."
            
            repository = _github.get_repo(repo_name)
            issues = repository.get_issues(state=state)
            
            output = []
            for i, issue in enumerate(issues[:limit]):
                labels_str = ", ".join([l.name for l in issue.labels]) or "no labels"
                output.append(
                    f"- [#{issue.number}]({issue.html_url}) {issue.title} ({labels_str})"
                )
            
            if not output:
                return f"No {state} issues found in {repo_name}."
            
            return f"📋 **Issues in {repo_name} ({state}):**\n" + "\n".join(output)
            
        except GithubException as e:
            logger.error(f"GitHub API error: {e}")
            return f"GitHub error: {e.data.get('message', str(e))}"
        except Exception as e:
            logger.error(f"Error getting issues: {e}")
            return f"Error: {str(e)}"
    
    registry.register(
        name="get_github_issues",
        description="Get issues from a GitHub repository.",
        parameters={
            "type": "object",
            "properties": {
                "repo": {
                    "type": "string",
                    "description": "Repository in format 'owner/repo'. Uses default if not specified."
                },
                "state": {
                    "type": "string",
                    "description": "Issue state: 'open', 'closed', or 'all'",
                    "default": "open",
                    "enum": ["open", "closed", "all"]
                },
                "limit": {
                    "type": "integer",
                    "description": "Maximum issues to return",
                    "default": 10
                }
            }
        },
        function=get_repo_issues
    )
    
    logger.info("Registered GitHub MCP tools")
