"""
Jarvis Orchestrator

Coordinates multiple agents to execute complex tasks
"""

import asyncio
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

from agents import ApiContractAgent, GitHubAgent, E2EAgent, BaseAgent


class JarvisOrchestrator:
    """Main orchestrator that coordinates agent execution"""

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize the orchestrator

        Args:
            config: Full Jarvis configuration
        """
        self.config = config
        self.agents: Dict[str, BaseAgent] = {}
        self.task_flows = config.get("orchestration", {}).get("task_flows", {})
        self.max_concurrent_agents = config.get("jarvis", {}).get("max_concurrent_agents", 5)
        self.timeout = config.get("jarvis", {}).get("timeout", 300)
        self.logger = self._setup_logger()

        self._initialize_agents()

    def _setup_logger(self) -> logging.Logger:
        """Setup orchestrator logger"""
        logger = logging.getLogger("jarvis.orchestrator")
        if not logger.handlers:
            handler = logging.StreamHandler()
            formatter = logging.Formatter(
                '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
            handler.setFormatter(formatter)
            logger.addHandler(handler)
            log_level = self.config.get("jarvis", {}).get("log_level", "INFO")
            logger.setLevel(getattr(logging, log_level))
        return logger

    def _initialize_agents(self):
        """Initialize all configured agents"""
        agents_config = self.config.get("agents", {})

        # Initialize API Contract Agent
        if "api_contract" in agents_config:
            agent_config = agents_config["api_contract"]
            if agent_config.get("enabled", True):
                try:
                    self.agents["api_contract"] = ApiContractAgent(agent_config)
                    self.logger.info("API Contract Agent initialized")
                except Exception as e:
                    self.logger.error(f"Failed to initialize API Contract Agent: {e}")

        # Initialize GitHub Agent
        if "github" in agents_config:
            agent_config = agents_config["github"]
            if agent_config.get("enabled", True):
                try:
                    self.agents["github"] = GitHubAgent(agent_config)
                    self.logger.info("GitHub Agent initialized")
                except Exception as e:
                    self.logger.error(f"Failed to initialize GitHub Agent: {e}")

        # Initialize E2E Agent
        if "e2e" in agents_config:
            agent_config = agents_config["e2e"]
            if agent_config.get("enabled", True):
                try:
                    self.agents["e2e"] = E2EAgent(agent_config)
                    self.logger.info("E2E Agent initialized")
                except Exception as e:
                    self.logger.error(f"Failed to initialize E2E Agent: {e}")

        # TODO: Initialize additional agents here
        # if "slack" in agents_config:
        #     self.agents["slack"] = SlackAgent(agents_config["slack"])

        self.logger.info(f"Initialized {len(self.agents)} agents")

    async def orchestrate(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        Main orchestration method

        Args:
            task: {
                "task_type": "generate_component_with_api",
                "figmaUrl": "...",
                "componentName": "UserManagement",
                "context": {...}
            }

        Returns:
            Aggregated results from all agents
        """
        start_time = datetime.now()
        task_type = task.get("task_type", "generic")

        self.logger.info(f"Orchestrating task: {task_type}")

        try:
            # Get execution plan for this task type
            execution_plan = self._create_execution_plan(task_type, task)

            # Execute plan
            results = await self._execute_plan(execution_plan, task)

            # Apply post-processing logic
            final_results = await self._post_process(task, results)

            execution_time = (datetime.now() - start_time).total_seconds()

            return {
                "status": "success",
                "task_type": task_type,
                "agents_executed": list(results.keys()),
                "results": final_results,
                "execution_time": execution_time,
                "recommendations": self._generate_recommendations(task, final_results),
                "timestamp": datetime.now().isoformat()
            }

        except Exception as e:
            self.logger.error(f"Orchestration failed: {e}", exc_info=True)
            execution_time = (datetime.now() - start_time).total_seconds()

            return {
                "status": "error",
                "error": str(e),
                "task_type": task_type,
                "execution_time": execution_time,
                "timestamp": datetime.now().isoformat()
            }

    def _create_execution_plan(
        self,
        task_type: str,
        task: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """
        Create execution plan based on task type

        Returns:
            List of agent execution steps
        """
        # Check if we have a predefined flow for this task type
        if task_type in self.task_flows:
            plan = self.task_flows[task_type]
            self.logger.info(f"Using predefined flow for {task_type}")
            return plan

        # Default plan based on task type
        if task_type == "generate_component_with_api":
            return [
                {
                    "agent": "api_contract",
                    "on_success": "continue",
                    "on_failure": "continue"
                },
                {
                    "agent": "github",
                    "condition": "api_contract.found == false",
                    "on_success": "continue",
                    "on_failure": "log_error"
                }
            ]
        elif task_type == "search_api_docs":
            return [
                {
                    "agent": "api_contract",
                    "on_success": "return",
                    "on_failure": "return_error"
                }
            ]
        elif task_type == "create_documentation_issue":
            return [
                {
                    "agent": "github",
                    "on_success": "return",
                    "on_failure": "return_error"
                }
            ]
        else:
            # Generic plan - try API contract agent
            return [
                {
                    "agent": "api_contract",
                    "on_success": "return",
                    "on_failure": "return"
                }
            ]

    async def _execute_plan(
        self,
        plan: List[Dict[str, Any]],
        task: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Execute the plan step by step"""
        results = {}

        for step in plan:
            agent_name = step.get("agent")

            # Check if agent exists and is enabled
            if agent_name not in self.agents:
                self.logger.warning(f"Agent {agent_name} not found, skipping")
                continue

            agent = self.agents[agent_name]
            if not agent.enabled:
                self.logger.warning(f"Agent {agent_name} is disabled, skipping")
                continue

            # Check condition
            if "condition" in step:
                if not self._evaluate_condition(step["condition"], results):
                    self.logger.info(f"Condition not met for {agent_name}, skipping")
                    continue

            # Execute agent
            self.logger.info(f"Executing agent: {agent_name}")
            try:
                agent_task = self._prepare_agent_task(agent_name, task, results)
                agent_result = await asyncio.wait_for(
                    agent.execute(agent_task),
                    timeout=self.timeout
                )
                results[agent_name] = agent_result

                # Handle result based on status
                if agent_result.get("status") == "error":
                    self.logger.error(f"Agent {agent_name} failed: {agent_result.get('error')}")
                    if step.get("on_failure") == "return_error":
                        break
                else:
                    self.logger.info(f"Agent {agent_name} completed successfully")
                    if step.get("on_success") == "return":
                        break

            except asyncio.TimeoutError:
                self.logger.error(f"Agent {agent_name} timed out")
                results[agent_name] = {
                    "status": "error",
                    "error": "Agent execution timed out",
                    "agent": agent_name
                }
            except Exception as e:
                self.logger.error(f"Agent {agent_name} failed: {e}", exc_info=True)
                results[agent_name] = {
                    "status": "error",
                    "error": str(e),
                    "agent": agent_name
                }

        return results

    def _evaluate_condition(self, condition: str, results: Dict[str, Any]) -> bool:
        """Evaluate a condition string"""
        try:
            # Simple condition evaluation
            # Format: "agent_name.field == value"
            # Example: "api_contract.found == false"

            parts = condition.split("==")
            if len(parts) != 2:
                parts = condition.split("!=")
                if len(parts) != 2:
                    self.logger.warning(f"Invalid condition format: {condition}")
                    return False
                operator = "!="
            else:
                operator = "=="

            left = parts[0].strip()
            right = parts[1].strip().lower()

            # Parse left side (agent.field)
            if "." not in left:
                return False

            agent_name, field = left.split(".", 1)

            if agent_name not in results:
                return False

            # Get field value
            value = results[agent_name]
            for key in field.split("."):
                if isinstance(value, dict) and key in value:
                    value = value[key]
                else:
                    return False

            # Convert value to string for comparison
            value_str = str(value).lower()

            # Evaluate
            if operator == "==":
                return value_str == right
            else:
                return value_str != right

        except Exception as e:
            self.logger.warning(f"Failed to evaluate condition: {condition}, error: {e}")
            return False

    def _prepare_agent_task(
        self,
        agent_name: str,
        original_task: Dict[str, Any],
        previous_results: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Prepare task parameters for a specific agent"""
        if agent_name == "api_contract":
            return {
                "component_name": original_task.get("componentName", ""),
                "search_type": original_task.get("search_type", "fuzzy"),
                "include_related": original_task.get("include_related", True)
            }
        elif agent_name == "github":
            component_name = original_task.get("componentName", "")
            return {
                "action": "create_issue",
                "component_name": component_name,
                "title": f"Missing API documentation for {component_name}",
                "figma_url": original_task.get("figmaUrl", ""),
                "context": original_task.get("context", {}),
                "check_duplicates": True
            }
        elif agent_name == "e2e":
            # Get API endpoints from api_contract agent if available
            api_endpoints = []
            if "api_contract" in previous_results:
                api_result = previous_results["api_contract"]
                if api_result.get("status") == "success" and api_result.get("found"):
                    api_endpoints = api_result.get("endpoints", [])

            return {
                "component_name": original_task.get("componentName", ""),
                "figma_url": original_task.get("figmaUrl", ""),
                "api_endpoints": api_endpoints,
                "features": original_task.get("features", []),
                "user_flows": original_task.get("user_flows", []),
                "context": original_task.get("context", {})
            }
        else:
            # Pass through original task
            return original_task

    async def _post_process(
        self,
        task: Dict[str, Any],
        results: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Post-process results and apply business logic"""
        processed = {}

        for agent_name, result in results.items():
            processed[agent_name] = result

        return processed

    def _generate_recommendations(
        self,
        task: Dict[str, Any],
        results: Dict[str, Any]
    ) -> List[str]:
        """Generate recommendations based on results"""
        recommendations = []

        # Check API contract results
        if "api_contract" in results:
            api_result = results["api_contract"]
            if not api_result.get("found", False):
                recommendations.append(
                    "API documentation not found. Consider creating it or updating search paths."
                )

        # Check GitHub results
        if "github" in results:
            github_result = results["github"]
            if github_result.get("created", False):
                issue_url = github_result.get("issue_url", "")
                recommendations.append(
                    f"GitHub issue created: {issue_url}. Track it for API documentation updates."
                )
            elif github_result.get("duplicate_found", False):
                issue_url = github_result.get("issue_url", "")
                recommendations.append(
                    f"Duplicate issue found: {issue_url}. API documentation is already being tracked."
                )

        # General recommendations
        if not recommendations:
            recommendations.append(
                "All agents completed successfully. Proceed with implementation."
            )

        return recommendations

    def get_agent_status(self) -> Dict[str, Any]:
        """Get status of all agents"""
        return {
            "agents": [agent.get_status() for agent in self.agents.values()],
            "total_agents": len(self.agents),
            "enabled_agents": sum(1 for agent in self.agents.values() if agent.enabled),
            "timestamp": datetime.now().isoformat()
        }

    def list_agents(self) -> List[Dict[str, Any]]:
        """List all available agents"""
        return [agent.get_status() for agent in self.agents.values()]
