
"""Local hardware detection and Ollama model recommendations."""

import json
import platform
import subprocess

import httpx
import psutil


OLLAMA_URL = "http://127.0.0.1:11434"


def detect_gpu() -> list[dict]:
    """Detect graphics adapters without assuming dedicated GPU memory."""
    if platform.system() != "Windows":
        return []

    try:
        result = subprocess.run(
            [
                "powershell.exe",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                "Get-CimInstance Win32_VideoController | "
                "Select-Object Name, AdapterRAM | ConvertTo-Json -Compress",
            ],
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        )

        data = json.loads(result.stdout)
        adapters = data if isinstance(data, list) else [data]

        return [
            {
                "name": gpu.get("Name", "Unknown"),
                "reported_memory_gb": round(
                    (gpu.get("AdapterRAM") or 0) / 1024**3, 2
                ),
            }
            for gpu in adapters
        ]

    except (
        OSError,
        subprocess.SubprocessError,
        ValueError,
    ):
        return []


def recommend_models(ram_gb: float) -> dict:
    """Conservative RAM-based recommendations for CPU inference."""

    if ram_gb < 7:
        standard = "qwen3:1.7b"
        high_performance = "qwen3:4b"
    elif ram_gb < 14:
        standard = "qwen3:4b"
        high_performance = "qwen3:4b"
    elif ram_gb < 28:
        standard = "qwen3:4b"
        high_performance = "qwen3:8b"
    elif ram_gb < 56:
        standard = "qwen3:8b"
        high_performance = "qwen3:14b"
    else:
        standard = "qwen3:14b"
        high_performance = "qwen3:32b"

    return {
        "standard": standard,
        "high_performance": high_performance,
        "selection_basis": "Conservative CPU and system RAM estimates",
    }


def detect_hardware() -> dict:
    memory = psutil.virtual_memory()
    ram_gb = round(memory.total / 1024**3, 2)
    available_gb = round(memory.available / 1024**3, 2)

    warnings = []

    if ram_gb < 7:
        warnings.append("Low system memory. Use a lightweight model.")

    if available_gb < 4:
        warnings.append(
            "Low available RAM. Close unnecessary applications."
        )

    return {
        "os": platform.system(),
        "architecture": platform.machine(),
        "cpu": platform.processor() or "Unknown",
        "physical_cores": psutil.cpu_count(logical=False),
        "logical_cores": psutil.cpu_count(logical=True),
        "total_ram_gb": ram_gb,
        "available_ram_gb": available_gb,
        "gpus": detect_gpu(),
        "inference_assumption": "CPU",
        "recommendations": recommend_models(ram_gb),
        "warnings": warnings,
    }


async def get_installed_models() -> dict:
    """Read installed models exclusively from local Ollama."""

    try:
        async with httpx.AsyncClient(
            timeout=5,
            trust_env=False,
            follow_redirects=False,
        ) as client:
            response = await client.get(f"{OLLAMA_URL}/api/tags")
            response.raise_for_status()

        models = response.json().get("models", [])

        return {
            "available": True,
            "models": [
                {
                    "name": model.get("name"),
                    "size_gb": round(
                        (model.get("size") or 0) / 1024**3, 2
                    ),
                }
                for model in models
            ],
        }

    except (httpx.HTTPError, ValueError):
        return {
            "available": False,
            "models": [],
            "error": "Local Ollama is unavailable.",
        }


async def get_hardware_report() -> dict:
    report = detect_hardware()
    report["ollama"] = await get_installed_models()
    return report


if __name__ == "__main__":
    import asyncio

    report = asyncio.run(get_hardware_report())
    print(json.dumps(report, indent=2))
