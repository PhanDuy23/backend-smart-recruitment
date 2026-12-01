"""Single-process WebSocket delivery for persisted notification signals."""

import asyncio
import logging
from collections import defaultdict
from collections.abc import Callable
from uuid import UUID

from fastapi import WebSocket
from sqlalchemy import event
from sqlalchemy.orm import Session

from modules.auth.infrastructure.tokens import InvalidAccessTokenError

logger = logging.getLogger(__name__)


class NotificationConnectionManager:
    """Tracks authenticated connections by user for the current BE process."""

    def __init__(self) -> None:
        self._connections: dict[UUID, set[WebSocket]] = defaultdict(set)
        self._locks: dict[WebSocket, asyncio.Lock] = {}
        self._tasks: set[asyncio.Task] = set()
        self._validators: dict[WebSocket, Callable[[], None]] = {}

    async def connect(
        self,
        user_id: UUID,
        websocket: WebSocket,
        validate: Callable[[], None] | None = None,
    ) -> None:
        # The endpoint accepts first so authentication can travel in a frame.
        self._connections[user_id].add(websocket)
        self._locks[websocket] = asyncio.Lock()
        if validate is not None:
            self._validators[websocket] = validate

    def disconnect(self, user_id: UUID, websocket: WebSocket) -> None:
        connections = self._connections.get(user_id)
        if connections is None:
            return
        connections.discard(websocket)
        self._locks.pop(websocket, None)
        self._validators.pop(websocket, None)
        if not connections:
            self._connections.pop(user_id, None)

    async def send(self, websocket: WebSocket, message: dict) -> None:
        lock = self._locks.get(websocket)
        if lock is None:
            return
        async with asyncio.timeout(5):
            async with lock:
                validate = self._validators.get(websocket)
                if validate is not None:
                    validate()
                await websocket.send_json(message)

    def schedule(self, user_id: UUID, message: dict) -> None:
        if not self._connections.get(user_id):
            return
        if len(self._tasks) >= 1024:
            logger.warning('Notification realtime overloaded; REST resync required')
            return
        task = asyncio.create_task(self.send_to_user(user_id, message))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def send_to_user(self, user_id: UUID, message: dict) -> None:
        # Iterate over a snapshot because failed sockets are removed below.
        async def deliver(websocket):
            try:
                await self.send(websocket, message)
            except Exception as error:
                logger.debug('Dropping disconnected notification socket')
                self.disconnect(user_id, websocket)
                try:
                    code = 4401 if isinstance(error, InvalidAccessTokenError) else 1013
                    await asyncio.wait_for(websocket.close(code=code), timeout=1)
                except Exception:
                    pass

        await asyncio.gather(
            *(deliver(socket) for socket in tuple(self._connections.get(user_id, ())))
        )

    async def shutdown(self) -> None:
        sockets = [socket for group in self._connections.values() for socket in group]
        for task in tuple(self._tasks):
            task.cancel()
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
        for socket in sockets:
            try:
                await asyncio.wait_for(socket.close(code=1012), timeout=2)
            except Exception:
                pass
        self._connections.clear()
        self._locks.clear()
        self._validators.clear()


manager = NotificationConnectionManager()


def _after_commit(session: Session) -> None:
    if session.in_nested_transaction():
        return
    pending = session.info.pop('notification_realtime_events', ())
    if not pending:
        return
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        # There is no live WebSocket loop (for example an offline worker).
        return
    for entries in pending.values():
        for user_id, payload in entries:
            manager.schedule(user_id, payload)


def _after_rollback(session: Session, transaction) -> None:
    pending = session.info.get('notification_realtime_events', {})
    for candidate in tuple(pending):
        ancestor = candidate
        while ancestor is not None:
            if ancestor is transaction:
                pending.pop(candidate, None)
                break
            ancestor = ancestor.parent


def _after_transaction_end(session: Session, transaction) -> None:
    # Session.close() can end a transaction without a soft-rollback callback.
    # Never allow queued signals to leak into a reused session's next commit.
    if transaction.parent is None:
        session.info.pop('notification_realtime_events', None)


# The persistent notification remains the source of truth. These hooks only
# enqueue a best-effort realtime signal after the caller's transaction commits.
event.listen(Session, 'after_commit', _after_commit)
event.listen(Session, 'after_soft_rollback', _after_rollback)
event.listen(Session, 'after_transaction_end', _after_transaction_end)
