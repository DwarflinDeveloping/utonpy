"""Small testing script: one cookie ID, behaves like one open browser tab.

Loads the site once, then every ~8 s sends a heartbeat, reads vote life and
casts up to VOTES_PER_ROUND votes if there is life left. Stops after ROUNDS
rounds or on Ctrl+C.

Set SERVER and COOKIE_ID below, then run:  python simple_vote.py
Your cookie ID works like a password: don't commit it.
"""
import time

from utonpy import Client

SERVER = "https://www.utonish.com/"
COOKIE_ID = "cs00AA0000000000000"  # your cookie ID (see the site's Settings page)
GAME = "combovote"                 # or "idlevote"
CATEGORY_ID = "country"
ITEM_ID = "de"
VOTE_TYPE = "like"                 # "like" or "dislike"
VOTES_PER_ROUND = 3
ROUNDS = 5
HEARTBEAT_SEC = 8

client = Client(SERVER, COOKIE_ID)
client.load_site()
print("name:", client.name())

try:
    for round_no in range(1, ROUNDS + 1):
        before = client.heartbeat(seconds=HEARTBEAT_SEC)
        count = min(VOTES_PER_ROUND, before.vote_life)
        if count:
            client.vote(GAME, CATEGORY_ID, ITEM_ID, VOTE_TYPE, count)
        after = client.vote_status()
        print(f"round {round_no}: life {before.vote_life} -> {after.vote_life}, "
              f"combo {before.vote_combo} -> {after.vote_combo}, voted {count}")
        if round_no < ROUNDS:
            time.sleep(HEARTBEAT_SEC)
except KeyboardInterrupt:
    pass

print("analytics:", client.analytics())
