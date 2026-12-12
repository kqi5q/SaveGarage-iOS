"""Exercise the existing device approval flow without accounts or live requests."""
import io
import json
import ssl
import threading
import unittest
from email.message import Message
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError

import garlic


class Response(io.BytesIO):
    def __init__(self, status, data):
        super().__init__(json.dumps(data).encode())
        self.code, self.headers = status, Message()


class IOSSignInTransportTests(unittest.TestCase):
    def setUp(self):
        self.client = garlic.Garlic(proxy="")
        self.opener = Mock()
        self.addCleanup(patch.stopall)
        patch.object(garlic.sys, "platform", "ios").start()
        patch.object(self.client, "_ios_signin_opener", return_value=self.opener).start()
        self.curl = patch.object(self.client, "_curl", side_effect=AssertionError("iOS must not spawn curl")).start()

    def test_existing_device_flow_uses_https_and_waits_on_pending(self):
        self.opener.open.side_effect = [
            Response(201, {"device_code": "dc_" + "x" * 20, "user_code": "ABCD-EFGH",
                           "verification_uri": "https://garlicsaves.com/device", "expires_in": 600, "interval": 3}),
            Response(202, {"status": "authorization_pending"}),
        ]
        callback = Mock()
        stop = Mock(spec=threading.Event)
        stop.wait.side_effect = [False, True]
        stop.is_set.return_value = False
        with self.assertRaises(garlic.SignInError) as refused:
            self.client.sign_in(callback, stop)
        self.assertEqual(refused.exception.code, "cancelled")
        self.assertEqual(callback.call_args.args[0], "ABCD-EFGH")
        reqs = [c.args[0] for c in self.opener.open.call_args_list]
        self.assertEqual([r.full_url for r in reqs], ["https://garlicsaves.com/api/v1/device/code",
                                                        "https://garlicsaves.com/api/v1/device/token"])
        for request in reqs:
            self.assertEqual(request.get_method(), "POST")
            self.assertNotIn("Authorization", request.headers)
            self.assertNotIn("X-worker-key", request.headers)
        self.curl.assert_not_called()

    def test_http_rate_limit_survives_transport(self):
        headers = Message()
        headers["Retry-After"] = "17"
        self.opener.open.side_effect = HTTPError("https://garlicsaves.com", 429, "rate limit", headers,
                                                io.BytesIO(b'{"status":"slow_down"}'))
        status, response_headers, body = self.client._device("/api/v1/device/token", {"device_code": "example"})
        self.assertEqual((status, response_headers["retry-after"], body["status"]), (429, "17", "slow_down"))

    def test_html_service_refusal_is_reported_as_unavailable(self):
        headers = Message()
        headers["Content-Type"] = "text/html; charset=utf-8"
        self.opener.open.side_effect = HTTPError(
            "https://garlicsaves.com", 403, "forbidden", headers,
            io.BytesIO(b"<html>Service unavailable</html>"),
        )
        callback = Mock()
        with self.assertRaises(garlic.SignInError) as raised:
            self.client.sign_in(callback, threading.Event())
        self.assertEqual(raised.exception.code, "unavailable")
        callback.assert_not_called()
        self.opener.open.assert_called_once()
        self.curl.assert_not_called()

    def test_tls_failure_does_not_include_request_data(self):
        self.opener.open.side_effect = URLError(ssl.SSLCertVerificationError("sensitive diagnostic"))
        with self.assertRaises(garlic.SignInError) as raised:
            self.client._device("/api/v1/device/token", {"device_code": "private-code"})
        self.assertEqual(raised.exception.code, "unreachable")
        self.assertEqual(raised.exception.detail, "iOS HTTPS: Certificate verification failed.")
        self.curl.assert_not_called()

    def test_nonofficial_origin_is_not_contacted(self):
        self.client.server = "https://example.com"
        with self.assertRaises(garlic.SignInError):
            self.client._device("/api/v1/device/code", {"name": garlic.DEVICE_NAME})
        self.opener.open.assert_not_called()


if __name__ == "__main__":
    unittest.main()
