import re


JIRA_TICKET_PATTERN = re.compile(r"\b([A-Z][A-Z0-9]+-[1-9][0-9]*)\b")

GITHUB_CLOSING_PATTERN = re.compile(
    r"(?i)(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s+#(\d+)"
)

GITHUB_REF_PATTERN = re.compile(r"(?:PR|pull request|issue)\s+#(\d+)", re.IGNORECASE)
