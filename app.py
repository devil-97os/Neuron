import os
from flask import Flask
from dotenv import load_dotenv
from flask_ask_sdk.skill_adapter import SkillAdapter
from waitress import serve
from interfaces.alexa import sb
from core.awareness import awareness
from core.router import router

load_dotenv()

SKILL_ID = os.environ["ALEXA_SKILL_ID"]
PORT = int(os.getenv("NEURON_PORT", "8765"))

app = Flask(__name__)

sb.skill_id = SKILL_ID

adapter = SkillAdapter(
    skill=sb.create(),
    skill_id=SKILL_ID,
    app=app
)

adapter.register(app=app, route="/alexa")


@app.get("/health")
def health():
    return {
        "project": "NEURON",
        "version": "0.1.0",
        "status": "online"
    }


if __name__ == "__main__":

    print("NEURON CORE ONLINE")
    print(f"Listening on port {PORT}")

    router.initialize()
    awareness.start()

    try:
        serve(
            app,
            host="127.0.0.1",
            port=PORT,
            threads=4
        )

    finally:
        awareness.stop()