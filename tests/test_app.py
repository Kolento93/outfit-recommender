import os
import io
import json
import subprocess
import sys
import pytest

def test_missing_api_keys_exits():
    """App should exit(1) if API keys are missing — tested in subprocess to avoid module cache."""
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY")}
    result = subprocess.run(
        [sys.executable, "app.py"],
        env=env,
        capture_output=True,
        text=True,
        cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        timeout=5,
    )
    assert result.returncode == 1
    assert "ERROR" in result.stdout or "ERROR" in result.stderr

def test_index_returns_200(client):
    resp = client.get("/")
    assert resp.status_code == 200

@pytest.fixture
def client():
    os.environ.setdefault("ANTHROPIC_API_KEY", "test-key")
    os.environ.setdefault("OPENAI_API_KEY", "test-key")
    import app as app_module
    app_module.app.config["TESTING"] = True
    with app_module.app.test_client() as c:
        yield c
