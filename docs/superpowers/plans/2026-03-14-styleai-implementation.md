# StyleAI Implementation Plan

> **For agentic workers:** REQUIRED: Use superpowers:subagent-driven-development (if subagents available) or superpowers:executing-plans to implement this plan. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a local Flask web app where users upload a full-body photo, Claude Vision analyzes their body type, and DALL·E 3 generates 3 personalized outfit recommendation images.

**Architecture:** Single-file Flask backend (`app.py`) serves an HTML template and two API endpoints. `/analyze` sends the uploaded image to Claude for body-type analysis. `/generate` has Claude create 3 outfit text plans, then calls DALL·E 3 three times to render each outfit as an image. Frontend is plain HTML + Tailwind CSS with vanilla JS.

**Tech Stack:** Python Flask 3, Anthropic SDK (claude-sonnet-4-6), OpenAI SDK (DALL·E 3), HTML + Tailwind CSS CDN, pytest

---

## File Map

| File | Responsibility |
|------|---------------|
| `app.py` | Flask app: startup validation, `/`, `/analyze`, `/generate` routes |
| `templates/index.html` | Complete frontend: upload, style selector, results cards |
| `requirements.txt` | Python dependencies |
| `.env.example` | Template showing required env var names (no real keys) |
| `.gitignore` | Excludes `.env`, `__pycache__`, `*.pyc`, `venv/` |
| `tests/test_app.py` | pytest: unit tests for backend logic |

---

## Chunk 1: Project Scaffolding

### Task 1: Create project files and virtualenv

**Files:**
- Create: `requirements.txt`
- Create: `.gitignore`
- Create: `.env.example`
- Create: `.env` (real keys, not committed)

- [ ] **Step 1: Create `requirements.txt`**

```
flask>=3.0
anthropic>=0.25
openai>=1.30
python-dotenv>=1.0
Pillow>=10.0
pytest>=8.0
```

- [ ] **Step 2: Create `.gitignore`**

```
.env
__pycache__/
*.pyc
*.pyo
venv/
.venv/
*.egg-info/
dist/
```

- [ ] **Step 3: Create `.env.example`**

```
ANTHROPIC_API_KEY=your_anthropic_api_key_here
OPENAI_API_KEY=your_openai_api_key_here
```

- [ ] **Step 4: Create `.env` with real keys**

Copy `.env.example` to `.env` and fill in real API keys:
```bash
cp .env.example .env
# Then edit .env with real ANTHROPIC_API_KEY and OPENAI_API_KEY
```

- [ ] **Step 5: Set up virtualenv and install dependencies**

```bash
cd /Users/bytedance/outfit-recommender
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Expected: All packages install without errors.

- [ ] **Step 6: Commit scaffolding**

```bash
git add requirements.txt .gitignore .env.example
git commit -m "chore: add project scaffolding and dependencies"
```

---

### Task 2: Flask app skeleton with startup validation

**Files:**
- Create: `app.py`
- Create: `tests/test_app.py`
- Create: `templates/index.html` (placeholder)

- [ ] **Step 1: Write failing test for startup validation**

Create `tests/test_app.py`:

```python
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
```

- [ ] **Step 2: Run test — expect FAIL**

```bash
source venv/bin/activate
pytest tests/test_app.py -v
```

Expected: `ModuleNotFoundError: No module named 'app'`

- [ ] **Step 3: Create `templates/index.html` placeholder**

```html
<!DOCTYPE html>
<html><head><title>StyleAI</title></head>
<body><h1>StyleAI — Coming soon</h1></body>
</html>
```

- [ ] **Step 4: Create `app.py` skeleton**

```python
import os
import sys
import re
import json
import base64
from io import BytesIO

from flask import Flask, render_template, request, jsonify
from dotenv import load_dotenv
import anthropic
from openai import OpenAI

load_dotenv()

# ── Startup validation ───────────────────────────────────────────────────────
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")

if not ANTHROPIC_API_KEY or not OPENAI_API_KEY:
    print("ERROR: ANTHROPIC_API_KEY and OPENAI_API_KEY must be set in .env")
    sys.exit(1)

# ── Flask app ────────────────────────────────────────────────────────────────
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB

claude = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
openai_client = OpenAI(api_key=OPENAI_API_KEY)

ALLOWED_STYLES = {
    "休闲日常", "职场通勤", "约会轻奢", "运动户外",
    "街头潮流", "度假风", "极简主义", "复古风"
}

# ── Routes ───────────────────────────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("index.html")


if __name__ == "__main__":
    app.run(debug=True, port=5000)
```

- [ ] **Step 5: Run tests — expect PASS**

```bash
pytest tests/test_app.py -v
```

Expected:
```
PASSED tests/test_app.py::test_missing_api_keys_exits
PASSED tests/test_app.py::test_index_returns_200
```

- [ ] **Step 6: Verify server starts**

```bash
python app.py
```

Expected: Flask starts on `http://localhost:5000`, browser shows "Coming soon".

- [ ] **Step 7: Commit**

```bash
git add app.py templates/index.html tests/test_app.py
git commit -m "feat: add Flask skeleton with startup validation"
```

---

## Chunk 2: /analyze Endpoint

### Task 3: Implement POST /analyze

**Files:**
- Modify: `app.py` — add `/analyze` route
- Modify: `tests/test_app.py` — add `/analyze` tests

- [ ] **Step 1: Write failing tests for /analyze**

Add to `tests/test_app.py`:

```python
import io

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
```

- [ ] **Step 2: Run tests — expect FAIL**

```bash
pytest tests/test_app.py::test_analyze_no_file tests/test_app.py::test_analyze_wrong_format -v
```

Expected: `404` (route doesn't exist yet)

- [ ] **Step 3: Implement `/analyze` in `app.py`**

Add this route to `app.py` after the index route:

```python
@app.route("/analyze", methods=["POST"])
def analyze():
    if "image" not in request.files:
        return jsonify({"error": "请上传图片文件"}), 400

    file = request.files["image"]
    if file.filename == "":
        return jsonify({"error": "请选择图片文件"}), 400

    # Validate format
    allowed_ext = {"jpg", "jpeg", "png"}
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in allowed_ext:
        return jsonify({"error": "请上传 JPG 或 PNG 格式图片"}), 400

    # Read and encode image
    image_data = file.read()
    media_type = "image/jpeg" if ext in {"jpg", "jpeg"} else "image/png"
    image_b64 = base64.standard_b64encode(image_data).decode("utf-8")

    prompt = (
        "分析这张全身照中人物的体型特征。以 JSON 格式返回：\n"
        '- body_type: 体型类型（如"修长型"、"梨形"、"沙漏形"等）\n'
        "- features: 特征列表（2-4项）\n"
        "- description: 一句话描述（中文，50字以内）\n"
        "- suggested_styles: 推荐风格（从以下选：休闲日常/职场通勤/约会轻奢/运动户外/街头潮流/度假风/极简主义/复古风）\n"
        "只返回 JSON，不要其他内容。"
    )

    try:
        response = claude.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=512,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": media_type,
                                "data": image_b64,
                            },
                        },
                        {"type": "text", "text": prompt},
                    ],
                }
            ],
        )
        text = response.content[0].text
        # Strip markdown fences if present
        text = re.sub(r"^```json\s*|\s*```$", "", text.strip())
        result = json.loads(text)
        return jsonify(result), 200

    except json.JSONDecodeError:
        return jsonify({"error": "体型分析失败，请重试"}), 500
    except Exception:
        return jsonify({"error": "体型分析失败，请重试"}), 500
```

- [ ] **Step 4: Run tests — expect PASS**

```bash
pytest tests/test_app.py::test_analyze_no_file tests/test_app.py::test_analyze_wrong_format -v
```

Expected: Both PASS.

- [ ] **Step 5: Smoke test with real API**

```bash
python app.py
# In another terminal:
curl -X POST http://localhost:5000/analyze \
  -F "image=@/path/to/a/test/photo.jpg"
```

Expected: JSON with `body_type`, `features`, `description`, `suggested_styles`.

- [ ] **Step 6: Commit**

```bash
git add app.py tests/test_app.py
git commit -m "feat: implement /analyze endpoint with Claude vision"
```

---

## Chunk 3: /generate Endpoint

### Task 4: Implement POST /generate

**Files:**
- Modify: `app.py` — add `/generate` route
- Modify: `tests/test_app.py` — add `/generate` tests

- [ ] **Step 1: Write failing tests for /generate**

Add to `tests/test_app.py`:

```python
def test_generate_missing_body_analysis(client):
    resp = client.post("/generate",
                       json={"selected_styles": ["休闲日常"]},
                       content_type="application/json")
    assert resp.status_code == 400
    assert "body_analysis" in resp.get_json()["error"]

def test_generate_invalid_style(client):
    resp = client.post("/generate",
                       json={
                           "body_analysis": {"body_type": "修长型", "features": [], "description": "test"},
                           "selected_styles": ["非法风格"]
                       },
                       content_type="application/json")
    assert resp.status_code == 400
    assert "非法风格标签" in resp.get_json()["error"]

def test_generate_valid_request(client, monkeypatch):
    """Mock both Claude (text plan) and OpenAI (image) calls."""
    outfit_plan = json.dumps([
        {"title": "方案A", "description": "白T+牛仔裤", "colors": ["#fff", "#000"]},
        {"title": "方案B", "description": "连衣裙", "colors": ["#f00"]},
        {"title": "方案C", "description": "西装", "colors": ["#333"]},
    ])

    class MockContent:
        text = outfit_plan
    class MockClaudeResp:
        content = [MockContent()]

    class MockImageData:
        url = "https://example.com/outfit.png"
    class MockImageResp:
        data = [MockImageData()]

    import app as app_module
    monkeypatch.setattr(app_module.claude.messages, "create", lambda **kw: MockClaudeResp())
    monkeypatch.setattr(app_module.openai_client.images, "generate", lambda **kw: MockImageResp())

    resp = client.post("/generate",
                       json={
                           "body_analysis": {"body_type": "修长型", "features": [], "description": "x"},
                           "selected_styles": ["休闲日常"]
                       },
                       content_type="application/json")
    assert resp.status_code == 200
    result = resp.get_json()
    assert "outfits" in result
    assert len(result["outfits"]) == 3
    assert result["outfits"][0]["image_url"] == "https://example.com/outfit.png"
```

- [ ] **Step 2: Run tests — expect FAIL**

```bash
pytest tests/test_app.py::test_generate_missing_body_analysis tests/test_app.py::test_generate_invalid_style -v
```

Expected: `404` (route doesn't exist yet)

- [ ] **Step 3: Implement `/generate` in `app.py`**

Add this route to `app.py`:

```python
@app.route("/generate", methods=["POST"])
def generate():
    data = request.get_json(silent=True) or {}

    body_analysis = data.get("body_analysis")
    selected_styles = data.get("selected_styles", [])

    if not body_analysis:
        return jsonify({"error": "缺少 body_analysis"}), 400

    # Validate styles
    if not selected_styles or not all(s in ALLOWED_STYLES for s in selected_styles):
        return jsonify({"error": "非法风格标签"}), 400

    body_type = body_analysis.get("body_type", "")
    description = body_analysis.get("description", "")
    styles_str = "、".join(selected_styles)

    # Step 1: Ask Claude to generate 3 outfit text plans
    plan_prompt = (
        f"你是一位专业时装搭配师。根据以下信息为用户设计3套穿搭方案：\n"
        f"体型：{body_type}\n"
        f"体型描述：{description}\n"
        f"偏好风格：{styles_str}\n\n"
        "请以 JSON 数组格式返回3套方案，每套包含：\n"
        "- title: 方案名称（中文，10字以内）\n"
        "- description: 具体搭配描述（中文，30字以内，包含具体单品名称）\n"
        "- colors: 主要颜色列表（hex 格式，2-3个颜色）\n"
        "- dalle_prompt: 英文 DALL·E prompt（描述穿搭外观，50词以内）\n"
        "只返回 JSON 数组，不要其他内容。"
    )

    try:
        plan_resp = claude.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=1024,
            messages=[{"role": "user", "content": plan_prompt}],
        )
        plan_text = plan_resp.content[0].text
        plan_text = re.sub(r"^```json\s*|\s*```$", "", plan_text.strip())
        outfit_plans = json.loads(plan_text)
    except Exception:
        return jsonify({"error": "穿搭生成失败，请重试"}), 500

    # Step 2: Generate DALL·E 3 images for each plan
    outfits = []
    for plan in outfit_plans[:3]:
        dalle_prompt = (
            f"Fashion photography, full body outfit: {plan.get('dalle_prompt', plan.get('description', ''))}. "
            f"Model with {body_type} figure. Clean white background. "
            "Photorealistic, high quality, editorial style."
        )
        try:
            img_resp = openai_client.images.generate(
                model="dall-e-3",
                prompt=dalle_prompt,
                size="1024x1024",
                quality="standard",
                n=1,
            )
            image_url = img_resp.data[0].url
            outfits.append({
                "title": plan.get("title", ""),
                "description": plan.get("description", ""),
                "colors": plan.get("colors", []),
                "image_url": image_url,
            })
        except Exception:
            # Skip this outfit if DALL·E fails, continue with others
            continue

    return jsonify({"outfits": outfits}), 200
```

- [ ] **Step 4: Run all tests — expect PASS**

```bash
pytest tests/test_app.py -v
```

Expected: All tests PASS.

- [ ] **Step 5: Smoke test with real API**

```bash
curl -X POST http://localhost:5000/generate \
  -H "Content-Type: application/json" \
  -d '{"body_analysis":{"body_type":"修长型","features":["均衡肩线"],"description":"身形修长"},"selected_styles":["休闲日常","约会轻奢"]}'
```

Expected: JSON with `outfits` array containing 3 items, each with `image_url`.

- [ ] **Step 6: Commit**

```bash
git add app.py tests/test_app.py
git commit -m "feat: implement /generate endpoint with Claude + DALL-E 3"
```

---

## Chunk 4: Frontend UI

### Task 5: Build complete frontend in `templates/index.html`

**Files:**
- Overwrite: `templates/index.html`

Design tokens (from UI/UX Pro Max):
- Style: Glassmorphism, background: `#f8f4f0` warm gradient
- Primary: `#171717`, CTA/Accent: `#D4AF37` (gold)
- Glass: `rgba(255,255,255,0.72)` + `backdrop-filter: blur(16px)`
- Fonts: Outfit (headings) + Work Sans (body) from Google Fonts
- Layout: 3/12 left sidebar (steps + analysis) + 9/12 main area

- [ ] **Step 1: Replace `templates/index.html` with full UI**

Write the complete HTML file (all in one):

```html
<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>StyleAI — AI 穿搭推荐</title>
<link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&family=Work+Sans:wght@300;400;500;600&display=swap" rel="stylesheet">
<script src="https://cdn.tailwindcss.com"></script>
<style>
  * { font-family: 'Outfit', sans-serif; }
  body {
    background: linear-gradient(135deg, #f8f4f0 0%, #ede8e3 40%, #e8e0d8 100%);
    min-height: 100vh;
  }
  .glass {
    background: rgba(255,255,255,0.72);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border: 1px solid rgba(255,255,255,0.4);
  }
  .upload-zone {
    border: 2px dashed rgba(212,175,55,0.45);
    background: rgba(255,255,255,0.45);
    backdrop-filter: blur(8px);
    transition: all 0.25s ease;
    cursor: pointer;
  }
  .upload-zone:hover, .upload-zone.dragover {
    border-color: #D4AF37;
    background: rgba(212,175,55,0.07);
  }
  .style-tag {
    background: rgba(255,255,255,0.6);
    border: 1px solid rgba(23,23,23,0.12);
    cursor: pointer;
    transition: all 0.2s ease;
    user-select: none;
  }
  .style-tag.active {
    background: #171717;
    color: #D4AF37;
    border-color: #171717;
  }
  .outfit-card {
    background: rgba(255,255,255,0.75);
    backdrop-filter: blur(12px);
    border: 1px solid rgba(255,255,255,0.5);
    transition: all 0.25s ease;
  }
  .outfit-card:hover { transform: translateY(-4px); box-shadow: 0 20px 40px rgba(0,0,0,0.12); }
  .btn-primary {
    background: #171717; color: #D4AF37;
    transition: all 0.2s ease; cursor: pointer;
  }
  .btn-primary:hover:not(:disabled) { background: #D4AF37; color: #171717; }
  .btn-primary:disabled { opacity: 0.4; cursor: not-allowed; }
  .step-dot {
    width: 28px; height: 28px; border-radius: 50%;
    display: flex; align-items: center; justify-content: center;
    font-size: 12px; font-weight: 600; flex-shrink: 0;
  }
  .step-dot.done { background: #D4AF37; color: #171717; }
  .step-dot.current { background: #171717; color: #D4AF37; border: 2px solid #D4AF37; }
  .step-dot.todo { background: rgba(23,23,23,0.1); color: #888; }
  .tag-label {
    font-family: 'Work Sans', sans-serif;
    font-size: 11px; letter-spacing: 0.08em;
    text-transform: uppercase; color: #888;
  }
  .toast {
    position: fixed; bottom: 24px; right: 24px;
    background: #171717; color: #fff;
    padding: 12px 20px; border-radius: 10px;
    font-size: 14px; z-index: 9999;
    transform: translateY(80px); opacity: 0;
    transition: all 0.3s ease;
  }
  .toast.show { transform: translateY(0); opacity: 1; }
  .skeleton {
    background: linear-gradient(90deg, #f0ece8 25%, #e8e0d8 50%, #f0ece8 75%);
    background-size: 200% 100%;
    animation: shimmer 1.5s infinite;
  }
  @keyframes shimmer { 0% { background-position: 200% 0; } 100% { background-position: -200% 0; } }
  .spinner {
    width: 18px; height: 18px; border: 2px solid rgba(212,175,55,0.3);
    border-top-color: #D4AF37; border-radius: 50%;
    animation: spin 0.7s linear infinite; display: inline-block;
  }
  @keyframes spin { to { transform: rotate(360deg); } }
</style>
</head>
<body class="p-6">

<!-- Toast notification -->
<div id="toast" class="toast"></div>

<!-- Navbar -->
<nav class="glass rounded-2xl px-6 py-4 flex items-center justify-between mb-8 shadow-sm">
  <div class="flex items-center gap-2">
    <svg class="w-7 h-7" style="color:#D4AF37" fill="none" stroke="currentColor" stroke-width="1.8" viewBox="0 0 24 24">
      <path stroke-linecap="round" stroke-linejoin="round" d="M6.75 7.5l3 2.25-3 2.25m4.5 0h3m-9 8.25h13.5A2.25 2.25 0 0021 18V6a2.25 2.25 0 00-2.25-2.25H5.25A2.25 2.25 0 003 6v12a2.25 2.25 0 002.25 2.25z"/>
    </svg>
    <span class="font-semibold text-lg tracking-tight text-[#171717]">Style<span style="color:#D4AF37">AI</span></span>
  </div>
  <p class="text-sm text-[#666]">上传全身照，获取专属穿搭推荐</p>
</nav>

<!-- Layout -->
<div class="max-w-6xl mx-auto grid grid-cols-12 gap-6">

  <!-- Left sidebar -->
  <aside class="col-span-3">
    <div class="glass rounded-2xl p-5 shadow-sm sticky top-6">
      <p class="tag-label mb-4">进度</p>

      <div class="flex items-start gap-3 mb-5 pl-3 py-1" style="border-left: 3px solid #D4AF37" id="step1-row">
        <div class="step-dot done" id="step1-dot">
          <svg class="w-3 h-3" fill="currentColor" viewBox="0 0 20 20"><path fill-rule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clip-rule="evenodd"/></svg>
        </div>
        <div><p class="text-sm font-semibold text-[#171717]">上传照片</p><p class="text-xs text-[#888] mt-0.5">全身正面照</p></div>
      </div>

      <div class="flex items-start gap-3 mb-5 pl-3 py-1" id="step2-row">
        <div class="step-dot current" id="step2-dot">2</div>
        <div><p class="text-sm font-semibold text-[#171717]">AI 分析体型</p><p class="text-xs text-[#888] mt-0.5" id="step2-sub">上传后点击分析</p></div>
      </div>

      <div class="flex items-start gap-3 pl-3 py-1" id="step3-row">
        <div class="step-dot todo" id="step3-dot">3</div>
        <div><p class="text-sm font-semibold text-[#888]" id="step3-label">生成穿搭推荐</p><p class="text-xs text-[#aaa] mt-0.5">DALL·E 生成效果图</p></div>
      </div>

      <div class="border-t border-[#e5e5e5] my-5"></div>

      <!-- Analysis result panel -->
      <div id="analysis-panel" class="hidden">
        <p class="tag-label mb-3">AI 分析结果</p>
        <div class="bg-[#171717] rounded-xl p-4 text-white">
          <div class="flex items-center gap-2 mb-2">
            <svg class="w-4 h-4" style="color:#D4AF37" fill="currentColor" viewBox="0 0 20 20"><path d="M10 12a2 2 0 100-4 2 2 0 000 4z"/><path fill-rule="evenodd" d="M.458 10C1.732 5.943 5.522 3 10 3s8.268 2.943 9.542 7c-1.274 4.057-5.064 7-9.542 7S1.732 14.057.458 10zM14 10a4 4 0 11-8 0 4 4 0 018 0z" clip-rule="evenodd"/></svg>
            <span class="text-xs font-medium" style="color:#D4AF37" id="analysis-body-type">--</span>
          </div>
          <p class="text-xs text-gray-300 leading-relaxed" id="analysis-description">--</p>
          <div id="analysis-tags" class="flex flex-wrap gap-1 mt-3"></div>
        </div>
      </div>

      <!-- Placeholder when no analysis yet -->
      <div id="analysis-placeholder">
        <p class="text-xs text-[#aaa] text-center py-4">分析结果将在此显示</p>
      </div>
    </div>
  </aside>

  <!-- Main content -->
  <main class="col-span-9 space-y-6">

    <!-- Upload + Preview row -->
    <div class="grid grid-cols-2 gap-5">
      <!-- Upload zone -->
      <div class="glass rounded-2xl p-6 shadow-sm">
        <p class="tag-label mb-4">上传全身照</p>
        <div class="upload-zone rounded-xl flex flex-col items-center justify-center text-center" style="min-height:220px"
             id="upload-zone" onclick="document.getElementById('file-input').click()">
          <svg class="w-10 h-10 mb-3" style="color:#D4AF37" fill="none" stroke="currentColor" stroke-width="1.5" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5m-13.5-9L12 3m0 0l4.5 4.5M12 3v13.5"/>
          </svg>
          <p class="text-sm font-medium text-[#171717] mb-1">点击或拖拽上传</p>
          <p class="text-xs text-[#888]">支持 JPG、PNG，最大 5MB</p>
        </div>
        <input type="file" id="file-input" accept=".jpg,.jpeg,.png" class="hidden">

        <!-- Analyze button -->
        <button id="btn-analyze" class="btn-primary w-full py-3 rounded-xl font-semibold text-sm mt-4 flex items-center justify-center gap-2" disabled>
          <svg class="w-4 h-4" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09z"/>
          </svg>
          <span id="btn-analyze-text">分析体型</span>
        </button>
      </div>

      <!-- Preview -->
      <div class="glass rounded-2xl p-6 shadow-sm">
        <p class="tag-label mb-4">照片预览</p>
        <div class="rounded-xl overflow-hidden bg-gradient-to-b from-[#f0ece8] to-[#e8e0d8] flex items-center justify-center" style="min-height:220px" id="preview-container">
          <svg class="w-20 h-20 text-[#c8c0b8]" fill="currentColor" viewBox="0 0 24 24">
            <path d="M12 2a5 5 0 015 5 5 5 0 01-5 5 5 5 0 01-5-5 5 5 0 015-5m0 12c5.33 0 8 2.67 8 4v2H4v-2c0-1.33 2.67-4 8-4z"/>
          </svg>
        </div>
      </div>
    </div>

    <!-- Style selector -->
    <div class="glass rounded-2xl p-6 shadow-sm">
      <div class="flex items-center justify-between mb-4">
        <p class="tag-label">选择穿搭风格</p>
        <span class="text-xs text-[#888]">可多选，至少选 1 个</span>
      </div>
      <div class="flex flex-wrap gap-2 mb-5" id="style-tags">
        <span class="style-tag text-sm px-4 py-2 rounded-full font-medium" data-style="休闲日常">休闲日常</span>
        <span class="style-tag text-sm px-4 py-2 rounded-full font-medium" data-style="职场通勤">职场通勤</span>
        <span class="style-tag text-sm px-4 py-2 rounded-full font-medium" data-style="约会轻奢">约会轻奢</span>
        <span class="style-tag text-sm px-4 py-2 rounded-full font-medium" data-style="运动户外">运动户外</span>
        <span class="style-tag text-sm px-4 py-2 rounded-full font-medium" data-style="街头潮流">街头潮流</span>
        <span class="style-tag text-sm px-4 py-2 rounded-full font-medium" data-style="度假风">度假风</span>
        <span class="style-tag text-sm px-4 py-2 rounded-full font-medium" data-style="极简主义">极简主义</span>
        <span class="style-tag text-sm px-4 py-2 rounded-full font-medium" data-style="复古风">复古风</span>
      </div>

      <button id="btn-generate" class="btn-primary w-full py-3 rounded-xl font-semibold text-base flex items-center justify-center gap-2" disabled>
        <svg class="w-5 h-5" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" d="M9.813 15.904L9 18.75l-.813-2.846a4.5 4.5 0 00-3.09-3.09L2.25 12l2.846-.813a4.5 4.5 0 003.09-3.09L9 5.25l.813 2.846a4.5 4.5 0 003.09 3.09L15.75 12l-2.846.813a4.5 4.5 0 00-3.09 3.09z"/>
        </svg>
        <span id="btn-generate-text">AI 生成穿搭推荐</span>
      </button>
    </div>

    <!-- Results -->
    <div id="results-section" class="hidden">
      <div class="flex items-center justify-between mb-4">
        <p class="tag-label">推荐结果</p>
        <span class="text-xs text-[#888]" id="results-count"></span>
      </div>
      <div class="grid grid-cols-3 gap-4" id="results-grid"></div>
      <p id="results-error" class="hidden text-center text-sm text-red-500 mt-4 py-6">所有穿搭生成失败，请重试</p>
    </div>

  </main>
</div>

<script>
// ── State ─────────────────────────────────────────────────────────────────
let state = {
  imageFile: null,
  analysisResult: null,
  selectedStyles: new Set(),
};

// ── Toast ─────────────────────────────────────────────────────────────────
function showToast(msg, duration = 3000) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.classList.add("show");
  setTimeout(() => el.classList.remove("show"), duration);
}

// ── Update button states ───────────────────────────────────────────────────
function updateButtons() {
  const btnAnalyze = document.getElementById("btn-analyze");
  const btnGenerate = document.getElementById("btn-generate");
  btnAnalyze.disabled = !state.imageFile;
  btnGenerate.disabled = !(state.analysisResult && state.selectedStyles.size > 0);
}

// ── File input ─────────────────────────────────────────────────────────────
function handleFile(file) {
  if (!file) return;
  const allowed = ["image/jpeg", "image/png"];
  if (!allowed.includes(file.type)) {
    showToast("请上传 JPG 或 PNG 格式图片");
    return;
  }
  if (file.size > 5 * 1024 * 1024) {
    showToast("图片大小不能超过 5MB");
    return;
  }
  state.imageFile = file;
  state.analysisResult = null;

  // Show preview
  const reader = new FileReader();
  reader.onload = (e) => {
    const container = document.getElementById("preview-container");
    container.innerHTML = `<img src="${e.target.result}" alt="上传的照片" class="w-full h-full object-contain" style="max-height:220px">`;
  };
  reader.readAsDataURL(file);

  updateButtons();
}

document.getElementById("file-input").addEventListener("change", (e) => {
  handleFile(e.target.files[0]);
});

// Drag and drop
const uploadZone = document.getElementById("upload-zone");
uploadZone.addEventListener("dragover", (e) => { e.preventDefault(); uploadZone.classList.add("dragover"); });
uploadZone.addEventListener("dragleave", () => uploadZone.classList.remove("dragover"));
uploadZone.addEventListener("drop", (e) => {
  e.preventDefault();
  uploadZone.classList.remove("dragover");
  handleFile(e.dataTransfer.files[0]);
});

// ── Style tag toggle ───────────────────────────────────────────────────────
document.getElementById("style-tags").addEventListener("click", (e) => {
  const tag = e.target.closest("[data-style]");
  if (!tag) return;
  const style = tag.dataset.style;
  if (state.selectedStyles.has(style)) {
    state.selectedStyles.delete(style);
    tag.classList.remove("active");
  } else {
    state.selectedStyles.add(style);
    tag.classList.add("active");
  }
  updateButtons();
});

// ── /analyze ──────────────────────────────────────────────────────────────
document.getElementById("btn-analyze").addEventListener("click", async () => {
  if (!state.imageFile) return;

  const btn = document.getElementById("btn-analyze");
  const btnText = document.getElementById("btn-analyze-text");
  btn.disabled = true;
  btnText.innerHTML = '<span class="spinner"></span> 分析中...';

  const formData = new FormData();
  formData.append("image", state.imageFile);

  try {
    const resp = await fetch("/analyze", { method: "POST", body: formData });
    const data = await resp.json();

    if (!resp.ok) {
      showToast(data.error || "分析失败，请重试");
      return;
    }

    state.analysisResult = data;

    // Update sidebar analysis panel
    document.getElementById("analysis-placeholder").classList.add("hidden");
    document.getElementById("analysis-panel").classList.remove("hidden");
    document.getElementById("analysis-body-type").textContent = data.body_type || "--";
    document.getElementById("analysis-description").textContent = data.description || "--";

    const tagsEl = document.getElementById("analysis-tags");
    tagsEl.innerHTML = (data.features || []).map(f =>
      `<span class="text-[10px] px-2 py-0.5 rounded-full" style="background:rgba(212,175,55,0.2);color:#D4AF37">${f}</span>`
    ).join("");

    // Update step indicators
    document.getElementById("step2-dot").className = "step-dot done";
    document.getElementById("step2-dot").innerHTML = '<svg class="w-3 h-3" fill="currentColor" viewBox="0 0 20 20"><path fill-rule="evenodd" d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z" clip-rule="evenodd"/></svg>';
    document.getElementById("step2-sub").textContent = "分析完成";
    document.getElementById("step3-dot").className = "step-dot current";
    document.getElementById("step3-label").className = "text-sm font-semibold text-[#171717]";

    // Pre-select suggested styles
    if (data.suggested_styles) {
      data.suggested_styles.forEach(s => {
        const tag = document.querySelector(`[data-style="${s}"]`);
        if (tag) { tag.classList.add("active"); state.selectedStyles.add(s); }
      });
    }

    showToast("体型分析完成！");

  } catch {
    showToast("网络错误，请重试");
  } finally {
    btn.disabled = false;
    btnText.textContent = "重新分析";
    updateButtons();
  }
});

// ── /generate ─────────────────────────────────────────────────────────────
document.getElementById("btn-generate").addEventListener("click", async () => {
  if (!state.analysisResult || state.selectedStyles.size === 0) return;

  const btn = document.getElementById("btn-generate");
  const btnText = document.getElementById("btn-generate-text");
  btn.disabled = true;
  btnText.innerHTML = '<span class="spinner"></span> AI 生成中，约需 30 秒...';

  // Show skeleton cards
  const resultsSection = document.getElementById("results-section");
  const resultsGrid = document.getElementById("results-grid");
  resultsSection.classList.remove("hidden");
  document.getElementById("results-error").classList.add("hidden");
  resultsGrid.innerHTML = [1,2,3].map(() => `
    <div class="outfit-card rounded-2xl overflow-hidden shadow-sm">
      <div class="skeleton h-52 w-full"></div>
      <div class="p-4 space-y-2">
        <div class="skeleton h-4 w-3/4 rounded"></div>
        <div class="skeleton h-3 w-full rounded"></div>
        <div class="skeleton h-3 w-5/6 rounded"></div>
      </div>
    </div>
  `).join("");

  try {
    const resp = await fetch("/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        body_analysis: state.analysisResult,
        selected_styles: Array.from(state.selectedStyles),
      }),
    });
    const data = await resp.json();

    if (!resp.ok) {
      showToast(data.error || "生成失败，请重试");
      resultsSection.classList.add("hidden");
      return;
    }

    if (!data.outfits || data.outfits.length === 0) {
      resultsGrid.innerHTML = "";
      document.getElementById("results-error").classList.remove("hidden");
      return;
    }

    document.getElementById("results-count").textContent = `${data.outfits.length} 套穿搭方案`;
    resultsGrid.innerHTML = data.outfits.map((outfit, i) => {
      const isHighlighted = i === 1;
      const colors = (outfit.colors || []).map(c =>
        `<span class="w-4 h-4 rounded-full border border-white shadow-sm inline-block" style="background:${c}"></span>`
      ).join("");
      return `
        <div class="outfit-card rounded-2xl overflow-hidden shadow-sm${isHighlighted ? '" style="border:1.5px solid #D4AF37' : ''}">
          <div class="relative overflow-hidden" style="height:210px">
            <img src="${outfit.image_url}" alt="${outfit.title}" class="w-full h-full object-cover">
            <span class="absolute top-3 left-3 text-[10px] font-semibold px-2 py-1 rounded-full"
                  style="background:${isHighlighted ? '#D4AF37;color:#171717' : '#171717;color:#D4AF37'}">
              ${isHighlighted ? 'AI 推荐' : `方案 0${i+1}`}
            </span>
          </div>
          <div class="p-4">
            <p class="font-semibold text-sm text-[#171717] mb-1">${outfit.title}</p>
            <p class="text-xs text-[#666] leading-relaxed mb-3">${outfit.description}</p>
            <div class="flex gap-1 mb-3">${colors}</div>
          </div>
        </div>
      `;
    }).join("");

    // Scroll to results
    resultsSection.scrollIntoView({ behavior: "smooth", block: "start" });

  } catch {
    showToast("网络错误，请重试");
    resultsSection.classList.add("hidden");
  } finally {
    btn.disabled = false;
    btnText.textContent = "重新生成";
    updateButtons();
  }
});

// Initial button state
updateButtons();
</script>
</body>
</html>
```

- [ ] **Step 2: Start the server and verify UI renders correctly**

```bash
python app.py
```

Open `http://localhost:5000` in browser. Verify:
- Glassmorphism navbar renders
- Upload zone displays with gold dashed border
- Style tags show, clicking toggles them
- "分析体型" button is disabled (no image)
- "AI 生成穿搭推荐" button is disabled

- [ ] **Step 3: Test full flow manually**

1. Upload a JPG photo — verify preview appears and "分析体型" button enables
2. Click "分析体型" — verify loading spinner, then analysis result appears in sidebar
3. Verify suggested styles are auto-selected
4. Click "AI 生成穿搭推荐" — verify skeleton cards appear, then real outfit images load
5. Verify middle card has gold border "AI 推荐" badge

- [ ] **Step 4: Test error scenarios**

1. Upload a `.gif` file — verify toast "请上传 JPG 或 PNG 格式图片"
2. Try to drag-drop a file — verify drag hover state and file is processed
3. Deselect all style tags — verify generate button disables

- [ ] **Step 5: Commit**

```bash
git add templates/index.html
git commit -m "feat: build complete frontend UI with Glassmorphism design"
```

---

## Chunk 5: Final Polish

### Task 6: Run all tests and final verification

**Files:**
- Modify: `tests/test_app.py` — ensure all tests pass

- [ ] **Step 1: Run full test suite**

```bash
source venv/bin/activate
pytest tests/test_app.py -v
```

Expected: All tests PASS. If any fail, fix before continuing.

- [ ] **Step 2: Check UI/UX Pre-Delivery Checklist**

Verify in browser:
- [ ] No emojis used as icons (all SVG)
- [ ] All clickable elements have `cursor-pointer`
- [ ] Hover states work on style tags, buttons, outfit cards
- [ ] Transitions are smooth (150-300ms)
- [ ] Upload zone drag-and-drop works
- [ ] Disabled buttons visually show opacity reduction
- [ ] Toast notifications appear and auto-dismiss
- [ ] Skeleton loading screens show during API calls

- [ ] **Step 3: Final commit**

```bash
git add -A
git commit -m "chore: final polish and verified test suite passing"
```

- [ ] **Step 4: Verify startup and README-level instructions work**

```bash
# Fresh terminal test:
cd /Users/bytedance/outfit-recommender
source venv/bin/activate
python app.py
# → Should print: Running on http://127.0.0.1:5000
# → Open browser, full flow works end-to-end
```

---

## Quick Start (after implementation)

```bash
cd /Users/bytedance/outfit-recommender
python3 -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in real API keys
python app.py
# Open http://localhost:5000
```
