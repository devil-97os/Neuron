
import json
import argparse

from statistics import mean
from core.semantic import SemanticRouter
from core.evolution import evolution
from tests.semantic_benchmark import TESTS


class LearningValidator:

    def evaluate(self, router, tests):

        results = []

        for query, expected in tests:

            result = router.classify(query)

            results.append({
                "query": query,
                "expected": expected,
                "actual": result["intent"],
                "correct": result["intent"] == expected,
                "latency_ms": result["duration_ms"]
            })

        correct = sum(r["correct"] for r in results)

        return {
            "total": len(results),
            "correct": correct,
            "accuracy": round(
                correct / len(results) * 100, 2
            ),
            "average_latency_ms": round(
                mean(r["latency_ms"] for r in results), 2
            ),
            "wrong_routes": sum(
                r["actual"] != "unknown"
                and not r["correct"]
                for r in results
            ),
            "results": results
        }

    def validate(self, approve=False):

        pending = [
            record
            for record in evolution.load()
            if record["status"] == "pending"
        ]

        if not pending:
            return {
                "status": "no_pending_examples"
            }

        print("LOADING BASELINE MODEL")
        baseline = SemanticRouter(
            include_pending=False
        )

        print("EVALUATING BASELINE")
        before = self.evaluate(baseline, TESTS)

        del baseline

        print("LOADING CANDIDATE MODEL")
        candidate = SemanticRouter(
            include_pending=True
        )

        print("EVALUATING CANDIDATE")
        after = self.evaluate(candidate, TESTS)

        regressions = []

        for old, new in zip(
            before["results"],
            after["results"]
        ):

            if old["correct"] and not new["correct"]:
                regressions.append(new)

        learning_tests = [
            (
                record["query"],
                "unknown"
                if record["intent"] == "general_knowledge"
                else record["intent"]
            )
            for record in pending
        ]

        learned = self.evaluate(
            candidate,
            learning_tests
        )

        passed = (
            not regressions
            and after["accuracy"] >= before["accuracy"]
            and after["wrong_routes"] == 0
            and after["average_latency_ms"] <= 50
            and learned["accuracy"] == 100
        )

        report = {
            "status": (
                "validation_passed"
                if passed
                else "validation_failed"
            ),
            "baseline_accuracy": before["accuracy"],
            "candidate_accuracy": after["accuracy"],
            "candidate_latency_ms": after[
                "average_latency_ms"
            ],
            "wrong_routes": after["wrong_routes"],
            "regressions": regressions,
            "learning_accuracy": learned["accuracy"],
            "learning_results": learned["results"],
            "pending_examples": len(pending),
            "approved_examples": 0
        }

        if passed and approve:

            report["approved_examples"] = (
                evolution.approve()
            )

            report["status"] = "learning_approved"

        return report


validator = LearningValidator()


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--approve",
        action="store_true"
    )

    args = parser.parse_args()

    report = validator.validate(
        approve=args.approve
    )

    print("\n===== EVOLUTION VALIDATION =====")

    print(json.dumps(
        report,
        indent=2
    ))
