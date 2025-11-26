from __future__ import annotations

import asyncio
from collections.abc import Coroutine
from typing import Optional

from ..services.progress_stream import ProgressManager
from .state import BatchSessionState


class TaskManager:
    """Utility to keep track of background asyncio tasks per NiceGUI session."""

    def __init__(self) -> None:
        self._tasks: set[asyncio.Task] = set()

    def create(self, coro: Coroutine) -> None:
        task = asyncio.create_task(self._wrap(coro))
        self._tasks.add(task)

    async def cancel_all(self) -> None:
        for task in list(self._tasks):
            task.cancel()
        for task in list(self._tasks):
            try:
                await task
            except asyncio.CancelledError:
                pass
        self._tasks.clear()

    async def _wrap(self, coro: Coroutine) -> None:
        try:
            await coro
        except asyncio.CancelledError:
            pass
        finally:
            task = asyncio.current_task()
            if task in self._tasks:
                self._tasks.remove(task)


class ProgressSubscription:
    def __init__(self, manager: ProgressManager, state: BatchSessionState) -> None:
        self._manager = manager
        self._state = state
        self._queue: Optional[asyncio.Queue] = None
        self._task: Optional[asyncio.Task] = None
        self._active_batch: Optional[str] = None

    def start(self, batch_id: str) -> None:
        if batch_id == self._active_batch:
            return
        self.stop()
        self._active_batch = batch_id
        self._queue = self._manager.add_listener(batch_id)
        self._task = asyncio.create_task(self._consume())

    def stop(self) -> None:
        if self._active_batch and self._queue:
            self._manager.remove_listener(self._active_batch, self._queue)
        if self._task:
            self._task.cancel()
        self._queue = None
        self._task = None
        self._active_batch = None

    async def _consume(self) -> None:
        assert self._queue is not None
        try:
            while True:
                payload = await self._queue.get()
                self._state.append_progress_event(payload)
        except asyncio.CancelledError:
            pass
