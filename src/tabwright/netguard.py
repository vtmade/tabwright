"""Refuse outbound network connections from the engine process (QA-SEC-001).

Installed by the CLI and the MCP server when TABWRIGHT_NO_NETWORK=1, and by the test suite.
Unix-domain sockets (local IPC) are allowed; anything that would reach another host is not."""

from __future__ import annotations

import os
import socket
from typing import Any

_state = {"installed": False}


class NetworkBlocked(RuntimeError):
    pass


def install() -> None:
    if _state["installed"]:
        return
    original_connect = socket.socket.connect
    original_connect_ex = socket.socket.connect_ex

    def _guard(sock: socket.socket) -> None:
        if getattr(socket, "AF_UNIX", None) is not None and sock.family == socket.AF_UNIX:
            return
        raise NetworkBlocked("tabwright makes no network connections (QA-SEC-001)")

    def connect(self: socket.socket, address: Any) -> None:
        _guard(self)
        original_connect(self, address)

    def connect_ex(self: socket.socket, address: Any) -> int:
        _guard(self)
        return original_connect_ex(self, address)

    socket.socket.connect = connect  # type: ignore[method-assign,assignment]
    socket.socket.connect_ex = connect_ex  # type: ignore[method-assign,assignment]
    _state["installed"] = True


def install_if_requested() -> None:
    if os.environ.get("TABWRIGHT_NO_NETWORK", "") == "1":
        install()
