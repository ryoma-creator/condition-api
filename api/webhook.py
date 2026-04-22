from http.server import BaseHTTPRequestHandler
import json
import os
import stripe
from dotenv import load_dotenv
load_dotenv()  # ローカルでは.envを読む、Vercelでは環境変数を使う
from supabase import create_client

stripe.api_key = os.environ.get("STRIPE_SECRET_KEY")
WEBHOOK_SECRET = os.environ.get("STRIPE_WEBHOOK_SECRET")

supabase = create_client(
    os.environ.get("SUPABASE_URL", ""),
    os.environ.get("SUPABASE_SERVICE_ROLE_KEY", ""),
)

class handler(BaseHTTPRequestHandler):

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        payload = self.rfile.read(length)
        sig = self.headers.get("Stripe-Signature", "")

        # Stripeからのリクエストか検証（偽造防止）
        try:
            event = stripe.Webhook.construct_event(payload, sig, WEBHOOK_SECRET)
        except Exception:
            self._respond(400, {"error": "Invalid signature"})
            return

        # 支払い完了イベント
        if event["type"] == "checkout.session.completed":
            session = event["data"]["object"]
            user_id = session.get("metadata", {}).get("user_id")
            customer_id = session.get("customer")
            subscription_id = session.get("subscription")

            if user_id:
                # Supabaseのsubscriptionsテーブルを更新
                supabase.table("subscriptions").upsert({
                    "user_id": user_id,
                    "stripe_customer_id": customer_id,
                    "stripe_subscription_id": subscription_id,
                    "status": "active",
                }).execute()

        # サブスクリプション解約イベント
        elif event["type"] == "customer.subscription.deleted":
            subscription_id = event["data"]["object"]["id"]
            supabase.table("subscriptions").update(
                {"status": "cancelled"}
            ).eq("stripe_subscription_id", subscription_id).execute()

        self._respond(200, {"received": True})

    def _respond(self, status, data):
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(data).encode())
