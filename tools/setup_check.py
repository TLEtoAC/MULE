"""Check and install what DETECTRA needs, used by start.bat.

Installs only missing packages, so a working environment is left untouched.
Exit code 0 means the core app can run; SAR drafting is optional.
"""
import importlib.util
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# module to import -> pip requirement
CORE = {
    "flask": "flask>=3", "flask_cors": "flask-cors>=6", "pandas": "pandas>=2", "numpy": "numpy",
    "scipy": "scipy", "sklearn": "scikit-learn>=1.3", "joblib": "joblib", "networkx": "networkx>=3",
    "threadpoolctl": "threadpoolctl", "torch": "torch",
}
SAR = {
    "dotenv": "python-dotenv", "langchain_core": "langchain-core>=1,<2",
    "langchain_community": "langchain-community>=0.4,<0.5", "langchain_openai": "langchain-openai>=1,<2",
    "langchain_text_splitters": "langchain-text-splitters>=1,<2", "faiss": "faiss-cpu", "pypdf": "pypdf",
    "sentence_transformers": "sentence-transformers",
}


def missing(packages):
    return [req for module, req in packages.items() if importlib.util.find_spec(module) is None]


def install(requirements, label):
    if not requirements:
        print(f"  [ok] {label} packages are installed")
        return True
    print(f"  Installing {label} packages: {', '.join(requirements)}")
    if any(r.startswith("torch") for r in requirements):
        print("  (PyTorch is a large download and can take several minutes)")
    result = subprocess.run([sys.executable, "-m", "pip", "install", *requirements])
    importlib.invalidate_caches()
    return result.returncode == 0 and not missing({k: v for k, v in (CORE | SAR).items() if v in requirements})


def groq_key():
    env = ROOT / "SAR" / ".env"
    example = ROOT / "SAR" / ".exampleenv"
    lines = env.read_text(encoding="utf-8").splitlines() if env.exists() else \
        example.read_text(encoding="utf-8").splitlines() if example.exists() else ["GROQ_API_KEY=", "GROQ_MODEL=openai/gpt-oss-120b"]
    values = dict(line.split("=", 1) for line in lines if "=" in line)
    if values.get("GROQ_API_KEY", "").strip() or os.getenv("GROQ_API_KEY", "").strip():
        print("  [ok] Groq API key found for SAR drafts")
        return
    if os.getenv("DETECTRA_NO_PROMPT") or not sys.stdin.isatty():
        print("  [skip] No Groq API key: SAR drafts stay off. Add GROQ_API_KEY to SAR\\.env to enable them.")
        return
    print("  SAR drafts need a free Groq API key from https://console.groq.com/keys")
    key = input("  Paste your Groq API key (or press Enter to skip): ").strip()
    if not key:
        print("  [skip] SAR drafts stay off until you add a key to SAR\\.env")
        return
    values["GROQ_API_KEY"] = key
    values.setdefault("GROQ_MODEL", "openai/gpt-oss-120b")
    env.write_text("".join(f"{k}={v}\n" for k, v in values.items()), encoding="utf-8")
    print("  [ok] Saved the key to SAR\\.env (this file is ignored by git)")


def staff_account():
    """Bank pages need a staff account. Offer to create the first one."""
    sys.path.insert(0, str(ROOT))
    from backend.security import _default_folder, accounts
    if accounts(_default_folder()):
        print("  [ok] Staff account found for the bank pages")
        return
    how = 'python -m backend.security add "Your name" approver'
    if os.getenv("DETECTRA_NO_PROMPT") or not sys.stdin.isatty():
        print(f"  [skip] No staff account: bank pages stay locked. Create one with: {how}")
        return
    print("  Bank pages need a staff account. You also need an authenticator app on your phone.")
    name = input("  Your name (or press Enter to skip): ").strip()
    if not name or subprocess.run([sys.executable, "-m", "backend.security", "add", name, "approver"], cwd=ROOT).returncode:
        print(f"  [skip] Bank pages stay locked. Create an account later with: {how}")
        return
    input("  Press Enter once the key is in your authenticator app: ")


def main():
    print(f"  Python {sys.version.split()[0]} at {sys.executable}")
    if sys.version_info < (3, 10):
        print("  [error] Python 3.10 or newer is required")
        return 1
    if not install(missing(CORE), "core"):
        print("  [error] Could not install the core packages. See the pip messages above.")
        return 1
    if not install(missing(SAR), "SAR"):
        print("  [warn] SAR packages failed to install. Everything else still works.")
    groq_key()
    staff_account()
    return 0


if __name__ == "__main__":
    sys.exit(main())
