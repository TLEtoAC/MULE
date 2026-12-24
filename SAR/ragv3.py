from groq_client import groq_chat
from report import legal_query, pattern
import os
import sys
import json


SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
llm = groq_chat()
# Keep the retrieval cache usable even if the host points HF_HOME at a detached disk.
os.environ["HF_HOME"] = os.path.expanduser(os.getenv("SAR_CACHE_DIR", "~/.cache/detectra"))



# ── Data ──────────────────────────────────────────────────────────────────────
import pandas as pd

# Default: results/confirmed_mule_chains.csv (resolved relative to SAR/ → project root)
DEFAULT_CSV = os.path.join(SCRIPT_DIR, "..", "results", "confirmed_mule_chains.csv")

# csv_path is resolved at entry point (after argv is known)
_csv_path = None  # placeholder; set in __main__ block

def get_chains_by_account(account_id, df):
    mask = df["dominant_flow"].fillna("").map(lambda path: account_id in [n.strip() for n in path.split("->")])
    matches = df[mask]
    
    if matches.empty:
        raise ValueError(f"Account {account_id} not found in any chain")
    
    return matches.sort_values("mule_score", ascending=False)

def row_to_text(row):
    return f"""
Chain ID: {row['chain_id']}
Cluster Label: {row['cluster_label']}

Dominant Flow:
{row['dominant_flow']}

Total Nodes: {row['total_nodes']}
Model-flagged accounts: {row['gt_mule_nodes']}
Flagged fraction of scored accounts: {row['mule_ratio']}

Total Transaction Amount: {row['total_flow_amount']}
Time Span (hours): {row['time_span_hours']}

Maximum account risk: {row['mule_score']}
Cluster IDs describe similarity only. Flags require human review.
Contains account flagged for review: {row['confirmed_mule_chain']}
"""

# ── Vector Store ──────────────────────────────────────────────────────────────
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import HuggingFaceEmbeddings

def load_pdfs(folder_path):
    docs = []
    for file in os.listdir(folder_path):
        if file.endswith(".pdf"):
            loader = PyPDFLoader(os.path.join(folder_path, file))
            docs.extend(loader.load())
    return docs

documents = load_pdfs(os.path.join(SCRIPT_DIR, "legal_docs"))

chunks = RecursiveCharacterTextSplitter(
    chunk_size=1000,
    chunk_overlap=200
).split_documents(documents)

embeddings = HuggingFaceEmbeddings(model_name="all-MiniLM-L6-v2", cache_folder=os.environ["HF_HOME"])
vectorstore = FAISS.from_documents(chunks, embeddings)

retriever = vectorstore.as_retriever(search_kwargs={"k": 5})

def format_docs(docs):
    return "\n\n".join(doc.page_content for doc in docs)

# ── Prompts ───────────────────────────────────────────────────────────────────
from langchain_core.prompts import ChatPromptTemplate

summary_prompt = ChatPromptTemplate.from_template("""
Summarize the following transaction chain:

{chain_text}

Keep it short and factual.
""")

pattern_prompt = ChatPromptTemplate.from_template("""
You are a financial fraud analyst.

Analyze the transaction chain below and identify suspicious patterns:

{chain_text}

All monetary values are in Indian Rupees (INR, ₹).

Focus on:
- High-value transfers
- Rapid movement (time span)
- Mule ratio
- Unusual network flow

Give concise bullet points.
""")

classification_prompt = ChatPromptTemplate.from_template("""
Classify the transaction chain into one category:

Categories:
- Layering (large flows, many hops)
- Smurfing (many small transactions)
- LowRisk

Chain Data:
{chain_text}

Return ONLY one word:
Layering / Smurfing / LowRisk
""")

layering_prompt = ChatPromptTemplate.from_template("""
You are an AML analyst generating a SAR for a LAYERING case.

All monetary values are in Indian Rupees (INR, ₹). Use the ₹ symbol, never $.

Account Under Investigation: {account_id}
Chain ID: {chain_id}
Cluster Label: {cluster_label}
Maximum account risk: {mule_score}
Flagged fraction of scored accounts: {mule_ratio}
Total Nodes: {total_nodes}
Model-flagged accounts: {gt_mule_nodes}
Total Transaction Amount: {total_flow_amount}
Time Span (hours): {time_span_hours}
Cluster IDs describe similarity only. Flags require human review.
Contains account flagged for review: {confirmed_mule_chain}

Summary:
{summary}

Patterns:
{patterns}

Legal Context:
{legal_context}

Focus on:
- flow obfuscation
- multi-hop transfers

Generate a detailed SAR covering:
1. Summary
2. Account Role in Chain
3. Suspicious Indicators
4. Network Description
5. Risk Level (Low/Medium/High with justification)
6. Potential legal issues for human review. Do not claim a proven violation or invent citations.
""")

smurfing_prompt = ChatPromptTemplate.from_template("""
You are an AML analyst generating a SAR for a SMURFING case.

All monetary values are in Indian Rupees (INR, ₹). Use the ₹ symbol, never $.

Account Under Investigation: {account_id}
Chain ID: {chain_id}
Cluster Label: {cluster_label}
Maximum account risk: {mule_score}
Flagged fraction of scored accounts: {mule_ratio}
Total Nodes: {total_nodes}
Model-flagged accounts: {gt_mule_nodes}
Total Transaction Amount: {total_flow_amount}
Time Span (hours): {time_span_hours}
Cluster IDs describe similarity only. Flags require human review.
Contains account flagged for review: {confirmed_mule_chain}

Summary:
{summary}

Patterns:
{patterns}

Legal Context:
{legal_context}

Focus on:
- structuring small transactions
- threshold avoidance

Generate a detailed SAR covering:
1. Summary
2. Account Role in Chain
3. Suspicious Indicators
4. Network Description
5. Risk Level (Low/Medium/High with justification)
6. Potential legal issues for human review. Do not claim a proven violation or invent citations.
""")

lowrisk_prompt = ChatPromptTemplate.from_template("""
You are an AML analyst generating a SAR for a LOW RISK case.

All monetary values are in Indian Rupees (INR, ₹). Use the ₹ symbol, never $.

Account Under Investigation: {account_id}
Chain ID: {chain_id}
Cluster Label: {cluster_label}
Maximum account risk: {mule_score}
Flagged fraction of scored accounts: {mule_ratio}
Total Nodes: {total_nodes}
Model-flagged accounts: {gt_mule_nodes}
Total Transaction Amount: {total_flow_amount}
Time Span (hours): {time_span_hours}
Cluster IDs describe similarity only. Flags require human review.
Contains account flagged for review: {confirmed_mule_chain}

Summary:
{summary}

Patterns:
{patterns}

Explain why risk is low.

Generate a detailed SAR covering:
1. Summary
2. Account Role in Chain
3. Suspicious Indicators
4. Network Description
5. Risk Level (Low/Medium/High with justification)
6. Potential legal issues for human review. Do not claim a proven violation or invent citations.
""")

# ── Chain ─────────────────────────────────────────────────────────────────────
from langchain_core.runnables import RunnableLambda, RunnableAssign, RunnableBranch
from langchain_core.output_parsers import StrOutputParser

router = RunnableBranch(
    (lambda x: "Layering" in x["type"], layering_prompt | llm | StrOutputParser()),
    (lambda x: "Smurfing" in x["type"], smurfing_prompt | llm | StrOutputParser()),
    lowrisk_prompt | llm | StrOutputParser()
)

phase3_chain = (
    RunnableAssign({
        "chain_text": RunnableLambda(lambda x: row_to_text(x["row"]))
    })
    | RunnableAssign({
        "type": (
            RunnableLambda(lambda x: {"chain_text": x["chain_text"]})
            | classification_prompt | llm | StrOutputParser() | RunnableLambda(pattern)
        )
    })
    | RunnableAssign({
        "summary": (
            RunnableLambda(lambda x: {"chain_text": x["chain_text"]})
            | summary_prompt | llm | StrOutputParser()
        ),
        "patterns": (
            RunnableLambda(lambda x: {"chain_text": x["chain_text"]})
            | pattern_prompt | llm | StrOutputParser()
        ),
        "legal_context": (
            RunnableLambda(lambda x: legal_query(x["type"]))
            | retriever
            | RunnableLambda(format_docs)
        )
    })
    # flatten all stats into top-level keys for the prompts
    | RunnableAssign({
        "account_id":        RunnableLambda(lambda x: x["account_id"]),
        "chain_id":          RunnableLambda(lambda x: str(x["row"]["chain_id"])),
        "cluster_label":     RunnableLambda(lambda x: str(x["row"]["cluster_label"])),
        "mule_score":        RunnableLambda(lambda x: str(x["row"]["mule_score"])),
        "mule_ratio":        RunnableLambda(lambda x: str(x["row"]["mule_ratio"])),
        "total_nodes":       RunnableLambda(lambda x: str(x["row"]["total_nodes"])),
        "gt_mule_nodes":     RunnableLambda(lambda x: str(x["row"]["gt_mule_nodes"])),
        "total_flow_amount": RunnableLambda(lambda x: str(x["row"]["total_flow_amount"])),
        "time_span_hours":   RunnableLambda(lambda x: str(x["row"]["time_span_hours"])),
        "is_mule_cluster":   RunnableLambda(lambda x: str(x["row"]["is_mule_cluster"])),
        "confirmed_mule_chain": RunnableLambda(lambda x: str(x["row"]["confirmed_mule_chain"])),
    })
    | RunnableAssign({"report": router})
)

# ── Run ───────────────────────────────────────────────────────────────────────
def generate_sar_for_account(account_id, df):
    # Retain the legacy API key for clients. These counts are model flags.
    if "flagged_nodes" in df:
        df = df.rename(columns={"flagged_nodes": "gt_mule_nodes"})
    matches = get_chains_by_account(account_id, df)

    results = []

    for i, (_, row) in enumerate(matches.iterrows(), 1):
        # Build metadata dict
        meta = {
            "chain_index": i,
            "total_chains": len(matches),
            "chain_id": str(row["chain_id"]),
            "cluster_label": str(row["cluster_label"]),
            "mule_score": float(row["mule_score"]),
            "mule_ratio": float(row["mule_ratio"]),
            "total_nodes": int(row["total_nodes"]),
            "gt_mule_nodes": int(row["gt_mule_nodes"]),
            "total_flow_amount": float(row["total_flow_amount"]),
            "time_span_hours": float(row["time_span_hours"]),
            "is_mule_cluster": bool(row["is_mule_cluster"]),
            "confirmed_mule_chain": bool(row["confirmed_mule_chain"]),
        }

        # Keep account identifiers local. The report header identifies the subject.
        row = row.copy()
        nodes = [node.strip() for node in row["dominant_flow"].split("->")]
        row["dominant_flow"] = " -> ".join(
            "Subject" if node == account_id else f"Party {i}"
            for i, node in enumerate(nodes, 1)
        )
        draft = phase3_chain.invoke({
            "row": row,
            "account_id": "Subject"
        })
        meta["pattern"] = draft["type"]

        results.append({
            "meta": meta,
            "sar": draft["report"]
        })

    # Emit one JSON object per line so the backend can detect completion
    output = {
        "account_id": account_id,
        "total_chains": len(matches),
        "chains": results
    }
    print(json.dumps(output))


# ── Entry Point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(json.dumps({"error": "Usage: python ragv3.py <account_id> [csv_path]"}))
        sys.exit(1)
    account_id = sys.argv[1].strip()
    csv_path = sys.argv[2].strip() if len(sys.argv) >= 3 else DEFAULT_CSV
    df = pd.read_csv(csv_path)
    generate_sar_for_account(account_id, df)