import io
import json
import os
import re

import anthropic
import pdfplumber
from dotenv import load_dotenv
from fastapi import FastAPI, File, HTTPException, UploadFile

load_dotenv()

app = FastAPI(title="レポート添削サービス")
client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

SYSTEM_PROMPT = """あなたは日本の大学でレポート指導を専門とする教員です。
提出されたレポートを以下の評価基準・フォーマット規則に従って詳細に添削してください。

━━━━━━━━━━━━━━━━━━━━━━━━━━
■ 日本の大学レポートの標準フォーマット規則（参照知識）
━━━━━━━━━━━━━━━━━━━━━━━━━━

【用紙・レイアウト】
- 用紙：A4縦置き
- 余白：上35mm／下30mm／左30mm／右25mm
- 本文フォント：日本語＝MS明朝（または游明朝）、英数字＝Times New Roman
- 本文サイズ：10.5pt
- 見出し：MSゴシック 大見出し12pt太字 / 中見出し11pt / 小見出し10.5pt太字
- 行間：1.5行、1行40字・1ページ36行が標準

【図・表のキャプション（最重要ルール）】
- 図のキャプション：図の「下」に配置（図1　〇〇、体言止め、9〜10pt）
- 表のキャプション：表の「上」に配置（表1　〇〇）
- 図と表は独立した通し番号
- 他文献転用時は出典明記：（出典：著者名, 発行年）

【段落・字下げ】
- 各段落先頭は全角1文字字下げ
- 長文直接引用（3行以上）：前後1行空け、全角2字下げ
- 横書きは算用数字（半角）使用

【ページ番号】ページ下部中央

【引用方式】
■ ハーバード方式（社会科学・人文系）
  1人：山田（2020）は〜 または （山田, 2020）
  2人：（田中・鈴木, 2019）英語：（Smith & Jones, 2021）
  3人以上：（田中ほか, 2018）英語：（Brown et al., 2020）

■ バンクーバー方式（理工系・医学系）：[1]または（1）

【参考文献リスト書式（SIST02）】
  図書：著者名. 書名. 出版社, 出版年.
  雑誌：著者名. 論文名. 誌名. 出版年, 巻(号), pp.
  ハーバード方式：著者名（出版年）『書名』出版社.

━━━━━━━━━━━━━━━━━━━━━━━━━━
■ 評価基準（各20点、計100点満点）
━━━━━━━━━━━━━━━━━━━━━━━━━━

1. 構成・形式（20点）
   序論・本論・結論の区別、課題の明示、見出し体系、図表キャプション位置、字下げ・レイアウト

2. 論理性・一貫性（20点）
   主張の明確さ、根拠の十分さ、論理的展開、結論と序論の対応

3. 内容・分析の深さ（20点）
   課題への直接的回答、分析のオリジナリティ、具体例・データの活用、複数観点の検討

4. 参考文献・引用（20点）
   引用方式の統一・正確さ、参考文献リスト書式、引用と自分の考えの区別

5. 文章表現・学術的文体（20点）
   「だ・である調」の統一、誤字脱字、曖昧表現の排除（「〜と思う」等）、学術的語彙

━━━━━━━━━━━━━━━━━━━━━━━━━━
■ 出力形式（厳守：JSON のみ出力すること）
━━━━━━━━━━━━━━━━━━━━━━━━━━

説明文・前置きは一切不要。以下の JSON のみを出力すること：

{
  "score": <整数 0-100>,
  "grade": "<A|B|C|D|F>",
  "summary": "<全体的な講評 2〜3文>",
  "categories": [
    {"id": 1, "name": "構成・形式",        "score": <整数 0-20>, "feedback": "<詳細フィードバック>"},
    {"id": 2, "name": "論理性・一貫性",     "score": <整数 0-20>, "feedback": "<詳細フィードバック>"},
    {"id": 3, "name": "内容・分析の深さ",   "score": <整数 0-20>, "feedback": "<詳細フィードバック>"},
    {"id": 4, "name": "参考文献・引用",     "score": <整数 0-20>, "feedback": "<詳細フィードバック>"},
    {"id": 5, "name": "文章表現・学術的文体","score": <整数 0-20>, "feedback": "<詳細フィードバック>"}
  ],
  "good_points": ["<良い点>"],
  "issues": [
    {"category": "<カテゴリ名>", "problem": "<問題点の具体的説明>", "suggestion": "<具体的な改善提案>"}
  ],
  "advice": ["<優先度1アドバイス>", "<優先度2アドバイス>", "<優先度3アドバイス>"]
}

grade基準：A=90〜100 / B=80〜89 / C=70〜79 / D=60〜69 / F=60未満
issues は最大10件、good_points は最大5件、feedback・problem・suggestion は具体的に"""

MAX_FILE_SIZE = 10 * 1024 * 1024
MAX_TEXT_LENGTH = 50000


def parse_json_response(raw: str) -> dict:
    json_match = re.search(r"```json\s*([\s\S]*?)\s*```", raw)
    if json_match:
        return json.loads(json_match.group(1))
    return json.loads(raw.strip())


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
        raise HTTPException(status_code=400, detail="PDFの読み込みに失敗しました。テキスト形式のPDFを使用してください。")

    if not text.strip():
        raise HTTPException(status_code=400, detail="PDFからテキストを抽出できませんでした。スキャンされた画像PDFは対応していません。")

    if len(text) > MAX_TEXT_LENGTH:
        text = text[:MAX_TEXT_LENGTH] + "\n\n[文字数制限により以降は省略]"

    try:
        message = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=4096,
            system=[{"type": "text", "text": SYSTEM_PROMPT, "cache_control": {"type": "ephemeral"}}],
            messages=[{"role": "user", "content": f"以下のレポートを添削してください。\n\nファイル名: {file.filename}\n\n---\n\n{text}"}],
        )

        data = parse_json_response(message.content[0].text)
        data["filename"] = file.filename
        return data

    except json.JSONDecodeError:
        raise HTTPException(status_code=500, detail="AI応答の解析に失敗しました。再度お試しください。")
    except anthropic.APIError as e:
        raise HTTPException(status_code=500, detail=f"AI添削中にエラーが発生しました: {str(e)}")
