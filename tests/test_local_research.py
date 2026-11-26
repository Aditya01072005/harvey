
from unittest.mock import AsyncMock

import httpx
import pytest

from sellbird.local_research import (
    LocalResearchCollector,
    ResearchError,
    MAX_RESPONSE_BYTES,
)


@pytest.fixture
def collector():
    return LocalResearchCollector(
        store=AsyncMock(),
        evidence=AsyncMock(),
    )


def test_url_normalization(collector):
    assert collector.validate_url(
        "example.com"
    ) == "https://example.com/"


@pytest.mark.parametrize(
    "url",
    [
        "ftp://example.com",
        "https://user:password@example.com",
        "https://example.com:8080",
        "",
    ],
)
def test_invalid_urls(collector, url):
    with pytest.raises(ValueError):
        collector.validate_url(url)


def test_html_extraction(collector):

    html = """
    <html>
        <head>
            <style>hidden CSS</style>
        </head>
        <body>
            <nav>Navigation menu</nav>
            <script>hidden JavaScript</script>
            <h1>Demo Retail</h1>
            <p>We operate multiple warehouses.</p>
            <footer>Footer content</footer>
        </body>
    </html>
    """

    text = collector.extract_text(html)

    assert "Demo Retail" in text
    assert "multiple warehouses" in text
    assert "hidden JavaScript" not in text
    assert "hidden CSS" not in text
    assert "Navigation menu" not in text
    assert "Footer content" not in text


@pytest.mark.asyncio
async def test_robots_allowed(collector):

    collector._download = AsyncMock(
        return_value=(
            200,
            "User-agent: *\nAllow: /",
            "text/plain",
        )
    )

    delay = await collector._check_robots(
        None,
        "https://example.com/about",
    )

    assert delay >= 1


@pytest.mark.asyncio
async def test_robots_disallowed(collector):

    collector._download = AsyncMock(
        return_value=(
            200,
            "User-agent: *\nDisallow: /private",
            "text/plain",
        )
    )

    with pytest.raises(ResearchError):
        await collector._check_robots(
            None,
            "https://example.com/private",
        )


@pytest.mark.asyncio
async def test_robots_missing(collector):

    collector._download = AsyncMock(
        return_value=(404, "", "")
    )

    delay = await collector._check_robots(
        None,
        "https://example.com/",
    )

    assert delay == 1.0


@pytest.mark.asyncio
async def test_robots_unavailable(collector):

    collector._download = AsyncMock(
        return_value=(503, "", "")
    )

    with pytest.raises(ResearchError):
        await collector._check_robots(
            None,
            "https://example.com/",
        )


@pytest.mark.asyncio
async def test_redirect_rejected(collector):

    def handler(request):
        return httpx.Response(
            302,
            headers={
                "Location": "https://example.org/"
            },
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:

        with pytest.raises(ResearchError):
            await collector._download(
                client,
                "https://example.com/",
            )


@pytest.mark.asyncio
async def test_response_size_limit(collector):

    def handler(request):
        return httpx.Response(
            200,
            content=b"x" * (MAX_RESPONSE_BYTES + 1),
            headers={"Content-Type": "text/html"},
        )

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(handler)
    ) as client:

        with pytest.raises(ResearchError):
            await collector._download(
                client,
                "https://example.com/",
            )


@pytest.mark.asyncio
async def test_prospect_collection(collector):

    collector.store.get_prospect.return_value = {
        "id": "prospect-1",
        "product_id": "product-1",
    }

    collector.collect = AsyncMock(
        return_value={
            "source_url": "https://example.com/",
            "text": "Demo warehouse inventory operations.",
            "characters": 36,
        }
    )

    collector.evidence.index_text.return_value = {
        "inserted": 1,
    }

    result = await collector.collect_prospect(
        "product-1",
        "prospect-1",
        "https://example.com/",
    )

    assert result["indexing"]["inserted"] == 1

    collector.evidence.index_text.assert_awaited_once()

    collector.store.update_prospect.assert_awaited_once_with(
        "product-1",
        "prospect-1",
        source_text="Demo warehouse inventory operations.",
        source_url="https://example.com/",
    )


@pytest.mark.asyncio
async def test_invalid_prospect_scope(collector):

    collector.store.get_prospect.return_value = None
    collector.collect = AsyncMock()

    with pytest.raises(ValueError):
        await collector.collect_prospect(
            "wrong-product",
            "prospect-1",
            "https://example.com/",
        )

    collector.collect.assert_not_awaited()
