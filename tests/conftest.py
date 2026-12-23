import os


# Keep unit tests independent from local secrets and infrastructure.
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+asyncpg://omnicopy:omnicopy-test@localhost:5432/omnicopy_test",
)
os.environ.setdefault(
    "SECRET_KEY",
    "test-only-secret-key-that-is-long-enough-for-the-settings-validator",
)
os.environ.setdefault("ALGORITHM", "HS256")
os.environ.setdefault("ACCESS_TOKEN_EXPIRE_MINUTES", "60")
os.environ.setdefault("CHROMA_HOST", "localhost")
os.environ.setdefault("CHROMA_PORT", "8001")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/15")
os.environ.setdefault("GROQ_API_KEY", "test-only-not-a-real-provider-key")
