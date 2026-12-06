
from datetime import datetime

from core.memory import memory


def format_time(timestamp):

    dt = datetime.fromisoformat(timestamp)

    return dt.strftime("%I:%M %p on %d %B")


def recall_experience(query):

    q = query.lower().strip()

    if any(phrase in q for phrase in [
        "how many memories",
        "memory statistics",
        "how many experiences"
    ]):

        stats = memory.statistics()

        count = stats["categories"].get(
            "episodic", 0
        )

        return (
            f"I currently have {count} "
            "recorded environmental experiences."
        )

    if any(phrase in q for phrase in [
        "last connected",
        "last connect",
        "last plug in",
        "last time i connected",
        "last plugged in",
        "last charge",
        "last time i charged"
    ]):

        results = memory.search(
            "Charger connected.", limit=100
        )

        results = [
            item for item in results
            if item["category"] == "episodic"
            and item["content"] == "Charger connected."
        ]

        if not results:
            return "I have no recorded charger connections."

        latest = max(results, key=lambda item: item["id"])

        return (
            "I last observed your charger connecting at "
            + format_time(latest["timestamp"]) + "."
        )

    if any(phrase in q for phrase in [
        "last disconnected",
        "last disconnect",
        "last unplug",
        "last time i disconnected",
        "last unplugged"
    ]):

        results = memory.search(
            "Charger disconnected.", limit=100
        )

        results = [
            item for item in results
            if item["category"] == "episodic"
            and item["content"] == "Charger disconnected."
        ]

        if not results:
            return "I have no recorded charger disconnections."

        latest = max(results, key=lambda item: item["id"])

        return (
            "I last observed your charger disconnecting at "
            + format_time(latest["timestamp"]) + "."
        )

    if any(phrase in q for phrase in [
        "what do you remember",
        "past experiences",
        "long term memory",
        "recall your memories",
        "what have you noticed recently",
        "what changes have you noticed recently",
        "recent events",
        "recent changes"
    ]):

        memories = memory.recall(
            category="episodic",
            limit=20
        )

        memories = [
            item for item in memories
            if item["content"] != "Initial world state acquired."
        ][:3]

        if not memories:
            return "I have no significant recorded experiences yet."

        descriptions = []

        for item in memories:

            descriptions.append(
                item["content"].rstrip(".")
                + " at "
                + format_time(item["timestamp"])
                + "."
            )

        return "From my recorded experiences: " + " ".join(
            descriptions
        )

    return None

