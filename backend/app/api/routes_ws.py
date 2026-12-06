from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from app.api.websocket import broadcaster

router = APIRouter()


@router.get("/runs/{run_id}")
async def get_run_status(run_id: str):
    state = await broadcaster.get_run_state(run_id)
    if state is None:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    return state


@router.post("/runs/{run_id}/cancel")
async def cancel_run(run_id: str):
    res = await broadcaster.cancel_run(run_id)
    if not res.get("found"):
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
    return {
        "run_id": run_id,
        "status": res["status"],
        "report_id": res.get("report_id"),
    }


@router.websocket("/runs/{run_id}/stream")
async def websocket_run_stream(websocket: WebSocket, run_id: str):
    await broadcaster.connect(run_id, websocket)
    try:
        while True:
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
    except (WebSocketDisconnect, Exception):
        pass
    finally:
        await broadcaster.disconnect(run_id, websocket)
