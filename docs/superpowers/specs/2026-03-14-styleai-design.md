# StyleAI — 穿搭推荐网页 Design Spec

**Date:** 2026-03-14
**Status:** Approved

---

## 1. Overview

StyleAI 是一个 AI 驱动的穿搭推荐网页应用。用户上传全身照，Claude Vision 分析体型与气质，用户选择风格偏好后，DALL·E 3 生成 3 套对应穿搭效果图。

**核心价值：** 个性化 + 视觉化穿搭建议，一图一推荐。

**范围说明：** 本地 Demo 应用，桌面端布局（无需响应式）。

---

## 2. Architecture

```
Frontend (HTML + Tailwind CSS) — Flask 服务端渲染，访问 http://localhost:5000
        │
        │ HTTP POST /analyze   (上传照片，multipart)
        │ HTTP POST /generate  (生成穿搭，JSON)
        ▼
Backend (Python Flask — app.py)
        ├── Claude API (claude-sonnet-4-6) — 图像分析，体型识别
        └── OpenAI API (DALL·E 3)         — 穿搭效果图生成
```

**说明：** 前端由 Flask 的 `templates/index.html` 提供，所有请求同源，无 CORS 问题。

**技术栈：**
- Frontend: 纯 HTML + Tailwind CSS CDN（单文件，无构建）
- Backend: Python Flask（单文件 `app.py`）
- AI: Anthropic Claude claude-sonnet-4-6 (vision) + OpenAI DALL·E 3
- 运行方式: 本地开发，`python app.py` 启动，访问 `http://localhost:5000`

**Python 依赖（requirements.txt）：**
```
flask>=3.0
anthropic>=0.25
openai>=1.30
python-dotenv>=1.0
Pillow>=10.0
```

**目录结构：**
```
outfit-recommender/
├── app.py              # Flask 后端（唯一后端文件）
├── templates/
│   └── index.html      # 前端页面（Flask 渲染）
├── .env                # API keys（不提交 git）
├── .gitignore          # 包含 .env、__pycache__、*.pyc
├── requirements.txt    # Python 依赖
└── docs/
    └── superpowers/specs/
        └── 2026-03-14-styleai-design.md
```

---

## 3. User Flow（3 步）

```
Step 1: 上传照片
  用户拖拽或点击上传全身正面照（JPG/PNG，≤5MB）
  → 前端校验格式和大小（超限则提示）
  → 照片预览显示在右侧
  → 点击"分析体型"按钮（按钮常驻，不依赖其他步骤）

Step 2: AI 分析 + 选择风格
  调用 /analyze 接口（按钮 loading 状态，分析期间禁用）
  → Claude 返回体型描述（JSON）
  → 左侧栏显示分析结果
  → 用户从 8 个风格标签中多选（至少选 1 个）
  → "AI 生成穿搭推荐"按钮解锁（分析完成 + 已选风格）

Step 3: 生成推荐
  点击"AI 生成穿搭推荐"（按钮 loading 状态，生成期间禁用）
  → 调用 /generate 接口
  → DALL·E 3 顺序生成 3 张穿搭效果图
  → 以卡片形式展示，附文字描述
  → 若全部失败，显示"生成失败，请重试"
```

**按钮状态规则：**
- "分析体型"：有图片时可点击
- "AI 生成穿搭推荐"：`/analyze` 成功 AND 已选至少 1 个风格标签 时可点击

---

## 4. API 设计

### 错误响应格式（统一）
所有接口出错时返回：
```json
{ "error": "Human-readable error message" }
```
HTTP 状态码：400（客户端错误）、500（服务端/AI API 错误）

---

### POST /analyze
**Request:** `multipart/form-data`
- `image`: 文件（JPG/PNG，服务端限制 ≤5MB via `MAX_CONTENT_LENGTH`）

**成功 Response (200):**
```json
{
  "body_type": "修长型",
  "features": ["均衡肩线", "腰线明显"],
  "description": "身形修长，肩线均衡，适合强调腰线的剪裁。建议高腰设计或收腰款式。",
  "suggested_styles": ["职场通勤", "约会轻奢", "极简主义"]
}
```

**错误 Response:**
- `400 {"error": "请上传 JPG 或 PNG 格式图片"}` — 格式错误
- `400 {"error": "图片大小不能超过 5MB"}` — 超过大小限制
- `500 {"error": "体型分析失败，请重试"}` — Claude API 异常

---

### POST /generate
**Request:** `application/json`
```json
{
  "body_analysis": {
    "body_type": "修长型",
    "features": ["均衡肩线", "腰线明显"],
    "description": "..."
  },
  "selected_styles": ["休闲日常", "约会轻奢"]
}
```
> 注：不传 `image_base64`，DALL·E 3 仅接受文字 prompt，无需原图。

**`selected_styles` 合法值（服务端校验）：**
`休闲日常` / `职场通勤` / `约会轻奢` / `运动户外` / `街头潮流` / `度假风` / `极简主义` / `复古风`
非法值时返回 `400 {"error": "非法风格标签"}`。

**成功 Response (200):**
```json
{
  "outfits": [
    {
      "title": "休闲通勤混搭",
      "description": "米白高腰阔腿裤 + 黑色修身针织衫，利落又不失温柔感。",
      "colors": ["#171717", "#e8e0d0", "#8b7355"],
      "image_url": "https://oaidalleapiprodscus.blob.core.windows.net/..."
    }
  ]
}
```
> `outfits` 数组长度为 0–3（单个 DALL·E 调用失败时跳过该项）。
> 前端：`outfits.length === 0` 时显示"所有穿搭生成失败，请重试"。

**错误 Response:**
- `400 {"error": "缺少 body_analysis"}` — 必填字段缺失
- `400 {"error": "非法风格标签"}` — selected_styles 含非法值
- `500 {"error": "穿搭生成失败，请重试"}` — 三次调用全部失败

---

## 5. Claude Prompt 设计

**体型分析 prompt（发送图片 + 文字）：**
```
分析这张全身照中人物的体型特征。以 JSON 格式返回：
- body_type: 体型类型（如"修长型"、"梨形"、"沙漏形"等）
- features: 特征列表（2-4项）
- description: 一句话描述（中文，50字以内）
- suggested_styles: 推荐风格（从以下选：休闲日常/职场通勤/约会轻奢/运动户外/街头潮流/度假风/极简主义/复古风）
只返回 JSON，不要其他内容。
```

**后端解析注意：** Claude 有时在 JSON 外包裹 ` ```json ``` ` markdown fence，解析前需用正则剥离：
```python
import re, json
text = response.content[0].text
text = re.sub(r'^```json\s*|\s*```$', '', text.strip())
data = json.loads(text)
```

**DALL·E 3 穿搭生成 prompt（每套一次调用）：**
```
Fashion photography, full body outfit, {style} style:
{outfit_description}
Model with {body_type} figure. Clean white background.
Photorealistic, high quality, editorial style.
```
> `{style}` 和 `{outfit_description}` 由 Claude 先生成文字方案（单次调用返回 3 套方案的标题+描述+颜色），再逐一调用 DALL·E 生成图片。

---

## 6. UI Design System

基于 UI/UX Pro Max 生成的设计系统：

| Token | Value |
|-------|-------|
| Style | Glassmorphism |
| Primary | #171717 |
| CTA / Accent | #D4AF37（金色）|
| Background | #f8f4f0（米色渐变）|
| Secondary | #404040 |
| Glass | rgba(255,255,255,0.72) + backdrop-blur(16px) |
| Font Heading | Outfit（300/600/700）|
| Font Body | Work Sans（400/500）|
| Border Radius | 16px（卡片）/ 12px（按钮）|
| Transition | 200-250ms ease |

**页面布局（桌面端，≥1024px）：**
- Navbar: 浮动毛玻璃导航栏
- 左栏（3/12）: 进度步骤 + AI 分析结果（sticky）
- 主区（9/12）: 上传区 / 风格选择 / 推荐结果卡片

---

## 7. Error Handling

| 场景 | 处理方式 |
|------|---------|
| 未上传图片就点分析 | 前端 disable 按钮，不可触发 |
| 图片格式不对（非JPG/PNG）| 前端校验，toast 提示 |
| 图片超过 5MB | 前端校验，toast 提示；后端 Flask `MAX_CONTENT_LENGTH` 兜底 |
| 未完成分析就点生成 | 前端 disable 生成按钮 |
| 未选风格就点生成 | 前端 disable 生成按钮 |
| Claude API 失败 | 后端返回 500，前端 toast "分析失败，请重试" |
| DALL·E 部分失败 | 跳过失败项，展示成功的；全失败则提示 |
| API key 未配置 | `app.py` 启动时检查，缺失则 `sys.exit(1)` 并打印提示 |

---

## 8. Security

- API keys 存储在 `.env`，通过 `python-dotenv` 读取，不提交 git
- 上传图片仅在内存中处理（base64），不落盘存储
- Flask 设置 `MAX_CONTENT_LENGTH = 5 * 1024 * 1024`（5MB 硬限制）
- `selected_styles` 在服务端校验，防止 prompt injection
- 无用户认证（本地/Demo 用途）
- `.gitignore` 包含 `.env`、`__pycache__`、`*.pyc`

---

## 9. Out of Scope

- 响应式移动端布局
- 用户登录 / 历史记录持久化
- 移动端 App
- 商品购买链接
- 多语言国际化
