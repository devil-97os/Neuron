
import json

from core.experience import experience
from core.evolution import evolution, VALID_INTENTS


class FeedbackEngine:

    def review(self, limit=30):

        records = experience.recent(limit=limit)

        for record in records:

            metadata = json.loads(record["metadata"])

            print(f"\nID: {record['id']}")
            print(f"Query: {record['content']}")
            print(f"Intent: {metadata.get('intent')}")
            print(f"Candidate: {metadata.get('best_candidate')}")
            print(f"Similarity: {metadata.get('similarity')}")
            print(f"Margin: {metadata.get('margin')}")

        return records

    def correct(self, record_id, intent):

        if intent not in VALID_INTENTS:
            return {
                "success": False,
                "reason": "Invalid intent"
            }

        records = experience.recent(limit=100)

        for record in records:

            if record["id"] == record_id:

                return evolution.learn(
                    record["content"],
                    intent
                )

        return {
            "success": False,
            "reason": "Experience not found"
        }


feedback = FeedbackEngine()


if __name__ == "__main__":

    print("EVOLUTION FEEDBACK ENGINE ONLINE")

    feedback.review()

    print("\nAVAILABLE INTENTS:")

    for intent in sorted(VALID_INTENTS):
        print("-", intent)

    while True:

        command = input(
            "\nEnter experience ID or exit: "
        ).strip()

        if command.lower() == "exit":
            break

        if not command.isdigit():
            print("Invalid experience ID")
            continue

        intent = input("Correct intent: ").strip()

        result = feedback.correct(
            int(command),
            intent
        )

        print(json.dumps(result, indent=2))
