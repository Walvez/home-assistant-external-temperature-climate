"""Coordinate HomeKit mode and temperature commands."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable, Coroutine
from typing import Any


def temperature_only_payload(data: dict[str, Any]) -> dict[str, Any]:
    """Remove an HVAC mode that HomeKit may attach to a temperature command."""
    return {key: value for key, value in data.items() if key != "hvac_mode"}


class PendingModeChange:
    """Delay a mode command so a following temperature command can cancel it."""

    def __init__(
        self,
        *,
        forward: Callable[[Any], Awaitable[None]],
        delay: float,
        create_task: Callable[
            [Coroutine[Any, Any, None]],
            asyncio.Task[None],
        ] = asyncio.create_task,
    ) -> None:
        self._forward = forward
        self._delay = delay
        self._create_task = create_task
        self._task: asyncio.Task[None] | None = None
        self._last_temperature_change: float | None = None

    def schedule(self, mode: Any) -> None:
        """Replace any pending mode command with a new one."""
        self.cancel()
        loop = asyncio.get_running_loop()
        if (
            self._last_temperature_change is not None
            and loop.time() - self._last_temperature_change <= self._delay
        ):
            return
        self._task = self._create_task(self._async_forward_after_delay(mode))

    def note_temperature_change(self) -> None:
        """Cancel a pending mode and suppress one that follows immediately."""
        self.cancel()
        self._last_temperature_change = asyncio.get_running_loop().time()

    def cancel(self) -> None:
        """Cancel the pending mode command, if any."""
        task = self._task
        self._task = None
        if task is not None and not task.done():
            task.cancel()

    async def _async_forward_after_delay(self, mode: Any) -> None:
        """Forward a mode after the HomeKit command-pair window."""
        current_task = asyncio.current_task()
        try:
            await asyncio.sleep(self._delay)
            await self._forward(mode)
        except asyncio.CancelledError:
            return
        finally:
            if self._task is current_task:
                self._task = None
