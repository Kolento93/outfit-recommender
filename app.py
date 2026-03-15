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
from PIL import Image, ImageDraw, ImageFilter
import pillow_heif
import urllib.request as _urllib_req
import tempfile
from ddgs import DDGS
from gradio_client import Client, handle_file
pillow_heif.register_heif_opener()

load_dotenv()

# ── Startup validation ───────────────────────────────────────────────────────
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY")
OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY")
HF_TOKEN = os.environ.get("HF_TOKEN")

if not (ANTHROPIC_API_KEY or "").strip() or not (OPENAI_API_KEY or "").strip():
    print("ERROR: ANTHROPIC_API_KEY and OPENAI_API_KEY must be set in .env")
    sys.exit(1)

# ── Flask app ────────────────────────────────────────────────────────────────
app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024  # 20 MB (HEIC originals can be large)

claude = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
openai_client = OpenAI(api_key=OPENAI_API_KEY)

ALLOWED_STYLES = {
    "休闲日常", "职场通勤", "约会轻奢", "运动户外",
    "街头潮流", "度假风", "极简主义", "复古风"
}

# ── IDM-VTON virtual try-on (HuggingFace) ────────────────────────────────────
def idmvton_tryon(client, user_jpeg_buf: BytesIO, garment_jpeg_buf: BytesIO, garment_desc: str = "", idx: int = 0) -> str:
    """
    Use IDM-VTON on HuggingFace Space for virtual try-on.
    Returns base64 data URL of result image.
    """
    import time as _time
    t0 = _time.time()
    user_tmp = garment_tmp = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as f:
            user_jpeg_buf.seek(0)
            f.write(user_jpeg_buf.read())
            user_tmp = f.name
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as f:
            garment_jpeg_buf.seek(0)
            f.write(garment_jpeg_buf.read())
            garment_tmp = f.name

        print(f"[IDM-VTON {idx}] 提交任务 ...")
        result = client.predict(
            dict={"background": handle_file(user_tmp), "layers": [], "composite": None},
            garm_img=handle_file(garment_tmp),
            garment_des=garment_desc or "fashionable outfit",
            is_checked=True,
            is_checked_crop=False,
            denoise_steps=30,
            seed=42,
            api_name="/tryon",
        )
        print(f"[IDM-VTON {idx}] 收到结果 ({_time.time()-t0:.1f}s)")
        output_path = result[0]
        with open(output_path, "rb") as f:
            img_bytes = f.read()
        img_b64 = base64.standard_b64encode(img_bytes).decode("utf-8")
        print(f"[IDM-VTON {idx}] 完成 {len(img_bytes)//1024}KB ({_time.time()-t0:.1f}s)")
        return f"data:image/png;base64,{img_b64}"
    finally:
        for p in [user_tmp, garment_tmp]:
            if p:
                try:
                    os.unlink(p)
                except Exception:
                    pass


# ── Clothing image search ────────────────────────────────────────────────────
def search_clothing_image(query: str, timeout: int = 6):
    """DuckDuckGo 搜索服装图片，返回 PNG BytesIO 或 None。"""
    try:
        with DDGS() as ddgs:
            results = list(ddgs.images(query, type_image="photo", size="Medium", max_results=8))
        for r in results:
            url = r.get("image", "")
            if not url:
                continue
            try:
                req = _urllib_req.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with _urllib_req.urlopen(req, timeout=timeout) as resp:
                    img_data = resp.read()
                img = Image.open(BytesIO(img_data)).convert("RGB")
                if max(img.width, img.height) > 1024:
                    img.thumbnail((1024, 1024), Image.LANCZOS)
                png_buf = BytesIO()
                img.save(png_buf, format="PNG")
                png_buf.seek(0)
                return png_buf
            except Exception:
                continue
    except Exception:
        pass
    return None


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
    allowed_ext = {"jpg", "jpeg", "png", "heic", "heif"}
    ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if ext not in allowed_ext:
        return jsonify({"error": "请上传 JPG、PNG 或 HEIC 格式图片"}), 400

    # Read image — convert to JPEG and resize to fit Claude's 5MB base64 limit (~3.7MB raw)
    image_data = file.read()
    img = Image.open(BytesIO(image_data)).convert("RGB")
    # Resize if too large (max 1920px on longest side)
    max_px = 1920
    if max(img.width, img.height) > max_px:
        img.thumbnail((max_px, max_px), Image.LANCZOS)
    # Compress until under 3.5MB raw (leaves headroom for base64 overhead)
    quality = 88
    while True:
        buf = BytesIO()
        img.save(buf, format="JPEG", quality=quality, optimize=True)
        if buf.tell() <= 3_500_000 or quality <= 50:
            break
        quality -= 8
    image_data = buf.getvalue()
    media_type = "image/jpeg"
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
    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({"error": f"体型分析失败：{str(e)}"}), 500


@app.route("/preview", methods=["POST"])
def preview():
    if "image" not in request.files:
        return jsonify({"error": "no image"}), 400
    file = request.files["image"]
    try:
        img = Image.open(BytesIO(file.read())).convert("RGB")
        if max(img.width, img.height) > 800:
            img.thumbnail((800, 800), Image.LANCZOS)
        buf = BytesIO()
        img.save(buf, format="JPEG", quality=80)
        b64 = base64.standard_b64encode(buf.getvalue()).decode("utf-8")
        return jsonify({"data_url": f"data:image/jpeg;base64,{b64}"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/generate", methods=["POST"])
def generate():
    # Accept multipart form-data (image + JSON fields)
    body_analysis_raw = request.form.get("body_analysis") or ""
    selected_styles_raw = request.form.get("selected_styles") or "[]"
    image_file = request.files.get("image")

    try:
        body_analysis = json.loads(body_analysis_raw)
        selected_styles = json.loads(selected_styles_raw)
    except Exception:
        return jsonify({"error": "参数格式错误"}), 400

    if not body_analysis:
        return jsonify({"error": "缺少 body_analysis"}), 400
    if not selected_styles or not all(s in ALLOWED_STYLES for s in selected_styles):
        return jsonify({"error": "非法风格标签"}), 400
    if not image_file:
        return jsonify({"error": "缺少图片"}), 400

    body_type = body_analysis.get("body_type", "")
    description = body_analysis.get("description", "")
    styles_str = "、".join(selected_styles)

    # Prepare user photo as JPEG for IDM-VTON
    raw = image_file.read()
    orig = Image.open(BytesIO(raw)).convert("RGB")
    if max(orig.width, orig.height) > 1024:
        orig.thumbnail((1024, 1024), Image.LANCZOS)
    user_jpeg_buf = BytesIO()
    orig.save(user_jpeg_buf, format="JPEG", quality=90)

    # Step 1: Claude generates 3 outfit text plans
    plan_prompt = (
        f"你是一位专业时装搭配师。根据以下信息为用户设计3套穿搭方案：\n"
        f"体型：{body_type}\n"
        f"体型描述：{description}\n"
        f"偏好风格：{styles_str}\n\n"
        "请以 JSON 数组格式返回3套方案，每套包含：\n"
        "- title: 方案名称（中文，10字以内）\n"
        "- description: 具体搭配描述（中文，30字以内，包含具体单品名称）\n"
        "- colors: 主要颜色列表（hex 格式，2-3个颜色）\n"
        "- search_query: 英文搜索词，用于搜索对应服装图片（15词以内，包含颜色/款式/单品名）\n"
        "只返回 JSON 数组，不要其他内容。"
    )
    try:
        plan_resp = claude.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=1024,
            messages=[{"role": "user", "content": plan_prompt}],
        )
        plan_text = re.sub(r"^```json\s*|\s*```$", "", plan_resp.content[0].text.strip())
        outfit_plans = json.loads(plan_text)
    except Exception:
        return jsonify({"error": "穿搭生成失败，请重试"}), 500

    # Step 2: For each plan, search clothing image + IDM-VTON try-on
    import time as _time
    print("[generate] 连接 IDM-VTON ...")
    hf_client = Client("yisol/IDM-VTON", hf_token=HF_TOKEN or None)
    print("[generate] 连接完成")

    outfits = []
    for idx, plan in enumerate(outfit_plans[:3]):
        search_q = plan.get("search_query") or plan.get("description", "")
        print(f"[generate] 方案{idx+1}: 搜索服装图片 '{search_q}'")
        t_plan = _time.time()
        try:
            # 2a: Search for real clothing image
            clothing_buf = search_clothing_image(f"{search_q} fashion outfit")
            if clothing_buf is None:
                print(f"[generate] 方案{idx+1}: 搜索失败，跳过")
                continue
            print(f"[generate] 方案{idx+1}: 搜索完成 ({_time.time()-t_plan:.1f}s)")

            # 2b: IDM-VTON virtual try-on
            clothing_buf.seek(0)
            garment_jpeg_buf = BytesIO()
            Image.open(clothing_buf).convert("RGB").save(garment_jpeg_buf, format="JPEG", quality=90)

            image_url = idmvton_tryon(
                hf_client,
                user_jpeg_buf,
                garment_jpeg_buf,
                garment_desc=plan.get("description", ""),
                idx=idx + 1,
            )
            outfits.append({
                "title": plan.get("title", ""),
                "description": plan.get("description", ""),
                "colors": plan.get("colors", []),
                "image_url": image_url,
            })
            print(f"[generate] 方案{idx+1}: 全程 {_time.time()-t_plan:.1f}s")
        except Exception as e:
            import traceback; traceback.print_exc()
            print(f"[generate] 方案{idx+1}: 失败 — {e}")
            continue

    if not outfits:
        return jsonify({"error": "图片生成失败，请稍后重试"}), 500

    return jsonify({"outfits": outfits}), 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(debug=os.environ.get("FLASK_DEBUG", "0") == "1", host="0.0.0.0", port=port)
