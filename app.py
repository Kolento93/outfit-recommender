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


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG", "1") == "1", port=5000)
