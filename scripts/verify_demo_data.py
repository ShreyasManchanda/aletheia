import sys
import os
import re
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

from storage.neo4j_client import get_neo4j
from storage.qdrant_client import get_qdrant
from shared.patterns import JIRA_TICKET_PATTERN, GITHUB_CLOSING_PATTERN, GITHUB_REF_PATTERN


def verify_event_nodes(neo4j) -> tuple[int, int]:
    result = neo4j._run("MATCH (e:Event) RETURN count(e) AS count")
    event_count = result[0].get("count", 0) if result else 0

    multi_source = neo4j._run("""
        MATCH (e:Event)<-[:PART_OF]-(d:Document)
        WITH e, collect(DISTINCT d.source) AS sources
        WHERE size(sources) >= 2
        RETURN e.id AS id, e.title AS title, sources
        LIMIT 20
    """)

    print(f"\n--- Event Nodes ---")
    print(f"Total events: {event_count}")
    print(f"Multi-source events: {len(multi_source)}")

    for ev in multi_source[:10]:
        print(f"  [{ev.get('id', '')[:8]}] '{ev.get('title', '')}' sources={ev.get('sources')}")

    return event_count, len(multi_source)


def verify_ticket_refs(neo4j, qdrant) -> tuple[int, int]:
    all_docs = neo4j._run("""
        MATCH (d:Document)
        WHERE d.source = 'slack'
        RETURN d.chunk_id AS chunk_id, d.source AS source
        LIMIT 50
    """)

    verified = 0
    broken = 0

    print(f"\n--- Slack→Jira Ticket Reference Verification ---")

    for doc in all_docs:
        payload = qdrant.retrieve_chunk(doc["chunk_id"])
        if not payload:
            continue
        text = payload.get("text", "") or payload.get("first_150_chars", "")
        tickets = re.findall(JIRA_TICKET_PATTERN, text)
        if not tickets:
            continue
        for ticket_id in tickets:
            exists = neo4j.document_exists(ticket_id, "jira")
            if exists:
                verified += 1
            else:
                broken += 1
                print(f"  BROKEN: Slack chunk {doc['chunk_id'][:8]} references {ticket_id}")

    print(f"Ticket refs verified: {verified}/{verified + broken}")
    return verified, broken


def verify_issue_refs(neo4j, qdrant) -> tuple[int, int]:
    all_docs = neo4j._run("""
        MATCH (d:Document)
        WHERE d.source = 'slack'
        RETURN d.chunk_id AS chunk_id, d.source AS source
        LIMIT 50
    """)

    verified = 0
    broken = 0

    print(f"\n--- Slack→GitHub Issue Reference Verification ---")

    for doc in all_docs:
        payload = qdrant.retrieve_chunk(doc["chunk_id"])
        if not payload:
            continue
        text = payload.get("text", "") or payload.get("first_150_chars", "")
        closing_issues = re.findall(GITHUB_CLOSING_PATTERN, text)
        ref_issues = re.findall(GITHUB_REF_PATTERN, text)
        issues = list(set(closing_issues + ref_issues))
        if not issues:
            continue
        for issue_num in issues:
            exists = neo4j._run(
                "MATCH (d:GitHubIssue) WHERE d.issue_number = $num RETURN count(d) AS count",
                {"num": int(issue_num)}
            )
            found = exists[0].get("count", 0) > 0 if exists else False
            if found:
                verified += 1
            else:
                broken += 1
                print(f"  BROKEN: Slack chunk {doc['chunk_id'][:8]} references issue #{issue_num}")

    print(f"Issue refs verified: {verified}/{verified + broken}")
    return verified, broken


def verify_next_session_edges(neo4j) -> int:
    result = neo4j._run("MATCH ()-[r:NEXT_SESSION]->() RETURN count(r) AS count")
    count = result[0].get("count", 0) if result else 0

    print(f"\n--- NEXT_SESSION Edges ---")
    print(f"Total NEXT_SESSION edges: {count}")

    sample = neo4j._run("""
        MATCH (a:SlackSession)-[r:NEXT_SESSION]->(b:SlackSession)
        RETURN a.source_scope AS channel, a.chunk_id AS from_id, b.chunk_id AS to_id
        LIMIT 5
    """)
    for s in sample:
        print(f"  {s.get('channel')}: {s.get('from_id', '')[:8]} → {s.get('to_id', '')[:8]}")

    return count


def verify_thread_edges(neo4j) -> int:
    result = neo4j._run("MATCH ()-[r:SESSION_HAS_THREAD]->() RETURN count(r) AS count")
    count = result[0].get("count", 0) if result else 0

    print(f"\n--- SESSION_HAS_THREAD Edges ---")
    print(f"Total SESSION_HAS_THREAD edges: {count}")

    return count


def verify_related_to_edges(neo4j) -> int:
    result = neo4j._run("MATCH ()-[r:RELATED_TO]->() RETURN count(r) AS count")
    count = result[0].get("count", 0) if result else 0

    print(f"\n--- RELATED_TO Edges ---")
    print(f"Total RELATED_TO edges: {count}")

    sample = neo4j._run("""
        MATCH (a:Document)-[r:RELATED_TO]->(b:Document)
        RETURN a.source AS a_source, b.source AS b_source, r.confidence AS conf, r.pass AS pass_num
        LIMIT 10
    """)
    for s in sample:
        print(f"  {s.get('a_source')} → {s.get('b_source')}  conf={s.get('conf'):.2f} pass={s.get('pass_num')}")

    return count


def verify_scope_registry(neo4j, pg) -> int:
    print(f"\n--- Scope Registry ---")

    with pg._get_conn().cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM scope_registry")
        total = cur.fetchone()[0]
        print(f"Total scopes: {total}")

        cur.execute("SELECT scope_id, scope_name, scope_type, team_label FROM scope_registry LIMIT 20")
        for row in cur.fetchall():
            print(f"  {row[0]}: {row[1]} ({row[2]}, {row[3]})")

    return total


def main():
    print("=" * 60)
    print("Aletheia — Demo Data Verification")
    print("=" * 60)

    try:
        neo4j = get_neo4j()
        qdrant = get_qdrant()
        from storage.postgres_client import get_postgres
        pg = get_postgres()

        if not neo4j.health_check():
            print("FATAL: Neo4j not reachable")
            sys.exit(1)
        if not qdrant.health_check():
            print("FATAL: Qdrant not reachable")
            sys.exit(1)

        doc_count = neo4j._run("MATCH (d:Document) RETURN count(d) AS count")
        total_docs = doc_count[0].get("count", 0) if doc_count else 0
        print(f"\nTotal document nodes: {total_docs}")

        ev_count, ev_multi = verify_event_nodes(neo4j)
        t_ver, t_broken = verify_ticket_refs(neo4j, qdrant)
        i_ver, i_broken = verify_issue_refs(neo4j, qdrant)
        ns_edges = verify_next_session_edges(neo4j)
        sh_edges = verify_thread_edges(neo4j)
        rt_edges = verify_related_to_edges(neo4j)
        sc_count = verify_scope_registry(neo4j, pg)

        print(f"\n{'=' * 60}")
        print("SUMMARY")
        print(f"{'=' * 60}")
        print(f"  Document nodes:              {total_docs}")
        print(f"  Event nodes:                 {ev_count} ({ev_multi} multi-source)")
        print(f"  Ticket refs:                 {t_ver} verified, {t_broken} broken")
        print(f"  Issue refs:                  {i_ver} verified, {i_broken} broken")
        print(f"  NEXT_SESSION edges:          {ns_edges}")
        print(f"  SESSION_HAS_THREAD edges:    {sh_edges}")
        print(f"  RELATED_TO edges:            {rt_edges}")
        print(f"  Scope registry entries:      {sc_count}")

        all_ok = (
            ev_count > 0
            and ev_multi > 0
            and t_broken == 0
            and i_broken == 0
            and ns_edges > 0
            and rt_edges > 0
        )

        if all_ok:
            print(f"\n  STATUS: ALL CHECKS PASSED")
            sys.exit(0)
        else:
            print(f"\n  STATUS: SOME CHECKS FAILED — see above")
            sys.exit(1)

    except Exception as e:
        print(f"\nFATAL: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
