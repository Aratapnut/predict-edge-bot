"""
BTC Edge Finder - TradingView to Telegram Alert Bot
====================================================
Receives webhook alerts from TradingView and sends to Telegram.

SETUP STEPS:
1. Create Telegram Bot (see instructions below)
2. Get your Chat ID
3. Set environment variables
4. Deploy to free server (Railway/Render)
5. Set TradingView alert webhook URL
"""

import os
import json
import logging
from datetime import datetime, timezone
from flask import Flask, request, jsonify
import requests

# ============================================================
# CONFIGURATION
# ============================================================
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "YOUR_CHAT_ID_HERE")
WEBHOOK_SECRET = os.environ.get("WEBHOOK_SECRET", "your_secret_key_123")
PORT = int(os.environ.get("PORT", 5000))

# ============================================================
# APP SETUP
# ============================================================
app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Track signals for paper trading
trade_log = []

# ============================================================
# TELEGRAM SENDER
# ============================================================
def send_telegram(message, parse_mode="HTML"):
    """Send message to Telegram"""
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": message,
        "parse_mode": parse_mode
    }
    try:
        resp = requests.post(url, json=payload, timeout=10)
        if resp.status_code == 200:
            logger.info("Telegram message sent")
            return True
        else:
            logger.error(f"Telegram error: {resp.status_code} {resp.text}")
            return False
    except Exception as e:
        logger.error(f"Telegram send failed: {e}")
        return False

# ============================================================
# FORMAT ALERT MESSAGE
# ============================================================
def format_signal(data):
    """Format TradingView signal into a nice Telegram message"""
    signal = data.get("signal", "UNKNOWN")
    factors = data.get("factors", 0)
    prob = data.get("prob", 0)
    
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    
    if signal == "BUY":
        emoji = "\U0001f7e2"  # green circle
        direction = "LONG / UP"
    elif signal == "SELL":
        emoji = "\U0001f534"  # red circle
        direction = "SHORT / DOWN"
    else:
        emoji = "\u26a0\ufe0f"  # warning
        direction = signal
    
    # Confluence bar visual
    bar = ""
    for i in range(6):
        if i < factors:
            bar += "\u2b1b"  # filled
        else:
            bar += "\u2b1c"  # empty
    
    # Grade based on factors
    if factors >= 5:
        grade = "A+ (STRONG)"
    elif factors >= 4:
        grade = "A (GOOD)"
    else:
        grade = "B (MODERATE)"
    
    message = (
        f"{emoji} <b>BTC EDGE SIGNAL</b> {emoji}\n"
        f"\n"
        f"<b>Direction:</b> {direction}\n"
        f"<b>Confluence:</b> {factors}/6 {bar}\n"
        f"<b>Grade:</b> {grade}\n"
        f"<b>Time:</b> {now}\n"
        f"\n"
        f"<i>Paper Trade - Execute on NEXT 5m candle open</i>"
    )
    
    return message

# ============================================================
# ROUTES
# ============================================================
@app.route("/", methods=["GET"])
def home():
    """Health check"""
    return jsonify({
        "status": "running",
        "bot": "BTC Edge Finder",
        "signals_received": len(trade_log)
    })

@app.route("/webhook", methods=["POST"])
def webhook():
    """Receive TradingView webhook alerts"""
    try:
        # Accept both JSON and plain text
        if request.is_json:
            data = request.get_json()
        else:
            raw = request.data.decode("utf-8").strip()
            # Try to parse as JSON
            try:
                data = json.loads(raw)
            except json.JSONDecodeError:
                # Plain text alert
                data = {"signal": raw, "factors": 0}
        
        logger.info(f"Webhook received: {data}")
        
        # Optional: verify secret (add ?secret=your_key to webhook URL)
        secret = request.args.get("secret", "")
        if WEBHOOK_SECRET != "your_secret_key_123" and secret != WEBHOOK_SECRET:
            logger.warning("Invalid webhook secret")
            return jsonify({"error": "unauthorized"}), 401
        
        # Log the trade
        trade_entry = {
            "time": datetime.now(timezone.utc).isoformat(),
            "signal": data.get("signal", "UNKNOWN"),
            "factors": data.get("factors", 0),
            "prob": data.get("prob", 0)
        }
        trade_log.append(trade_entry)
        
        # Send to Telegram
        message = format_signal(data)
        sent = send_telegram(message)
        
        return jsonify({
            "status": "ok",
            "telegram_sent": sent,
            "trade_number": len(trade_log)
        })
    
    except Exception as e:
        logger.error(f"Webhook error: {e}")
        return jsonify({"error": str(e)}), 500

@app.route("/log", methods=["GET"])
def get_log():
    """View recent signals (last 20)"""
    return jsonify({
        "total_signals": len(trade_log),
        "recent": trade_log[-20:]
    })

@app.route("/test", methods=["GET"])
def test_telegram():
    """Test Telegram connection"""
    sent = send_telegram(
        "\u2705 <b>Bot Connected!</b>\n\n"
        "BTC Edge Finder webhook is active.\n"
        "Waiting for TradingView signals..."
    )
    return jsonify({"telegram_sent": sent})

# ============================================================
# RUN
# ============================================================
if __name__ == "__main__":
    logger.info(f"Starting webhook server on port {PORT}")
    app.run(host="0.0.0.0", port=PORT)
