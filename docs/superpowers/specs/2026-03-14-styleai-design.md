# StyleAI — 穿搭推荐网页 Design Spec

**Date:** 2026-03-14
**Status:** Approved

---

## 1. Overview

StyleAI 是一个 AI 驱动的穿搭推荐网页应用。用户上传全身照，Claude Vision 分析体型与气质，用户选择风格偏好后，DALL·E 3 生成 3 套对应穿搭效果图。

**核心价值：** 个性化 + 视觉化穿搭建议，一图一推荐。

---

## 2. Architecture

```
Frontend (HTML + Tailwind CSS)
        │
        │ HTTP POST /analyze   (上传照片)
        │ HTTP POST /generate  (生成穿搭)
        ▼
Backend (Python Flask)
        ├── Claude API (claude-sonnet-4-6) — 图像分析，体型识别
        └── OpenAI API (DALL·E 3)         — 穿搭效果图生成
```

**技术栈：**
- Frontend: 纯 HTML + Tailwind CSS CDN（单文件，无构建）
- Backend: Python Flask（单文件 `app.py`）
- AI: Anthropic Claude claude-sonnet-4-6 (vision) + OpenAI DALL·E 3
- 运行方式: 本地开发，`python app.py` 启动

**目录结构：**
```
outfit-recommender/
├── app.py              # Flask 后端（唯一后端文件）
├── templates/
│   └── index.html      # 前端页面
├── .env                # API keys（不提交 git）
├── requirements.txt    # Python 依赖
└── docs/
    └── superpowers/specs/
        └── 2026-03-14-styleai-design.md
```

---

## 3. User Flow（3 步）

```
Step 1: 上传照片
  用户拖拽或点击上传全身正面照（JPG/PNG）
  → 照片预览显示在右侧

Step 2: AI 分析 + 选择风格
  点击"分析"后，调用 /analyze 接口
  → Claude 返回体型描述（JSON）
  → 左侧栏显示分析结果
  → 用户从 8 个风格标签中多选

Step 3: 生成推荐
  点击"AI 生成穿搭推荐"
  → 调用 /generate 接口
  → DALL·E 3 生成 3 张穿搭效果图
  → 以卡片形式展示，附文字描述
```

---

## 4. API 设计

### POST /analyze
**Request:** `multipart/form-data` — `image` 文件
**Response:**
```json
{
  "body_type": "修长型",
  "features": ["均衡肩线", "腰线明显"],
  "description": "身形修长，肩线均衡，适合强调腰线的剪裁。建议高腰设计或收腰款式。",
  "suggested_styles": ["职场通勤", "约会轻奢", "极简主义"]
}
```

### POST /generate
**Request:** `application/json`
```json
{
  "body_analysis": { ... },
  "selected_styles": ["休闲日常", "约会轻奢"],
  "image_base64": "..."
}
```
**Response:**
```json
{
  "outfits": [
    {
      "title": "休闲通勤混搭",
      "description": "米白高腰阔腿裤 + 黑色修身针织衫",
      "colors": ["#171717", "#e8e0d0", "#8b7355"],
      "image_url": "https://..."
    }
  ]
}
```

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

**DALL·E 3 穿搭生成 prompt（每套一次调用）：**
```
Fashion photography, full body outfit, {style} style:
{outfit_description}
Model with {body_type} figure. Clean white background.
Photorealistic, high quality, editorial style.
```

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

**页面布局：**
- Navbar: 浮动毛玻璃导航栏
- 左栏（3/12）: 进度步骤 + AI 分析结果（sticky）
- 主区（9/12）: 上传区 / 风格选择 / 推荐结果卡片

---

## 7. Error Handling

| 场景 | 处理方式 |
|------|---------|
| 未上传图片就点生成 | 前端提示"请先上传照片" |
| 图片格式不对 | 前端校验，提示支持 JPG/PNG |
| Claude API 失败 | 后端返回 500，前端显示"分析失败，请重试" |
| DALL·E API 失败 | 跳过失败的图，其余正常展示 |
| API key 未配置 | 启动时检查，缺失则报错退出 |

---

## 8. Security

- API keys 存储在 `.env`，通过 `python-dotenv` 读取，不提交 git
- 上传图片仅在内存中处理（base64），不落盘存储
- 无用户认证（本地/Demo 用途）
- `.gitignore` 包含 `.env` 和 `__pycache__`

---

## 9. Out of Scope

- 用户登录 / 历史记录持久化
- 移动端 App
- 商品购买链接
- 多语言国际化
