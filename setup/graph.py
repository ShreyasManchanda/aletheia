import logging

from langgraph.graph import StateGraph, END, START

from setup.state import SetupState
from setup.checkpointer import get_checkpointer


logger = logging.getLogger(__name__)


def route_next(state: SetupState) -> str:
    if state.get("error"):
        logger.error(f"Setup failed at phase {state.get('phase')}: {state.get('error')}")
        return "fail"
    
    phase = state.get("phase", 0)
    
    if phase == 1:
        return "entity_config"
    elif phase == 2:
        return "user_permission"
    elif phase == 3:
        return "bulk_ingestion"
    elif phase == 4:
        return "verification"
    elif phase == 5:
        return "webhook_activation"
    elif phase == 6:
        return "complete"
    
    return "fail"


def build_setup_graph():
    from setup.nodes.oauth import phase_1_oauth
    from setup.nodes.entity_config import phase_2_entity_config
    from setup.nodes.user_permission import phase_3_user_permission
    from setup.nodes.bulk_ingestion import phase_4_bulk_ingestion
    from setup.nodes.verification import phase_5_verification
    from setup.nodes.webhook_activation import phase_6_webhook_activation
    
    builder = StateGraph(SetupState)
    
    builder.add_node("oauth", phase_1_oauth)
    builder.add_node("entity_config", phase_2_entity_config)
    builder.add_node("user_permission", phase_3_user_permission)
    builder.add_node("bulk_ingestion", phase_4_bulk_ingestion)
    builder.add_node("verification", phase_5_verification)
    builder.add_node("webhook_activation", phase_6_webhook_activation)
    
    builder.add_edge(START, "oauth")
    
    builder.add_conditional_edges("oauth", route_next, {
        "entity_config": "entity_config",
        "fail": END,
    })
    
    builder.add_conditional_edges("entity_config", route_next, {
        "user_permission": "user_permission",
        "fail": END,
    })
    
    builder.add_conditional_edges("user_permission", route_next, {
        "bulk_ingestion": "bulk_ingestion",
        "fail": END,
    })
    
    builder.add_conditional_edges("bulk_ingestion", route_next, {
        "verification": "verification",
        "fail": END,
    })
    
    builder.add_conditional_edges("verification", route_next, {
        "webhook_activation": "webhook_activation",
        "fail": END,
    })
    
    builder.add_conditional_edges("webhook_activation", route_next, {
        "complete": END,
        "fail": END,
    })
    
    checkpointer = get_checkpointer()
    graph = builder.compile(checkpointer=checkpointer)
    
    return graph
