import re
import time
from html import escape
from ask_sdk_core.skill_builder import SkillBuilder
from ask_sdk_core.dispatch_components import (
    AbstractRequestHandler,
    AbstractExceptionHandler
)
from ask_sdk_core.utils import (
    is_request_type,
    is_intent_name
)
from core.agent import reason
from senses.system import get_system_status


FAILED_RESPONSES = (
    "My cognitive engine is taking too long.",
    "My cognitive engine is currently unavailable.",
    "I could not generate a response."
)


def _normalize_spoken_query(raw_query):
    """Restore natural question/command phrasing when Alexa strips carrier words."""
    q = " ".join((raw_query or "").strip().split())
    if not q:
        return ""

    lower = q.lower()

    # Strip leftover leading "to " if nested inside a carrier phrase
    if lower.startswith("to "):
        q = q[3:].strip()
        lower = q.lower()

    # Restore interrogatives stripped by carrier utterances
    if lower.startswith(("much ", "many ", "hot ", "long ", "fast ", "old ", "does ", "do ")):
        return f"How {q}"
    if lower.startswith(("did i ", "was my ", "was the ", "is my next ")):
        return f"When {q}"
    if lower.startswith(("my laptop ", "my computer ", "my machine ", "electricity being ")):
        return f"Is {q}"
    if lower.startswith(("i connected ", "i running ", "i plugged ")):
        return f"Am {q}"
    if lower.startswith(("you capable ", "your abilities", "your capabilities")):
        return f"What are {q}" if not lower.startswith("you ") else f"Are {q}"
    if lower.startswith(("the sky ", "gravity ", "quantum ", "time ", "ai ", "water ")):
        return f"Explain {q}"

    return q


def _clean_for_speech(text):
    """Strip markdown/LaTeX artifacts so Alexa neural TTS reads cleanly."""
    cleaned = re.sub(r"[`*_#$\\]+", " ", text or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned or "I do not have a response for that."


class LaunchHandler(AbstractRequestHandler):

    def can_handle(self, handler_input):
        return is_request_type("LaunchRequest")(handler_input)

    def handle(self, handler_input):
        speech = (
            "NEURON online. Neural core initialized. "
            "Ask me anything."
        )

        return handler_input.response_builder \
            .speak(speech) \
            .ask("What would you like to know?") \
            .response


class StatusHandler(AbstractRequestHandler):

    def can_handle(self, handler_input):
        return is_intent_name("SystemStatusIntent")(handler_input)

    def handle(self, handler_input):
        s = get_system_status()

        speech = (
            f"Computer connected. "
            f"CPU utilization is {s['cpu_percent']} percent. "
            f"Memory utilization is {s['ram_percent']} percent."
        )

        return handler_input.response_builder \
            .speak(speech) \
            .ask("Awaiting your next instruction.") \
            .response


class QueryHandler(AbstractRequestHandler):

    def can_handle(self, handler_input):
        return is_intent_name("NeuronQueryIntent")(handler_input)

    def handle(self, handler_input):
        start = time.perf_counter()

        envelope = handler_input.request_envelope
        session_id = (
            envelope.session.session_id
            if envelope.session and envelope.session.session_id
            else "alexa-default"
        )

        intent = envelope.request.intent
        slot = intent.slots.get("query")
        raw_query = slot.value if slot else None
        query = _normalize_spoken_query(raw_query)

        if not query:
            return handler_input.response_builder \
                .speak("I did not receive a valid request.") \
                .ask("Please repeat your question.") \
                .response

        print(f"USER (raw='{raw_query}' -> normalized='{query}'):")

        attributes = handler_input.attributes_manager.session_attributes
        raw_history = attributes.get("history", [])

        history = []

        for i in range(0, len(raw_history) - 1, 2):
            user_message = raw_history[i]
            assistant_message = raw_history[i + 1]

            if (
                user_message.get("role") == "user"
                and assistant_message.get("role") == "assistant"
                and assistant_message.get("content") not in FAILED_RESPONSES
            ):
                history.extend([user_message, assistant_message])

        history = history[-8:]

        answer = reason(query, history, session_id=session_id)

        if answer and answer not in FAILED_RESPONSES:
            history.extend([
                {"role": "user", "content": query},
                {"role": "assistant", "content": answer}
            ])
        else:
            print("MEMORY: Failed response ignored")

        attributes["history"] = history[-8:]

        spoken_answer = _clean_for_speech(answer)
        elapsed = time.perf_counter() - start

        print("NEURON:", spoken_answer)
        print(f"PROCESSING TIME: {elapsed:.2f}s")

        return handler_input.response_builder \
            .speak(escape(spoken_answer)) \
            .ask("Anything else?") \
            .response


class StopHandler(AbstractRequestHandler):

    def can_handle(self, handler_input):
        return (
            is_intent_name("AMAZON.StopIntent")(handler_input)
            or
            is_intent_name("AMAZON.CancelIntent")(handler_input)
        )

    def handle(self, handler_input):
        return handler_input.response_builder \
            .speak("NEURON standing by.") \
            .set_should_end_session(True) \
            .response


class HelpHandler(AbstractRequestHandler):

    def can_handle(self, handler_input):
        return is_intent_name("AMAZON.HelpIntent")(handler_input)

    def handle(self, handler_input):
        return handler_input.response_builder \
            .speak(
                "I am NEURON. Ask me any general question, or ask about your laptop's status and memories."
            ) \
            .ask("What would you like to know?") \
            .response


class FallbackHandler(AbstractRequestHandler):

    def can_handle(self, handler_input):
        return is_intent_name("AMAZON.FallbackIntent")(handler_input)

    def handle(self, handler_input):
        return handler_input.response_builder \
            .speak(
                "I did not quite catch that. Try asking a question or saying explain, followed by your topic."
            ) \
            .ask("What would you like to ask?") \
            .response


class SessionEndedHandler(AbstractRequestHandler):

    def can_handle(self, handler_input):
        return is_request_type("SessionEndedRequest")(handler_input)

    def handle(self, handler_input):
        print("NEURON SESSION ENDED")
        return handler_input.response_builder.response


class UnknownRequestHandler(AbstractRequestHandler):

    def can_handle(self, handler_input):
        return True

    def handle(self, handler_input):
        request = handler_input.request_envelope.request
        print("UNHANDLED REQUEST TYPE:", type(request).__name__)

        return handler_input.response_builder \
            .speak("That request is not supported yet.") \
            .response


class ErrorHandler(AbstractExceptionHandler):

    def can_handle(self, handler_input, exception):
        return True

    def handle(self, handler_input, exception):
        print("NEURON ERROR:", repr(exception))

        return handler_input.response_builder \
            .speak("Neural core encountered an error.") \
            .set_should_end_session(True) \
            .response


sb = SkillBuilder()

sb.add_request_handler(LaunchHandler())
sb.add_request_handler(StatusHandler())
sb.add_request_handler(QueryHandler())
sb.add_request_handler(StopHandler())
sb.add_request_handler(HelpHandler())
sb.add_request_handler(FallbackHandler())
sb.add_request_handler(SessionEndedHandler())
sb.add_request_handler(UnknownRequestHandler())

sb.add_exception_handler(ErrorHandler())
