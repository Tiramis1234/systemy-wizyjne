import time
from collections.abc import Callable, Iterator

import cv2
import numpy as np
import pytest

from app.core.errors import SourceReadError
from app.outputs.udp_position_sender import Position
from app.pipeline.marker_tracking import MarkerParams
from app.tracking.tracker import MarkerTracker

WIDTH, HEIGHT = 160, 120
BLUE = (255, 0, 0)
PARAMS = MarkerParams(min_area=50, mirror=False, grid_size=8)
# Far longer than one loop of the tracker; a failing test ends instead of hanging.
WAIT_TIMEOUT_S = 2.0


class FakeSource:
    """A camera that always shows a blue circle in cell (1, 6), until it fails."""

    def __init__(self) -> None:
        self.failing = False

    def read(self) -> np.ndarray:
        if self.failing:
            raise SourceReadError("Camera 0 did not return a frame (disconnected?).")
        image = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
        cv2.circle(image, (30, 100), 8, BLUE, thickness=cv2.FILLED)
        return image


class FakeSender:
    def __init__(self) -> None:
        self.sent: list[Position] = []
        self.closed = False

    @property
    def packets_sent(self) -> int:
        return len(self.sent)

    def send(self, position: Position) -> None:
        self.sent.append(position)

    def close(self) -> None:
        self.closed = True


def wait_until(condition: Callable[[], bool]) -> None:
    deadline = time.perf_counter() + WAIT_TIMEOUT_S
    while not condition():
        assert time.perf_counter() < deadline, "condition not met in time"
        time.sleep(0.005)


@pytest.fixture
def tracker() -> Iterator[MarkerTracker]:
    tracker = MarkerTracker()
    tracker.params = PARAMS
    yield tracker
    tracker.stop()  # never leave a thread running after a test


def test_tracker_is_idle_before_start(tracker: MarkerTracker) -> None:
    assert not tracker.running
    assert tracker.latest is None
    assert tracker.packets_sent == 0


def test_running_tracker_sends_positions_and_keeps_the_latest_result(
    tracker: MarkerTracker,
) -> None:
    sender = FakeSender()

    tracker.start(FakeSource(), sender)
    wait_until(lambda: len(sender.sent) >= 3)

    assert tracker.running
    assert sender.sent[0] == (0.1875, 0.8125)
    assert tracker.latest is not None
    assert tracker.latest.position == (0.1875, 0.8125)
    assert tracker.packets_sent >= 3


def test_stop_ends_the_thread_and_closes_the_sender(tracker: MarkerTracker) -> None:
    sender = FakeSender()
    tracker.start(FakeSource(), sender)
    wait_until(lambda: len(sender.sent) >= 1)

    tracker.stop()
    count = len(sender.sent)
    time.sleep(0.1)

    assert not tracker.running
    assert sender.closed
    assert len(sender.sent) == count  # nothing is sent after stop


def test_changed_parameters_are_used_by_the_running_tracker(tracker: MarkerTracker) -> None:
    sender = FakeSender()
    tracker.start(FakeSource(), sender)
    wait_until(lambda: len(sender.sent) >= 1)

    tracker.params = PARAMS.model_copy(update={"min_area": 100_000})

    wait_until(lambda: sender.sent[-1] is None)  # the blob is now too small


def test_tracker_stops_itself_when_the_camera_fails(tracker: MarkerTracker) -> None:
    source, sender = FakeSource(), FakeSender()
    tracker.start(source, sender)
    wait_until(lambda: len(sender.sent) >= 1)

    source.failing = True
    wait_until(lambda: not tracker.running)

    assert sender.closed
    assert "did not return a frame" in tracker.message


def test_starting_again_replaces_the_previous_run(tracker: MarkerTracker) -> None:
    first, second = FakeSender(), FakeSender()
    tracker.start(FakeSource(), first)
    wait_until(lambda: len(first.sent) >= 1)

    tracker.start(FakeSource(), second)
    wait_until(lambda: len(second.sent) >= 1)

    assert first.closed
    assert tracker.running


def test_packets_are_sent_often_enough_for_the_game(tracker: MarkerTracker) -> None:
    sender = FakeSender()
    tracker.start(FakeSource(), sender)

    time.sleep(0.5)

    # The game drops the signal after 0.3 s without a packet; at least 5 packets
    # in 0.5 s means a gap of at most about 0.1 s.
    assert len(sender.sent) >= 5
