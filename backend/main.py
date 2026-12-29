from pathlib import Path
from datetime import datetime
from fastapi import FastAPI,WebSocket,WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from backend.config import settings
from backend.database import Base,engine,SessionLocal
from backend import models
from backend.models import User
from backend.security import decode_token
from backend.realtime import manager
from backend.routes import auth,menu,orders,operations,ai,payments,feedback,reports,qr

if len(settings.secret_key)<32: raise RuntimeError("Set SECRET_KEY to a random value of at least 32 characters in .env")
app=FastAPI(title=settings.app_name,version="3.0.0",description="Role-based canteen operations, ordering, inventory, real-time updates and AI copilot")
app.add_middleware(CORSMiddleware,allow_origins=[x.strip() for x in settings.cors_origins.split(",") if x.strip()],allow_credentials=True,allow_methods=["GET","POST","PATCH","PUT","DELETE","OPTIONS"],allow_headers=["Authorization","Content-Type"])
for r in [auth.router,menu.router,orders.router,operations.router,ai.router,payments.router,feedback.router,reports.router,qr.router]: app.include_router(r)

@app.on_event("startup")
def startup(): Base.metadata.create_all(bind=engine)

@app.get("/api/health")
def health(): return {"status":"ok","app":settings.app_name,"version":"3.0.0","realtime":"websocket"}

@app.websocket("/ws")
async def websocket_endpoint(websocket:WebSocket):
    token=websocket.query_params.get("token",""); db=SessionLocal(); user=None
    try:
        payload=decode_token(token); user=db.get(User,int(payload["sub"]))
        if not user or not user.is_active: user=None
    except Exception: user=None
    finally: db.close()
    if not user: await websocket.close(code=4401,reason="Authentication required"); return
    await manager.connect(websocket,user.id,user.role)
    try:
        await websocket.send_json({"type":"connected","role":user.role})
        while True: await websocket.receive_text()
    except WebSocketDisconnect: manager.disconnect(websocket)
    except Exception: manager.disconnect(websocket)

frontend=Path(__file__).resolve().parent.parent/"frontend"
app.mount("/",StaticFiles(directory=str(frontend),html=True),name="frontend")
