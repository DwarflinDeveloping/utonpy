"""HTTP client for the IdleVote API."""
from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from urllib.parse import urlsplit

import requests

from . import __version__
from .errors import ChangeFailed, RejectedError
from .models import (Analytics, Game, LeaderboardOrder, OnlineUsers, SiteAnalytics, Sort, StatsTable, Vote,
                     VoteStatus, VoteType)

DEFAULT_USER_AGENT = f"utonpy/{__version__}"


def _parse_json(text: str):
    """Parses an answer body. Some endpoints (such as ``change_name.php``) print
    their HTTP status code right after the JSON, as in ``{"change":"failed"}200``;
    that trailing number is ignored. Anything else after the JSON is an error."""
    text = text.strip()
    data, end = json.JSONDecoder().raw_decode(text)
    rest = text[end:].strip()
    if rest and not rest.isdigit():
        raise ValueError(f"unexpected data after the JSON: {rest[:40]!r}")
    return data


class Client:
    """One player on one IdleVote server.

    ``base_url`` is the server's address, such as ``"http://localhost:8080"``.
    ``cookie_id`` is the player's ID; leave it out to have the server assign one
    with :meth:`load_site` (servers do that only on the first visit from an IP).

    By default the client says what it is: its ``User-Agent`` is
    ``utonpy/<version>``. ``Origin`` and ``Referer`` are set to ``base_url``,
    because the server only answers requests that come from its own pages.
    Every default header can be replaced or removed through ``headers``
    (a value of ``None`` removes a header).
    """

    def __init__(
        self,
        base_url: str,
        cookie_id: str | None = None,
        *,
        session: requests.Session | None = None,
        headers: Mapping[str, str | None] | None = None,
        timeout: float = 15,
    ):
        parts = urlsplit(base_url)
        if parts.scheme not in ("http", "https") or not parts.netloc or parts.path not in ("", "/"):
            raise ValueError(f"base_url must look like http(s)://host[:port], got {base_url!r}")
        self.base_url = f"{parts.scheme}://{parts.netloc}"
        self.session = session or requests.Session()
        self.timeout = timeout
        self.headers: dict[str, str] = {
            "User-Agent": DEFAULT_USER_AGENT,
            "Accept": "application/json, */*;q=0.5",
            "Origin": self.base_url,
            "Referer": self.base_url + "/",
        }
        for key, value in (headers or {}).items():
            if value is None:
                self.headers.pop(key, None)
            else:
                self.headers[key] = value
        self.cookie_id = cookie_id

    def __repr__(self) -> str:
        shown = f"…{self.cookie_id[-4:]}" if self.cookie_id else None
        return f"Client({self.base_url!r}, cookie_id={shown!r})"

    # -- transport ---------------------------------------------------------------

    def _cookies(self) -> dict[str, str]:
        if not self.cookie_id:
            return {}
        return {"cookie_id": self.cookie_id, "sign_up": "0", "sign_in": "0"}

    def _post(self, path: str, fields: Mapping[str, object] | None = None) -> requests.Response:
        # Sent as multipart/form-data, like the site's own pages do.
        files = {k: (None, str(v)) for k, v in (fields or {}).items()} or None
        response = self.session.post(
            self.base_url + path,
            files=files,
            data=None if files else b"",
            headers=self.headers,
            cookies=self._cookies(),
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response

    def _post_json(self, path: str, fields: Mapping[str, object] | None = None) -> dict:
        response = self._post(path, fields)
        if not response.content.strip():
            raise RejectedError(f"POST {path} was not accepted (empty response)")
        try:
            return _parse_json(response.text)
        except ValueError as e:
            raise RejectedError(f"POST {path} returned something other than JSON") from e

    def _get_json(self, path: str) -> dict:
        response = self.session.get(self.base_url + path, headers=self.headers, timeout=self.timeout)
        response.raise_for_status()
        return response.json()

    # -- session -----------------------------------------------------------------

    def load_site(self, last_view: int = 0) -> str | None:
        """Reports a page view. Returns the cookie ID the server assigned, if it
        assigned one (only on an IP's first visit, and only without a cookie ID)."""
        response = self._post("/site_load.php", {"lastView": last_view})
        assigned = response.cookies.get("cookie_id")
        if assigned:
            self.cookie_id = assigned
        return assigned

    def new_session(self) -> None:
        """Starts a new visit, as the site does after 30 minutes away."""
        self._post("/site_session_new.php")

    def heartbeat(self, clicks: int = 0, seconds: int = 0) -> VoteStatus:
        """Reports activity since the last heartbeat (the site sends one about every
        8 s) and returns the current vote life and combo."""
        data = self._post_json("/site_session.php", {"clickNew": int(clicks), "timeNewSec": int(seconds)})
        return VoteStatus(int(data["vote_life"]), int(data["vote_combo"]))

    def vote_status(self) -> VoteStatus:
        """Current vote life and combo, without reporting activity."""
        data = self._post_json("/idlevote/check_vote_life_unregistered.php")
        return VoteStatus(int(data["vote_life"]), int(data["vote_combo"]))

    # -- voting ------------------------------------------------------------------

    def vote_batch(self, game: Game, votes: Iterable[Vote]) -> None:
        """Sends several votes in one request.

        The server answers vote batches with an empty body whether or not it
        counted them; check :meth:`vote_status` afterwards. Votes beyond the
        current vote life are not counted.
        """
        if game not in ("idlevote", "combovote"):
            raise ValueError(f"unknown game {game!r}")
        payload = {str(i): v.to_wire() for i, v in enumerate(votes)}
        if not payload:
            return
        self._post(f"/{game}/{game}_unregistered.php",
                   {"voteNew": json.dumps(payload, separators=(",", ":"))})

    def vote(self, game: Game, category_id: str, item_id: str, vote_type: VoteType = "like",
             count: int = 1) -> None:
        """Casts ``count`` votes of one kind for one item."""
        if vote_type not in ("like", "dislike"):
            raise ValueError(f"vote_type must be 'like' or 'dislike', got {vote_type!r}")
        self.vote_batch(game, [Vote(category_id, item_id, vote_type)] * int(count))

    # -- player ------------------------------------------------------------------

    def analytics(self) -> Analytics:
        """The player's totals: page views, clicks, time on site and votes."""
        return Analytics.from_json(self._post_json("/analytics/check_user_analytics_unregistered.php"))

    def name(self) -> str:
        """The player's display name."""
        return self._post_json("/setting/check_name.php")["name"]

    def change_name(self, new_name: str) -> None:
        """Changes the display name. Raises :class:`ChangeFailed` with the server's
        error code: -1 too soon (``wait_seconds`` says how long), -2 bad length,
        -3 same as now, -4 taken or reserved, -5 not allowed."""
        data = self._post_json("/setting/change_name.php", {"nameNew": new_name})
        if data.get("change") != "succeeded":
            raise ChangeFailed("name", int(data.get("error", 0)), data.get("time"))

    def change_cookie_id(self, new_cookie_id: str) -> str:
        """Switches this client to another existing cookie ID, as the settings page
        does. Returns that player's name. Raises :class:`ChangeFailed`: -1 not 19
        characters, -2 same as now, -3 unknown ID or too many attempts."""
        data = self._post_json("/setting/change_cookieid.php",
                               {"cookieIDOld": self.cookie_id or "", "cookieIDNew": new_cookie_id})
        if data.get("change") != "succeeded":
            raise ChangeFailed("cookie ID", int(data.get("error", 0)))
        self.cookie_id = new_cookie_id
        return data.get("name", "")

    # -- public data (rebuilt by the server once a minute) ------------------------

    def home_item(self, game: Game, item_id: str = "utonish") -> dict:
        """Counts for the site's own item: ``like_vote``, ``dislike_vote``, ``point_sum``."""
        return self._get_json(f"/data/{game}/last_{item_id}.json")

    def top5(self, game: Game, sort: Sort = "sortdesc_pointsum") -> dict:
        """Every category with its totals and top five items."""
        return self._get_json(f"/data/{game}/last_top5_{sort}.json")

    def category(self, game: Game, category_id: str, sort: Sort = "sortdesc_pointsum") -> dict:
        """All items of one category, keyed by item ID."""
        return self._get_json(f"/data/{game}/last_{category_id}_{sort}.json")

    def leaderboard(self, order: LeaderboardOrder = "combo") -> dict:
        """Top 100 players by ``order``, keyed by rank ("1", "2", ...)."""
        return self._get_json(f"/data/leaderboard/last_top100_sortdesc_{order}.json")

    def site_analytics(self) -> SiteAnalytics:
        """Totals over all players: users, sessions, page views, clicks, time and votes."""
        return SiteAnalytics.from_json(self._get_json("/data/analytics/last.json"))

    def online_users(self) -> OnlineUsers:
        """How many players are on the site right now."""
        return OnlineUsers.from_json(self._get_json("/data/analytics/realtime_user.json"))

    def country_stats(self, table: StatsTable) -> dict:
        """A country table (gdp, gdp-ppp, population or wealth), keyed by rank
        ("1", "2", ...). Each row has the base-year value and its yearly change;
        the ``now`` fields are placeholders that the site's pages compute live."""
        if table not in ("gdp", "gdp-ppp", "population", "wealth"):
            raise ValueError(f"unknown stats table {table!r}")
        return self._get_json(f"/data/stats/country/{table}.json")

    # -- tools ---------------------------------------------------------------------

    def ip(self) -> str:
        """The client's IP address as the server sees it. Needs no cookie ID."""
        return self._post_json("/tool/ip/ip.php")["ip"]

    def report_counter(self, plus: int = 0, minus: int = 0, reset: int = 0) -> None:
        """Reports presses of the counter tool (+1, -1 and reset) since the last
        report, as the counter page does every few seconds. The count itself is
        kept by the client; the server only adds up the presses."""
        self._post("/tool/counter/counter.php",
                   {"countPlusNew": int(plus), "countMinusNew": int(minus), "countResetNew": int(reset)})
