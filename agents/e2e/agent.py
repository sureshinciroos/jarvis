"""
E2E Testing Agent

Generates end-to-end tests for UI components based on API contracts and component specifications
"""

import os
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime

import sys
sys.path.append(str(Path(__file__).parent.parent))
from base_agent import BaseAgent


class E2EAgent(BaseAgent):
    """Agent for generating end-to-end tests for UI components"""

    def __init__(self, config: Dict[str, Any]):
        super().__init__("e2e", config)
        self.test_framework = config.get("test_framework", "playwright")  # playwright, cypress, etc.
        self.output_path = Path(config.get("output_path", "tests/e2e"))
        self.test_template = config.get("test_template", "default")
        self.include_api_mocks = config.get("include_api_mocks", True)
        self.include_accessibility = config.get("include_accessibility", True)

        # Validate configuration after setting attributes
        if self.enabled and not self.validate_config():
            self.logger.warning(f"{self.name} agent configuration validation failed")
            self.enabled = False

    def validate_config(self) -> bool:
        """Validate agent configuration"""
        if self.test_framework not in ["playwright", "cypress", "selenium"]:
            self.logger.warning(f"Unsupported test framework: {self.test_framework}. Using default.")
            self.test_framework = "playwright"

        # Create output directory if it doesn't exist
        try:
            self.output_path.mkdir(parents=True, exist_ok=True)
            return True
        except Exception as e:
            self.logger.error(f"Failed to create output path {self.output_path}: {e}")
            return False

    async def execute(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute E2E test generation

        Args:
            task: {
                "component_name": "UserManagement",
                "figma_url": "https://...",
                "api_endpoints": [...],  # From api_contract agent
                "features": ["login", "logout", "update profile"],
                "user_flows": [...],
                "context": {...}
            }

        Returns:
            Dict with generated test files and metadata
        """
        try:
            component_name = task.get("component_name", "")
            if not component_name:
                return {
                    "status": "error",
                    "error": "component_name is required",
                    "agent": self.name
                }

            figma_url = task.get("figma_url", "")
            api_endpoints = task.get("api_endpoints", [])
            features = task.get("features", [])
            user_flows = task.get("user_flows", [])
            context = task.get("context", {})

            # Check cache
            cache_key = f"{component_name}:{self.test_framework}"
            if cached_result := self.get_cached(cache_key):
                self.logger.info(f"Returning cached E2E tests for {component_name}")
                cached_result["from_cache"] = True
                return cached_result

            # Generate test specifications
            self.logger.info(f"Generating E2E tests for: {component_name}")
            test_specs = self._generate_test_specs(
                component_name,
                features,
                user_flows,
                api_endpoints
            )

            # Generate test files
            generated_files = await self._generate_test_files(
                component_name,
                test_specs,
                api_endpoints,
                figma_url,
                context
            )

            result = {
                "status": "success",
                "component_name": component_name,
                "test_framework": self.test_framework,
                "generated_files": generated_files,
                "test_specs": test_specs,
                "coverage": self._calculate_coverage(test_specs, features),
                "agent": self.name,
                "timestamp": datetime.now().isoformat()
            }

            # Cache result
            self.set_cached(cache_key, result)

            return result

        except Exception as e:
            self.logger.error(f"E2E test generation failed: {e}", exc_info=True)
            return {
                "status": "error",
                "error": str(e),
                "agent": self.name
            }

    def _generate_test_specs(
        self,
        component_name: str,
        features: List[str],
        user_flows: List[str],
        api_endpoints: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Generate test specifications based on component requirements"""
        test_specs = []

        # If no explicit features provided, infer from API endpoints
        if not features and api_endpoints:
            features = self._infer_features_from_endpoints(api_endpoints)

        # Generate test spec for each feature
        for feature in features:
            spec = {
                "feature": feature,
                "test_name": f"test_{component_name.lower().replace(' ', '_')}_{feature.lower().replace(' ', '_')}",
                "description": f"Test {feature} functionality in {component_name}",
                "test_cases": self._generate_test_cases(feature, api_endpoints),
                "assertions": self._generate_assertions(feature),
                "prerequisites": []
            }
            test_specs.append(spec)

        # Add integration tests for user flows
        for flow in user_flows:
            spec = {
                "feature": f"User Flow: {flow}",
                "test_name": f"test_{component_name.lower().replace(' ', '_')}_flow_{flow.lower().replace(' ', '_')}",
                "description": f"Test complete user flow: {flow}",
                "test_cases": self._generate_flow_test_cases(flow, api_endpoints),
                "assertions": [],
                "prerequisites": []
            }
            test_specs.append(spec)

        # Add accessibility tests if enabled
        if self.include_accessibility:
            test_specs.append({
                "feature": "Accessibility",
                "test_name": f"test_{component_name.lower().replace(' ', '_')}_accessibility",
                "description": f"Test accessibility compliance for {component_name}",
                "test_cases": self._generate_accessibility_tests(),
                "assertions": [],
                "prerequisites": []
            })

        return test_specs

    def _infer_features_from_endpoints(self, api_endpoints: List[Dict[str, Any]]) -> List[str]:
        """Infer features from API endpoints"""
        features = []
        for endpoint in api_endpoints:
            method = endpoint.get("method", "GET").upper()
            if method == "GET":
                features.append("View/List data")
            elif method == "POST":
                features.append("Create new item")
            elif method == "PUT" or method == "PATCH":
                features.append("Update existing item")
            elif method == "DELETE":
                features.append("Delete item")

        # Remove duplicates while preserving order
        return list(dict.fromkeys(features))

    def _generate_test_cases(self, feature: str, api_endpoints: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Generate test cases for a feature"""
        test_cases = []

        # Happy path
        test_cases.append({
            "type": "happy_path",
            "description": f"Successfully {feature.lower()}",
            "steps": [
                "Navigate to component page",
                f"Perform {feature.lower()} action",
                "Verify success message/state"
            ],
            "expected_result": f"{feature} completes successfully"
        })

        # Error handling
        test_cases.append({
            "type": "error_handling",
            "description": f"Handle errors during {feature.lower()}",
            "steps": [
                "Navigate to component page",
                f"Attempt {feature.lower()} with invalid data",
                "Verify error message is displayed"
            ],
            "expected_result": "Appropriate error message shown"
        })

        # Validation
        if "create" in feature.lower() or "update" in feature.lower():
            test_cases.append({
                "type": "validation",
                "description": f"Validate input for {feature.lower()}",
                "steps": [
                    "Navigate to form",
                    "Submit without required fields",
                    "Verify validation messages"
                ],
                "expected_result": "Validation errors displayed"
            })

        return test_cases

    def _generate_flow_test_cases(self, flow: str, api_endpoints: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Generate test cases for user flows"""
        return [{
            "type": "integration",
            "description": f"Complete user flow: {flow}",
            "steps": [
                "Start at entry point",
                "Follow user flow steps",
                "Complete flow",
                "Verify final state"
            ],
            "expected_result": f"User flow '{flow}' completes successfully"
        }]

    def _generate_accessibility_tests(self) -> List[Dict[str, Any]]:
        """Generate accessibility test cases"""
        return [
            {
                "type": "accessibility",
                "description": "Keyboard navigation works",
                "steps": ["Navigate using Tab key", "Activate elements with Enter/Space"],
                "expected_result": "All interactive elements accessible via keyboard"
            },
            {
                "type": "accessibility",
                "description": "Screen reader compatibility",
                "steps": ["Check ARIA labels", "Verify semantic HTML"],
                "expected_result": "Component is screen reader friendly"
            },
            {
                "type": "accessibility",
                "description": "Color contrast meets WCAG standards",
                "steps": ["Check color contrast ratios"],
                "expected_result": "All text meets WCAG AA standards"
            }
        ]

    def _generate_assertions(self, feature: str) -> List[str]:
        """Generate common assertions for a feature"""
        assertions = [
            "Element is visible",
            "Element is enabled",
            "Expected text is present"
        ]

        if "create" in feature.lower() or "update" in feature.lower():
            assertions.extend([
                "Form submits successfully",
                "Success message appears",
                "Data is persisted"
            ])

        if "delete" in feature.lower():
            assertions.extend([
                "Confirmation dialog appears",
                "Item is removed from list"
            ])

        return assertions

    async def _generate_test_files(
        self,
        component_name: str,
        test_specs: List[Dict[str, Any]],
        api_endpoints: List[Dict[str, Any]],
        figma_url: str,
        context: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Generate actual test files based on specifications"""
        generated_files = []

        # Generate main test file
        if self.test_framework == "playwright":
            test_content = self._generate_playwright_test(
                component_name, test_specs, api_endpoints, figma_url, context
            )
        elif self.test_framework == "cypress":
            test_content = self._generate_cypress_test(
                component_name, test_specs, api_endpoints, figma_url, context
            )
        else:
            test_content = self._generate_generic_test(
                component_name, test_specs, api_endpoints, figma_url, context
            )

        file_info = {
            "file_path": str(self.output_path / f"{component_name.lower().replace(' ', '-')}.spec.ts"),
            "content": test_content,
            "framework": self.test_framework,
            "test_count": len(test_specs),
            "file_type": "test"
        }
        generated_files.append(file_info)

        # Generate API mock file if enabled
        if self.include_api_mocks and api_endpoints:
            mock_content = self._generate_api_mocks(component_name, api_endpoints)
            mock_file_info = {
                "file_path": str(self.output_path / f"{component_name.lower().replace(' ', '-')}.mocks.ts"),
                "content": mock_content,
                "framework": self.test_framework,
                "file_type": "mock"
            }
            generated_files.append(mock_file_info)

        return generated_files

    def _generate_playwright_test(
        self,
        component_name: str,
        test_specs: List[Dict[str, Any]],
        api_endpoints: List[Dict[str, Any]],
        figma_url: str,
        context: Dict[str, Any]
    ) -> str:
        """Generate Playwright test file"""
        lines = [
            f"import {{ test, expect }} from '@playwright/test';",
            "",
            f"// E2E tests for {component_name}",
            f"// Generated by Jarvis E2E Agent on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        ]

        if figma_url:
            lines.append(f"// Design reference: {figma_url}")

        lines.append("")
        lines.append(f"test.describe('{component_name}', () => {{")

        # Setup and teardown
        lines.append("  test.beforeEach(async ({ page }) => {")
        lines.append(f"    // Navigate to {component_name} page")
        lines.append(f"    await page.goto('/{component_name.lower().replace(' ', '-')}');")
        lines.append("  });")
        lines.append("")

        # Generate tests for each spec
        for spec in test_specs:
            test_name = spec.get("test_name", "").replace("test_", "")
            description = spec.get("description", "")

            lines.append(f"  test('{test_name}', async ({{ page }}) => {{")
            lines.append(f"    // {description}")
            lines.append("")

            # Add test steps based on test cases
            for test_case in spec.get("test_cases", []):
                lines.append(f"    // {test_case.get('description', '')}")
                for step in test_case.get("steps", []):
                    lines.append(f"    // TODO: {step}")
                lines.append("")

            # Add assertions
            for assertion in spec.get("assertions", []):
                lines.append(f"    // Assert: {assertion}")

            lines.append("    // TODO: Implement test logic")
            lines.append("  });")
            lines.append("")

        lines.append("});")

        return "\n".join(lines)

    def _generate_cypress_test(
        self,
        component_name: str,
        test_specs: List[Dict[str, Any]],
        api_endpoints: List[Dict[str, Any]],
        figma_url: str,
        context: Dict[str, Any]
    ) -> str:
        """Generate Cypress test file"""
        lines = [
            f"describe('{component_name}', () => {{",
            f"  // E2E tests for {component_name}",
            f"  // Generated by Jarvis E2E Agent on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        ]

        if figma_url:
            lines.append(f"  // Design reference: {figma_url}")

        lines.append("")

        # Setup
        lines.append("  beforeEach(() => {")
        lines.append(f"    cy.visit('/{component_name.lower().replace(' ', '-')}');")
        lines.append("  });")
        lines.append("")

        # Generate tests
        for spec in test_specs:
            test_name = spec.get("test_name", "").replace("test_", "")
            description = spec.get("description", "")

            lines.append(f"  it('{test_name}', () => {{")
            lines.append(f"    // {description}")

            for test_case in spec.get("test_cases", []):
                lines.append(f"    // {test_case.get('description', '')}")

            lines.append("    // TODO: Implement test logic")
            lines.append("  });")
            lines.append("")

        lines.append("});")

        return "\n".join(lines)

    def _generate_generic_test(
        self,
        component_name: str,
        test_specs: List[Dict[str, Any]],
        api_endpoints: List[Dict[str, Any]],
        figma_url: str,
        context: Dict[str, Any]
    ) -> str:
        """Generate generic test template"""
        lines = [
            f"// E2E tests for {component_name}",
            f"// Generated by Jarvis E2E Agent on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            f"// Framework: {self.test_framework}",
        ]

        if figma_url:
            lines.append(f"// Design reference: {figma_url}")

        lines.append("")
        lines.append("Test Specifications:")
        lines.append("")

        for idx, spec in enumerate(test_specs, 1):
            lines.append(f"{idx}. {spec.get('feature', '')}")
            lines.append(f"   Test: {spec.get('test_name', '')}")
            lines.append(f"   Description: {spec.get('description', '')}")

            for test_case in spec.get("test_cases", []):
                lines.append(f"   - {test_case.get('description', '')}")

            lines.append("")

        return "\n".join(lines)

    def _generate_api_mocks(
        self,
        component_name: str,
        api_endpoints: List[Dict[str, Any]]
    ) -> str:
        """Generate API mock data for testing"""
        lines = [
            f"// API mocks for {component_name} tests",
            f"// Generated by Jarvis E2E Agent",
            "",
            "export const apiMocks = {",
        ]

        for endpoint in api_endpoints:
            method = endpoint.get("method", "GET")
            path = endpoint.get("path", "")
            mock_name = f"{method.lower()}_{path.replace('/', '_').replace('-', '_')}"

            lines.append(f"  {mock_name}: {{")
            lines.append(f"    method: '{method}',")
            lines.append(f"    path: '{path}',")
            lines.append("    response: {")
            lines.append("      // TODO: Add mock response data")
            lines.append("      success: true,")
            lines.append("      data: {}")
            lines.append("    }")
            lines.append("  },")

        lines.append("};")

        return "\n".join(lines)

    def _calculate_coverage(
        self,
        test_specs: List[Dict[str, Any]],
        features: List[str]
    ) -> Dict[str, Any]:
        """Calculate test coverage metrics"""
        return {
            "total_tests": len(test_specs),
            "features_covered": len(features),
            "has_accessibility_tests": self.include_accessibility,
            "has_api_mocks": self.include_api_mocks,
            "coverage_percentage": min(100, (len(test_specs) / max(len(features), 1)) * 100) if features else 0
        }
