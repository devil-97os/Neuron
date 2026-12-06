
import time
import threading
import copy

from core.world_state import world
from core.memory import memory


class AwarenessEngine:

    def __init__(self, interval=15):
        self.interval = interval
        self.state = {}
        self.events = []
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.thread = None

    def start(self):
        if self.thread and self.thread.is_alive():
            return

        self.stop_event.clear()

        self.thread = threading.Thread(
            target=self.loop,
            daemon=True,
            name="NEURON-Awareness"
        )

        self.thread.start()

        print("AWARENESS ENGINE ONLINE")

    def stop(self):
        self.stop_event.set()

    def loop(self):
        while not self.stop_event.is_set():

            try:
                new_state = world.observe()

                with self.lock:
                    previous = self.state

                    self.detect_changes(
                        previous,
                        new_state
                    )

                    self.state = new_state

                print(
                    "AWARENESS: World state updated",
                    flush=True
                )

            except Exception as e:
                print("AWARENESS ERROR:", repr(e))

            self.stop_event.wait(self.interval)

    def record_event(self, event_type, description):
        event = {
            "timestamp": time.time(),
            "type": event_type,
            "description": description
        }

        self.events.append(event)

        try:
            memory.remember(
                category="episodic",
                content=description,
                metadata={"event_type": event_type},
                importance=0.8 if "warning" in event_type else 0.5
            )
        except Exception as e:
            print("MEMORY ERROR:", repr(e), flush=True)
        self.events = self.events[-100:]

        print("EVENT:", description, flush=True)

    def detect_changes(self, old, new):

        if not old:
            self.record_event(
                "initialization",
                "Initial world state acquired."
            )
            return

        old_pc = old.get("computer", {})
        new_pc = new.get("computer", {})

        old_charging = old_pc.get("charging")
        new_charging = new_pc.get("charging")

        if old_charging != new_charging:
            self.record_event(
                "power_change",
                "Charger connected."
                if new_charging
                else "Charger disconnected."
            )

        old_ram = old_pc.get("ram_percent", 0)
        new_ram = new_pc.get("ram_percent", 0)

        if abs(new_ram - old_ram) >= 10:
            self.record_event(
                "memory_change",
                f"RAM usage changed from "
                f"{old_ram}% to {new_ram}%."
            )

        if old_ram < 85 <= new_ram:
            self.record_event(
                "memory_warning",
                "High memory utilization detected."
            )

        old_battery = old_pc.get("battery_percent")
        new_battery = new_pc.get("battery_percent")

        if (
            old_battery is not None
            and new_battery is not None
            and old_battery > 20 >= new_battery
        ):
            self.record_event(
                "battery_warning",
                "Battery level is critically low."
            )

    def snapshot(self):
        with self.lock:
            return copy.deepcopy(self.state)

    def recent_events(self):
        with self.lock:
            return copy.deepcopy(self.events[-10:])


awareness = AwarenessEngine()


if __name__ == "__main__":

    awareness.start()

    try:
        while True:
            time.sleep(1)

    except KeyboardInterrupt:
        awareness.stop()
        print("AWARENESS ENGINE OFFLINE")

