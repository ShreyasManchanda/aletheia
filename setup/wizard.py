import asyncio
import logging
import os
import sys

from dotenv import load_dotenv
load_dotenv()

from setup.graph import build_setup_graph
from setup.state import SetupState


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def print_banner():
    print("""
    ╔═══════════════════════════════════════════════════════════╗
    ║                                                           ║
    ║   █████╗ ██╗    ██╗███████╗███████╗ █████╗ ██╗     ███████╗███████╗ █████╗ ██╗██╗  ██╗
    ║  ██╔══██╗██║    ██║██╔════╝██╔════╝██╔══██╗██║     ██╔════╝██╔════╝██╔══██╗██║╚██╗██╔╝
    ║  ███████║██║ █╗ ██║█████╗  █████╗  ███████║██║     ███████╗█████╗  ███████║██║ ╚███╔╝ 
    ║  ██╔══██║██║███╗██║██╔══╝  ██╔══╝  ██╔══██║██║     ╚════██║██╔══╝  ██╔══██║██║ ██╔██╗ 
    ║  ██║  ██║╚███╔███╔╝███████╗███████╗██║  ██║███████╗███████║███████╗██║  ██║██║██╔╝ ██╗
    ║  ╚═╝  ╚═╝ ╚══╝╚══╝ ╚══════╝╚══════╝╚═╝  ╚═╝╚══════╝╚══════╝╚══════╝╚═╝  ╚═╝╚═╝╚═╝  ╚═╝
    ║                                                           ║
    ║         Company Knowledge Assistant — Setup Wizard       ║
    ║                                                           ║
    ╚═══════════════════════════════════════════════════════════╝
    """)


async def run_setup():
    print_banner()
    print("\nStarting 6-phase setup wizard...")
    print("=" * 60)
    
    initial_state: SetupState = {
        "oauth_tokens": {},
        "oauth_status": {},
        "yaml_path": "",
        "entity_config_done": False,
        "user_count": 0,
        "unmatched_users": [],
        "ingestion_progress": {},
        "health_results": {},
        "worker_pids": [],
        "error": "",
        "phase": 0,
        "skip_verification": os.environ.get("SKIP_VERIFICATION", "").lower() == "true",
    }
    
    try:
        graph = build_setup_graph()
        
        config = {"configurable": {"thread_id": "aletheia-setup"}}
        result = await graph.ainvoke(initial_state, config)
        
        final_phase = result.get("phase", 0)
        final_error = result.get("error", "")
        
        if final_phase == 6 and not final_error:
            print("\n" + "=" * 60)
            print("🎉 ALETHEIA SETUP COMPLETE!")
            print("=" * 60)
            print("\nSystem is now live and ingesting.")
            print(f"  - User count: {result.get('user_count', 0)}")
            print(f"  - Worker PIDs: {result.get('worker_pids', [])}")
            print("\nAccess Aletheia at: http://localhost:8000")
            return 0
        else:
            print("\n" + "=" * 60)
            print("❌ SETUP FAILED")
            print("=" * 60)
            print(f"\nFailed at phase {final_phase}: {final_error}")
            return 1
    
    except KeyboardInterrupt:
        print("\n\nSetup interrupted by user")
        return 1
    except Exception as e:
        logger.exception("Setup failed with exception")
        print(f"\n❌ Setup failed: {e}")
        return 1


def main():
    exit_code = asyncio.run(run_setup())
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
