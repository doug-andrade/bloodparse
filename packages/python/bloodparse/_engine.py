"""The program ``bloodparse``, asked for things over its stdin and stdout.

serve.blood describes the requests and answers. The program runs in a process of its own because PDFium can't be used from
several threads, and because a crash or a parse that never ends then stays outside of Python.
"""

import json
import os
import struct
import subprocess
import threading
import weakref
from pathlib import Path
from typing import Any, Dict, NamedTuple, Optional, Tuple

from ._f32 import f32
from .types import ParseError

#: The program, with the libraries it loads beside it.
PROGRAM = Path(__file__).with_name("engine") / "bloodparse"

_HEAD = struct.Struct("!QQ")


class Document(NamedTuple):
    #: Where the file is, or ``None`` when ``data`` holds it.
    path: Optional[str]
    data: bytes
    #: What to call it in a message.
    name: str


class EngineStopped(ParseError):
    """The program ended without an answer."""


class DeadlinePassed(Exception):
    """The program was killed because the answer took too long."""


def _to_f32(text: str) -> float:
    # the program writes the shortest text that stands for each number
    return f32(float(text))


#: Those that a child process made by ``fork`` has to let go of.
_engines: "weakref.WeakSet[Engine]" = weakref.WeakSet()


class Engine:
    """One running program, which holds to ``config``. Not for use by two threads at once."""

    def __init__(self, config: Dict[str, Any], has_deadline: bool = False):
        """``has_deadline`` is whether the caller ends what takes too long, in
        place of the program's own limit on time.
        """
        # Its messages go where those of Python go. Without buffers, a process
        # that is forked in the middle of a request has nothing left to write.
        self._process = subprocess.Popen(
            [PROGRAM, "serve", *(["--timeout=0"] if has_deadline else [])],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            bufsize=0,
        )
        _engines.add(self)
        self._forked = False
        self._ready = False
        self._refusal: Optional[ParseError] = None
        self._lock = threading.Lock()
        try:
            self._send({"op": "configure", "config": config}, b"")
        except BaseException:
            self.kill()
            raise

    def wait_until_ready(self) -> None:
        if self._forked:
            raise ParseError("the document was opened in another process, before a fork")
        if not self._ready:
            try:
                self._receive()
            except EngineStopped:
                raise
            except ParseError as e:
                self._refusal = e
            self._ready = True
        if self._refusal is not None:
            raise ParseError(str(self._refusal))

    def has_stopped(self) -> bool:
        return self._process.poll() is not None

    def request(
        self,
        request: Dict[str, Any],
        document: Optional[Document] = None,
        timeout: Optional[float] = None,
    ) -> Tuple[Any, memoryview]:
        """The answer, and the bytes of its pictures.

        ``timeout`` is in seconds and doesn't count the start of the program,
        which is killed when they are over.
        """
        self.wait_until_ready()
        data = b""
        if document is not None:
            data = document.data
            if document.path is not None:
                request = {**request, "path": document.path}
        if timeout is None:
            self._send(request, data)
            return self._receive()

        state = {"answered": False, "expired": False}

        def expire() -> None:
            with self._lock:
                if not state["answered"]:
                    state["expired"] = True
                    self._process.kill()

        timer = threading.Timer(timeout, expire)
        timer.daemon = True
        timer.start()
        try:
            self._send(request, data)
            return self._receive()
        except EngineStopped:
            if state["expired"]:
                raise DeadlinePassed() from None
            raise
        finally:
            with self._lock:
                state["answered"] = True
            timer.cancel()
            if state["expired"]:
                # also when the answer came at the last moment
                raise DeadlinePassed() from None

    def _send(self, request: Dict[str, Any], data: bytes) -> None:
        try:
            text = json.dumps(request, ensure_ascii=False, allow_nan=False).encode()
        except UnicodeEncodeError as e:
            raise ParseError(str(e)) from e
        pipe: Any = self._process.stdin
        try:
            for part in (_HEAD.pack(len(text), len(data)) + text, data):
                left = memoryview(part)
                while left:
                    left = left[pipe.write(left) :]
        except OSError:
            raise self._stopped() from None

    def _receive(self) -> Tuple[Any, memoryview]:
        text_size, data_size = _HEAD.unpack(self._read(_HEAD.size))
        answer = json.loads(self._read(text_size), parse_float=_to_f32)
        files = memoryview(self._read(data_size))
        if "error" in answer:
            raise ParseError(answer["error"])
        return answer["result"], files

    def _read(self, count: int) -> bytearray:
        pipe: Any = self._process.stdout
        data = bytearray(count)
        left = memoryview(data)
        while left:
            size = pipe.readinto(left)
            if not size:
                raise self._stopped()
            left = left[size:]
        return data

    def _stopped(self) -> EngineStopped:
        try:
            self._process.wait(timeout=1)  # for its own exit status
        except subprocess.TimeoutExpired:
            pass
        self.kill()
        return EngineStopped(f"exit status {self._process.returncode}")

    def stop(self) -> None:
        """Let an idle program end by itself."""
        self._close_pipe(self._process.stdin)
        try:
            self._process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
        self.kill()

    def kill(self) -> None:
        """End the program at once. Can be repeated."""
        if self._forked:
            return  # it is the parent's
        self._process.kill()
        self._process.wait()
        self._close_pipe(self._process.stdin)
        self._close_pipe(self._process.stdout)

    def let_go(self) -> None:
        """In a child made by ``fork``: leave the program to the parent.

        An open end of a pipe here would also keep the program from noticing
        that the parent is gone.
        """
        self._forked = True
        self._process.returncode = 0  # or Popen would wait for it
        self._close_pipe(self._process.stdin)
        self._close_pipe(self._process.stdout)

    @staticmethod
    def _close_pipe(pipe: Any) -> None:
        try:
            pipe.close()
        except OSError:
            pass  # what was left to write has nowhere to go

    def __enter__(self) -> "Engine":
        return self

    def __exit__(self, *exc_info: Any) -> None:
        self.kill()

    def __del__(self) -> None:
        if hasattr(self, "_process"):
            self.kill()


def _after_fork() -> None:
    for engine in list(_engines):
        engine.let_go()


os.register_at_fork(after_in_child=_after_fork)
