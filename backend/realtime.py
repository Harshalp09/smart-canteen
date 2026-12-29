from fastapi import WebSocket
class ConnectionManager:
    def __init__(self): self.connections=[]
    async def connect(self, ws:WebSocket, user_id:int, role:str):
        await ws.accept(); self.connections.append({"ws":ws,"user_id":user_id,"role":role})
    def disconnect(self, ws): self.connections=[c for c in self.connections if c["ws"] is not ws]
    async def publish(self, event, roles=None, user_ids=None):
        stale=[]
        for c in list(self.connections):
            if (roles and c["role"] in roles) or (user_ids and c["user_id"] in user_ids):
                try: await c["ws"].send_json(event)
                except Exception: stale.append(c["ws"])
        for ws in stale: self.disconnect(ws)
manager=ConnectionManager()
