import httpx
import pytest


@pytest.fixture
async def api(core):
    transport = httpx.ASGITransport(app=core.app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
