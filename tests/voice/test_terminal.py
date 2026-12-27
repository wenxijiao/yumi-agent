import asyncio
import os
import sys
from types import SimpleNamespace

import pytest
from yumi.voice.terminal import EnterToWake


@pytest.mark.skipif(sys.platform == "win32", reason="Windows polls the console instead of registering a pipe reader")
def test_enter_handler_is_removed_before_pause_or_shutdown(monkeypatch):
    async def run():
        read, write = os.pipe()
        called = asyncio.Event()
        with os.fdopen(read) as stdin, os.fdopen(write, "w") as writer:
            fake = SimpleNamespace(isatty=lambda: True, fileno=stdin.fileno, readline=stdin.readline)
            monkeypatch.setattr("yumi.voice.terminal.sys.stdin", fake)
            async with EnterToWake(called.set):
                writer.write("\n")
                writer.flush()
                await asyncio.wait_for(called.wait(), timeout=1)
            assert asyncio.get_running_loop().remove_reader(read) is False

    asyncio.run(run())


def test_windows_enter_polling_is_cancelled_on_exit(monkeypatch):
    # Simulate a console without changing the platform seen by asyncio.
    stdin = SimpleNamespace(isatty=lambda: True)
    monkeypatch.setattr("yumi.voice.terminal.sys", SimpleNamespace(platform="win32", stdin=stdin))
    keys = ["\r"]
    monkeypatch.setitem(sys.modules, "msvcrt", SimpleNamespace(kbhit=lambda: bool(keys), getwch=keys.pop))

    async def run():
        called = asyncio.Event()
        async with EnterToWake(called.set) as handler:
            await asyncio.wait_for(called.wait(), timeout=1)
            poller = handler._task
            assert poller is not None and not poller.done()
        assert poller.cancelled()

    asyncio.run(run())
