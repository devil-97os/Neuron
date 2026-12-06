import json
import argparse
from statistics import mean
from sentence_transformers import SentenceTransformer

from core.semantic import SemanticRouter
from core.evolution import evolution
from tests.semantic_benchmark import TESTS


MAX_LATENCY_MS = 50.0


def _expected_label(intent):
    return "unknown" if intent == "general_knowledge" else intent


class SelectiveLearningValidator:

    def evaluate(self, router, tests):
        results = []

        for query, expected in tests:
            res = router.classify(query)
            results.append({
                "query": query,
                "expected": expected,
                "actual": res["intent"],
                "best_candidate": res["best_candidate"],
                "similarity": res["similarity"],
                "margin": res["margin"],
                "correct": res["intent"] == expected,
                "latency_ms": res["duration_ms"]
            })

        correct = sum(r["correct"] for r in results)

        return {
            "total": len(results),
            "correct": correct,
            "accuracy": round(correct / len(results) * 100, 2) if results else 100.0,
            "average_latency_ms": round(mean(r["latency_ms"] for r in results), 2) if results else 0.0,
            "wrong_routes": sum(
                r["actual"] != "unknown" and not r["correct"]
                for r in results
            ),
            "results": results
        }

    def validate(self, approve=False):
        records = evolution.load()
        pending = [r for r in records if r["status"] == "pending"]
        approved = [r for r in records if r["status"] == "approved"]

        if not pending:
            return {
                "status": "no_pending_examples",
                "approved_existing": len(approved)
            }

        # Load MiniLM once and share across baseline + all candidate checks to save RAM
        shared_model = SentenceTransformer(
            "sentence-transformers/all-MiniLM-L6-v2",
            device="cpu"
        )

        baseline_router = SemanticRouter(
            include_pending=False,
            model=shared_model,
            verbose=False
        )

        baseline_eval = self.evaluate(baseline_router, TESTS)
        approved_tests = [
            (r["query"], _expected_label(r["intent"]))
            for r in approved
        ]
        approved_eval = self.evaluate(baseline_router, approved_tests)

        accepted_candidates = []
        rejected_candidates = []

        for candidate in pending:
            trial_set = accepted_candidates + [candidate]
            trial_router = SemanticRouter(
                include_pending=False,
                candidate_examples=trial_set,
                model=shared_model,
                verbose=False
            )

            # 1. Check main regression benchmark
            bench_eval = self.evaluate(trial_router, TESTS)
            regressions = [
                new for old, new in zip(baseline_eval["results"], bench_eval["results"])
                if old["correct"] and not new["correct"]
            ]

            # 2. Check previously approved examples retention
            retention_eval = self.evaluate(trial_router, approved_tests)
            approved_regressions = [
                new for old, new in zip(approved_eval["results"], retention_eval["results"])
                if old["correct"] and not new["correct"]
            ]

            # 3. Check that all accepted candidates + current candidate classify properly
            trial_tests = [
                (r["query"], _expected_label(r["intent"]))
                for r in trial_set
            ]
            learning_eval = self.evaluate(trial_router, trial_tests)
            self_result = learning_eval["results"][-1]

            reasons = []
            if regressions:
                reasons.append(f"Caused {len(regressions)} benchmark regression(s)")
            if approved_regressions:
                reasons.append(f"Broke {len(approved_regressions)} previously approved example(s)")
            if bench_eval["wrong_routes"] > 0:
                reasons.append(f"Introduced {bench_eval['wrong_routes']} wrong route(s)")
            if bench_eval["accuracy"] < baseline_eval["accuracy"]:
                reasons.append(
                    f"Accuracy dropped from {baseline_eval['accuracy']}% to {bench_eval['accuracy']}%"
                )
            if bench_eval["average_latency_ms"] > MAX_LATENCY_MS:
                reasons.append(
                    f"Latency {bench_eval['average_latency_ms']}ms exceeded {MAX_LATENCY_MS}ms"
                )
            if learning_eval["accuracy"] < 100.0:
                reasons.append("Candidate or previously accepted peer failed self-recognition")

            if not reasons:
                accepted_candidates.append(candidate)
            else:
                rejected_candidates.append({
                    "query": candidate["query"],
                    "intent": candidate["intent"],
                    "reasons": reasons,
                    "self_classification": self_result,
                    "benchmark_regressions": regressions,
                    "approved_regressions": approved_regressions
                })

        # 4. Final joint verification on all accepted candidates together
        final_router = SemanticRouter(
            include_pending=False,
            candidate_examples=accepted_candidates,
            model=shared_model,
            verbose=False
        )
        final_bench = self.evaluate(final_router, TESTS)
        final_approved = self.evaluate(final_router, approved_tests)
        final_candidates = self.evaluate(
            final_router,
            [(r["query"], _expected_label(r["intent"])) for r in accepted_candidates]
        )

        joint_safe = (
            final_bench["accuracy"] >= baseline_eval["accuracy"]
            and final_bench["wrong_routes"] == 0
            and final_bench["average_latency_ms"] <= MAX_LATENCY_MS
            and final_approved["accuracy"] == approved_eval["accuracy"]
            and final_candidates["accuracy"] == 100.0
        )

        approved_count = 0
        if approve and accepted_candidates and joint_safe:
            approved_count = evolution.approve_queries(
                [c["query"] for c in accepted_candidates]
            )

        status = "dry_run_complete"
        if approve:
            status = "selective_learning_approved" if approved_count > 0 else "no_safe_candidates_approved"

        return {
            "status": status,
            "baseline_examples_count": len(baseline_router.examples),
            "baseline_accuracy": baseline_eval["accuracy"],
            "final_accuracy": final_bench["accuracy"],
            "final_latency_ms": final_bench["average_latency_ms"],
            "final_wrong_routes": final_bench["wrong_routes"],
            "approved_retention_accuracy": final_approved["accuracy"],
            "pending_evaluated": len(pending),
            "accepted_count": len(accepted_candidates),
            "rejected_count": len(rejected_candidates),
            "approved_committed": approved_count,
            "accepted_candidates": [
                {"query": c["query"], "intent": c["intent"]}
                for c in accepted_candidates
            ],
            "rejected_candidates": rejected_candidates
        }


selective_validator = SelectiveLearningValidator()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Selective regression validator for EVOLUTION learning candidates."
    )
    parser.add_argument(
        "--approve",
        action="store_true",
        help="Commit verified safe candidates to approved status."
    )
    args = parser.parse_args()

    report = selective_validator.validate(approve=args.approve)
    print("\n===== EVOLUTION SELECTIVE VALIDATION =====")
    print(json.dumps(report, indent=2))
