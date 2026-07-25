from qdrant_client.http.models import Filter, FieldCondition, MatchAny

from storage.postgres_client import get_postgres


def get_permitted_scopes(user_id: str) -> list[str]:
    pg = get_postgres()
    return pg.get_user_scopes(user_id)


def make_scope_filter(permitted_scopes: list[str]) -> Filter:
    if not permitted_scopes:
        return Filter(
            must=[FieldCondition(key="source_scope", match=MatchAny(any=[""]))]
        )
    return Filter(
        must=[FieldCondition(key="source_scope", match=MatchAny(any=permitted_scopes))]
    )


def get_rbac_filter(user_id: str) -> Filter:
    scopes = get_permitted_scopes(user_id)
    return make_scope_filter(scopes)
