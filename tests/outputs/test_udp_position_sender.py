import json
import socket
from collections.abc import Iterator

import pytest

from app.outputs.udp_position_sender import UdpPositionSender, encode_packet

LOCALHOST = "127.0.0.1"
# Longer than a local datagram ever takes; a failing test ends instead of hanging.
RECEIVE_TIMEOUT_S = 1.0


@pytest.fixture
def receiver() -> Iterator[socket.socket]:
    """Plays the game: a UDP socket on a free port chosen by the system (port 0)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind((LOCALHOST, 0))
        sock.settimeout(RECEIVE_TIMEOUT_S)
        yield sock


def test_packet_with_a_position_is_json_with_u_and_v() -> None:
    assert json.loads(encode_packet((0.0625, 0.9375))) == {"u": 0.0625, "v": 0.9375}


def test_packet_without_a_marker_has_null_coordinates() -> None:
    assert json.loads(encode_packet(None)) == {"u": None, "v": None}


def test_sender_delivers_the_packet(receiver: socket.socket) -> None:
    port = receiver.getsockname()[1]

    with UdpPositionSender(LOCALHOST, port) as sender:
        sender.send((0.4375, 0.5625))

    data, _ = receiver.recvfrom(2048)
    assert json.loads(data) == {"u": 0.4375, "v": 0.5625}


def test_sender_counts_sent_packets(receiver: socket.socket) -> None:
    port = receiver.getsockname()[1]

    with UdpPositionSender(LOCALHOST, port) as sender:
        sender.send(None)
        sender.send((0.0625, 0.0625))

        assert sender.packets_sent == 2


def test_sending_with_no_listener_does_not_fail() -> None:
    # UDP has no connection: the game may be started after the tracking.
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        probe.bind((LOCALHOST, 0))
        free_port = probe.getsockname()[1]

    with UdpPositionSender(LOCALHOST, free_port) as sender:
        sender.send((0.5, 0.5))
        sender.send((0.5, 0.5))
