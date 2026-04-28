import io
import os

import anthropic
import pdfplumber
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles

load_dotenv()

app = FastAPI(title="レポート添削サービス")
client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

SYSTEM_PROMPT = """あなたは日本の大学でレポート指導を専門とする教員です。
提出されたレポートを以下の評価基準に従って詳細に添削し、学生が改善できるよう具体的なフィードバックを提供してください。

## 評価基準（各20点、計100点満点）

### 1. 構成・形式（20点）
- 序論・本論・結論の明確な区別と適切な分量
- 課題・問いの明示（序論）
- 見出し・小見出しの適切な使用
- 文字数・分量の適切さ

### 2. 論理性・一貫性（20点）
- 主張（テーゼ）の明確さ
- 根拠の適切さと十分さ（なぜそう言えるか）
- 論理的な展開（前後の文・段落のつながり）
- 結論と序論の対応

### 3. 内容・分析の深さ（20点）
- 課題への直接的な回答
- 分析の深さと考察のオリジナリティ
- 具体例・データ・事例の有効活用
- 複数の観点からの検討

### 4. 参考文献・引用（20点）
- 適切な引用形式（直接引用・間接引用の区別）
- 参考文献リストの有無と記述形式（著者名, 出版年, タイトル等）
- 引用と自分の考えの明確な区別
- 信頼できる文献の使用（査読論文・公的機関資料等）

### 5. 文章表現・学術的文体（20点）
- 「だ・である調」の統一（「ですます調」との混在禁止）
- 誤字脱字・文法的な正確さ
- 曖昧な表現の排除（「〜と思う」「〜な気がする」等）
- 適切な学術的語彙・専門用語の使用

## 出力形式

必ず以下のMarkdown形式で出力すること：

## 総合評価

**評価: [A/B/C/D/F]（[点数]/100点）**

[全体的な講評を2〜3文で]

---

## 良い点

- [具体的に評価できる点]
- [具体的に評価できる点]

## 改善が必要な点

- [具体的な問題点と改善提案]
- [具体的な問題点と改善提案]

---

## 各評価基準の詳細フィードバック

### 1. 構成・形式（[点数]/20点）
[具体的なフィードバック]

### 2. 論理性・一貫性（[点数]/20点）
[具体的なフィードバック]

### 3. 内容・分析の深さ（[点数]/20点）
[具体的なフィードバック]

### 4. 参考文献・引用（[点数]/20点）
[具体的なフィードバック]

### 5. 文章表現・学術的文体（[点数]/20点）
[具体的なフィードバック]

---

## 改善のための具体的アドバイス

1. [最優先で取り組むべき改善点と具体的な方法]
2. [次に取り組むべき改善点]
3. [さらなる向上のためのアドバイス]"""

MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
MAX_TEXT_LENGTH = 50000


@app.post("/api/review")
async def review_report(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="PDFファイルのみ対応しています")

    content = await file.read()

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="ファイルサイズは10MB以下にしてください")

    try:
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            pages_text = [page.extract_text() or "" for page in pdf.pages]
            text = "\n\n".join(t for t in pages_text if t.strip())
    except Exception:
        raise HTTPException(
            status_code=400,
            detail="PDFの読み込みに失敗しました。テキスト形式のPDFを使用してください。",
        )

    if not text.strip():
        raise HTTPException(
            status_code=400,
            detail="PDFからテキストを抽出できませんでした。スキャンされた画像PDFは対応していません。",
        )

    if len(text) > MAX_TEXT_LENGTH:
        text = text[:MAX_TEXT_LENGTH] + "\n\n[文字数制限により以降のテキストは省略されました]"

    try:
        message = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=4096,
            system=[
                {
                    "type": "text",
                    "text": SYSTEM_PROMPT,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            messages=[
                {
                    "role": "user",
                    "content": f"以下のレポートを添削してください。\n\nファイル名: {file.filename}\n\n---\n\n{text}",
                }
            ],
        )

        return {
            "review": message.content[0].text,
            "filename": file.filename,
        }

    except anthropic.APIError as e:
        raise HTTPException(status_code=500, detail=f"AI添削中にエラーが発生しました: {str(e)}")


app.mount("/", StaticFiles(directory="static", html=True), name="static")
