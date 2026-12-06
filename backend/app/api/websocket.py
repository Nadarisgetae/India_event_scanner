import json
import asyncio
from typing import Dict, List, Set, Any, Optional
from fastapi import WebSocket


class RunBroadcaster:
    """
    Manages active WebSocket connections, asyncio tasks, and status state for reasoning runs.
    Maintains an in-memory event buffer so late-joining clients or HTTP polling recover full history.
    """
    MAX_RUN_HISTORY = 100

    def __init__(self):
        self._connections: Dict[str, Set[WebSocket]] = {}
        self._history: Dict[str, List[Dict[str, Any]]] = {}
        self._tasks: Dict[str, asyncio.Task] = {}
        self._status: Dict[str, Dict[str, Any]] = {}
        self._lock = asyncio.Lock()

    def _evict_old_runs_locked(self):
        while len(self._history) > self.MAX_RUN_HISTORY:
            oldest_id = next(iter(self._history))
            # Prefer evicting runs that are not actively running
            if self._status.get(oldest_id, {}).get("status") == "running" and len(self._history) > 1:
                finished_id = next(
                    (rid for rid in self._history if self._status.get(rid, {}).get("status") != "running"),
                    oldest_id,
                )
            else:
                finished_id = oldest_id
            self._history.pop(finished_id, None)
            self._status.pop(finished_id, None)
            self._tasks.pop(finished_id, None)

    async def register_task(self, run_id: str, task: asyncio.Task):
        async with self._lock:
            self._tasks[run_id] = task
            if run_id not in self._status:
                self._status[run_id] = {"status": "running", "report_id": None, "error": None}
            if run_id not in self._history:
                self._history[run_id] = []
            self._evict_old_runs_locked()
        task.add_done_callback(lambda _t, rid=run_id: self._tasks.pop(rid, None) if self._tasks.get(rid) is _t else None)

    async def init_run(self, run_id: str):
        async with self._lock:
            if run_id not in self._status:
                self._status[run_id] = {"status": "running", "report_id": None, "error": None}
            if run_id not in self._history:
                self._history[run_id] = []
            self._evict_old_runs_locked()

    async def mark_status(self, run_id: str, status: str, report_id: Optional[str] = None, error: Optional[str] = None):
        async with self._lock:
            cur = self._status.get(run_id, {"status": "running", "report_id": None, "error": None})
            cur["status"] = status
            if report_id is not None:
                cur["report_id"] = report_id
            if error is not None:
                cur["error"] = error
            self._status[run_id] = cur

    async def cancel_run(self, run_id: str) -> Dict[str, Any]:
        task_to_cancel: Optional[asyncio.Task] = None
        async with self._lock:
            cur = self._status.get(run_id)
            if cur is None and run_id not in self._history:
                return {"found": False, "status": "not_found"}
            cur_status = (cur or {}).get("status", "running")
            if cur_status in ("completed", "cancelled", "error"):
                return {"found": True, "status": cur_status, "report_id": (cur or {}).get("report_id")}

            self._status[run_id] = {"status": "cancelled", "report_id": None, "error": None}
            task_to_cancel = self._tasks.get(run_id)

        if task_to_cancel and not task_to_cancel.done():
            task_to_cancel.cancel()

        await self.broadcast(
            run_id,
            {
                "step_id": "CANCELLED",
                "status": "cancelled",
                "summary": "Analysis stopped by user.",
            },
        )
        return {"found": True, "status": "cancelled", "report_id": None}

    async def get_run_state(self, run_id: str) -> Optional[Dict[str, Any]]:
        async with self._lock:
            if run_id not in self._status and run_id not in self._history:
                return None
            meta = self._status.get(run_id, {"status": "running", "report_id": None, "error": None})
            return {
                "run_id": run_id,
                "status": meta.get("status", "running"),
                "report_id": meta.get("report_id"),
                "error": meta.get("error"),
                "events": list(self._history.get(run_id, [])),
            }

    async def connect(self, run_id: str, websocket: WebSocket):
        await websocket.accept()
        async with self._lock:
            if run_id not in self._connections:
                self._connections[run_id] = set()
            self._connections[run_id].add(websocket)
            history_copy = list(self._history.get(run_id, []))

        try:
            for msg in history_copy:
                await websocket.send_text(json.dumps(msg))
        except Exception:
            await self.disconnect(run_id, websocket)

    async def disconnect(self, run_id: str, websocket: WebSocket):
        async with self._lock:
            if run_id in self._connections and websocket in self._connections[run_id]:
                self._connections[run_id].remove(websocket)
                if not self._connections[run_id]:
                    del self._connections[run_id]

    async def broadcast(self, run_id: str, message: Dict[str, Any]):
        async with self._lock:
            if run_id not in self._history:
                self._history[run_id] = []
            # Avoid duplicate CANCELLED frames and prevent COMPLETE/ERROR after cancellation
            cur_status = (self._status.get(run_id) or {}).get("status")
            sid = message.get("step_id")
            if sid == "CANCELLED" and any(
                m.get("step_id") == "CANCELLED" for m in self._history[run_id]
            ):
                return
            if cur_status == "cancelled" and sid in ("COMPLETE", "ERROR"):
                return

            hist_entry = {k: v for k, v in message.items() if k != "report"}
            self._history[run_id].append(hist_entry)

            if sid == "COMPLETE":
                self._status[run_id] = {
                    "status": "completed",
                    "report_id": message.get("report_id"),
                    "error": None,
                }
            elif sid == "CANCELLED":
                self._status[run_id] = {"status": "cancelled", "report_id": None, "error": None}
            elif sid == "ERROR":
                self._status[run_id] = {
                    "status": "error",
                    "report_id": None,
                    "error": message.get("summary") or "Execution error",
                }

            self._evict_old_runs_locked()
            targets = list(self._connections.get(run_id, []))

        dead = []
        for ws in targets:
            try:
                await ws.send_text(json.dumps(message))
            except Exception:
                dead.append(ws)

        if dead:
            async with self._lock:
                for d in dead:
                    if run_id in self._connections and d in self._connections[run_id]:
                        self._connections[run_id].remove(d)


broadcaster = RunBroadcaster()
