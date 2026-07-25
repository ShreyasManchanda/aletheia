import os

from langgraph.checkpoint.postgres import PostgresSaver


DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql://aletheia:aletheia@localhost:5432/aletheia"
)


def get_checkpointer() -> PostgresSaver:
    checkpointer = PostgresSaver.from_conn_string(DATABASE_URL)
    checkpointer.setup()
    return checkpointer
