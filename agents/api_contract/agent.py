"""
API Contract Agent

Searches and retrieves API documentation from git repositories
"""

import os
import re
import asyncio
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime
import fnmatch

import sys
sys.path.append(str(Path(__file__).parent.parent))
from base_agent import BaseAgent


class ApiContractAgent(BaseAgent):
    """Agent for searching and retrieving API contract documentation"""

    def __init__(self, config: Dict[str, Any]):
        super().__init__("api_contract", config)
        self.repo_path = Path(config.get("repo_path", ""))
        self.search_paths = config.get("search_paths", ["docs/api", "api-contracts"])
        self.file_patterns = config.get("file_patterns", ["*.md", "*.yaml", "*.json"])
        self.cache_enabled = config.get("cache_enabled", True)

        # Validate configuration after setting attributes
        if self.enabled and not self.validate_config():
            self.logger.warning(f"{self.name} agent configuration validation failed")
            self.enabled = False

    def validate_config(self) -> bool:
        """Validate agent configuration"""
        if not self.repo_path or not self.repo_path.exists():
            self.logger.error(f"API docs repository path not found: {self.repo_path}")
            return False
        return True

    async def execute(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute API contract search

        Args:
            task: {
                "component_name": "UserManagement",
                "search_type": "fuzzy|exact|regex",
                "include_related": bool
            }

        Returns:
            Dict with API contract information
        """
        try:
            component_name = task.get("component_name", "")
            search_type = task.get("search_type", "fuzzy")
            include_related = task.get("include_related", True)

            if not component_name:
                return {
                    "status": "error",
                    "error": "component_name is required",
                    "agent": self.name
                }

            # Check cache
            cache_key = f"{component_name}:{search_type}:{include_related}"
            if self.cache_enabled:
                cached_result = self.get_cached(cache_key)
                if cached_result:
                    self.logger.info(f"Returning cached result for {component_name}")
                    cached_result["from_cache"] = True
                    return cached_result

            # Search for API contracts
            self.logger.info(f"Searching API contracts for: {component_name}")
            search_results = await self._search_contracts(
                component_name,
                search_type,
                include_related
            )

            if not search_results:
                result = {
                    "status": "not_found",
                    "found": False,
                    "component_name": component_name,
                    "searched_paths": [str(p) for p in self._get_search_directories()],
                    "agent": self.name,
                    "timestamp": datetime.now().isoformat()
                }
            else:
                endpoints = await self._extract_endpoints(search_results)
                result = {
                    "status": "success",
                    "found": True,
                    "component_name": component_name,
                    "endpoints": endpoints,
                    "source_files": [str(f) for f in search_results],
                    "agent": self.name,
                    "timestamp": datetime.now().isoformat()
                }

            # Cache result
            if self.cache_enabled:
                self.set_cached(cache_key, result)

            return result

        except Exception as e:
            self.logger.error(f"API contract search failed: {e}", exc_info=True)
            return {
                "status": "error",
                "error": str(e),
                "agent": self.name
            }

    async def _search_contracts(
        self,
        component_name: str,
        search_type: str,
        include_related: bool
    ) -> List[Path]:
        """Search for API contract files"""
        matching_files = []

        for search_dir in self._get_search_directories():
            if not search_dir.exists():
                self.logger.warning(f"Search directory not found: {search_dir}")
                continue

            for file_pattern in self.file_patterns:
                for file_path in search_dir.rglob(file_pattern):
                    if await self._file_matches(file_path, component_name, search_type):
                        matching_files.append(file_path)

        # Remove duplicates
        matching_files = list(set(matching_files))

        self.logger.info(f"Found {len(matching_files)} matching files")
        return matching_files

    def _get_search_directories(self) -> List[Path]:
        """Get list of directories to search"""
        dirs = []
        for search_path in self.search_paths:
            full_path = self.repo_path / search_path
            if full_path.exists():
                dirs.append(full_path)
        return dirs

    async def _file_matches(
        self,
        file_path: Path,
        component_name: str,
        search_type: str
    ) -> bool:
        """Check if file matches search criteria"""
        file_name = file_path.stem.lower()
        component_lower = component_name.lower()

        # Convert component name variations
        component_kebab = component_lower.replace(" ", "-").replace("_", "-")
        component_snake = component_lower.replace(" ", "_").replace("-", "_")
        component_camel = ''.join(word.capitalize() for word in component_lower.split())

        search_terms = [
            component_lower,
            component_kebab,
            component_snake,
            component_camel.lower()
        ]

        if search_type == "exact":
            return file_name in search_terms
        elif search_type == "fuzzy":
            # Check if any search term is in the filename
            if any(term in file_name for term in search_terms):
                return True
            # Check file content
            return await self._content_matches(file_path, search_terms)
        elif search_type == "regex":
            pattern = re.compile(component_name, re.IGNORECASE)
            return bool(pattern.search(file_name))

        return False

    async def _content_matches(self, file_path: Path, search_terms: List[str]) -> bool:
        """Check if file content contains search terms"""
        try:
            content = file_path.read_text(encoding='utf-8').lower()
            return any(term in content for term in search_terms)
        except Exception as e:
            self.logger.warning(f"Failed to read file {file_path}: {e}")
            return False

    async def _extract_endpoints(self, files: List[Path]) -> List[Dict[str, Any]]:
        """Extract API endpoint information from files"""
        endpoints = []

        for file_path in files:
            try:
                content = file_path.read_text(encoding='utf-8')

                if file_path.suffix == '.md':
                    endpoints.extend(self._parse_markdown(content, file_path))
                elif file_path.suffix in ['.yaml', '.yml']:
                    endpoints.extend(self._parse_yaml(content, file_path))
                elif file_path.suffix == '.json':
                    endpoints.extend(self._parse_json(content, file_path))
                else:
                    # Generic text extraction
                    endpoints.append({
                        "source": str(file_path),
                        "content": content[:500],  # First 500 chars
                        "type": "raw"
                    })

            except Exception as e:
                self.logger.warning(f"Failed to parse file {file_path}: {e}")

        return endpoints

    def _parse_markdown(self, content: str, file_path: Path) -> List[Dict[str, Any]]:
        """Parse markdown API documentation"""
        endpoints = []

        # Look for common patterns in markdown API docs
        # Pattern: ## GET /api/users
        pattern = r'##\s+(GET|POST|PUT|DELETE|PATCH)\s+([^\n]+)'
        matches = re.finditer(pattern, content, re.MULTILINE | re.IGNORECASE)

        for match in matches:
            method = match.group(1).upper()
            path = match.group(2).strip()

            # Extract description (text after the endpoint until next heading)
            start_pos = match.end()
            next_heading = re.search(r'\n##', content[start_pos:])
            end_pos = next_heading.start() + start_pos if next_heading else len(content)
            description = content[start_pos:end_pos].strip()[:200]  # First 200 chars

            endpoints.append({
                "method": method,
                "path": path,
                "description": description,
                "source": str(file_path),
                "type": "rest"
            })

        # If no structured endpoints found, return file summary
        if not endpoints:
            endpoints.append({
                "source": str(file_path),
                "content": content[:500],
                "type": "markdown"
            })

        return endpoints

    def _parse_yaml(self, content: str, file_path: Path) -> List[Dict[str, Any]]:
        """Parse YAML API documentation (OpenAPI/Swagger)"""
        try:
            import yaml
            data = yaml.safe_load(content)

            endpoints = []

            # OpenAPI format
            if 'paths' in data:
                for path, methods in data['paths'].items():
                    for method, details in methods.items():
                        if isinstance(details, dict):
                            endpoints.append({
                                "method": method.upper(),
                                "path": path,
                                "description": details.get('summary', details.get('description', '')),
                                "source": str(file_path),
                                "type": "openapi"
                            })

            if not endpoints:
                endpoints.append({
                    "source": str(file_path),
                    "content": str(data)[:500],
                    "type": "yaml"
                })

            return endpoints

        except ImportError:
            self.logger.warning("PyYAML not installed, skipping YAML parsing")
            return [{
                "source": str(file_path),
                "content": content[:500],
                "type": "yaml_raw"
            }]
        except Exception as e:
            self.logger.warning(f"Failed to parse YAML: {e}")
            return []

    def _parse_json(self, content: str, file_path: Path) -> List[Dict[str, Any]]:
        """Parse JSON API documentation"""
        try:
            import json
            data = json.loads(content)

            # Try to extract endpoint information
            endpoints = []

            # Postman collection format
            if 'item' in data:
                for item in data['item']:
                    if 'request' in item:
                        request = item['request']
                        endpoints.append({
                            "method": request.get('method', 'GET'),
                            "path": request.get('url', {}).get('raw', ''),
                            "description": item.get('name', ''),
                            "source": str(file_path),
                            "type": "postman"
                        })

            if not endpoints:
                endpoints.append({
                    "source": str(file_path),
                    "content": json.dumps(data, indent=2)[:500],
                    "type": "json"
                })

            return endpoints

        except Exception as e:
            self.logger.warning(f"Failed to parse JSON: {e}")
            return []
