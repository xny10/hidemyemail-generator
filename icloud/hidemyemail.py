import asyncio
import json
import os
import ssl
from typing import Optional

import aiohttp
import certifi


def _default_host() -> str:
    """Returns the iCloud HME API host, optionally overridden via env var."""
    return os.environ.get("ICLOUD_HME_HOST", "p68-maildomainws.icloud.com").strip()


class HideMyEmail:
    params = {
        "clientBuildNumber": "2536Project32",
        "clientMasteringNumber": "2536B20",
        "clientId": "",
        "dsid": "",  # Directory Services Identifier (DSID) is a method of identifying AppleID accounts
    }

    def __init__(
        self,
        label: str = "rtuna's gen",
        cookies: str = "",
        dsid: Optional[str] = None,
        client_id: Optional[str] = None,
        host: Optional[str] = None,
    ):
        """Initializes the HideMyEmail class.

        Args:
            label (str)             Label that will be set for all emails generated.
            cookies (str)           Cookie string to be used with requests. Required for authorization.
            dsid (Optional[str])    Override the ``dsid`` query parameter. Falls back to the
                                    ``ICLOUD_DSID`` environment variable.
            client_id (Optional[str]) Override the ``clientId`` query parameter. Falls back to the
                                    ``ICLOUD_CLIENT_ID`` environment variable.
            host (Optional[str])    Override the iCloud API host (e.g. ``p65-maildomainws.icloud.com``).
                                    Falls back to the ``ICLOUD_HME_HOST`` environment variable.
        """
        self.label = label
        self.cookies = cookies

        host = (host or _default_host()).strip()
        self.base_url_v1 = f"https://{host}/v1/hme"
        self.base_url_v2 = f"https://{host}/v2/hme"

        # Build a per-instance copy of params so callers can override dsid /
        # clientId without mutating the class-level default.
        self.params = dict(HideMyEmail.params)
        dsid = (dsid if dsid is not None else os.environ.get("ICLOUD_DSID", "")).strip()
        client_id = (
            client_id if client_id is not None else os.environ.get("ICLOUD_CLIENT_ID", "")
        ).strip()
        if dsid:
            self.params["dsid"] = dsid
        if client_id:
            self.params["clientId"] = client_id

    async def __aenter__(self):
        connector = aiohttp.TCPConnector(
            ssl_context=ssl.create_default_context(cafile=certifi.where())
        )
        self.s = aiohttp.ClientSession(
            headers={
                "Connection": "keep-alive",
                "Pragma": "no-cache",
                "Cache-Control": "no-cache",
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36",
                "Content-Type": "text/plain",
                "Accept": "*/*",
                "Sec-GPC": "1",
                "Origin": "https://www.icloud.com",
                "Sec-Fetch-Site": "same-site",
                "Sec-Fetch-Mode": "cors",
                "Sec-Fetch-Dest": "empty",
                "Referer": "https://www.icloud.com/",
                "Accept-Language": "en-US,en-GB;q=0.9,en;q=0.8,cs;q=0.7",
                "sec-ch-ua": '"Brave";v="141", "Not?A_Brand";v="8", "Chromium";v="141"',
                "sec-ch-ua-mobile": "?0",
                "sec-ch-ua-platform": '"macOS"',
                "Cookie": self.__cookies.strip(),
            },
            timeout=aiohttp.ClientTimeout(total=10),
            connector=connector,
        )

        return self

    async def __aexit__(self, exc_t, exc_v, exc_tb):
        await self.s.close()

    @property
    def cookies(self) -> str:
        return self.__cookies

    @cookies.setter
    def cookies(self, cookies: str):
        # remove new lines/whitespace for security reasons
        self.__cookies = cookies.strip()

    @staticmethod
    async def _decode_response(resp: aiohttp.ClientResponse) -> dict:
        """Reads and decodes a JSON response, attaching diagnostics on failure.

        Apple's HME endpoints sometimes return non-JSON bodies (empty, HTML
        login pages, redirects) when authentication fails or the wrong shard
        is hit. The original code simply propagated the cryptic aiohttp
        ``Attempt to decode JSON with unexpected mimetype:`` error. Here we
        capture the actual status, content-type and a body excerpt so the
        operator can see what iCloud actually responded with.
        """
        body = await resp.text(errors="replace")
        content_type = resp.headers.get("Content-Type", "<missing>")

        if not body.strip():
            return {
                "error": 1,
                "reason": (
                    f"Empty response from {resp.url} "
                    f"(status={resp.status}, content-type={content_type!r}). "
                    "iCloud often returns this when cookies are expired, the "
                    "Apple ID lacks an iCloud+ subscription, or the request "
                    "hit the wrong API shard. See the README's Troubleshooting section."
                ),
            }

        try:
            data = json.loads(body)
        except ValueError:
            preview = body.strip()[:500]
            return {
                "error": 1,
                "reason": (
                    f"Non-JSON response from {resp.url} "
                    f"(status={resp.status}, content-type={content_type!r}). "
                    f"Body preview: {preview!r}"
                ),
            }

        if not isinstance(data, dict):
            return {
                "error": 1,
                "reason": (
                    f"Unexpected JSON shape from {resp.url}: expected an object, got {type(data).__name__}"
                ),
            }
        return data

    async def generate_email(self) -> dict:
        """Generates an email"""
        try:
            async with self.s.post(
                f"{self.base_url_v1}/generate",
                params=self.params,
                json={"langCode": "en-us"},
            ) as resp:
                return await self._decode_response(resp)
        except asyncio.TimeoutError:
            return {"error": 1, "reason": "Request timed out"}
        except Exception as e:
            return {"error": 1, "reason": str(e)}

    async def reserve_email(self, email: str) -> dict:
        """Reserves an email and registers it for forwarding"""
        try:
            payload = {
                "hme": email,
                "label": self.label,
                "note": "Generated by rtuna's iCloud email generator",
            }
            async with self.s.post(
                f"{self.base_url_v1}/reserve",
                params=self.params,
                json=payload,
            ) as resp:
                return await self._decode_response(resp)
        except asyncio.TimeoutError:
            return {"error": 1, "reason": "Request timed out"}
        except Exception as e:
            return {"error": 1, "reason": str(e)}

    async def list_email(self) -> dict:
        """List all HME"""
        try:
            async with self.s.get(
                f"{self.base_url_v2}/list", params=self.params
            ) as resp:
                return await self._decode_response(resp)
        except asyncio.TimeoutError:
            return {"error": 1, "reason": "Request timed out"}
        except Exception as e:
            return {"error": 1, "reason": str(e)}
