from http.server import BaseHTTPRequestHandler
import json
import os
import stripe
from dotenv import load_dotenv
load_dotenv()  # ローカルでは.envを読む、Vercelでは環境変数を使う

stripe.api_key = os.environ.get("STRIPE_SECRET_KEY")

class handler(BaseHTTPRequestHandler):

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length))

        user_id = body.get("user_id")
        email = body.get("email")

        # Stripeのチェックアウトセッションを作成
        # 成功・キャンセル時にアプリへリダイレクト
        session = stripe.checkout.Session.create(
            payment_method_types=["card"],
            mode="subscription",
            line_items=[{
                "price_data": {
                    "currency": "jpy",
                    "product_data": {
                        "name": "Condition Tracker Pro",
                        "description": "コンディション管理 + AI分析",
                    },
                    # 月額500円
                    "unit_amount": 500,
                    "recurring": {"interval": "month"},
                },
                "quantity": 1,
            }],
            customer_email=email,
            # 支払い完了後にアプリへ戻るURL
            success_url="https://condition-tracker.vercel.app/success?session_id={CHECKOUT_SESSION_ID}",
            cancel_url="https://condition-tracker.vercel.app/cancel",
            # SupabaseのユーザーIDをメタデータに保存（Webhook で使う）
            metadata={"user_id": user_id},
        )

        self._respond(200, {"checkout_url": session.url})

    def do_OPTIONS(self):
        self.send_response(200)
        self._cors()
        self.end_headers()

    def _respond(self, status, data):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self._cors()
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
