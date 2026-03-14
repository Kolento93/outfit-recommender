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


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG", "1") == "1", port=5000)
