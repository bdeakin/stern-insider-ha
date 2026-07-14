"""Client for Stern Insider Connected public kiosk leaderboards."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlparse

from aiohttp import ClientError, ClientSession, ClientTimeout

from .const import (
    ACTION_GET_GAME_INFO,
    ACTION_GET_LEADERBOARD,
    ACTION_GET_SUITE_SCORES,
    ACTION_NAME_GAME_INFO,
    ACTION_NAME_LEADERBOARD,
    ACTION_NAME_SUITE_SCORES,
    INSIDER_ORIGIN,
    SHORT_LINK_HOSTS,
)

_LOGGER = logging.getLogger(__name__)

_SUITE_PATH_RE = re.compile(
    r"/leaderboard/kiosk/([0-9a-fA-F-]{36})", re.IGNORECASE
)
_CHUNK_PATH_RE = re.compile(r'/_next/static/chunks/[^"\']+\.js')
_ACTION_RE = re.compile(
    r'createServerReference\)\("([0-9a-f]+)"[^)]*"?(getLeaderboard(?:SuiteScores)?|getGameInfo)"?\)'
)
_FLIGHT_LINE_RE = re.compile(r"^(\d+):(.*)$")


class SternInsiderError(Exception):
    """Base exception for Stern Insider client errors."""


class SternInsiderInvalidUrlError(SternInsiderError):
    """Raised when a leaderboard URL cannot be resolved."""


class SternInsiderApiError(SternInsiderError):
    """Raised when Stern returns an unexpected API response."""


@dataclass
class ScoreEntry:
    """A single leaderboard score row."""

    rank: int
    score: int
    nickname: str
    user_id: str | None = None
    avatar: str | None = None
    when: str | None = None
    timezone: str | None = None
    roles: list[str] = field(default_factory=list)
    session: str | None = None

    @classmethod
    def from_api(cls, data: dict[str, Any]) -> ScoreEntry:
        """Create from API payload."""
        return cls(
            rank=int(data.get("Rank") or 0),
            score=int(data.get("Score") or 0),
            nickname=str(data.get("Nickname") or "Unknown"),
            user_id=str(data["UserID"]) if data.get("UserID") is not None else None,
            avatar=data.get("Avatar"),
            when=data.get("When"),
            timezone=data.get("Timezone"),
            roles=list(data.get("Roles") or []),
            session=str(data["Session"]) if data.get("Session") is not None else None,
        )

    def as_dict(self) -> dict[str, Any]:
        """Serialize for entity attributes."""
        return {
            "rank": self.rank,
            "score": self.score,
            "nickname": self.nickname,
            "user_id": self.user_id,
            "avatar": self.avatar,
            "when": self.when,
            "timezone": self.timezone,
            "roles": self.roles,
            "session": self.session,
        }


@dataclass
class TitleLeaderboard:
    """Scores for one game title within a suite."""

    title_code: str
    game_name: str
    scores: list[ScoreEntry] = field(default_factory=list)

    @property
    def top_score(self) -> ScoreEntry | None:
        """Return the rank-1 score if present."""
        return self.scores[0] if self.scores else None


@dataclass
class LeaderboardSuite:
    """Resolved suite metadata plus per-title scores."""

    suite_id: str
    name: str
    kiosk_url: str
    source_url: str
    active: bool = False
    location_name: str | None = None
    start_when: str | None = None
    end_when: str | None = None
    title_codes: list[str] = field(default_factory=list)
    titles: list[TitleLeaderboard] = field(default_factory=list)
    raw_leaderboard: dict[str, Any] = field(default_factory=dict)

    @property
    def title_count(self) -> int:
        """Number of game titles on the suite."""
        return len(self.titles)


class SternInsiderClient:
    """Async client for public Stern kiosk leaderboards."""

    def __init__(self, session: ClientSession) -> None:
        """Initialize the client."""
        self._session = session
        self._actions: dict[str, str] = {
            ACTION_NAME_LEADERBOARD: ACTION_GET_LEADERBOARD,
            ACTION_NAME_SUITE_SCORES: ACTION_GET_SUITE_SCORES,
            ACTION_NAME_GAME_INFO: ACTION_GET_GAME_INFO,
        }
        self._game_names: dict[str, str] = {}

    async def resolve_suite(self, url: str) -> tuple[str, str]:
        """Resolve a short or full kiosk URL to (suite_id, canonical_url)."""
        cleaned = (url or "").strip()
        if not cleaned:
            raise SternInsiderInvalidUrlError("URL is required")

        if "://" not in cleaned:
            cleaned = f"https://{cleaned}"

        parsed = urlparse(cleaned)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise SternInsiderInvalidUrlError(f"Invalid URL: {url}")

        match = _SUITE_PATH_RE.search(parsed.path)
        if match:
            suite_id = match.group(1).lower()
            return suite_id, f"{INSIDER_ORIGIN}/leaderboard/kiosk/{suite_id}"

        host = parsed.netloc.lower()
        if host not in SHORT_LINK_HOSTS and "sternpinball.com" not in host:
            raise SternInsiderInvalidUrlError(
                "URL must be a sternlb.com or Insider Connected kiosk link"
            )

        try:
            async with self._session.get(
                cleaned,
                allow_redirects=True,
                timeout=ClientTimeout(total=30),
            ) as response:
                final_url = str(response.url)
                location = response.headers.get("Location", "")
        except ClientError as err:
            raise SternInsiderApiError(f"Could not resolve URL: {err}") from err

        match = _SUITE_PATH_RE.search(urlparse(final_url).path)
        if not match and location:
            match = _SUITE_PATH_RE.search(location)

        if not match:
            try:
                async with self._session.get(
                    cleaned,
                    allow_redirects=False,
                    timeout=ClientTimeout(total=15),
                ) as response:
                    location = response.headers.get("Location", "")
            except ClientError as err:
                raise SternInsiderApiError(f"Could not resolve URL: {err}") from err
            match = _SUITE_PATH_RE.search(location)

        if not match:
            raise SternInsiderInvalidUrlError(
                "Could not find a leaderboard suite ID in that URL"
            )

        suite_id = match.group(1).lower()
        return suite_id, f"{INSIDER_ORIGIN}/leaderboard/kiosk/{suite_id}"

    async def fetch_suite(self, url: str) -> LeaderboardSuite:
        """Fetch full suite metadata and scores for a public kiosk URL."""
        suite_id, kiosk_url = await self.resolve_suite(url)
        meta = await self._call_action(
            ACTION_NAME_LEADERBOARD,
            kiosk_url,
            [{"suiteId": suite_id}],
        )
        if meta.get("code") not in (0, None) and "Leaderboard" not in meta:
            raise SternInsiderApiError(
                meta.get("message") or f"Leaderboard error (code {meta.get('code')})"
            )

        leaderboard = meta.get("Leaderboard") or {}
        scores_payload = await self._call_action(
            ACTION_NAME_SUITE_SCORES,
            kiosk_url,
            [{"suiteId": suite_id}],
        )
        message = scores_payload.get("message") or ""
        if (
            scores_payload.get("code") not in (0, 5, None)
            and "Suite" not in scores_payload
            and "No scores" not in str(message)
        ):
            raise SternInsiderApiError(message or "Could not load scores")

        title_codes = list((leaderboard.get("Filter") or {}).get("Titles") or [])
        await self._ensure_game_names(kiosk_url)

        suite_rows = scores_payload.get("Suite") or []
        by_code: dict[str, list[ScoreEntry]] = {}
        for row in suite_rows:
            lb = row.get("Leaderboard") or {}
            code = str(lb.get("Title") or "").upper()
            if not code:
                continue
            by_code[code] = [ScoreEntry.from_api(s) for s in (row.get("Scores") or [])]

        ordered_codes = title_codes or list(by_code.keys())
        titles = [
            TitleLeaderboard(
                title_code=code,
                game_name=self._game_names.get(code, code),
                scores=by_code.get(code, []),
            )
            for code in ordered_codes
        ]

        return LeaderboardSuite(
            suite_id=suite_id,
            name=str(leaderboard.get("Name") or "Stern Leaderboard"),
            kiosk_url=kiosk_url,
            source_url=url,
            active=bool(leaderboard.get("Active")),
            location_name=leaderboard.get("HomeLocationName"),
            start_when=leaderboard.get("StartWhen"),
            end_when=leaderboard.get("EndWhen"),
            title_codes=ordered_codes,
            titles=titles,
            raw_leaderboard=leaderboard,
        )

    async def _ensure_game_names(self, kiosk_url: str) -> None:
        """Load and cache game title code → name map."""
        if self._game_names:
            return
        try:
            catalog = await self._call_action(
                ACTION_NAME_GAME_INFO,
                kiosk_url,
                [{}],
                expect_status_code=False,
            )
        except SternInsiderError as err:
            _LOGGER.warning("Could not load Stern game catalog: %s", err)
            return

        names: dict[str, str] = {}
        if isinstance(catalog, dict):
            for value in catalog.values():
                if not isinstance(value, dict):
                    continue
                code = value.get("code")
                name = value.get("name")
                if code and name:
                    names[str(code).upper()] = str(name)
        self._game_names = names

    async def _call_action(
        self,
        action_name: str,
        kiosk_url: str,
        payload: list[Any],
        *,
        expect_status_code: bool = True,
        rediscovered: bool = False,
    ) -> dict[str, Any]:
        """Invoke a Next.js server action and parse the flight response."""
        action_id = self._actions[action_name]
        try:
            async with self._session.post(
                kiosk_url,
                data=json.dumps(payload),
                headers={
                    "Next-Action": action_id,
                    "Accept": "text/x-component",
                    "Content-Type": "text/plain;charset=UTF-8",
                    "Origin": INSIDER_ORIGIN,
                    "Referer": kiosk_url,
                },
                timeout=ClientTimeout(total=30),
            ) as response:
                body = await response.text()
                status = response.status
        except ClientError as err:
            raise SternInsiderApiError(f"Request failed: {err}") from err

        if status >= 500 and not rediscovered:
            _LOGGER.warning(
                "Stern action %s failed with HTTP %s; rediscovering action IDs",
                action_name,
                status,
            )
            await self._rediscover_actions(kiosk_url)
            return await self._call_action(
                action_name,
                kiosk_url,
                payload,
                expect_status_code=expect_status_code,
                rediscovered=True,
            )

        if status >= 400:
            raise SternInsiderApiError(f"HTTP {status} from Stern kiosk action")

        parsed = self._parse_flight(body, expect_status_code=expect_status_code)
        if parsed is None:
            if not rediscovered:
                await self._rediscover_actions(kiosk_url)
                return await self._call_action(
                    action_name,
                    kiosk_url,
                    payload,
                    expect_status_code=expect_status_code,
                    rediscovered=True,
                )
            raise SternInsiderApiError("Could not parse Stern response")
        return parsed

    def _parse_flight(
        self, body: str, *, expect_status_code: bool
    ) -> dict[str, Any] | None:
        """Parse a Next.js flight / server-action response body."""
        for line in body.splitlines():
            match = _FLIGHT_LINE_RE.match(line)
            if not match:
                continue
            rest = match.group(2)
            if not rest or rest[0] not in "{[":
                continue
            try:
                obj = json.loads(rest)
            except json.JSONDecodeError:
                continue
            if not isinstance(obj, dict):
                continue
            if expect_status_code:
                if "code" in obj or "Leaderboard" in obj or "Suite" in obj:
                    return obj
            else:
                sample = next(iter(obj.values()), None)
                if isinstance(sample, dict) and "code" in sample and "name" in sample:
                    return obj
                if "code" in obj:
                    return obj
        return None

    async def _rediscover_actions(self, kiosk_url: str) -> None:
        """Scrape current Next.js action IDs from the kiosk JS bundles."""
        try:
            async with self._session.get(
                kiosk_url, timeout=ClientTimeout(total=30)
            ) as response:
                html = await response.text()
        except ClientError as err:
            raise SternInsiderApiError(
                f"Could not reload kiosk page for action rediscovery: {err}"
            ) from err

        chunk_paths = sorted(set(_CHUNK_PATH_RE.findall(html)))
        discovered: dict[str, str] = {}
        for path in chunk_paths:
            try:
                async with self._session.get(
                    f"{INSIDER_ORIGIN}{path}",
                    timeout=ClientTimeout(total=30),
                ) as response:
                    if response.status != 200:
                        continue
                    js = await response.text()
            except ClientError:
                continue

            for match in _ACTION_RE.finditer(js):
                action_id, name = match.group(1), match.group(2)
                discovered[name] = action_id

            if (
                ACTION_NAME_LEADERBOARD in discovered
                and ACTION_NAME_SUITE_SCORES in discovered
                and ACTION_NAME_GAME_INFO in discovered
            ):
                break

        if ACTION_NAME_LEADERBOARD not in discovered:
            raise SternInsiderApiError(
                "Could not rediscover Stern leaderboard action IDs"
            )

        self._actions.update(discovered)
        _LOGGER.info("Rediscovered Stern action IDs: %s", discovered)
