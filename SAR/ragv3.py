from dotenv import load_dotenv
import os
import sys
import json
import urllib.request

# Load .env from the SAR directory
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(SCRIPT_DIR, ".env"))

# Also load backend/.env as fallback (shares the same GROQ_API_KEY)
_backend_env = os.path.join(SCRIPT_DIR, "..", "backend", ".env")
if os.path.exists(_backend_env):
    load_dotenv(_backend_env, override=False)  # don't override SAR/.env values

# ── Groq config (same pattern as backend/server.py) ──────────────────────────
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODELS  = ["llama3-70b-8192", "llama3-8b-8192", "mixtral-8x7b-32768", "gemma2-9b-it"]

# ── Gemini / LangChain (commented out — replaced by Groq below) ──────────────
# api_key = os.getenv("GOOGLE_API_KEY")
#
# from langchain_community.document_loaders import PyPDFLoader
# from langchain_text_splitters import RecursiveCharacterTextSplitter
# from langchain_community.vectorstores import FAISS
# from langchain_community.embeddings import HuggingFaceEmbeddings
#
# def load_pdfs(folder_path):
#     docs = []
#     for file in os.listdir(folder_path):
#         if file.endswith(".pdf"):
#             loader = PyPDFLoader(os.path.join(folder_path, file))
#             docs.extend(loader.load())
#     return docs
#
# documents = load_pdfs(os.path.join(SCRIPT_DIR, "legal_docs"))
# chunks = RecursiveCharacterTextSplitter(
#     chunk_size=1000, chunk_overlap=200
# ).split_documents(documents)
# embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2")
# vectorstore = FAISS.from_documents(chunks, embeddings)
# retriever = vectorstore.as_retriever(search_kwargs={"k": 5})
# def format_docs(docs):
#     return "\n\n".join(doc.page_content for doc in docs)
#
# from langchain_google_genai import ChatGoogleGenerativeAI
# llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=0)
#
# from langchain_core.prompts import ChatPromptTemplate
# from langchain_core.runnables import RunnableLambda, RunnableAssign, RunnableBranch
# from langchain_core.output_parsers import StrOutputParser
# (all prompt templates and chain definitions removed — see git history)
# ─────────────────────────────────────────────────────────────────────────────

import pandas as pd


# ── Data helpers ──────────────────────────────────────────────────────────────
DEFAULT_CSV = os.path.join(SCRIPT_DIR, "..", "BGLR2", "results", "confirmed_mule_chains.csv")

def get_chains_by_account(account_id, df):
    mask = df["dominant_flow"].str.contains(account_id, na=False)
    matches = df[mask]
    if matches.empty:
        raise ValueError(f"Account {account_id} not found in any chain")
    return matches.sort_values("mule_score", ascending=False)

def row_to_text(row):
    return f"""Chain ID: {row['chain_id']}
Cluster Label: {row['cluster_label']}
Dominant Flow: {row['dominant_flow']}
Total Nodes: {row['total_nodes']}
Mule Nodes: {row['gt_mule_nodes']}
Mule Ratio: {row['mule_ratio']}
Total Transaction Amount: ₹{float(row['total_flow_amount']):,.2f}
Time Span (hours): {row['time_span_hours']}
Mule Score: {row['mule_score']}
Is Mule Cluster: {row['is_mule_cluster']}
Confirmed Mule Chain: {row['confirmed_mule_chain']}"""


# ── Groq helper (identical to backend/server.py call_groq) ───────────────────
def call_groq(prompt, max_tokens=800, temperature=0.3):
    if not GROQ_API_KEY:
        return "⚠ GROQ_API_KEY not configured. Add it to SAR/.env or backend/.env"

    last_error = None
    for model in GROQ_MODELS:
        payload = json.dumps({
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
            "temperature": temperature
        }).encode()
        req = urllib.request.Request(
            "https://api.groq.com/openai/v1/chat/completions",
            data=payload,
            headers={
                "Authorization": f"Bearer {GROQ_API_KEY}",
                "Content-Type": "application/json",
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                "Accept": "application/json",
            }
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                result = json.loads(resp.read())
            return result["choices"][0]["message"]["content"].strip()
        except urllib.error.HTTPError as e:
            last_error = f"HTTP {e.code}: {e.reason}"
            if e.code == 429:
                break   # rate-limited — no point trying other models
            continue
        except Exception as e:
            last_error = str(e)
            continue

    return f"⚠ AI service unavailable ({last_error}). Check GROQ_API_KEY at console.groq.com"


# ── SAR generation ────────────────────────────────────────────────────────────
def classify_chain(chain_text):
    prompt = f"""Classify this transaction chain into exactly one category:
- Layering  (large flows, many hops, flow obfuscation)
- Smurfing  (many small transactions, threshold avoidance)
- LowRisk   (low mule score, minimal suspicious indicators)

Chain Data:
{chain_text}

Return ONLY one word: Layering / Smurfing / LowRisk"""
    result = call_groq(prompt, max_tokens=10, temperature=0)
    for label in ("Layering", "Smurfing", "LowRisk"):
        if label.lower() in result.lower():
            return label
    return "LowRisk"


def generate_summary(chain_text):
    prompt = f"""Summarize the following transaction chain in 2-3 sentences. Be factual and concise.
All monetary values are in Indian Rupees (₹).

{chain_text}"""
    return call_groq(prompt, max_tokens=200, temperature=0.2)


def detect_patterns(chain_text):
    prompt = f"""You are a financial fraud analyst. Analyze this transaction chain and list suspicious patterns as bullet points.
All monetary values are in Indian Rupees (₹).

Focus on:
- High-value transfers
- Rapid movement (time span)
- Mule ratio
- Unusual network flow

Chain Data:
{chain_text}"""
    return call_groq(prompt, max_tokens=300, temperature=0.3)


def generate_sar_report(account_id, row, chain_type, summary, patterns):
    type_focus = {
        "Layering": "Focus on flow obfuscation and multi-hop transfers.",
        "Smurfing": "Focus on structuring small transactions to avoid CTR thresholds.",
        "LowRisk":  "Explain why the risk is assessed as low despite being flagged.",
    }.get(chain_type, "")

    prompt = f"""You are an AML analyst generating a Suspicious Activity Report (SAR) for the Reserve Bank of India.
All monetary values are in Indian Rupees (₹). Use the ₹ symbol, never $.

Case Type: {chain_type}
Account Under Investigation: {account_id}
Chain ID: {row['chain_id']}
Cluster Label: {row['cluster_label']}
Mule Score: {row['mule_score']}
Mule Ratio: {row['mule_ratio']}
Total Nodes: {row['total_nodes']}
Mule Nodes: {row['gt_mule_nodes']}
Total Transaction Amount: ₹{float(row['total_flow_amount']):,.2f}
Time Span (hours): {row['time_span_hours']}
Is Mule Cluster: {row['is_mule_cluster']}
Confirmed Mule Chain: {row['confirmed_mule_chain']}

Chain Summary:
{summary}

Detected Patterns:
{patterns}

{type_focus}

Generate a formal SAR report with these sections:
1. Executive Summary
2. Account Role in Chain
3. Suspicious Indicators
4. Network Description
5. Risk Level (Low / Medium / High with justification)
6. Applicable Legal Violations (PMLA 2002, RBI AML guidelines)"""

    return call_groq(prompt, max_tokens=1000, temperature=0.3)


def generate_sar_for_account(account_id, df):
    matches = get_chains_by_account(account_id, df)
    results = []

    for i, (_, row) in enumerate(matches.iterrows(), 1):
        chain_text  = row_to_text(row)
        summary     = generate_summary(chain_text)
        patterns    = detect_patterns(chain_text)
        chain_type  = classify_chain(chain_text)
        sar_text    = generate_sar_report(account_id, row, chain_type, summary, patterns)

        results.append({
            "meta": {
                "chain_index":        i,
                "total_chains":       len(matches),
                "chain_id":           str(row["chain_id"]),
                "cluster_label":      str(row["cluster_label"]),
                "mule_score":         float(row["mule_score"]),
                "mule_ratio":         float(row["mule_ratio"]),
                "total_nodes":        int(row["total_nodes"]),
                "gt_mule_nodes":      int(row["gt_mule_nodes"]),
                "total_flow_amount":  float(row["total_flow_amount"]),
                "time_span_hours":    float(row["time_span_hours"]),
                "is_mule_cluster":    bool(row["is_mule_cluster"]),
                "confirmed_mule_chain": bool(row["confirmed_mule_chain"]),
                "chain_type":         chain_type,
            },
            "sar": sar_text
        })

    output = {
        "account_id":   account_id,
        "total_chains": len(matches),
        "chains":       results
    }
    print(json.dumps(output))


# ── Entry Point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(json.dumps({"error": "Usage: python ragv3.py <account_id> [csv_path]"}))
        sys.exit(1)

    account_id = sys.argv[1].strip()
    csv_path   = sys.argv[2].strip() if len(sys.argv) >= 3 else DEFAULT_CSV

    df = pd.read_csv(csv_path)
    generate_sar_for_account(account_id, df)
