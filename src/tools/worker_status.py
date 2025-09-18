import sys
import json
from pathlib import Path
from datetime import datetime, timezone

# Make project packages importable when running directly
SRC_DIR = Path(__file__).resolve().parents[1]
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from config.settings import get_config  # noqa: E402
from storage.database import DatabaseManager  # noqa: E402


def fmt_dt(dt: datetime | None) -> str:
    if not dt:
        return "-"
    # Ensure timezone-aware for consistent diff
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")


def main():
    import asyncio

    async def _run(json_output: bool = False):
        config = get_config()
        db = DatabaseManager(config.database.url)
        await db.initialize()
        rows = await db.list_workers_status()
        # Add age in seconds
        now = datetime.now(timezone.utc)
        for r in rows:
            hb = r.get("last_heartbeat")
            if hb and hb.tzinfo is None:
                hb = hb.replace(tzinfo=timezone.utc)
            age = (now - hb).total_seconds() if hb else None
            r["last_heartbeat_str"] = fmt_dt(hb)
            r["started_at_str"] = fmt_dt(r.get("started_at"))
            r["age_sec"] = int(age) if age is not None else None
        if json_output:
            print(json.dumps(rows, default=str, ensure_ascii=False, indent=2))
        else:
            if not rows:
                print("No workers found in worker_status table.")
                return
            # Pretty print table
            headers = [
                "worker_name",
                "pid",
                "status",
                "last_heartbeat_str",
                "age_sec",
                "started_at_str",
            ]
            widths = {h: max(len(h), max(len(str(r.get(h, ''))) for r in rows)) for h in headers}
            line = " | ".join(h.ljust(widths[h]) for h in headers)
            sep = "-+-".join("-" * widths[h] for h in headers)
            print(line)
            print(sep)
            for r in rows:
                print(" | ".join(str(r.get(h, "")).ljust(widths[h]) for h in headers))

    json_flag = "--json" in sys.argv
    asyncio.run(_run(json_output=json_flag))


if __name__ == "__main__":
    main()
