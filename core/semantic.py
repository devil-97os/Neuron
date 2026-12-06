import time
from copy import deepcopy
from sentence_transformers import SentenceTransformer
from core.evolution import evolution


INTENTS = {
    "battery_status": [
        "Is my laptop charging?",
        "Am I running on battery power?",
        "How much battery is remaining?",
        "Is my computer plugged in?",
        "What is my battery percentage?",
        "Is my machine receiving power?",
        "Is electricity being supplied to my computer?",
        "Am I connected to an external power source?",
        "Is my computer using mains power?",
        "What percentage of power remains?",
        "How much battery power is left?",
        "What is my remaining charge percentage?",
        "How much charge is remaining in my laptop?",
    ],

    "ram_status": [
        "How much RAM is available?",
        "How much memory is being used?",
        "What is my current RAM usage?",
        "How much free system memory do I have?",
    ],

    "gpu_status": [
        "What is my GPU temperature?",
        "How much VRAM is being used?",
        "How hot is my graphics card?",
        "Is my graphics processor overheating?",
        "How hot is my graphics processor?",
        "Is my video card running too hot?",
        "How much graphics memory is occupied?",
        "What is my current video memory usage?",
        "How much dedicated GPU memory is used?",
        "How much graphics memory is available?",
        "What is my VRAM utilization?",
        "How much GPU memory is free?",
    ],

    "last_charge": [
        "When did I last connect my charger?",
        "When was my last charging session?",
        "When did I plug in my laptop?",
        "At what time did I connect the power cable?"
    ],

    "last_disconnect": [
        "When did I disconnect my charger?",
        "When did I last unplug my laptop?",
        "When was the power cable disconnected?"
    ],

    "recent_events": [
        "What have you noticed recently?",
        "What changes have you observed?",
        "Tell me about your recent experiences.",
        "What environmental changes have occurred?"
    ],

    "memory_count": [
        "How many memories do you have?",
        "How many experiences have you recorded?",
        "Show me your memory statistics.",
        "How many observations have you recorded?",
        "What is the total number of stored experiences?",
        "How many events are in your database?",
        "How many records are in your long term memory?",
        "How many environmental events have you saved?",
    ],

    "capabilities": [
        "What can you do?",
        "What are your abilities?",
        "What capabilities do you have?",
        "What tools can you access?",
        "What functions are available to you?",
        "What operations can you perform?",
        "What services do you provide?",
        "What are you capable of doing?",
    ],

    "general_knowledge": [
        "How does a battery work?",
        "Explain lithium ion batteries.",
        "What is electricity?",
        "How does computer memory work?",
        "What is a graphics processor?",
        "Explain how computers work.",
        "Write a poem about memories.",
        "Tell me a story.",
        "Explain quantum mechanics.",
        "What is artificial intelligence?",
        "Who discovered gravity?",
        "Explain the concept of human memory.",
        "What functions does Python provide?"
    ]
}

INTENT_THRESHOLDS = {
    "battery_status": (0.58, 0.10),
    "ram_status": (0.58, 0.10),
    "gpu_status": (0.58, 0.10),
    "last_charge": (0.70, 0.07),
    "last_disconnect": (0.70, 0.07),
    "recent_events": (0.58, 0.10),
    "memory_count": (0.58, 0.10),
    "capabilities": (0.58, 0.10)
}


class SemanticRouter:

    def __init__(
        self,
        include_pending=False,
        candidate_examples=None,
        model=None,
        verbose=True
    ):
        start = time.perf_counter()

        self.model = model or SentenceTransformer(
            "sentence-transformers/all-MiniLM-L6-v2",
            device="cpu"
        )

        self.labels = []
        self.examples = []

        intents = deepcopy(INTENTS)

        learned = evolution.examples(
            include_pending=include_pending
        )

        for label, examples in learned.items():
            intents.setdefault(label, []).extend(examples)

        if candidate_examples:
            if isinstance(candidate_examples, dict):
                for label, examples in candidate_examples.items():
                    intents.setdefault(label, []).extend(examples)
            else:
                for item in candidate_examples:
                    intents.setdefault(item["intent"], []).append(item["query"])

        for intent, examples in intents.items():
            for example in examples:
                self.labels.append(intent)
                self.examples.append(example)

        self.embeddings = self.model.encode(
            self.examples,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False
        )

        if verbose:
            print(
                "SEMANTIC ENGINE ONLINE:",
                round(time.perf_counter() - start, 2),
                "seconds"
            )
            print("TOTAL INTENT EXAMPLES:", len(self.examples))
            print("LEARNED INTENTS:", len(learned))

    def classify(self, query):
        start = time.perf_counter()

        embedding = self.model.encode(
            [query],
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False
        )[0]

        scores = self.embeddings @ embedding

        q = query.lower().strip()

        historical = any(phrase in q for phrase in [
            "when did",
            "when was",
            "at what time",
            "last time"
        ])

        power_related = any(word in q for word in [
            "charger", "charging", "adapter",
            "power", "plug", "cable", "mains"
        ])

        disconnect_action = any(word in q for word in [
            "disconnect",
            "unplug",
            "remove",
            "detach",
            "take off"
        ])

        connect_action = any(word in q for word in [
            "connect",
            "plug in",
            "hook up",
            "attach"
        ])

        if historical and power_related:
            excluded_intent = None

            if disconnect_action:
                excluded_intent = "last_charge"
            elif connect_action:
                excluded_intent = "last_disconnect"

            if excluded_intent:
                for i, label in enumerate(self.labels):
                    if label == excluded_intent:
                        scores[i] = -1.0

        intent_scores = {}

        for label, score in zip(self.labels, scores):
            score = float(score)
            intent_scores[label] = max(
                intent_scores.get(label, -1),
                score
            )

        ranked = sorted(
            intent_scores.items(),
            key=lambda x: x[1],
            reverse=True
        )

        intent, confidence = ranked[0]
        margin = confidence - ranked[1][1]

        minimum_score, minimum_margin = INTENT_THRESHOLDS.get(
            intent, (1.0, 1.0)
        )

        historical_query = any(phrase in q for phrase in [
            "when did",
            "at what time",
            "when was",
            "last time"
        ])

        explanation_query = q.startswith((
            "why ",
            "how does ",
            "how do ",
            "explain ",
            "what is the difference"
        ))

        if historical_query and intent in (
            "last_charge",
            "last_disconnect"
        ):
            minimum_score = 0.70
            minimum_margin = 0.05

        duration_query = q.startswith((
            "how long",
            "for how long",
            "what was the duration"
        ))

        accepted = (
            intent != "general_knowledge"
            and not explanation_query
            and not duration_query
            and confidence >= minimum_score
            and margin >= minimum_margin
        )

        return {
            "intent": intent if accepted else "unknown",
            "best_candidate": intent,
            "similarity": round(confidence, 4),
            "margin": round(margin, 4),
            "duration_ms": round(
                (time.perf_counter() - start) * 1000,
                2
            )
        }


if __name__ == "__main__":
    router = SemanticRouter()

    while True:
        query = input("\nYOU: ")
        if query.lower() == "exit":
            break
        print(router.classify(query))
