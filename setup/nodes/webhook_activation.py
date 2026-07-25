import asyncio
import logging
import os
import subprocess
import sys
from pathlib import Path

from setup.state import SetupState


logger = logging.getLogger(__name__)


WORKER_TIMEOUT = 30


async def phase_6_webhook_activation(state: SetupState) -> SetupState:
    worker_pids: list[int] = []
    errors: list[str] = []
    
    ingestion_pid = await _start_worker("ingestion_worker")
    if ingestion_pid:
        worker_pids.append(ingestion_pid)
        logger.info(f"Started ingestion_worker with PID {ingestion_pid}")
    else:
        errors.append("Failed to start ingestion_worker")
    
    linking_pid = await _start_worker("linking_worker")
    if linking_pid:
        worker_pids.append(linking_pid)
        logger.info(f"Started linking_worker with PID {linking_pid}")
    else:
        errors.append("Failed to start linking_worker")
    
    await _store_worker_pids(worker_pids)
    
    return {
        **state,
        "worker_pids": worker_pids,
        "phase": 6,
        "error": "" if not errors else "; ".join(errors),
    }


async def _start_worker(worker_name: str) -> int | None:
    project_root = Path(__file__).parent.parent.parent
    worker_path = project_root / "worker" / f"{worker_name}.py"
    
    if not worker_path.exists():
        logger.error(f"Worker not found: {worker_path}")
        return None
    
    try:
        process = subprocess.Popen(
            [sys.executable, "-m", f"worker.{worker_name}"],
            cwd=str(project_root),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        
        await asyncio.sleep(WORKER_TIMEOUT)
        
        poll = process.poll()
        if poll is not None:
            stderr = process.stderr.read().decode() if process.stderr else ""
            logger.error(f"Worker {worker_name} exited with code {poll}: {stderr}")
            return None
        
        return process.pid
    except Exception as e:
        logger.error(f"Failed to start {worker_name}: {e}")
        return None


async def _store_worker_pids(pids: list[int]) -> None:
    from storage.postgres_client import get_postgres
    
    pg = get_postgres()
    conn = pg._get_conn()
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO settings (key, value)
            VALUES ('worker_pids', %s)
            ON CONFLICT (key) DO UPDATE SET value = %s
            """,
            (",".join(map(str, pids)), ",".join(map(str, pids)))
        )
    conn.commit()


def stop_workers() -> None:
    from storage.postgres_client import get_postgres
    
    pg = get_postgres()
    conn = pg._get_conn()
    with conn.cursor() as cur:
        cur.execute("SELECT value FROM settings WHERE key = 'worker_pids'")
        result = cur.fetchone()
        if result:
            pids = [int(p) for p in result[0].split(",") if p.isdigit()]
            for pid in pids:
                try:
                    if sys.platform == "win32":
                        subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True)
                    else:
                        import os
                        os.kill(pid, 15)
                    logger.info(f"Stopped worker PID {pid}")
                except Exception as e:
                    logger.warning(f"Failed to stop PID {pid}: {e}")
            
            cur.execute("DELETE FROM settings WHERE key = 'worker_pids'")
            conn.commit()


if __name__ == "__main__":
    asyncio.run(phase_6_webhook_activation({}))
