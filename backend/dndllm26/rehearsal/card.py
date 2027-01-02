"""Whether somebody is in the middle of something else on this PC, such as another game or a film."""

from __future__ import annotations

import sys

FULL_SCREEN = {2, 3, 4}  # Windows: a full-screen program, a full-screen game, a presentation


def another_full_screen() -> bool:
    """Windows knows this, because it holds its notifications back then. The game's own window doesn't count."""
    if sys.platform != "win32":
        return False
    import ctypes

    try:
        state = ctypes.c_int(0)
        if ctypes.windll.shell32.SHQueryUserNotificationState(ctypes.byref(state)) != 0:
            return False
        if state.value not in FULL_SCREEN:
            return False
        user32 = ctypes.windll.user32
        user32.GetForegroundWindow.restype = ctypes.c_void_p
        title = ctypes.create_unicode_buffer(200)
        user32.GetWindowTextW(ctypes.c_void_p(user32.GetForegroundWindow()), title, 200)
        return not title.value.startswith("Tavernlight")
    except (AttributeError, OSError):
        return False
