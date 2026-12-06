
import threading

from core.reflex import reflex
from core.recall import recall_experience
from core.semantic import SemanticRouter
from core.experience import experience


ROUTES = {
    "battery_status": (
        reflex,
        "is my laptop charging"
    ),
    "ram_status": (
        reflex,
        "how much ram is available"
    ),
    "gpu_status": (
        reflex,
        "what is my gpu temperature"
    ),
    "last_charge": (
        recall_experience,
        "when did i last connect my charger"
    ),
    "last_disconnect": (
        recall_experience,
        "when did i last disconnect my charger"
    ),
    "recent_events": (
        recall_experience,
        "what have you noticed recently"
    ),
    "memory_count": (
        recall_experience,
        "how many memories do you have"
    ),
    "capabilities": (
        reflex,
        "what are your capabilities"
    )
}


class CognitiveRouter:

    def __init__(self):
        self.semantic = None
        self.lock = threading.Lock()

    def initialize(self):

        with self.lock:

            if self.semantic is None:

                self.semantic = SemanticRouter()

                print(
                    "COGNITIVE ROUTER ONLINE",
                    flush=True
                )

    def route(self, query):

        self.initialize()

        with self.lock:
            result = self.semantic.classify(query)

        print(
            "SEMANTIC ROUTE:", result,
            flush=True
        )

        try:
            experience.record(query, result)
        except Exception as e:
            print("EXPERIENCE ERROR:", repr(e), flush=True)

        intent = result["intent"]

        if intent not in ROUTES:
            return None

        handler, canonical_query = ROUTES[intent]

        return handler(canonical_query)


router = CognitiveRouter()


if __name__ == "__main__":

    from actions.system_tools import register_system_tools

    register_system_tools()

    router.initialize()

    while True:

        query = input("\nYOU: ")

        if query.lower() == "exit":
            break

        answer = router.route(query)

        print(
            "NEURON:",
            answer or "Reasoning required."
        )

