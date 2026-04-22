from http.server import BaseHTTPRequestHandler
import json
import os
from openai import OpenAI
from dotenv import load_dotenv
load_dotenv()  # ローカルでは.envを読む、Vercelでは環境変数を使う

# APIキーはVercelの環境変数に入れる（コードに書かない）
client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

class handler(BaseHTTPRequestHandler):

    def do_GET(self):
        self._respond(200, {"status": "ok", "message": "analyze API is running"})


    def do_POST(self):
        # リクエストのJSONを読み取る
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length))

        entries = body.get("entries", [])

        # 過去データを文字列に整形
        context = "\n".join([
            f"{e['date']}: 就寝{e.get('bed_time','')}→起床{e.get('wake_time','')} "
            f"睡眠{e.get('sleep_hours','')}h(質{e.get('sleep_quality','')}) "
            f"疲労{e.get('fatigue','')} 集中{e.get('focus','')} "
            f"コールド{'◯' if e.get('cold_shower') else '×'} "
            f"運動{'◯' if e.get('exercise') else '×'} 食事:{e.get('meal','')}"
            for e in entries
        ]) if entries else "記録なし"

        # OpenAIを叩く（キーはサーバー側だけ）
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": f"""あなたはコンディション分析の専門家。
以下のデータからパターンと危険な傾向を分析してください。

データ：
{context}

以下のJSON形式だけで返してください：
{{
  "alerts": [
    {{
      "level": "danger" | "warning" | "good",
      "title": "タイトル（15字以内）",
      "detail": "具体的な説明"
    }}
  ],
  "summary": "全体の傾向（40字以内）"
}}"""
                }
            ]
        )

        # 結果をExpoアプリに返す
        result = response.choices[0].message.content
        # JSONブロックだけ抽出
        import re
        match = re.search(r'\{[\s\S]*\}', result)
        data = json.loads(match.group() if match else result)

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        # Expoアプリからのリクエストを許可（CORS）
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    def do_OPTIONS(self):
        # CORSのプリフライトリクエストに対応
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
