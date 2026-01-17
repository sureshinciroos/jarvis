"""
Base Agent Class for Jarvis MCP Server

All agents should inherit from this base class to ensure
consistent interface and behavior.
"""

import logging
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from datetime import datetime


class BaseAgent(ABC):
    """Abstract base class for all Jarvis agents"""

    def __init__(self, name: str, config: Dict[str, Any]):
        """
        Initialize the base agent

        Args:
            name: Agent name/identifier
            config: Agent-specific configuration
        """
        self.name = name
        self.config = config
        self.enabled = config.get("enabled", True)
        self.priority = config.get("priority", 999)
        self.logger = self._setup_logger()
        self.cache = {}
        self.cache_ttl = config.get("cache_ttl", 3600)

        if self.enabled:
            self.logger.info(f"{self.name} agent initialized")

    def _setup_logger(self) -> logging.Logger:
        """Setup agent-specific logger"""
        logger = logging.getLogger(f"jarvis.agent.{self.name}")
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)
            logger.setLevel(logging.INFO)
        return logger

    @abstractmethod
    async def execute(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute the agent's main functionality

        Args:
            task: Task parameters and context

        Returns:
            Dict containing agent results

        Raises:
            Exception: If execution fails
        """
        pass

    def validate_config(self) -> bool:
        """
        Validate agent configuration

        Returns:
            True if configuration is valid, False otherwise
        """
        return True

    def get_cached(self, key: str) -> Optional[Any]:
        """Get value from cache if not expired"""
        if key in self.cache:
            cached_data, timestamp = self.cache[key]
            if (datetime.now() - timestamp).seconds < self.cache_ttl:
                self.logger.debug(f"Cache hit for key: {key}")
                return cached_data
            else:
                self.logger.debug(f"Cache expired for key: {key}")
                del self.cache[key]
        return None

    def set_cached(self, key: str, value: Any) -> None:
        """Set value in cache with current timestamp"""
        self.cache[key] = (value, datetime.now())
        self.logger.debug(f"Cached value for key: {key}")

    def clear_cache(self) -> None:
        """Clear all cached data"""
        self.cache.clear()
        self.logger.info("Cache cleared")

    def get_status(self) -> Dict[str, Any]:
        """
        Get agent status information

        Returns:
            Dict containing agent status
        """
        return {
            "name": self.name,
            "enabled": self.enabled,
            "priority": self.priority,
            "cache_size": len(self.cache),
            "status": "operational" if self.enabled else "disabled"
        }

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}(name='{self.name}', enabled={self.enabled})>"
