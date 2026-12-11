"""Small data classes for the API's responses and requests."""
from __future__ import annotations

from dataclasses import dataclass, fields
from typing import Literal

Game = Literal["idlevote", "combovote"]
VoteType = Literal["like", "dislike"]
Sort = Literal["sortdesc_pointsum", "sortdesc_likevote", "sortdesc_dislikevote", "sortasc_name"]
LeaderboardOrder = Literal[
    "like_idlevote", "dislike_idlevote", "combo", "like_combovote", "dislike_combovote",
    "like_combopoint", "dislike_combopoint", "total_combopoint", "sum_combopoint",
    "click", "time_min", "pv",
]
StatsTable = Literal["gdp", "gdp-ppp", "population", "wealth"]


@dataclass(frozen=True)
class Vote:
    """One vote in a batch."""
    category_id: str
    item_id: str
    vote_type: VoteType = "like"

    def to_wire(self) -> dict:
        return {"voteType": self.vote_type, "categoryId": self.category_id, "itemId": self.item_id}


@dataclass(frozen=True)
class VoteStatus:
    """Answer of the heartbeat and the vote life check."""
    vote_life: int
    vote_combo: int


@dataclass(frozen=True)
class Analytics:
    """A player's totals, as shown on the analytics page."""
    vote_life: int
    page_view: int
    click: int
    time_site_sec: int
    like_idlevote: int
    dislike_idlevote: int
    like_combovote: int
    dislike_combovote: int
    like_combopoint: int
    dislike_combopoint: int

    @classmethod
    def from_json(cls, data: dict) -> Analytics:
        return cls(**{f.name: int(data.get(f.name, 0)) for f in fields(cls)})


@dataclass(frozen=True)
class SiteAnalytics:
    """Totals over all players (``/data/analytics/last.json``, rebuilt once a minute).

    The ``*_total`` fields are all-time totals. The others count activity within
    the minute the snapshot was taken; servers build it at the start of a minute,
    so they are usually 0.
    """
    page_view: int
    page_view_total: int
    user_site_total: int
    session_site_total: int
    click: int
    click_total: int
    time_site_sec: int
    time_site_total_sec: int
    like_idlevote: int
    like_idlevote_total: int
    like_idlepoint_total: int
    dislike_idlevote: int
    dislike_idlevote_total: int
    dislike_idlepoint_total: int
    like_combovote: int
    like_combovote_total: int
    like_combopoint: int
    like_combopoint_total: int
    dislike_combovote: int
    dislike_combovote_total: int
    dislike_combopoint: int
    dislike_combopoint_total: int

    @classmethod
    def from_json(cls, data: dict) -> SiteAnalytics:
        return cls(**{f.name: int(data.get(f.name, 0)) for f in fields(cls)})


@dataclass(frozen=True)
class OnlineUsers:
    """Players online right now (``/data/analytics/realtime_user.json``, every 10 s)."""
    site: int
    app: int
    total: int

    @classmethod
    def from_json(cls, data: dict) -> OnlineUsers:
        return cls(int(data.get("site", 0)), int(data.get("app", 0)), int(data.get("total", 0)))
