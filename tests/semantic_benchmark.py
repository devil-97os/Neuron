
import json
from pathlib import Path
from statistics import mean

from core.semantic import SemanticRouter


TESTS = [
    ("Is my laptop receiving external power?", "battery_status"),
    ("Am I using battery power right now?", "battery_status"),
    ("What percentage of power remains?", "battery_status"),

    ("How much unused RAM do I have?", "ram_status"),
    ("Tell me my current memory utilization", "ram_status"),

    ("What is the temperature of my video card?", "gpu_status"),
    ("How much graphics memory is occupied?", "gpu_status"),

    ("At what time did I attach my laptop charger?", "last_charge"),
    ("When did I hook up my power adapter?", "last_charge"),
    ("When did I last connect the charging cable?", "last_charge"),

    ("When did I take my laptop off mains power?", "last_disconnect"),
    ("When did I remove the charger?", "last_disconnect"),

    ("What have you experienced lately?", "recent_events"),
    ("What changes have you detected?", "recent_events"),

    ("How many observations have you recorded?", "memory_count"),
    ("How many events have you saved so far?", "memory_count"),

    ("What operations can you perform?", "capabilities"),
    ("What functions are available to you?", "capabilities"),

    ("How does a lithium battery work?", "unknown"),
    ("Why does my laptop disconnect from power?", "unknown"),
    ("Write a poem about memories", "unknown"),
    ("What is the difference between RAM and ROM?", "unknown"),
    ("How do I install a graphics driver?", "unknown"),
    ("Explain quantum mechanics", "unknown"),
    ("What is the meaning of life?", "unknown"),

    ("When did electricity get discovered?", "unknown"),
    ("When was the first laptop invented?", "unknown"),
    ("Write a story about a charger", "unknown"),
    ("How many memories can a human brain store?", "unknown"),
    ("Why is my GPU overheating?", "unknown")
]

if __name__ == "__main__":

    router = SemanticRouter()

    results = []

    for query, expected in TESTS:

        result = router.classify(query)

        correct = result["intent"] == expected

        results.append({
            "query": query,
            "expected": expected,
            "correct": correct,
            **result
        })

        status = "PASS" if correct else "FAIL"

        print(
            f"[{status}] {query}\n"
            f"  Expected: {expected}\n"
            f"  Received: {result['intent']}\n"
            f"  Similarity: {result['similarity']}\n"
            f"  Margin: {result['margin']}\n"
        )


    correct_count = sum(r["correct"] for r in results)

    false_activations = sum(
        r["expected"] == "unknown"
        and r["intent"] != "unknown"
        for r in results
    )

    wrong_routes = sum(
        r["intent"] != "unknown"
        and r["intent"] != r["expected"]
        for r in results
    )

    summary = {
        "total_tests": len(results),
        "correct": correct_count,
        "accuracy": round(
            correct_count / len(results) * 100, 2
        ),
        "average_latency_ms": round(
            mean(r["duration_ms"] for r in results), 2
        ),
        "false_activations": false_activations,
        "wrong_routes": wrong_routes
    }

    print("\n========== BENCHMARK SUMMARY ==========")
    print(json.dumps(summary, indent=2))

    output = Path("data")
    output.mkdir(exist_ok=True)

    (output / "semantic_benchmark.json").write_text(
        json.dumps({
            "summary": summary,
            "results": results
        }, indent=2),
        encoding="utf-8"
    )
