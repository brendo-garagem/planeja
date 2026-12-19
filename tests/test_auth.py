import base64
import hashlib
import http.server
import json
import threading
import unittest
import urllib.parse
import urllib.request
from unittest import mock

from planeja import auth, config


def _jwt(claims: dict) -> str:
    body = base64.urlsafe_b64encode(json.dumps(claims).encode()).rstrip(b"=").decode()
    return f"x.{body}.y"


class PkceTest(unittest.TestCase):
    def test_challenge_is_sha256_of_verifier(self):
        verifier, challenge = auth.pkce_pair()
        self.assertGreaterEqual(len(verifier), 43)
        expected = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        self.assertEqual(challenge, expected)

    def test_authorize_url(self):
        url = auth.authorize_url("http://127.0.0.1:5555/callback", "abc", "st")
        parsed = urllib.parse.urlparse(url)
        q = dict(urllib.parse.parse_qsl(parsed.query))
        self.assertEqual(f"{parsed.scheme}://{parsed.netloc}{parsed.path}", config.GOOGLE_AUTH_URL)
        self.assertEqual(q["client_id"], config.GOOGLE_CLIENT_ID)
        self.assertEqual(q["redirect_uri"], "http://127.0.0.1:5555/callback")
        self.assertEqual(q["code_challenge_method"], "S256")
        self.assertEqual(q["state"], "st")
        self.assertEqual(q["scope"].split(), config.SCOPES)


class CallbackTest(unittest.TestCase):
    def _serve(self):
        server = http.server.HTTPServer(("127.0.0.1", 0), type("H", (auth._Callback,), {}))
        out = {}
        t = threading.Thread(target=lambda: out.update(auth.wait_for_code(server, timeout_s=5)))
        t.start()
        return server, out, t

    def test_receives_code(self):
        server, out, t = self._serve()
        port = server.server_address[1]
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/callback?code=XYZ&state=S") as r:
            self.assertEqual(r.status, 200)
        t.join(5)
        server.server_close()
        self.assertEqual((out.get("code"), out.get("state")), ("XYZ", "S"))

    def test_receives_error(self):
        server, out, t = self._serve()
        port = server.server_address[1]
        urllib.request.urlopen(f"http://127.0.0.1:{port}/callback?error=access_denied").read()
        t.join(5)
        server.server_close()
        self.assertNotIn("code", out)
        self.assertEqual(out.get("error"), "access_denied")


class SessionTest(unittest.TestCase):
    def test_firebase_sign_in_response(self):
        s = auth.session_from_firebase({"idToken": "i", "refreshToken": "r", "expiresIn": "3600",
                                        "email": "p@exemplo.com", "displayName": "Pessoa", "localId": "u1"})
        self.assertEqual((s.access_token, s.refresh_token, s.email, s.name, s.uid), ("i", "r", "p@exemplo.com", "Pessoa", "u1"))
        self.assertEqual(auth.Session.from_json(s.to_json()), s)

    def test_refresh_keeps_identity(self):
        prev = auth.Session("old", "r1", 0, "p@exemplo.com", "Pessoa", "u1")
        s = auth.session_from_refresh({"id_token": _jwt({}), "refresh_token": "r2", "expires_in": "3600", "user_id": "u1"}, prev)
        self.assertEqual((s.refresh_token, s.email, s.name, s.uid), ("r2", "p@exemplo.com", "Pessoa", "u1"))

    def test_exchange_goes_google_then_firebase(self):
        with mock.patch.object(auth, "_post_form", return_value={"id_token": "GID"}) as form, \
             mock.patch.object(auth, "_post_json", return_value={"idToken": "i", "refreshToken": "r"}) as js:
            auth.exchange_code("CODE", "VERIF", "http://127.0.0.1:1/callback")
        sent = form.call_args.args[1]
        self.assertEqual((sent["code"], sent["code_verifier"], sent["grant_type"]), ("CODE", "VERIF", "authorization_code"))
        body = js.call_args.args[1]
        self.assertIn("id_token=GID", body["postBody"])
        self.assertIn("providerId=google.com", body["postBody"])
        self.assertTrue(js.call_args.args[0].startswith(config.FIREBASE_SIGN_IN_URL))


if __name__ == "__main__":
    unittest.main()
