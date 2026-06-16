"""Terminal logging for startup and UI events."""

from __future__ import annotations

import logging
import sys
import time
from contextlib import contextmanager
from functools import wraps
from typing import Callable, Iterator, TypeVar

F = TypeVar("F", bound=Callable[..., object])

_LOGGER: logging.Logger | None = None


def get_logger() -> logging.Logger:
    global _LOGGER  # noqa: PLW0603
    if _LOGGER is None:
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s | %(levelname)-7s | %(message)s",
            datefmt="%H:%M:%S",
            stream=sys.stdout,
            force=True,
        )
        _LOGGER = logging.getLogger("fleet_explorer")
    return _LOGGER


@contextmanager
def log_phase(label: str) -> Iterator[None]:
    logger = get_logger()
    started = time.perf_counter()
    logger.info("▶ START  %s", label)
    try:
        yield
    finally:
        logger.info("■ DONE   %s (%.2f s)", label, time.perf_counter() - started)


def log_event(message: str, *args: object) -> None:
    get_logger().info(message, *args)


def timed(label: str) -> Callable[[F], F]:
    def decorator(func: F) -> F:
        @wraps(func)
        def wrapper(*args, **kwargs):
            with log_phase(label):
                return func(*args, **kwargs)

        return wrapper  # type: ignore[return-value]

    return decorator
