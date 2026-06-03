"""
Quick check to verify your Groq API key is working.
Run: python check_groq.py
"""
import urllib.request
import json
import os
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), "backend", ".env"))
API_KEY = os.environ.get("GROQ_API_KEY", "").strip()

if not API_KEY:
    print("❌ GROQ_API_KEY not found in bank_section/backend/.env")
    exit(1)

print(f"🔑 Key found: {API_KEY[:8]}...{API_KEY[-4:]}")
print("📡 Testing connection to Groq...\n")

payload = json.dumps({
    "model": "llama-3.1-8b-instant",
    "messages": [{"role": "user", "content": "Say 'API key works!' in exactly 3 words."}],
    "max_tokens": 20
}).encode()

req = urllib.request.Request(
    "https://api.groq.com/openai/v1/chat/completions",
    data=payload,
    headers={
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "application/json",
    }
)

try:
    with urllib.request.urlopen(req, timeout=15) as resp:
        result = json.loads(resp.read())
    reply = result["choices"][0]["message"]["content"].strip()
    print(f"✅ API key is working!")
    print(f"   Model response: {reply}")
except urllib.error.HTTPError as e:
    body = e.read().decode()
    print(f"❌ HTTP {e.code}: {e.reason}")
    try:
        detail = json.loads(body)
        print(f"   Error: {detail.get('error', {}).get('message', body)}")
    except Exception:
        print(f"   Response: {body}")
except urllib.error.URLError as e:
    print(f"❌ Connection failed: {e.reason}")
    print("   Check your internet connection.")
except Exception as e:
    print(f"❌ Unexpected error: {e}")
