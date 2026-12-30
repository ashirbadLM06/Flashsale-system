import asyncio
from datetime import datetime, timezone

class EventManager:
    def __init__(self):
        self.clients = set()
        self.history = []

    def emit(self, kind, message, **extra):
        item = {
            "id": f"{int(datetime.now(timezone.utc).timestamp()*1000)}-{len(self.history)}",
            "time": datetime.now(timezone.utc).isoformat(),
            "kind": kind, "message": message, **extra
        }
        self.history = (self.history + [item])[-200:]
        for q in list(self.clients):
            try:
                q.put_nowait(item)
            except asyncio.QueueFull:
                try:
                    q.get_nowait()
                    q.put_nowait(item)
                except Exception:
                    pass
        return item

events = EventManager()
