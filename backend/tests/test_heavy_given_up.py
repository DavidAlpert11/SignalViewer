"""1.40: a heavy job whose asker left while it waited for its turn is not started (app.common.heavy)."""
import asyncio

import pytest
from fastapi import HTTPException

from app import common


def test_a_job_whose_asker_left_is_dropped(monkeypatch):
    ran = []

    async def go(gone):
        async def fake():
            return gone
        monkeypatch.setattr(common, "asker_gone", fake)
        return await common.heavy(lambda: ran.append(1) or "done")
    assert asyncio.run(go(False)) == "done" and ran == [1]
    with pytest.raises(HTTPException) as e:
        asyncio.run(go(True))
    assert e.value.status_code == 499 and ran == [1]


def test_without_a_request_the_job_runs():
    assert asyncio.run(common.asker_gone()) is False
