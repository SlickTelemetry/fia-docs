from __future__ import annotations

from __future__ import annotations

import asyncio
from collections import deque
from typing import Deque, Dict, List

from fastapi import WebSocket


class ProgressManager:
    """Manages active websocket connections per job."""

    def __init__(self) -> None:
        self._connections: Dict[str, List[WebSocket]] = {}
        self._history: Dict[str, Deque[dict]] = {}
        self._listeners: Dict[str, List[asyncio.Queue[dict]]] = {}
        self._max_history = 200

    async def connect(self, websocket: WebSocket, job_id: str) -> None:
        await websocket.accept()
        sockets = self._connections.setdefault(job_id, [])
        if websocket not in sockets:
            sockets.append(websocket)

        for event in list(self._history.get(job_id, [])):
            try:
                await websocket.send_json(event)
            except Exception:  # noqa: BLE001
                self.disconnect(websocket, job_id)
                break

    def disconnect(self, websocket: WebSocket, job_id: str) -> None:
        sockets = self._connections.get(job_id)
        if not sockets:
            return
        try:
            sockets.remove(websocket)
        except ValueError:
            pass
        if not sockets:
            self._connections.pop(job_id, None)

    async def push_update(self, job_id: str, payload: dict) -> None:
        history = self._history.setdefault(job_id, deque(maxlen=self._max_history))
        history.append(payload)

        sockets = list(self._connections.get(job_id, []))
        for websocket in sockets:
            try:
                await websocket.send_json(payload)
            except Exception:  # noqa: BLE001
                self.disconnect(websocket, job_id)

        listeners = list(self._listeners.get(job_id, []))
        for queue in listeners:
            try:
                queue.put_nowait(payload)
            except asyncio.QueueFull:
                try:
                    queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
                try:
                    queue.put_nowait(payload)
                except asyncio.QueueFull:
                    continue

    def add_listener(self, job_id: str) -> asyncio.Queue[dict]:
        queue: asyncio.Queue[dict] = asyncio.Queue(maxsize=self._max_history)
        for event in list(self._history.get(job_id, [])):
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                break
        listeners = self._listeners.setdefault(job_id, [])
        listeners.append(queue)
        return queue

    def remove_listener(self, job_id: str, queue: asyncio.Queue[dict]) -> None:
        listeners = self._listeners.get(job_id)
        if not listeners:
            return
        try:
            listeners.remove(queue)
        except ValueError:
            return
        if not listeners:
            self._listeners.pop(job_id, None)

    def get_history(self, job_id: str) -> list[dict]:
        return list(self._history.get(job_id, []))
