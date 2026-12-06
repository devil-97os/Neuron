import os
import requests
from dotenv import load_dotenv

load_dotenv()

OLLAMA_URL = os.getenv(
    "OLLAMA_URL", "http://127.0.0.1:11434"
)

MODEL = os.getenv(
    "OLLAMA_MODEL",
    "qwen3-vl:4b-instruct-q4_K_M"
)

SYSTEM_PROMPT = """
You are NEURON, a personal artificial intelligence
developed by Neuron Labs.

You run locally on the user's computer and communicate
through Amazon Alexa.

Be intelligent, natural, concise and helpful.
Respond in one or two short spoken sentences.
Use previous conversation messages to understand
follow-up questions and references.

If the user asks what they previously said,
answer using the actual conversation history.

If the user requests an example without specifying
a topic, use the most recent relevant topic.

Do not invent memories.
Do not use markdown, emojis or special formatting.
Never claim to perform actions you have not performed.
"""


def think(query, history=None):
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT}
    ]

    messages.extend((history or [])[-8:])

    messages.append({
        "role": "user",
        "content": query
    })

    try:
        response = requests.post(
            f"{OLLAMA_URL}/api/chat",
            json={
                "model": MODEL,
                "messages": messages,
                "stream": False,
                "keep_alive": "10m",
                "options": {
                    "num_ctx": 2048,
                    "num_predict": 50,
                    "temperature": 0.4
                }
            },
            timeout=5
        )

        response.raise_for_status()

        answer = response.json()["message"]["content"]
        return answer.strip() or "I could not generate a response."

    except requests.Timeout:
        return "My cognitive engine is taking too long."

    except Exception as e:
        print("BRAIN ERROR:", repr(e))
        return "My cognitive engine is currently unavailable."


if __name__ == "__main__":
    while True:
        query = input("YOU: ")

        if query.lower() == "exit":
            break

        print("NEURON:", think(query))