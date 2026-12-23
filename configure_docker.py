"""Generate local Compose credentials only for a new, empty installation."""

import secrets
from pathlib import Path


def main():
    root = Path(__file__).resolve().parent
    env = root / ".env"
    if env.exists():
        raise SystemExit("Existing .env left unchanged. See README.md for upgrades.")
    password = secrets.token_urlsafe(24)
    result = (root / ".env.example").read_text(encoding="utf8")
    result = result.replace(
        "POSTGRES_PASSWORD=postgres", "POSTGRES_PASSWORD=" + password
    )
    result = result.replace("postgres:postgres@", "postgres:" + password + "@")
    result = result.replace(
        "replace-with-a-random-secret-key-at-least-32-characters-long",
        secrets.token_urlsafe(48),
    )
    with env.open("x", encoding="utf8") as stream:
        stream.write(result)
    env.chmod(0o600)
    print("Created .env for a fresh Compose installation. Add GROQ_API_KEY for AI.")


if __name__ == "__main__":
    main()
