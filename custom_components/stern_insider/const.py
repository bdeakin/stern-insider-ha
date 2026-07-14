"""Constants for the Stern Insider Connected Leaderboard integration."""

from __future__ import annotations

from datetime import timedelta
from typing import Final

DOMAIN: Final = "stern_insider"
ATTRIBUTION: Final = "Data provided by Stern Insider Connected"

DEFAULT_NAME: Final = "Stern Leaderboard"
DEFAULT_SCAN_INTERVAL: Final = timedelta(minutes=5)
DEFAULT_MAX_SCORES: Final = 10
MIN_SCAN_INTERVAL_SECONDS: Final = 60

CONF_URL: Final = "url"
CONF_MAX_SCORES: Final = "max_scores"

INSIDER_ORIGIN: Final = "https://insider.sternpinball.com"
SHORT_LINK_HOSTS: Final = ("sternlb.com", "www.sternlb.com")

# Next.js server-action IDs for the kiosk page. These can change when Stern
# redeploys; the client rediscovers them from the page bundle on failure.
ACTION_GET_LEADERBOARD: Final = "40d326eeff033897e585d72b50ca4b433955bfbc7a"
ACTION_GET_SUITE_SCORES: Final = "40c00fd380f729592175237acf3c78bca55dad60a6"
ACTION_GET_GAME_INFO: Final = "00ea7130389329ddeab24bf04308dcd43ea25b46ab"

ACTION_NAME_LEADERBOARD: Final = "getLeaderboard"
ACTION_NAME_SUITE_SCORES: Final = "getLeaderboardSuiteScores"
ACTION_NAME_GAME_INFO: Final = "getGameInfo"
