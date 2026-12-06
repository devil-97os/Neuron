
from core.memory import memory


class ExperienceEngine:

    def record(self, query, result):

        intent = result.get("intent", "unknown")

        metadata = {
            "intent": intent,
            "best_candidate": result.get("best_candidate"),
            "similarity": result.get("similarity"),
            "margin": result.get("margin"),
            "duration_ms": result.get("duration_ms"),
            "feedback": "unverified"
        }

        return memory.remember(
            category="routing_experience",
            content=query,
            metadata=metadata,
            importance=0.7 if intent == "unknown" else 0.3
        )

    def recent(self, limit=10):

        return memory.recall(
            category="routing_experience",
            limit=limit
        )

    def statistics(self):

        stats = memory.statistics()

        return {
            "total_experiences": stats[
                "categories"
            ].get("routing_experience", 0)
        }


experience = ExperienceEngine()


if __name__ == "__main__":

    import json

    print("EXPERIENCE ENGINE ONLINE")

    print(json.dumps(
        experience.statistics(),
        indent=2
    ))

    print(json.dumps(
        experience.recent(),
        indent=2
    ))
