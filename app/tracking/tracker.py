"""Background marker tracking: camera frame -> position -> UDP packet, in a loop.

The loop runs in its own thread, not on browser requests: the game drops the
signal after 0.3 s without a packet, and a browser slows down the timers of a
tab that is hidden behind the game window to about one per second.

Two threads touch the tracker: the loop writes results, HTTP requests read them
and change parameters. The lock protects the values that belong together
(the latest result and the message).
"""

import threading
import time
from typing import Protocol

import numpy as np

from app.core.errors import VisionError
from app.outputs.udp_position_sender import Position
from app.pipeline.marker_tracking import MarkerParams, TrackResult, track_frame

# Upper limit of loops per second. The game needs a packet every 0.3 s; 30 per
# second (one every 33 ms) leaves a 9x margin for a slow frame, and is as fast
# as a typical 30 fps camera delivers new frames anyway.
SEND_RATE_HZ = 30

# How long stop() waits for the loop to end. One loop is a camera read plus
# processing, well under a second; the limit only prevents waiting forever.
STOP_TIMEOUT_S = 2.0

IDLE_MESSAGE = "Tracking is stopped."
RUNNING_MESSAGE = "Tracking is running."


class FrameSource(Protocol):
    def read(self) -> np.ndarray: ...


class PositionSender(Protocol):
    def send(self, position: Position) -> None: ...

    def close(self) -> None: ...


class MarkerTracker:
    def __init__(self) -> None:
        # Replaced as a whole object (never modified in place), so the loop
        # always sees one complete set of parameters.
        self.params = MarkerParams()
        self.latest: TrackResult | None = None
        self.message = IDLE_MESSAGE
        self.packets_sent = 0
        self._lock = threading.Lock()
        self._stop_requested = threading.Event()
        self._thread: threading.Thread | None = None

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self, source: FrameSource, sender: PositionSender) -> None:
        self.stop()
        self._stop_requested.clear()
        self.latest = None
        self.packets_sent = 0
        self.message = RUNNING_MESSAGE
        # daemon: the thread never keeps the program alive on its own.
        self._thread = threading.Thread(target=self._run, args=(source, sender), daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._thread is None:
            return
        self._stop_requested.set()
        self._thread.join(timeout=STOP_TIMEOUT_S)
        self._thread = None

    def _run(self, source: FrameSource, sender: PositionSender) -> None:
        interval = 1 / SEND_RATE_HZ
        message = IDLE_MESSAGE
        try:
            while not self._stop_requested.is_set():
                started = time.perf_counter()
                result = track_frame(source.read(), self.params)
                sender.send(result.position)
                with self._lock:
                    self.latest = result
                    self.packets_sent += 1
                # Sleep for the rest of the interval; wait() returns at once
                # when stop is requested, so stopping is not delayed.
                elapsed = time.perf_counter() - started
                self._stop_requested.wait(max(0.0, interval - elapsed))
        except VisionError as error:
            # E.g. the camera was closed or unplugged: end the loop and say why.
            message = f"Tracking stopped: {error}"
        except OSError as error:
            message = f"Tracking stopped: cannot send packets ({error})."
        finally:
            sender.close()
            with self._lock:
                self.message = message

    def preview(self, source: FrameSource) -> TrackResult:
        """Process one frame without sending it: for tuning before the start."""
        result = track_frame(source.read(), self.params)
        with self._lock:
            self.latest = result
        return result

    def snapshot(self) -> tuple[TrackResult | None, str, int]:
        """The latest result, message and packet count, read together."""
        with self._lock:
            return self.latest, self.message, self.packets_sent
