from typing import Any
from fastapi import WebSocket

class WSManager:
    def __init__(self):
        self.connections: list[WebSocket] = []
    def attach(self, ws: WebSocket):
        if ws not in self.connections: self.connections.append(ws)
    def disconnect(self, ws: WebSocket):
        if ws in self.connections: self.connections.remove(ws)
    async def broadcast(self, msg: dict[str, Any]):
        for ws in list(self.connections):
            try: await ws.send_json(msg)
            except Exception: self.disconnect(ws)

ws_manager = WSManager()