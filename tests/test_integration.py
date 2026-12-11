"""Integration tests against a running IdleVote Community *test* server.

Skipped unless UTONPY_TEST_SERVER is set, e.g.:

    UTONPY_TEST_SERVER=http://localhost:8081 python -m unittest discover -s tests

The server must be the project's isolated test instance (docker-compose.test.yml),
which trusts the X-Test-Ip header. That lets every test act as a new visitor from
its own IP, so each one gets a fresh cookie ID. Never point this at a public server.
"""
import os
import random
import time
import unittest

from utonpy import ChangeFailed, Client, RejectedError, Vote

SERVER = os.environ.get("UTONPY_TEST_SERVER")


def new_player() -> Client:
    ip = "10.%d.%d.%d" % (random.randint(0, 255), random.randint(0, 255), random.randint(1, 254))
    c = Client(SERVER, headers={"X-Test-Ip": ip})
    assert c.load_site(), "the test server did not assign a cookie ID"
    return c


def avoid_life_tick():
    while 30 - int(time.time()) % 30 <= 3 or int(time.time()) % 30 == 0:
        time.sleep(0.5)


@unittest.skipUnless(SERVER, "set UTONPY_TEST_SERVER to a test server")
class AgainstTestServer(unittest.TestCase):

    def test_new_player(self):
        avoid_life_tick()
        c = new_player()
        self.assertRegex(c.cookie_id, r"^cs\d{2}[A-Z]{2}[0-9a-f]{13}$")
        status = c.heartbeat(seconds=1)
        self.assertEqual((status.vote_life, status.vote_combo), (10, 0))
        self.assertEqual(c.vote_status(), status)
        self.assertEqual(c.name(), "Unknown")

    def test_second_visit_from_same_ip_gets_no_id(self):
        first = new_player()
        second = Client(SERVER, headers={"X-Test-Ip": first.headers["X-Test-Ip"]})
        self.assertIsNone(second.load_site())
        with self.assertRaises(RejectedError):
            second.heartbeat()

    def test_combovote(self):
        avoid_life_tick()
        c = new_player()
        c.vote("combovote", "country", "de", count=3)
        c.vote_batch("combovote", [Vote("country", "fr", "dislike")])
        self.assertEqual(c.vote_status().vote_combo, 4)
        a = c.analytics()
        self.assertEqual((a.like_combovote, a.dislike_combovote), (3, 1))
        self.assertEqual((a.like_combopoint, a.dislike_combopoint), (6, 4))
        self.assertEqual(a.vote_life, 6)

    def test_idlevote(self):
        avoid_life_tick()
        c = new_player()
        c.vote("idlevote", "os", "linux", count=2)
        c.vote("idlevote", "os", "ios", "dislike")
        a = c.analytics()
        self.assertEqual((a.like_idlevote, a.dislike_idlevote, a.vote_life), (2, 1, 7))
        self.assertEqual(c.vote_status().vote_combo, 0)

    def test_change_name(self):
        c = new_player()
        name = "Py" + c.cookie_id[-8:]
        c.change_name(name)
        self.assertEqual(c.name(), name)
        with self.assertRaises(ChangeFailed) as e:
            c.change_name(name + "x")
        self.assertEqual(e.exception.code, -1)
        self.assertGreater(e.exception.wait_seconds, 0)

    def test_change_cookie_id(self):
        a, b = new_player(), new_player()
        with self.assertRaises(ChangeFailed) as e:
            b.change_cookie_id("short")
        self.assertEqual(e.exception.code, -1)
        self.assertEqual(b.change_cookie_id(a.cookie_id), "Unknown")
        self.assertEqual(b.cookie_id, a.cookie_id)

    def test_wrong_origin_is_rejected(self):
        c = new_player()
        c.headers["Origin"] = "https://example.invalid"
        with self.assertRaises(RejectedError):
            c.vote_status()

    def test_public_data(self):
        c = Client(SERVER)
        self.assertEqual(set(c.home_item("idlevote")), {"like_vote", "dislike_vote", "point_sum"})
        self.assertIn("country", c.top5("combovote", "sortasc_name"))
        self.assertIn("de", c.category("idlevote", "country", "sortasc_name"))
        self.assertIsInstance(c.leaderboard("combo"), dict)

    def test_site_analytics_and_online_users(self):
        before = Client(SERVER).site_analytics()
        c = new_player()
        c.heartbeat(clicks=2, seconds=1)
        online = c.online_users()
        self.assertEqual(online.total, online.site + online.app)
        # The snapshot is rebuilt once a minute, so only check it is consistent.
        self.assertGreaterEqual(c.site_analytics().user_site_total, before.user_site_total)

    def test_country_stats(self):
        c = Client(SERVER)
        for table in ("gdp", "gdp-ppp", "population", "wealth"):
            rows = c.country_stats(table)
            self.assertIn("country", rows["1"])

    def test_tools(self):
        ip = "10.%d.%d.%d" % (random.randint(0, 255), random.randint(0, 255), random.randint(1, 254))
        self.assertEqual(Client(SERVER, headers={"X-Test-Ip": ip}).ip(), ip)
        new_player().report_counter(plus=3, reset=1)


if __name__ == "__main__":
    unittest.main()
