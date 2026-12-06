
import time
from dataclasses import dataclass
from typing import Callable


@dataclass
class Tool:
    name: str
    description: str
    function: Callable
    parameters: dict
    permission: str = "read"


class ToolRegistry:

    def __init__(self):
        self.tools = {}

    def register(self, tool):
        if tool.name in self.tools:
            raise ValueError(
                f"Duplicate tool: {tool.name}"
            )

        self.tools[tool.name] = tool

        print(f"TOOL REGISTERED: {tool.name}")

    def discover(self):
        return [
            {
                "name": tool.name,
                "description": tool.description,
                "parameters": tool.parameters,
                "permission": tool.permission
            }
            for tool in self.tools.values()
        ]

    def execute(self, name, arguments=None):
        start = time.perf_counter()

        if name not in self.tools:
            return {
                "success": False,
                "error": "Unknown tool"
            }

        tool = self.tools[name]

        if tool.permission != "read":
            return {
                "success": False,
                "error": "Action requires authorization"
            }

        try:
            result = tool.function(**(arguments or {}))

            return {
                "success": True,
                "tool": name,
                "result": result,
                "duration_ms": round(
                    (time.perf_counter() - start) * 1000,
                    2
                )
            }

        except Exception as e:
            return {
                "success": False,
                "tool": name,
                "error": str(e)
            }


registry = ToolRegistry()
