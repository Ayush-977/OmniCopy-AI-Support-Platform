"""Initialize an empty server. Never change a running installation's credentials."""

import getpass
import os
import re
import secrets
import sys
from pathlib import Path

os.chdir(Path(__file__).resolve().parents[1])
domain = sys.argv[1] if len(sys.argv) == 2 else ""
if not re.fullmatch(r"(?:[a-z0-9][a-z0-9-]*\.)+[a-z]{2,}", domain):
    raise SystemExit("Pass the DNS hostname without a scheme or path")
os.umask(0o077)
if any(Path(p).exists() for p in (".env.production", "ops/metrics.key")):
    raise SystemExit("Existing credentials left unchanged")
key = getpass.getpass("Groq API key (hidden): ").strip()
if not re.fullmatch(r"[A-Za-z0-9_-]{16,}", key):
    raise SystemExit("Enter a valid key")
token = secrets.token_urlsafe
metrics = token(42)
with open(".env.production", "x") as f:
    f.write(f"""DOMAIN={domain}
POSTGRES_PASSWORD={token(36)}
SECRET_KEY={token(48)}
METRICS_TOKEN={metrics}
GRAFANA_PASSWORD={token(36)}
GROQ_API_KEY={key}
RETRIEVAL_MODE=auto
ALLOW_SIGNUP=false
""")
with open("ops/metrics.key", "x") as f:
    f.write(metrics)
print("Production settings created. Keep .env.production and ops/metrics.key private.")
