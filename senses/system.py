import psutil
import platform
import subprocess
import shutil

def get_system_status():
    ram = psutil.virtual_memory()
    battery = psutil.sensors_battery()

    status = {
        "computer": platform.node(),
        "cpu_percent": psutil.cpu_percent(interval=0.2),
        "ram_percent": ram.percent,
        "ram_used_gb": round(ram.used / 1024**3, 2),
        "battery_percent": battery.percent if battery else None,
        "gpu": None,
        "storage": []
    }

    for partition in psutil.disk_partitions():
        try:
            usage = psutil.disk_usage(partition.mountpoint)
            status["storage"].append({
                "drive": partition.device,
                "free_gb": round(usage.free / 1024**3, 2)
            })
        except OSError:
            pass

    if shutil.which("nvidia-smi"):
        try:
            result = subprocess.check_output(
                [
                    "nvidia-smi",
                    "--query-gpu=name,temperature.gpu,",
                    "utilization.gpu,memory.used,memory.total",
                    "--format=csv,noheader,nounits"
                ],
                text=True,
                timeout=2
            )   

            name, temp, util, used, total = [
                x.strip() for x in result.strip().splitlines()[0].split(",")
            ]

            status["gpu"] = {
                "name": name,
                "temperature": temp,
                "utilization": util,
                "memory_used_mb": used,
                "memory_total_mb": total
            }
        except Exception:
            pass

    return status

if __name__ == "__main__":
    import json
    print(json.dumps(get_system_status(), indent=2))