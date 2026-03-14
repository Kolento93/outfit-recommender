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

if not (ANTHROPIC_API_KEY or "").strip() or not (OPENAI_API_KEY or "").strip():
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


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG", "1") == "1", port=5000)
