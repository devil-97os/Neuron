
import psutil

from core.awareness import awareness
from core.tools import registry
from core.world_state import world

def reflex(query):
    q = query.lower().strip()

    # Power awareness
    if any(word in q for word in [
        "charging", "charger", "battery"
    ]):
        battery = psutil.sensors_battery()

        if battery is None:
            return "Battery information is unavailable."

        charging = (
            "connected to power"
            if battery.power_plugged
            else "not connected to power"
        )

        return (
            f"Your laptop is {charging}. "
            f"Battery level is {battery.percent:.0f} percent."
        )

    # Memory awareness
    if any(word in q for word in [
        "ram", "available memory", "memory usage"
    ]):
        memory = psutil.virtual_memory()
        available = memory.available / 1024**3

        return (
            f"You have {available:.2f} gigabytes "
            f"of available RAM. "
            f"Memory utilization is {memory.percent} percent."
        )

    # Recent environmental events
    if any(phrase in q for phrase in [
        "recent events",
        "recent changes",
        "changes have you",
        "noticed recently",
        "happened recently"
    ]):
        events = awareness.recent_events()

        if not events:
            return "I have not recorded any recent events."

        descriptions = [
            event["description"]
            for event in events[-3:]
        ]

        return "Recently, I observed: " + " ".join(descriptions)

    # GPU awareness
    if any(word in q for word in [
        "gpu temperature", "graphics card", "vram"
    ]):
        state = awareness.snapshot()
        if not state:
            state = world.observe()

        gpu = state.get("gpu", {})

        if not gpu.get("available"):
            return "My GPU telemetry is currently unavailable."

        return (
            f"Your {gpu['name']} is running at "
            f"{gpu['temperature']} degrees Celsius, "
            f"with {gpu['vram_used_mb']:.0f} megabytes "
            f"of video memory in use."
        )

    # Capability awareness
    if any(phrase in q for phrase in [
        "your abilities",
        "your capabilities",
        "what can you do",
        "available tools"
    ]):
        tools = registry.discover()

        return (
            f"I currently have {len(tools)} registered tools. "
            "I can monitor your computer, observe environmental "
            "changes, inspect memory and reason using local AI."
        )

    # No reflex matched.
    return None
