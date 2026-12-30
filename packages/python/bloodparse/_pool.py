"""Keeps some programs running. Follows LiteParse packages/python/liteparse/_pool.py; not public, use
``BloodParse(pool_size=..., parse_timeout=...)``."""

import os
import threading
import weakref
from typing import Any, Dict, List, Optional, Set, Tuple

from ._engine import DeadlinePassed, Document, Engine, EngineStopped
from .types import ParseError, ParseTimeoutError

#: Those that a child process made by ``fork`` has to start again.
_pools: "weakref.WeakSet[WorkerPool]" = weakref.WeakSet()


class WorkerPool:
    """A fixed number of programs, each killed and replaced when a parse takes too long."""

    _workers: Set[Engine]
    #: One entry for each program without work. ``None`` is one that has to be started first.
    _idle: List[Optional[Engine]]

    def __init__(
        self,
        config: Dict[str, Any],
        pool_size: int,
        parse_timeout: Optional[float] = None,
    ):
        if pool_size < 1:
            raise ValueError("pool_size must be >= 1")
        if parse_timeout is not None and not 0 < parse_timeout <= threading.TIMEOUT_MAX:
            raise ValueError("parse_timeout must be > 0 seconds")
        self._config = config
        self._size = pool_size
        self._timeout = parse_timeout
        self._closed = False
        self._empty()
        try:
            self._idle = [self._start() for _ in range(pool_size)]
        except BaseException:
            for worker in self._workers:
                worker.kill()
            raise
        _pools.add(self)

    def _empty(self) -> None:
        """No program runs; each starts when it is needed.

        In a child made by ``fork``, another thread of the parent may have held
        the lock, so there is a new one.
        """
        self._changed = threading.Condition()
        self._workers = set()
        self._idle = [None] * self._size

    def _start(self) -> Engine:
        worker = Engine(self._config, self._timeout is not None)
        self._workers.add(worker)
        return worker

    def _take(self) -> Engine:
        with self._changed:
            while not self._closed and not self._idle:
                self._changed.wait()
            if self._closed:
                raise ParseError("parser pool is closed")
            worker = self._idle.pop()
            try:
                if worker is not None and worker.has_stopped():
                    self._discard(worker)
                    worker = None
                return self._start() if worker is None else worker
            except BaseException:
                self._idle.append(None)  # for the next to try
                self._changed.notify()
                raise

    def _discard(self, worker: Engine) -> None:
        self._workers.discard(worker)
        worker.kill()

    def _give_back(self, worker: Engine, usable: bool) -> None:
        with self._changed:
            if worker not in self._workers:
                return  # this is a child that was forked during the request
            if not usable or self._closed:
                self._discard(worker)
            if self._closed:
                return
            entry: Optional[Engine] = worker if usable else None
            try:
                if entry is None:
                    entry = self._start()
            except OSError:
                pass  # then the next parse tries, and says what is wrong
            finally:
                self._idle.append(entry)
                self._changed.notify()

    def request(self, request: Dict[str, Any], document: Document) -> Tuple[Any, memoryview]:
        """Carry out one request on an idle program.

        ``parse_timeout`` is for the work itself, not the wait for a program.
        """
        worker = self._take()
        usable = False
        try:
            answer = worker.request(request, document, self._timeout)
            usable = True
            return answer
        except DeadlinePassed:
            assert self._timeout is not None
            raise ParseTimeoutError(
                f"parse of {document.name} exceeded {self._timeout}s; "
                "the worker process was killed",
                source=document.name,
                timeout=self._timeout,
            ) from None
        except EngineStopped as e:
            raise ParseError(
                f"bloodparse worker process died while parsing {document.name}: {e}"
            ) from None
        except ParseError:
            usable = True  # it said what is wrong with the document
            raise
        finally:
            self._give_back(worker, usable)

    def warm_up(self) -> None:
        """Wait until every program has started."""
        with self._changed:
            if self._closed:
                return
            # those at work have started
            for i, worker in enumerate(self._idle):
                if worker is None:
                    worker = self._idle[i] = self._start()
                worker.wait_until_ready()

    def close(self) -> None:
        """Stop all programs once they are done. Can be repeated."""
        with self._changed:
            if self._closed:
                return
            self._closed = True
            for worker in self._idle:
                if worker is not None:
                    self._workers.discard(worker)
                    worker.stop()
            self._idle.clear()
            self._changed.notify_all()


def _after_fork() -> None:
    for pool in list(_pools):
        pool._empty()


os.register_at_fork(after_in_child=_after_fork)
