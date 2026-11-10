"""Sends the marker position to the SYGNAL / 08 game as UDP datagrams.

Packet format expected by the game: JSON text {"u": 0.4375, "v": 0.5625}, where
u and v are fractions 0-1 of the frame width and height; {"u": null, "v": null}
means "the camera works but the marker is not visible".

UDP has no connection and no confirmation: a packet is simply sent. That fits
here, because a lost position is replaced by the next one a moment later, and
the tracking can run before the game is started.
"""

import json
import socket
from types import TracebackType
from typing import Self

# (u, v), or None when the marker is not visible.
Position = tuple[float, float] | None


def encode_packet(position: Position) -> bytes:
    u, v = position if position is not None else (None, None)
    # json.dumps writes None as null, which is what the game checks for.
    return json.dumps({"u": u, "v": v}).encode("utf-8")


class UdpPositionSender:
    def __init__(self, host: str, port: int) -> None:
        self.address = (host, port)
        self.packets_sent = 0
        # AF_INET = IPv4, SOCK_DGRAM = UDP.
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def send(self, position: Position) -> None:
        self._socket.sendto(encode_packet(position), self.address)
        self.packets_sent += 1

    def close(self) -> None:
        self._socket.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()
