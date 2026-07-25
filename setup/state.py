from typing import TypedDict, Any


class SetupState(TypedDict, total=False):
    oauth_tokens: dict[str, str]
    oauth_status: dict[str, str]
    yaml_path: str
    entity_config_done: bool
    user_count: int
    unmatched_users: list[str]
    ingestion_progress: dict[str, dict[str, Any]]
    health_results: dict[str, Any]
    worker_pids: list[int]
    error: str
    phase: int
    skip_verification: bool
