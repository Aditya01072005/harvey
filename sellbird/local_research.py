
import asyncio
import logging

from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

import httpx

from bs4 import BeautifulSoup

from sellbird.public_http import public_http_client
from sellbird.local_store import LocalStore
from sellbird.local_evidence import LocalEvidenceStore


logger = logging.getLogger("sellbird.local_research")

USER_AGENT = "HarveyLocalResearch/1.0"
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_TEXT_LENGTH = 30000
REQUEST_TIMEOUT = 15.0


class ResearchError(RuntimeError):
    pass


class LocalResearchCollector:

    def __init__(
        self,
        store: LocalStore,
        evidence: LocalEvidenceStore | None = None,
    ):
        self.store = store
        self.evidence = evidence or LocalEvidenceStore(
            store
        )

    @staticmethod
    def validate_url(url: str) -> str:

        url = url.strip()

        if not url:
            raise ValueError("Website URL is required")

        if "://" not in url:
            url = "https://" + url

        parsed = urlsplit(url)

        if parsed.scheme not in ("http", "https"):
            raise ValueError("Only HTTP(S) is allowed")

        if not parsed.hostname:
            raise ValueError("Invalid website hostname")

        if parsed.username or parsed.password:
            raise ValueError(
                "URL credentials are not allowed"
            )

        if parsed.port not in (None, 80, 443):
            raise ValueError(
                "Non-standard ports are not allowed"
            )

        return urlunsplit((
            parsed.scheme,
            parsed.netloc,
            parsed.path or "/",
            parsed.query,
            "",
        ))

    async def _download(
        self,
        client: httpx.AsyncClient,
        url: str,
    ) -> tuple[int, str, str]:

        async with asyncio.timeout(REQUEST_TIMEOUT):

            async with client.stream(
                "GET",
                url,
                follow_redirects=False,
            ) as response:

                if 300 <= response.status_code < 400:
                    raise ResearchError(
                        "Website redirects are not supported. "
                        "Provide the final website URL."
                    )

                if response.status_code != 200:
                    return response.status_code, "", ""

                content_type = response.headers.get(
                    "content-type", ""
                ).lower()

                data = bytearray()

                async for chunk in response.aiter_bytes():

                    data.extend(chunk)

                    if len(data) > MAX_RESPONSE_BYTES:
                        raise ResearchError(
                            "Website response exceeds size limit"
                        )

                encoding = response.encoding or "utf-8"

                return (
                    response.status_code,
                    data.decode(
                        encoding,
                        errors="replace",
                    ),
                    content_type,
                )

    async def _check_robots(
        self,
        client: httpx.AsyncClient,
        url: str,
    ) -> float:

        parsed = urlsplit(url)

        robots_url = urlunsplit((
            parsed.scheme,
            parsed.netloc,
            "/robots.txt",
            "",
            "",
        ))

        status, content, _ = await self._download(
            client,
            robots_url,
        )

        if status in (404, 410):
            return 1.0

        if status != 200:
            raise ResearchError(
                f"Cannot verify robots.txt: HTTP {status}"
            )

        parser = RobotFileParser()
        parser.set_url(robots_url)
        parser.parse(content.splitlines())

        if not parser.can_fetch(USER_AGENT, url):
            raise ResearchError(
                "Website collection disallowed by robots.txt"
            )

        delay = parser.crawl_delay(USER_AGENT) or 1

        rate = parser.request_rate(USER_AGENT)

        if rate and rate.requests > 0:
            delay = max(
                delay,
                rate.seconds / rate.requests,
            )

        if delay > 60:
            raise ResearchError(
                "Website requires a longer crawl delay"
            )

        return max(1.0, float(delay))

    @staticmethod
    def extract_text(html: str) -> str:

        soup = BeautifulSoup(
            html,
            "html.parser",
        )

        for tag in soup([
            "script",
            "style",
            "noscript",
            "iframe",
            "svg",
            "nav",
            "footer",
            "form",
        ]):
            tag.decompose()

        text = soup.get_text(
            separator=" ",
            strip=True,
        )

        return " ".join(
            text.split()
        )[:MAX_TEXT_LENGTH]

    async def collect(
        self,
        url: str,
    ) -> dict:

        url = self.validate_url(url)

        try:
            async with public_http_client(
                timeout=REQUEST_TIMEOUT,
                headers={
                    "User-Agent": USER_AGENT,
                    "Accept": (
                        "text/html,"
                        "application/xhtml+xml,"
                        "text/plain"
                    ),
                },
            ) as client:

                delay = await self._check_robots(
                    client,
                    url,
                )

                await asyncio.sleep(delay)

                status, html, content_type = (
                    await self._download(client, url)
                )

                if status != 200:
                    raise ResearchError(
                        f"Website returned HTTP {status}"
                    )

                if not any(
                    allowed in content_type
                    for allowed in (
                        "text/html",
                        "application/xhtml+xml",
                    )
                ):
                    raise ResearchError(
                        "Website did not return HTML"
                    )

                text = self.extract_text(html)

                if len(text) < 50:
                    raise ResearchError(
                        "Insufficient website text extracted"
                    )

                logger.info(
                    "Public website collected host=%s chars=%d",
                    urlsplit(url).hostname,
                    len(text),
                )

                return {
                    "source_url": url,
                    "text": text,
                    "characters": len(text),
                    "collected_at": datetime.now(
                        timezone.utc
                    ).isoformat(),
                }

        except ResearchError:
            raise

        except (httpx.HTTPError, TimeoutError) as exc:
            raise ResearchError(
                f"Website collection failed: "
                f"{type(exc).__name__}"
            ) from exc

    async def collect_prospect(
        self,
        product_id: str,
        prospect_id: str,
        url: str,
    ) -> dict:

        prospect = await self.store.get_prospect(
            product_id,
            prospect_id,
        )

        if prospect is None:
            raise ValueError(
                "Prospect not found for this product"
            )

        result = await self.collect(url)

        indexed = await self.evidence.index_text(
            product_id=product_id,
            prospect_id=prospect_id,
            text=result["text"],
            source_url=result["source_url"],
        )

        await self.store.update_prospect(
            product_id,
            prospect_id,
            source_text=result["text"],
            source_url=result["source_url"],
        )

        return {
            **result,
            "indexing": indexed,
        }
