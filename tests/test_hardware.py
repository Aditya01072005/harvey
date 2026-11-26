
from sellbird.hardware import detect_hardware, recommend_models


def test_low_memory_recommendation():
    result = recommend_models(4)
    assert result["standard"] == "qwen3:1.7b"


def test_standard_memory_recommendation():
    result = recommend_models(16)
    assert result["standard"] == "qwen3:4b"
    assert result["high_performance"] == "qwen3:8b"


def test_high_memory_recommendation():
    result = recommend_models(32)
    assert result["standard"] == "qwen3:8b"
    assert result["high_performance"] == "qwen3:14b"


def test_hardware_detection():
    report = detect_hardware()

    assert report["total_ram_gb"] > 0
    assert report["logical_cores"] > 0
    assert report["available_ram_gb"] >= 0
    assert isinstance(report["gpus"], list)
    assert isinstance(report["warnings"], list)
    assert "standard" in report["recommendations"]


def test_hardware_api_registered():
    from sellbird.dashboard import app

    assert any(
        getattr(route, "path", None) == "/api/local/hardware"
        for route in app.routes
    )
