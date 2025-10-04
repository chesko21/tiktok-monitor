import asyncio
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from tiktok_manager import connections, ensure_set, start_monitor, stop_monitor, is_user_live

app = FastAPI()
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
async def index():
    return FileResponse("static/index.html")


@app.get("/.well-known/appspecific/com.chrome.devtools.json")
async def chrome_devtools_check():
    return JSONResponse({"status": "ok"})


@app.get("/is_live/{username}")
async def api_is_live(username: str):
    result = await is_user_live(username)
    return JSONResponse(result)


@app.post("/monitor/start")
async def api_start(req: Request):
    body = await req.json()
    username = body.get("username")
    if not username:
        return JSONResponse({"error": "missing username"}, status_code=400)
    result = await start_monitor(username)
    return JSONResponse(result)


@app.post("/monitor/stop")
async def api_stop(req: Request):
    body = await req.json()
    username = body.get("username")
    if not username:
        return JSONResponse({"error": "missing username"}, status_code=400)
    result = await stop_monitor(username)
    return JSONResponse(result)


@app.websocket("/ws/{username}")
async def websocket_endpoint(websocket: WebSocket, username: str):
    await websocket.accept()
    ensure_set(username)
    connections[username].add(websocket)
    try:
        while True:
            try:
                await websocket.receive_text()
            except WebSocketDisconnect:
                break
    finally:
        connections[username].discard(websocket)
        try:
            await websocket.close()
        except:
            pass


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
