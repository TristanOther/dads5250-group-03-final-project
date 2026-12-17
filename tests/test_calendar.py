"""Offline tests. All OAuth files are synthetic and confined to temporary folders."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from google.auth.exceptions import RefreshError
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from httplib2 import Response

from src import calendar_auth as auth
from src import calendar_client as client
from src import calendar_server as server

START = "2027-01-04T09:00:00-05:00"
END = "2027-01-04T18:00:00Z"


def interval(left, right):
    return {"start": f"2027-01-04T{left}:00:00+00:00",
            "end": f"2027-01-04T{right}:00:00+00:00"}


def response(**primary):
    return {"calendars": {"primary": primary}}


class FailureChecks:
    def assert_unknown(self, result, code):
        self.assertEqual(result["status"], "unknown")
        self.assertEqual(result["error"]["code"], code)
        self.assertNotIn("free", result)
        self.assertNotIn("busy", result)
        self.assertNotIn("PRIVATE", str(result))


class CalendarTests(FailureChecks, unittest.TestCase):
    def setUp(self):
        self.credentials = self.enterContext(patch.object(server, "get_credentials"))
        self.build = self.enterContext(patch.object(server, "build"))
        self.api = self.build.return_value.__enter__.return_value
        self.query = self.api.freebusy.return_value.query
        self.execute = self.query.return_value.execute

    def check(self, payload):
        self.execute.return_value = payload
        return server.get_calendar_availability(START, END)

    def test_primary_only_and_no_event_metadata(self):
        busy = dict(interval(15, 16), summary="PRIVATE", attendees=["PRIVATE"])
        data = self.check(response(busy=[busy]))
        self.query.assert_called_once_with(body={
            "timeMin": interval(14, 18)["start"], "timeMax": interval(14, 18)["end"],
            "timeZone": "UTC", "items": [{"id": "primary"}],
        })
        self.api.events.assert_not_called()
        self.assertEqual(data, {
            "status": "ok", "calendar": "primary", "timezone": "UTC",
            "range": interval(14, 18), "busy": [interval(15, 16)],
            "free": [interval(14, 15), interval(16, 18)],
        })

    def test_sort_clip_merge_and_full_calendar(self):
        data = self.check(response(busy=[
            interval(17, 20), interval(13, 16), interval(15, 17)
        ]))
        self.assertEqual(data["busy"], [interval(14, 18)])
        self.assertEqual(data["free"], [])

    def test_empty_success(self):
        self.assertEqual(self.check(response(busy=[]))["free"], [interval(14, 18)])

    def test_dst_offset_change(self):
        self.execute.return_value = response(busy=[])
        result = server.get_calendar_availability(
            "2027-03-14T01:30-05:00", "2027-03-14T03:30-04:00"
        )
        self.assertEqual(result["free"], [{
            "start": "2027-03-14T06:30:00+00:00", "end": "2027-03-14T07:30:00+00:00"
        }])

    def test_bad_ranges_before_auth(self):
        for start in (None, "", "2027-01-04", "2027-01-04T12:00", "2027-02-30T12:00Z",
                      "2027-01-04T12:00+01:65", END, "2027-01-04T14:00-05:00"):
            with self.subTest(start=start):
                self.assert_unknown(server.get_calendar_availability(start, END), "invalid_range")
        self.credentials.assert_not_called()
        self.build.assert_not_called()

    def test_partial_and_calendar_errors(self):
        for data in (response(errors=[{"reason": "PRIVATE"}], busy=[]),
                     dict(response(busy=[]), error="PRIVATE")):
            self.assert_unknown(self.check(data), "calendar_unavailable")

    def test_incomplete_responses_never_mean_free(self):
        for data in (None, {}, {"calendars": {}}, response(), response(busy=None),
                     response(busy={}), response(busy=[interval(15, 16), {}]),
                     response(busy=[interval(17, 15)]), response(busy=[None]),
                     response(busy=[{"start": "PRIVATE", "end": END}]),
                     dict(response(busy=[]), timeMax=START)):
            with self.subTest(data=data):
                self.assert_unknown(self.check(data), "invalid_response")

    def test_request_failures_are_sanitized(self):
        for error in (HttpError(Response({"status": "403"}), b"PRIVATE"), TimeoutError("PRIVATE")):
            self.execute.side_effect = error
            self.assert_unknown(self.check(None), "api_error")
        self.execute.side_effect = RefreshError("PRIVATE")
        self.assert_unknown(self.check(None), "authentication")


class AuthTests(FailureChecks, unittest.TestCase):
    def setUp(self):
        directory = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(auth, "DIRECTORY", directory))
        self.flow = self.enterContext(patch.object(auth.InstalledAppFlow, "from_client_config"))
        self.refresh = self.enterContext(patch.object(Credentials, "refresh"))
        self.build = self.enterContext(patch.object(server, "build"))
        self.config = directory / "credentials.json"
        self.token = directory / "token.json"
        self.desktop = {"installed": {"client_id": "test", "client_secret": "PRIVATE"}}
        self.config.write_text(json.dumps(self.desktop))
        self.data = dict(token="PRIVATE", refresh_token="PRIVATE", client_id="test",
                         client_secret="PRIVATE", scopes=auth.SCOPES, expiry="2099-01-01T00:00:00Z")

    def test_explicit_auth_and_cached_reuse(self):
        credentials = Credentials.from_authorized_user_info(self.data)
        self.flow.return_value.run_local_server.return_value = credentials
        auth.get_credentials(interactive=True)
        self.flow.assert_called_once_with(
            self.desktop, ["https://www.googleapis.com/auth/calendar.freebusy"]
        )
        self.assertTrue(self.token.is_file())
        self.assertTrue(auth.get_credentials().valid)
        self.flow.assert_called_once()
        self.refresh.assert_not_called()

    def test_google_client_only_posts_to_freebusy(self):
        self.token.write_text(json.dumps(self.data))
        self.build.side_effect = build
        reply = Response({"status": "200"}), json.dumps(response(busy=[])).encode()
        with patch("httplib2.Http.request", return_value=reply) as request:
            result = server.get_calendar_availability(START, END)
        self.assertEqual(result["status"], "ok", result)
        request.assert_called_once()
        args, kwargs = request.call_args
        self.assertEqual(args[0].partition("?")[0], "https://www.googleapis.com/calendar/v3/freeBusy")
        self.assertEqual(args[1], "POST")
        self.assertEqual(json.loads(kwargs["body"])["items"], [{"id": "primary"}])

    def test_expired_token_refresh_persisted(self):
        self.data["expiry"] = "2000-01-01T00:00:00Z"
        self.token.write_text(json.dumps(self.data))

        def refresh(credentials, request):
            credentials.token = "renewed"
            credentials.expiry = None

        with patch.object(auth.Credentials, "refresh", new=refresh):
            auth.get_credentials()
        self.assertEqual(json.loads(self.token.read_text())["token"], "renewed")
        self.flow.assert_not_called()

    def test_missing_invalid_or_overprivileged_token(self):
        for data in (None, "PRIVATE", json.dumps(dict(self.data, scopes=["other"])),
                     json.dumps(dict(self.data, client_id="other"))):
            if data:
                self.token.write_text(data)
            self.assert_unknown(server.get_calendar_availability(START, END), "authentication")
        self.config.unlink()
        result = server.get_calendar_availability(START, END)
        self.assert_unknown(result, "authentication")
        self.assertIn("credentials.json", result["error"]["message"])
        self.flow.assert_not_called()
        self.refresh.assert_not_called()
        self.build.assert_not_called()

    def test_refresh_failure_preserves_token(self):
        original = json.dumps(dict(self.data, expiry="2000-01-01T00:00:00Z"))
        self.token.write_text(original)
        self.refresh.side_effect = RefreshError("PRIVATE")
        self.assert_unknown(server.get_calendar_availability(START, END), "authentication")
        self.assertEqual(self.token.read_text(), original)
        self.flow.assert_not_called()
        self.build.assert_not_called()

    def test_consent_failure_redacted(self):
        self.flow.side_effect = RuntimeError("PRIVATE")
        with self.assertRaises(auth.AuthenticationError) as caught:
            auth.get_credentials(interactive=True)
        self.assertNotIn("PRIVATE", str(caught.exception))
        self.assertFalse(self.token.exists())


class MCPTests(FailureChecks, unittest.IsolatedAsyncioTestCase):
    async def test_offline_stdio_round_trip(self):
        # Patch inside the child process before the server starts accepting calls.
        script = """
from unittest.mock import MagicMock
from src import calendar_server as server
server.get_credentials = MagicMock()
server.build = MagicMock()
api = server.build.return_value.__enter__.return_value
api.freebusy.return_value.query.return_value.execute.return_value = %r
server.mcp.run(transport="stdio")
""" % response(busy=[interval(15, 16)])
        with patch.object(client._SERVER, "args", ["-c", script]):
            result = await client.get_calendar_availability(START, END)
        self.assertEqual(result["status"], "ok", result)
        self.assertEqual(result["busy"], [interval(15, 16)])
        self.assertEqual(result["free"], [interval(14, 15), interval(16, 18)])

    async def test_transport_failure(self):
        with patch.object(client, "stdio_client", side_effect=OSError("PRIVATE")):
            self.assert_unknown(await client.get_calendar_availability(START, END), "mcp_error")
