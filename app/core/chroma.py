import os
from functools import lru_cache


@lru_cache(maxsize=1)
def get_chroma_client():
    import onnxruntime

    onnxruntime.disable_telemetry_events()
    os.environ["ANONYMIZED_TELEMETRY"] = "FALSE"
    import chromadb

    host = os.getenv("CHROMA_HOST", "localhost")
    port = int(os.getenv("CHROMA_PORT", "8001"))
    return chromadb.HttpClient(host=host, port=port)


@lru_cache(maxsize=1)
def get_ticket_collection():
    return get_chroma_client().get_or_create_collection(
        name="omnicopy_tickets",
        metadata={"description": "User-scoped OmniCopy support tickets"},
    )


class _LazyCollection:
    """Defer network access until a vector operation is actually requested."""

    def __getattr__(self, name):
        return getattr(get_ticket_collection(), name)


ticket_collection = _LazyCollection()
