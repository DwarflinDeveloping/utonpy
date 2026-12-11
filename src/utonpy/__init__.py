"""utonpy: an unofficial Python client for the IdleVote API."""

__version__ = "0.2.0"

from .client import DEFAULT_USER_AGENT, Client  # noqa: E402
from .errors import ChangeFailed, RejectedError, UtonpyError  # noqa: E402
from .models import Analytics, OnlineUsers, SiteAnalytics, Vote, VoteStatus  # noqa: E402

__all__ = [
    "Client", "DEFAULT_USER_AGENT", "Vote", "VoteStatus", "Analytics", "SiteAnalytics", "OnlineUsers",
    "UtonpyError", "RejectedError", "ChangeFailed", "__version__",
]
