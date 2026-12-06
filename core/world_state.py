import platform
import psutil
import shutil
import subprocess
import time
from datetime import datetime


class WorldState:

    def __init__(self):
        self.started_at = time.time()
        self.state = {}

    def observe(self):
        memory = psutil.virtual_memory()
        battery = psutil.sensors_battery()

        self.state = {
            "timestamp": datetime.now().isoformat(),
            "self": {
                "name": "NEURON",
                "version": "0.2.0",
                "status": "online",
                "uptime_seconds": round(
                    time.time() - self.started_at, 2
                )
            },
            "computer": {
                "hostname": platform.node(),
                "os": platform.system(),
                "cpu_percent": psutil.cpu_percent(
                    interval=0.1
                ),
                "ram_percent": memory.percent,
                "ram_available_gb": round(
                    memory.available / 1024**3, 2
                ),
                "battery_percent": (
                    battery.percent if battery else None
                ),
                "charging": (
                    battery.power_plugged if battery else None
                )
            },
            "gpu": self.observe_gpu(),
            "environment": {
                "physical_sensors": [],
                "camera_active": False,
                "microphone_active": False
            },
            "capabilities": [
                "voice_conversation",
                "local_ai_reasoning",
                "session_memory",
                "computer_observation"
            ]
        }

        return self.state

    def observe_gpu(self):
        if not shutil.which("nvidia-smi"):
            return {"available": False}

        try:
            output = subprocess.check_output(
                [
                    "nvidia-smi",
                    "--query-gpu=name,temperature.gpu,"
                    "utilization.gpu,memory.used,memory.total",
                    "--format=csv,noheader,nounits"
                ],
                text=True,
                timeout=5
            )

            name, temp, util, used, total = [
                x.strip()
                for x in output.strip().splitlines()[0].split(",")
            ]

            return {
                "available": True,
                "name": name,
                "temperature": float(temp),
                "utilization": float(util),
                "vram_used_mb": float(used),
                "vram_total_mb": float(total)
            }

        except Exception as e:
            return {
                "available": False,
                "error": str(e)
            }


world = WorldState()


if __name__ == "__main__":
    import json
    print(json.dumps(world.observe(), indent=2))