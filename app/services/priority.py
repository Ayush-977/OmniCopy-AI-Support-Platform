"""Apply the same triage rules to local and queued deployments."""


def classify_priority(title: str, description: str) -> str:
    text = (title + " " + description).lower()
    for priority, words in (
        ("URGENT", ("critical", "system down", "outage", "security breach")),
        ("HIGH", ("error", "failure", "not working", "crashed", "blocked")),
        ("MEDIUM", ("slow", "delay", "issue")),
    ):
        if any(word in text for word in words):
            return priority
    return "LOW"
