import os
from datetime import datetime
from zoneinfo import ZoneInfo

from kitty.fast_data_types import Screen, add_timer, get_boss, get_options
from kitty.tab_bar import (
    DrawData,
    ExtraData,
    TabBarData,
    as_rgb,
    draw_tab_with_fade,
)
from kitty.utils import color_as_int

_timer_id = None


def _redraw_tab_bar(_timer):
    for tm in get_boss().all_tab_managers:
        tm.mark_tab_bar_dirty()


# Remote host -> IANA timezone, used to show the remote host's wall-clock time
# next to the local one while an ssh session is focused. Keys are matched
# against the destination typed on the ssh command line (user@ stripped), so
# list every alias you actually use. Unknown hosts fall back to DEFAULT_REMOTE_TZ.
REMOTE_TIMEZONES: dict[str, str] = {
    # "my-server.example.com": "Europe/Sofia",
}
DEFAULT_REMOTE_TZ = "UTC"

# ssh flags that consume the following argument
_SSH_FLAGS_WITH_ARG = set("bcDEeFIiJLlmOopQRSWw")


def _ssh_destination(cmdline: list[str]) -> str | None:
    """Return the host part of the destination from an ssh command line."""
    args = iter(cmdline[1:])
    for arg in args:
        if arg == "--":
            arg = next(args, None)
            if arg is None:
                return None
        elif arg.startswith("-"):
            if len(arg) == 2 and arg[1] in _SSH_FLAGS_WITH_ARG:
                next(args, None)
            continue
        if arg.startswith("ssh://"):
            arg = arg[6:].split("/", 1)[0]
        host = arg.rsplit("@", 1)[-1]
        return host.split(":", 1)[0] or None
    return None


def _active_ssh_host() -> str | None:
    """Destination host of the focused window's ssh client, or None if not ssh."""
    try:
        tab = get_boss().active_tab
        window = tab.active_window if tab is not None else None
        if window is None:
            return None
        for proc in window.child.foreground_processes:
            cmdline = list(proc.get("cmdline") or ())
            if cmdline and os.path.basename(cmdline[0]).lower() == "ssh":
                return _ssh_destination(cmdline)
    except Exception:
        pass
    return None


def _clock_text(now: datetime) -> str:
    local = now.strftime("%a %d %b %H:%M")
    host = _active_ssh_host()
    if host is None:
        return f" {local} "
    tz_name = REMOTE_TIMEZONES.get(host, DEFAULT_REMOTE_TZ)
    try:
        r = now.astimezone(ZoneInfo(tz_name))
        # Only repeat the date for the remote side when it is a different day.
        remote = r.strftime("%H:%M" if r.date() == now.date() else "%a %d %b %H:%M")
    except Exception:
        remote = "??:??"
    label = host.split(".", 1)[0]
    return f" {label} {remote}  local {local} "


def draw_tab(
    draw_data: DrawData,
    screen: Screen,
    tab: TabBarData,
    before: int,
    max_title_length: int,
    index: int,
    is_last: bool,
    extra_data: ExtraData,
) -> int:
    global _timer_id
    if _timer_id is None:
        # HH:MM clock, so a coarse refresh is enough
        _timer_id = add_timer(_redraw_tab_bar, 2.0, True)

    end = draw_tab_with_fade(
        draw_data, screen, tab, before, max_title_length, index, is_last, extra_data
    )
    if is_last:
        clock = _clock_text(datetime.now().astimezone())
        if screen.columns - screen.cursor.x > len(clock):
            screen.cursor.x = screen.columns - len(clock)
            screen.cursor.fg = as_rgb(color_as_int(get_options().foreground))
            screen.cursor.bg = 0
            screen.draw(clock)
    return end
