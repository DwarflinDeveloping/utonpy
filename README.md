# utonpy

An unofficial Python client for the IdleVote API, made for
IdleVote Community servers. It covers everything a player can do on the
site: heartbeats, vote life, IdleVote and ComboVote votes, analytics, names,
and the public JSON snapshots (top 5, categories, leaderboards).

utonpy is a community project. It is not made, endorsed or supported by
Utonish.

## Install

Requires Python 3.10+ and `requests`.

```bash
pip install git+https://github.com/DwarflinDeveloping/utonpy
```

## Quick start

```python
from utonpy import Client

client = Client("http://localhost:8080", "cs00AA0000000000000")

status = client.heartbeat()          # VoteStatus(vote_life=..., vote_combo=...)
client.vote("combovote", "country", "de", count=3)
print(client.vote_status())
print(client.analytics())
print(client.leaderboard("combo")["1"])
```

No cookie ID yet? Let the server assign one. Servers do this only on the first
visit from an IP address, just like a browser's first visit:

```python
client = Client("http://localhost:8080")
client.load_site()
print(client.cookie_id)
```

`simple_vote.py` is a small test script that behaves like one open browser
tab: a heartbeat every 8 seconds and a few votes while vote life lasts. Set
`SERVER` and `COOKIE_ID` at the top of the file, then run `python simple_vote.py`.
Your cookie ID works like a password, so don't commit it.

## API

| Method | What it does |
| --- | --- |
| `load_site(last_view=0)` | Reports a page view; returns the cookie ID if the server assigned one |
| `new_session()` | Starts a new visit |
| `heartbeat(clicks=0, seconds=0)` | Reports activity; returns `VoteStatus` |
| `vote_status()` | Current `VoteStatus` without reporting activity |
| `vote(game, category_id, item_id, vote_type="like", count=1)` | Casts votes for one item |
| `vote_batch(game, [Vote(...), ...])` | Casts mixed votes in one request |
| `analytics()` | The player's totals as `Analytics` |
| `name()`, `change_name(name)` | Display name |
| `change_cookie_id(cookie_id)` | Switches to another existing cookie ID |
| `home_item(game)`, `top5(game, sort)`, `category(game, category_id, sort)`, `leaderboard(order)` | Public snapshots, rebuilt once a minute |
| `site_analytics()` | Totals over all players as `SiteAnalytics` (rebuilt once a minute) |
| `online_users()` | Players online right now as `OnlineUsers` (rebuilt every 10 seconds) |
| `country_stats(table)` | Country table: `"gdp"`, `"gdp-ppp"`, `"population"` or `"wealth"` |
| `ip()` | Your IP address as the server sees it |
| `report_counter(plus=0, minus=0, reset=0)` | Reports presses of the counter tool |

`game` is `"idlevote"` or `"combovote"`.

## How the API behaves

- **Rejected requests get an empty `200`**, not an error status: a wrong
  `Origin`, an unknown cookie ID or invalid fields all look alike. Calls that
  expect an answer raise `RejectedError` then.
- **Some answers end with the HTTP status code** right after the JSON, such as
  `{"change":"failed","error":"-1","time":61346}200` from `change_name.php`.
  The client ignores a trailing number like that.
- **Vote batches always answer with an empty body**, counted or not. Check
  `vote_status()` afterwards.
- **Vote life** starts at 10, is capped at 60 and recovers by 1 at every :00
  and :30 of the clock. IdleVote and ComboVote share it; votes beyond it are
  not counted.
- **ComboVote:** each vote raises your combo by 1 and is worth the new combo
  value. IdleVote votes don't change the combo.
- `change_name` and `change_cookie_id` raise `ChangeFailed` with the server's
  error code (see their docstrings).

## Headers

By default the client identifies itself honestly: `User-Agent: utonpy/<version>`.
`Origin` and `Referer` are set to the server's own address, because the server
only answers requests that come from its pages. Applications can replace or
remove any header:

```python
Client(url, cookie_id, headers={"User-Agent": "my-tool/1.0 (contact@example.org)"})
Client(url, cookie_id, headers={"Referer": None})   # None removes a header
```

A custom `requests.Session` (for proxies, retries, adapters) can be passed as
`session=`.

## Development

```bash
python -m venv .venv && .venv/bin/pip install -e .
.venv/bin/python -m unittest discover -s tests
```

The integration tests need the IdleVote Community *test* server
(`docker-compose.test.yml`, port 8081) and are skipped otherwise:

```bash
UTONPY_TEST_SERVER=http://localhost:8081 .venv/bin/python -m unittest discover -s tests
```
