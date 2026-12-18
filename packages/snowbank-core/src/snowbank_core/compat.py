"""Python version compatibility shims.

uAgents constructs agents with ``asyncio.get_event_loop_policy().get_event_loop()``. Python 3.14
no longer creates a loop implicitly there, so constructing an agent in the main thread raises
``RuntimeError: There is no current event loop``. :func:`ensure_event_loop` creates and installs
a loop explicitly; callers pass it to ``Agent(loop=...)`` so the deprecated policy path is never hit.
"""

from __future__ import annotations

import asyncio
import sys
import warnings


def ensure_event_loop() -> asyncio.AbstractEventLoop:
    try:
        return asyncio.get_running_loop()
    except RuntimeError:
        pass
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        try:
            loop = asyncio.get_event_loop_policy().get_event_loop()
            if not loop.is_closed():
                return loop
        except RuntimeError:
            pass
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    return loop


def python_note() -> str | None:
    if sys.version_info >= (3, 14):
        return (
            f"Python {sys.version_info.major}.{sys.version_info.minor}: using an explicit event loop "
            "for uAgents (implicit loop creation was removed in 3.14)"
        )
    return None
