"""Jalankan pekerjaan database di worker; callback hanya berjalan di thread Tk."""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any


class TaskRunner:
    """Satu pekerjaan aktif agar aksi GUI tidak saling mendahului."""

    def __init__(self, root, on_busy: Callable[[bool], None], on_error: Callable) -> None:
        self.root = root
        self.on_busy = on_busy
        self.on_error = on_error
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="cinema-gui")
        self.busy = False
        self._closed = False
        self._poll_id = None

    def submit(
        self,
        work: Callable[[], Any],
        on_success: Callable[[Any], None],
        *,
        on_failure: Callable[[Exception], None] | None = None,
    ) -> bool:
        if self.busy or self._closed:
            return False
        self.busy = True
        self.on_busy(True)
        future = self._executor.submit(work)

        def poll() -> None:
            self._poll_id = None
            if self._closed:
                return
            if not future.done():
                self._poll_id = self.root.after(50, poll)
                return
            self.busy = False
            self.on_busy(False)
            try:
                result = future.result()
            except Exception as exc:
                if on_failure is not None:
                    on_failure(exc)
                self.on_error(exc)
                return
            try:
                on_success(result)
            except Exception as exc:
                self.on_error(exc)

        self._poll_id = self.root.after(50, poll)
        return True

    def close(self, cleanup: Callable[[], None] | None = None) -> None:
        self._closed = True
        if self._poll_id is not None:
            self.root.after_cancel(self._poll_id)
        if cleanup is not None:
            self._executor.submit(cleanup)
        self._executor.shutdown(wait=False, cancel_futures=cleanup is None)
