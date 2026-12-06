import json
import os
from pathlib import Path
from datetime import datetime


ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
DATA_DIR.mkdir(exist_ok=True)

LEARNING_FILE = DATA_DIR / "learned_intents.json"


VALID_INTENTS = {
    "battery_status",
    "ram_status",
    "gpu_status",
    "last_charge",
    "last_disconnect",
    "recent_events",
    "memory_count",
    "capabilities",
    "general_knowledge"
}


class EvolutionEngine:

    def load(self):
        if not LEARNING_FILE.exists():
            return []

        return json.loads(
            LEARNING_FILE.read_text(encoding="utf-8")
        )

    def save(self, records):
        temporary = LEARNING_FILE.with_suffix(".tmp")

        temporary.write_text(
            json.dumps(records, indent=2),
            encoding="utf-8"
        )

        os.replace(temporary, LEARNING_FILE)

    def learn(self, query, intent):
        query = query.strip()

        if intent not in VALID_INTENTS:
            raise ValueError("Invalid intent")

        if not query:
            raise ValueError("Empty learning example")

        records = self.load()

        for record in records:
            if record["query"].casefold() == query.casefold():
                return {
                    "success": False,
                    "reason": "Example already exists"
                }

        record = {
            "query": query,
            "intent": intent,
            "timestamp": datetime.now().astimezone().isoformat(),
            "source": "explicit_user_feedback",
            "status": "pending"
        }

        records.append(record)
        self.save(records)

        return {
            "success": True,
            "record": record
        }

    def examples(self, include_pending=False):
        examples = {}

        for record in self.load():
            if (
                record["status"] == "approved"
                or (
                    include_pending
                    and record["status"] == "pending"
                )
            ):
                examples.setdefault(
                    record["intent"], []
                ).append(record["query"])

        return examples

    def approve(self):
        records = self.load()
        count = 0

        for record in records:
            if record["status"] == "pending":
                record["status"] = "approved"
                count += 1

        self.save(records)
        return count

    def approve_queries(self, queries):
        target_set = {q.casefold().strip() for q in queries}
        if not target_set:
            return 0

        records = self.load()
        count = 0
        now_iso = datetime.now().astimezone().isoformat()

        for record in records:
            if (
                record["status"] == "pending"
                and record["query"].casefold().strip() in target_set
            ):
                record["status"] = "approved"
                record["approved_at"] = now_iso
                count += 1

        if count > 0:
            self.save(records)

        return count

    def rollback(self):
        records = self.load()

        approved = [
            r for r in records
            if r["status"] == "approved"
        ]

        if not approved:
            return None

        latest = approved[-1]
        latest["status"] = "disabled"

        self.save(records)
        return latest

    def statistics(self):
        records = self.load()

        return {
            "total_examples": len(records),
            "approved": sum(
                r["status"] == "approved"
                for r in records
            ),
            "pending": sum(
                r["status"] == "pending"
                for r in records
            ),
            "disabled": sum(
                r["status"] == "disabled"
                for r in records
            )
        }


evolution = EvolutionEngine()


if __name__ == "__main__":
    print("EVOLUTION ENGINE ONLINE")
    print(json.dumps(
        evolution.statistics(),
        indent=2
    ))
