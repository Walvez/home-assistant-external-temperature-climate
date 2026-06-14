"""Helpers for forwarding commands to the source climate entity."""

from __future__ import annotations

from collections.abc import Callable, Coroutine
from typing import Any


async def async_forward_entity_call(
    *,
    get_entity: Callable[[str], Any],
    source_entity_id: str,
    method: str,
    data: dict[str, Any],
    context: Any,
) -> Any:
    """Call the source entity without re-entering the climate service."""
    source = get_entity(source_entity_id)
    if source is None:
        raise RuntimeError(f"Source entity is unavailable: {source_entity_id}")

    async def _call_source() -> Any:
        source.async_set_context(context)
        return await getattr(source, method)(**data)

    return await source.async_request_call(_call_source())


def schedule_service_call(
    *,
    create_task: Callable[..., Any],
    service_call: Callable[..., Coroutine[Any, Any, Any]],
    domain: str,
    service: str,
    payload: dict[str, Any],
) -> Any:
    """Schedule a same-domain service after the current call yields."""
    return create_task(
        service_call(domain, service, payload, blocking=True),
        name=f"external_temperature_climate {domain}.{service}",
        eager_start=False,
    )
