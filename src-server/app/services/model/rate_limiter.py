import threading
import time
from collections import deque
from collections.abc import Callable

MAX_REQUESTS = 10
WINDOW_SECONDS = 60


class RateLimiter:
    """Peticiones al modelo en el último minuto. Vive en memoria."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._requests: deque[float] = deque()
        # FastAPI atiende las rutas síncronas en varios hilos.
        self._lock = threading.Lock()

    def allow(self) -> bool:
        """Cuenta la petición si cabe; una rechazada no cuenta."""
        with self._lock:
            now = self._clock()
            while self._requests and now - self._requests[0] >= WINDOW_SECONDS:
                self._requests.popleft()
            if len(self._requests) >= MAX_REQUESTS:
                return False
            self._requests.append(now)
            return True
