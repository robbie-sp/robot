import httpx
import pytest

BASE_URL = "http://127.0.0.1:8765"


@pytest.fixture
async def api(core):
    transport = httpx.ASGITransport(app=core.app)
    async with httpx.AsyncClient(transport=transport, base_url=BASE_URL) as client:
        yield client
