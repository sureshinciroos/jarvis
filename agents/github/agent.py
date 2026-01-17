"""
GitHub Agent

Creates and manages GitHub issues, PRs, and labels
"""

import os
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime

import sys
sys.path.append(str(Path(__file__).parent.parent))
from base_agent import BaseAgent


class GitHubAgent(BaseAgent):
    """Agent for managing GitHub issues and pull requests"""

    def __init__(self, config: Dict[str, Any]):
        super().__init__("github", config)
        self.token = config.get("token") or os.getenv("GITHUB_TOKEN")
        self.repo_owner = config.get("repo_owner") or os.getenv("GITHUB_REPO_OWNER")
        self.repo_name = config.get("repo_name") or os.getenv("GITHUB_REPO_NAME")
        self.default_labels = config.get("default_labels", ["api-docs", "auto-generated"])
        self.default_assignees = config.get("default_assignees", [])
        self.issue_template = config.get("issue_template", "")
        self.check_duplicates = config.get("check_duplicates", True)

        self.github = None
        self.repo = None

        # Validate and initialize after setting attributes
        if self.enabled:
            if self.validate_config():
                self._initialize_github()
            else:
                self.logger.warning(f"{self.name} agent configuration validation failed")
                self.enabled = False

    def validate_config(self) -> bool:
        """Validate GitHub configuration"""
        if not self.token:
            self.logger.error("GitHub token not provided")
            return False
        if not self.repo_owner or not self.repo_name:
            self.logger.error("GitHub repository owner/name not provided")
            return False
        return True

    def _initialize_github(self) -> bool:
        """Initialize GitHub API client"""
        try:
            from github import Github
            self.github = Github(self.token)
            self.repo = self.github.get_repo(f"{self.repo_owner}/{self.repo_name}")

            # Test connection
            _ = self.repo.name
            self.logger.info(f"Connected to GitHub repo: {self.repo_owner}/{self.repo_name}")
            return True

        except ImportError:
            self.logger.error("PyGithub not installed. Run: pip install PyGithub")
            self.enabled = False
            return False
        except Exception as e:
            self.logger.error(f"Failed to initialize GitHub client: {e}")
            self.enabled = False
            return False

    async def execute(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute GitHub operation

        Args:
            task: {
                "action": "create_issue|update_issue|create_pr",
                "title": "Issue title",
                "body": "Issue body",
                "labels": ["label1"],
                "assignees": ["user1"],
                "component_name": "UserManagement",
                "check_duplicates": bool
            }

        Returns:
            Dict with operation results
        """
        if not self.enabled:
            return {
                "status": "error",
                "error": "GitHub agent is not enabled or not configured properly",
                "agent": self.name
            }

        try:
            action = task.get("action", "create_issue")

            if action == "create_issue":
                return await self._create_issue(task)
            elif action == "update_issue":
                return await self._update_issue(task)
            elif action == "search_issues":
                return await self._search_issues(task)
            else:
                return {
                    "status": "error",
                    "error": f"Unknown action: {action}",
                    "agent": self.name
                }

        except Exception as e:
            self.logger.error(f"GitHub operation failed: {e}", exc_info=True)
            return {
                "status": "error",
                "error": str(e),
                "agent": self.name
            }

    async def _create_issue(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """Create a GitHub issue"""
        try:
            title = task.get("title", "")
            body = task.get("body", "")
            labels = task.get("labels", []) + self.default_labels
            assignees = task.get("assignees", []) + self.default_assignees
            component_name = task.get("component_name", "")
            check_duplicates = task.get("check_duplicates", self.check_duplicates)
            figma_url = task.get("figma_url", "")
            context = task.get("context", "")

            # Generate title if not provided
            if not title and component_name:
                title = f"Missing API documentation for {component_name}"

            # Generate body from template if not provided
            if not body and self.issue_template:
                body = self._format_issue_template(
                    component_name=component_name,
                    context=context,
                    figma_url=figma_url
                )
            elif not body:
                body = self._generate_default_body(component_name, figma_url)

            # Check for duplicates
            duplicate_issue = None
            if check_duplicates:
                duplicate_issue = await self._find_duplicate_issue(title, component_name)
                if duplicate_issue:
                    self.logger.info(f"Duplicate issue found: #{duplicate_issue.number}")
                    return {
                        "status": "duplicate",
                        "created": False,
                        "duplicate_found": True,
                        "issue_number": duplicate_issue.number,
                        "issue_url": duplicate_issue.html_url,
                        "agent": self.name,
                        "timestamp": datetime.now().isoformat()
                    }

            # Create issue
            self.logger.info(f"Creating GitHub issue: {title}")
            issue = self.repo.create_issue(
                title=title,
                body=body,
                labels=labels,
                assignees=assignees
            )

            self.logger.info(f"Issue created: #{issue.number}")

            return {
                "status": "success",
                "created": True,
                "duplicate_found": False,
                "issue_number": issue.number,
                "issue_url": issue.html_url,
                "title": title,
                "labels_added": labels,
                "assignees_added": assignees,
                "agent": self.name,
                "timestamp": datetime.now().isoformat()
            }

        except Exception as e:
            self.logger.error(f"Failed to create issue: {e}", exc_info=True)
            raise

    async def _find_duplicate_issue(
        self,
        title: str,
        component_name: str
    ) -> Optional[Any]:
        """Search for duplicate issues"""
        try:
            # Search open issues with similar title
            query = f"{component_name} in:title repo:{self.repo_owner}/{self.repo_name} is:open is:issue"

            issues = self.github.search_issues(query=query)

            for issue in issues:
                # Check if title is similar
                if title.lower() in issue.title.lower() or issue.title.lower() in title.lower():
                    return issue

            return None

        except Exception as e:
            self.logger.warning(f"Duplicate search failed: {e}")
            return None

    async def _update_issue(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """Update an existing GitHub issue"""
        try:
            issue_number = task.get("issue_number")
            if not issue_number:
                return {
                    "status": "error",
                    "error": "issue_number is required",
                    "agent": self.name
                }

            issue = self.repo.get_issue(issue_number)

            # Update fields
            if "title" in task:
                issue.edit(title=task["title"])
            if "body" in task:
                issue.edit(body=task["body"])
            if "labels" in task:
                issue.set_labels(*task["labels"])
            if "assignees" in task:
                issue.edit(assignees=task["assignees"])
            if "state" in task:
                issue.edit(state=task["state"])

            # Add comment if provided
            if "comment" in task:
                issue.create_comment(task["comment"])

            return {
                "status": "success",
                "updated": True,
                "issue_number": issue_number,
                "issue_url": issue.html_url,
                "agent": self.name,
                "timestamp": datetime.now().isoformat()
            }

        except Exception as e:
            self.logger.error(f"Failed to update issue: {e}", exc_info=True)
            raise

    async def _search_issues(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """Search GitHub issues"""
        try:
            query = task.get("query", "")
            state = task.get("state", "open")  # open, closed, all
            labels = task.get("labels", [])

            # Build search query
            search_query = f"repo:{self.repo_owner}/{self.repo_name} is:issue is:{state}"

            if query:
                search_query += f" {query}"

            if labels:
                for label in labels:
                    search_query += f" label:{label}"

            issues = self.github.search_issues(query=search_query)

            results = []
            for issue in issues[:10]:  # Limit to 10 results
                results.append({
                    "number": issue.number,
                    "title": issue.title,
                    "state": issue.state,
                    "url": issue.html_url,
                    "labels": [label.name for label in issue.labels],
                    "created_at": issue.created_at.isoformat()
                })

            return {
                "status": "success",
                "issues": results,
                "total_count": issues.totalCount,
                "agent": self.name,
                "timestamp": datetime.now().isoformat()
            }

        except Exception as e:
            self.logger.error(f"Failed to search issues: {e}", exc_info=True)
            raise

    def _format_issue_template(
        self,
        component_name: str,
        context: str,
        figma_url: str
    ) -> str:
        """Format issue body from template"""
        return self.issue_template.format(
            component_name=component_name,
            context=context or "No additional context provided",
            figma_url=figma_url or "N/A"
        )

    def _generate_default_body(self, component_name: str, figma_url: str) -> str:
        """Generate default issue body"""
        body = f"## Missing API Documentation\n\n"
        body += f"**Component**: {component_name}\n\n"
        body += f"### What's Needed\n\n"
        body += f"- API endpoint documentation\n"
        body += f"- Request/Response schemas\n"
        body += f"- Error handling details\n"
        body += f"- Authentication requirements\n\n"

        if figma_url:
            body += f"### Design Reference\n\n"
            body += f"{figma_url}\n\n"

        body += f"### Generated By\n\n"
        body += f"Jarvis MCP Server - Auto-generated issue\n\n"
        body += f"_Created: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}_\n"

        return body

    def get_status(self) -> Dict[str, Any]:
        """Get GitHub agent status"""
        status = super().get_status()

        if self.enabled and self.repo:
            try:
                status["repo"] = f"{self.repo_owner}/{self.repo_name}"
                status["authenticated_user"] = self.github.get_user().login
            except Exception as e:
                status["connection_error"] = str(e)

        return status
