"""Offline tests: what the client sends, without a server."""
import json
import unittest
from unittest import mock

import requests

from utonpy import DEFAULT_USER_AGENT, ChangeFailed, Client, RejectedError, Vote, __version__


def fake_response(body: bytes = b"", cookies: dict | None = None) -> requests.Response:
    r = requests.Response()
    r.status_code = 200
    r._content = body
    for k, v in (cookies or {}).items():
        r.cookies.set(k, v)
    return r


class Construction(unittest.TestCase):
    def test_base_url_is_normalised(self):
        self.assertEqual(Client("http://localhost:8080/").base_url, "http://localhost:8080")

    def test_bad_base_urls_are_refused(self):
        for url in ["localhost:8080", "ftp://x", "http://x/idlevote/", ""]:
            with self.subTest(url=url):
                with self.assertRaises(ValueError):
                    Client(url)

    def test_default_headers_are_honest(self):
        c = Client("http://localhost:8080")
        self.assertEqual(c.headers["User-Agent"], f"utonpy/{__version__}")
        self.assertEqual(DEFAULT_USER_AGENT, f"utonpy/{__version__}")
        self.assertEqual(c.headers["Origin"], "http://localhost:8080")
        self.assertEqual(c.headers["Referer"], "http://localhost:8080/")
        self.assertFalse(any(k.lower().startswith("sec-") for k in c.headers))

    def test_headers_can_be_overridden_and_removed(self):
        c = Client("http://localhost:8080", headers={"User-Agent": "my-app/2", "Referer": None, "X-Extra": "1"})
        self.assertEqual(c.headers["User-Agent"], "my-app/2")
        self.assertNotIn("Referer", c.headers)
        self.assertEqual(c.headers["X-Extra"], "1")

    def test_repr_hides_most_of_the_cookie_id(self):
        self.assertNotIn("cs00AA00000000000ab", repr(Client("http://x", "cs00AA00000000000ab")))


class Requests(unittest.TestCase):
    def setUp(self):
        self.session = mock.create_autospec(requests.Session, instance=True)
        self.client = Client("http://localhost:8080", "cs00AA0000000000abc", session=self.session)

    def sent(self):
        args, kwargs = self.session.post.call_args
        return args[0], kwargs

    def test_vote_batch_payload(self):
        self.session.post.return_value = fake_response()
        self.client.vote("combovote", "country", "de", "dislike", count=2)
        url, kw = self.sent()
        self.assertEqual(url, "http://localhost:8080/combovote/combovote_unregistered.php")
        payload = json.loads(kw["files"]["voteNew"][1])
        self.assertEqual(payload, {
            "0": {"voteType": "dislike", "categoryId": "country", "itemId": "de"},
            "1": {"voteType": "dislike", "categoryId": "country", "itemId": "de"},
        })
        self.assertEqual(kw["cookies"], {"cookie_id": "cs00AA0000000000abc", "sign_up": "0", "sign_in": "0"})

    def test_empty_batch_sends_nothing(self):
        self.client.vote_batch("idlevote", [])
        self.session.post.assert_not_called()

    def test_bad_arguments(self):
        with self.assertRaises(ValueError):
            self.client.vote_batch("othervote", [Vote("a", "b")])
        with self.assertRaises(ValueError):
            self.client.vote("idlevote", "a", "b", "love")

    def test_heartbeat_fields_and_answer(self):
        self.session.post.return_value = fake_response(b'{"vote_life":12,"vote_combo":3}')
        status = self.client.heartbeat(clicks=4, seconds=8)
        _, kw = self.sent()
        self.assertEqual(kw["files"], {"clickNew": (None, "4"), "timeNewSec": (None, "8")})
        self.assertEqual((status.vote_life, status.vote_combo), (12, 3))

    def test_empty_answer_is_rejected(self):
        self.session.post.return_value = fake_response(b"")
        with self.assertRaises(RejectedError):
            self.client.heartbeat()

    def test_trailing_status_code_is_ignored(self):
        # The live server prints its status code after some answers, e.g. change_name.php.
        self.session.post.return_value = fake_response(b'{"change":"failed","error":"-1","time":61346}200')
        with self.assertRaises(ChangeFailed) as cm:
            self.client.change_name("New Name")
        self.assertEqual((cm.exception.code, cm.exception.wait_seconds), (-1, 61346))
        self.session.post.return_value = fake_response(b'{"name":"Bob"}200\n')
        self.assertEqual(self.client.name(), "Bob")

    def test_other_trailing_data_is_rejected(self):
        for body in [b'{"name":"Bob"}<br>', b'{"name":"Bob"}{"x":1}', b'<html>error</html>', b'{"name":']:
            with self.subTest(body=body):
                self.session.post.return_value = fake_response(body)
                with self.assertRaises(RejectedError):
                    self.client.name()

    def test_change_name_success(self):
        self.session.post.return_value = fake_response(b'{"change":"succeeded"}200')
        self.client.change_name("New Name")
        _, kw = self.sent()
        self.assertEqual(kw["files"], {"nameNew": (None, "New Name")})

    def test_ip(self):
        self.session.post.return_value = fake_response(b'{"ip":"203.0.113.7"}')
        self.assertEqual(self.client.ip(), "203.0.113.7")
        url, _ = self.sent()
        self.assertEqual(url, "http://localhost:8080/tool/ip/ip.php")

    def test_report_counter(self):
        self.session.post.return_value = fake_response(b"")
        self.client.report_counter(plus=5, minus=1)
        url, kw = self.sent()
        self.assertEqual(url, "http://localhost:8080/tool/counter/counter.php")
        self.assertEqual(kw["files"], {"countPlusNew": (None, "5"), "countMinusNew": (None, "1"),
                                       "countResetNew": (None, "0")})

    def test_data_files(self):
        r = fake_response(b'{"site":3,"app":1,"total":4}')
        self.session.get.return_value = r
        online = self.client.online_users()
        self.assertEqual((online.site, online.app, online.total), (3, 1, 4))
        self.assertEqual(self.session.get.call_args.args[0],
                         "http://localhost:8080/data/analytics/realtime_user.json")
        self.session.get.return_value = fake_response(b'{"user_site_total":9,"click_total":2}')
        site = self.client.site_analytics()
        self.assertEqual((site.user_site_total, site.click_total, site.page_view), (9, 2, 0))
        with self.assertRaises(ValueError):
            self.client.country_stats("gpd")

    def test_load_site_takes_assigned_cookie(self):
        self.client.cookie_id = None
        self.session.post.return_value = fake_response(cookies={"cookie_id": "cs11BB1111111111def"})
        self.assertEqual(self.client.load_site(), "cs11BB1111111111def")
        self.assertEqual(self.client.cookie_id, "cs11BB1111111111def")
        _, kw = self.sent()
        self.assertEqual(kw["cookies"], {})


if __name__ == "__main__":
    unittest.main()
