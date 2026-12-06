
import psutil
from datetime import datetime

from core.tools import Tool, registry
from core.world_state import world
from core.awareness import awareness


def get_world_state():
    state = awareness.snapshot()

    if state:
        return state

    return world.observe()


def get_recent_events():
    return {
        "events": awareness.recent_events()
    }


def get_current_time():
    now = datetime.now()

    return {
        "datetime": now.isoformat(),
        "day": now.strftime("%A")
    }


def get_memory_usage():
    memory = psutil.virtual_memory()

    return {
        "percent": memory.percent,
        "total_gb": round(memory.total / 1024**3, 2),
        "available_gb": round(
            memory.available / 1024**3, 2
        )
    }


def get_top_processes():
    processes = []

    for process in psutil.process_iter(
        ["pid", "name", "memory_info"]
    ):
        try:
            info = process.info
            memory = info["memory_info"]

            if memory:
                processes.append({
                    "pid": info["pid"],
                    "name": info["name"],
                    "memory_mb": round(
                        memory.rss / 1024**2, 2
                    )
                })

        except (
            psutil.NoSuchProcess,
            psutil.AccessDenied,
            psutil.ZombieProcess
        ):
            continue

    return sorted(
        processes,
        key=lambda x: x["memory_mb"],
        reverse=True
    )[:5]


def get_capabilities():
    return registry.discover()


def register_system_tools():

    definitions = {
        "get_world_state": (
            "Observe the current computer and NEURON state.",
            get_world_state
        ),
        "get_current_time": (
            "Retrieve the current local date and time.",
            get_current_time
        ),
        "get_memory_usage": (
            "Inspect current computer RAM usage.",
            get_memory_usage
        ),
        "get_top_processes": (
            "Identify processes consuming the most RAM.",
            get_top_processes
        ),
        "get_capabilities": (
            "Discover NEURON's currently available tools.",
            get_capabilities
        ),
        "get_recent_events": (
            "Retrieve recently observed environmental changes, "
            "including charging, battery and memory events.",
            get_recent_events
        )
    }

    for name, (description, function) in definitions.items():

        if name in registry.tools:
            continue

        registry.register(
            Tool(
                name=name,
                description=description,
                function=function,
                parameters={
                    "type": "object",
                    "properties": {},
                    "additionalProperties": False
                },
                permission="read"
            )
        )


if __name__ == "__main__":
    import json

    register_system_tools()

    for tool in registry.discover():

        print("\nTESTING:", tool["name"])

        print(json.dumps(
            registry.execute(tool["name"]),
            indent=2,
            default=str
        ))
