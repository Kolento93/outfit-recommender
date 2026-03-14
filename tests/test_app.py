import os
import io
import json
import subprocess
import sys
import pytest

def test_missing_api_keys_exits():
    """App should exit(1) if API keys are missing — tested in subprocess to avoid module cache."""
    import tempfile
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    app_path = os.path.join(project_root, "app.py")
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY")}
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [sys.executable, app_path],
            env=env,
            capture_output=True,
            text=True,
            cwd=tmpdir,  # No .env here, so load_dotenv() finds nothing
            timeout=5,
        )
    assert result.returncode == 1
    assert "ERROR" in result.stdout or "ERROR" in result.stderr

def test_index_returns_200(client):
    resp = client.get("/")
    assert resp.status_code == 200

@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    import app as app_module
    app_module.app.config["TESTING"] = True
    with app_module.app.test_client() as c:
        yield c

def test_analyze_no_file(client):
    resp = client.post("/analyze")
    assert resp.status_code == 400
    assert b"error" in resp.data

def test_analyze_wrong_format(client):
    data = {"image": (io.BytesIO(b"fake gif data"), "photo.gif")}
    resp = client.post("/analyze", data=data, content_type="multipart/form-data")
    assert resp.status_code == 400
    data_json = resp.get_json()
    assert "JPG" in data_json["error"] or "PNG" in data_json["error"]

def test_analyze_valid_image(client, monkeypatch):
    """Mock Claude response and verify parsing."""
    mock_response_text = '{"body_type":"修长型","features":["均衡肩线"],"description":"身形修长","suggested_styles":["职场通勤"]}'

    class MockContent:
        text = mock_response_text

    class MockResponse:
        content = [MockContent()]

    def mock_create(**kwargs):
        return MockResponse()

    import app as app_module
    monkeypatch.setattr(app_module.claude.messages, "create", mock_create)

    # Create a minimal valid JPEG (1x1 pixel)
    from PIL import Image
    img = Image.new("RGB", (1, 1), color=(255, 0, 0))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    buf.seek(0)

    data = {"image": (buf, "photo.jpg")}
    resp = client.post("/analyze", data=data, content_type="multipart/form-data")
    assert resp.status_code == 200
    result = resp.get_json()
    assert "body_type" in result
    assert "features" in result
