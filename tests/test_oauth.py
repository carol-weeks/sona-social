"""Tests for signing in with Google, Facebook or Apple, against a pretend
Google and a pretend Facebook that run here. Run: python3 tests/test_oauth.py

Always Talking With Sona. Copyright (C) 2026 Carol and Josh (jhdrummer3).
AGPL-3.0.
"""
import base64
import hashlib
import json
import os
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "server"))
import sona_oauth  # noqa: E402
import sona_social_server as srv  # noqa: E402

FAKE = {"codes": {}, "wrong_nonce": False, "who": ("g-111", "Grace Hopper")}


def b64(d):
    return base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=") \
        .decode()


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def reply(self, status, data=None, location=None):
        body = json.dumps(data or {}).encode()
        self.send_response(status)
        if location:
            self.send_header("Location", location)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = {k: v[-1] for k, v in urllib.parse.parse_qs(u.query).items()}
        if u.path in ("/google/authorize", "/facebook/authorize"):
            assert q["response_type"] == "code" and q["state"]
            code = "code-" + q["state"][:8]
            FAKE["codes"][code] = q
            self.reply(302, location=q["redirect_uri"] + "?" +
                       urllib.parse.urlencode({"code": code,
                                               "state": q["state"]}))
        elif u.path == "/facebook/token":
            sent = FAKE["codes"].pop(q.get("code"), None)
            if not sent or q.get("client_secret") != "fb-secret":
                return self.reply(400, {"error": "bad code"})
            self.reply(200, {"access_token": "fb-token"})
        elif u.path == "/facebook/me":
            assert q["access_token"] == "fb-token"
            self.reply(200, {"id": "fb-222", "name": "Frank Facebook"})
        else:
            self.reply(404)

    def do_POST(self):
        n = int(self.headers["Content-Length"])
        f = {k: v[-1] for k, v in urllib.parse.parse_qs(
            self.rfile.read(n).decode()).items()}
        if self.path != "/google/token":
            return self.reply(404)
        sent = FAKE["codes"].pop(f.get("code"), None)
        if not sent or f.get("client_secret") != "g-secret":
            return self.reply(400, {"error": "invalid_grant"})
        challenge = base64.urlsafe_b64encode(hashlib.sha256(
            f["code_verifier"].encode()).digest()).rstrip(b"=").decode()
        if challenge != sent["code_challenge"]:
            return self.reply(400, {"error": "bad PKCE"})
        sub, name = FAKE["who"]
        claims = {"iss": "https://accounts.google.com", "aud": "g-client",
                  "exp": time.time() + 600, "sub": sub, "name": name,
                  "nonce": "wrong" if FAKE["wrong_nonce"] else sent["nonce"]}
        self.reply(200, {"id_token": f"{b64({'alg': 'none'})}.{b64(claims)}."
                                     "sig", "access_token": "x"})


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


OPEN = urllib.request.build_opener(NoRedirect)


def get(url):
    """(status, Location) without following redirects."""
    try:
        r = OPEN.open(url, timeout=10)
        return r.status, r.headers.get("Location"), r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Location"), e.read()


def main():
    fake = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
    threading.Thread(target=fake.serve_forever, daemon=True).start()
    fb = f"http://127.0.0.1:{fake.server_address[1]}"
    tmp = tempfile.mkdtemp(prefix="sona-oauth-test-")
    store = srv.Store(os.path.join(tmp, "db"))
    httpd = srv.Server(("127.0.0.1", 0), store, quiet=True)
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    cfg = os.path.join(tmp, "oauth.json")
    with open(cfg, "w") as f:
        json.dump({"public_url": base,
                   "google": {"client_id": "g-client",
                              "client_secret": "g-secret",
                              "authorize_url": fb + "/google/authorize",
                              "token_url": fb + "/google/token"},
                   "facebook": {"client_id": "fb-client",
                                "client_secret": "fb-secret",
                                "authorize_url": fb + "/facebook/authorize",
                                "token_url": fb + "/facebook/token",
                                "me_url": fb + "/facebook/me"}}, f)
    httpd.oauth = sona_oauth.Flow(*sona_oauth.load_config(cfg))
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    def api(method, path, body=None, token=None, expect=200):
        req = urllib.request.Request(base + "/api/" + path, method=method,
                                     data=json.dumps(body).encode()
                                     if body is not None else None)
        req.add_header("Content-Type", "application/json")
        if token:
            req.add_header("Authorization", "Bearer " + token)
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                status, out = r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            status, out = e.code, json.loads(e.read())
        assert status == expect, (path, status, out)
        return out

    def sign_in(provider, app="web", poll=None, link=None):
        q = {"app": app}
        if poll:
            q["poll"] = poll
        if link:
            q["link"] = link
        st, loc, _ = get(f"{base}/auth/{provider}/start?" +
                         urllib.parse.urlencode(q))
        assert st == 302 and loc.startswith(fb), (st, loc)
        st, loc, _ = get(loc)                       # the company says yes
        assert st == 302 and loc.startswith(base + f"/auth/{provider}/"
                                                   "callback")
        return get(loc), loc

    info = api("GET", "info")
    assert [p["id"] for p in info["sign_in_with"]] == ["google", "facebook"]
    # 1. a new person signs in with Google on the web page
    (st, loc, _), callback = sign_in("google")
    assert st == 302 and loc.startswith("/#/oauth/"), (st, loc)
    me = api("POST", "auth/redeem", {"code": loc.split("/")[-1]})
    assert me["new"] and me["name"] == "Grace Hopper" and \
        me["username"] == "grace.hopper" and me["is_admin"], me
    assert api("GET", "me", token=me["token"])["name"] == "Grace Hopper"
    api("POST", "auth/redeem", {"code": loc.split("/")[-1]}, expect=400)
    st, _, body = get(callback)                       # replayed: refused
    assert st == 400 and b"expired" in body
    # 2. the same Google account again: the same person, not new
    (st, loc, _), _ = sign_in("google")
    again = api("POST", "auth/redeem", {"code": loc.split("/")[-1]})
    assert not again["new"] and again["username"] == "grace.hopper"
    # 3. a forged ID token (wrong nonce) is refused
    FAKE["wrong_nonce"] = True
    (st, loc, _), _ = sign_in("google")
    err = api("POST", "auth/redeem", {"code": loc.split("/")[-1]}, expect=400)
    assert "does not match" in err["error"], err
    FAKE["wrong_nonce"] = False
    # 4. the desktop app: it waits, then gets the sign-in
    poll = "p" * 40
    assert api("POST", "auth/poll", {"id": poll}) == {"waiting": True}
    (st, loc, body), _ = sign_in("google", app="desktop", poll=poll)
    assert st == 200 and b"You are signed in" in body
    got = api("POST", "auth/poll", {"id": poll})
    assert got["username"] == "grace.hopper" and got["token"]
    assert api("POST", "auth/poll", {"id": poll}) == {"waiting": True}
    st, _, _ = get(f"{base}/auth/google/start?app=desktop&poll=short")
    assert st == 400
    # 5. Facebook
    (st, loc, _), _ = sign_in("facebook")
    fbme = api("POST", "auth/redeem", {"code": loc.split("/")[-1]})
    assert fbme["new"] and fbme["name"] == "Frank Facebook"
    # 6. cancelled at the company
    st, loc, _ = get(f"{base}/auth/google/start?app=web")
    state = urllib.parse.parse_qs(urllib.parse.urlparse(loc).query)["state"][0]
    st, loc, _ = get(f"{base}/auth/google/callback?error=access_denied&"
                     f"state={state}")
    err = api("POST", "auth/redeem", {"code": loc.split("/")[-1]}, expect=400)
    assert "cancelled" in err["error"]
    # 7. a person with a password connects Google to the same account
    carol = api("POST", "signup", {"username": "carol", "name": "Carol",
                                   "password": "password1"})["token"]
    FAKE["who"] = ("g-333", "Carol Weeks")
    t = api("POST", "auth/link-ticket", {"provider": "google"}, carol)
    assert t["url"].startswith("/auth/google/start?app=web&link=")
    link = urllib.parse.parse_qs(urllib.parse.urlparse(t["url"]).query)["link"][0]
    (st, loc, _), _ = sign_in("google", link=link)
    assert loc == "/#/settings/linked-google", loc
    logins = api("GET", "me/logins", token=carol)
    assert [p["id"] for p in logins["linked"]] == ["google"] and \
        logins["has_password"]
    (st, loc, _), _ = sign_in("google")
    assert api("POST", "auth/redeem", {"code": loc.split("/")[-1]})[
        "username"] == "carol"
    # the ticket works once only
    st, _, _ = get(f"{base}/auth/google/start?app=web&link={link}")
    assert st == 400
    # 8. Grace's Google account cannot be taken over by Carol
    FAKE["who"] = ("g-111", "Grace Hopper")
    t = api("POST", "auth/link-ticket", {"provider": "google"}, carol)
    link = urllib.parse.parse_qs(urllib.parse.urlparse(t["url"]).query)["link"][0]
    (st, loc, _), _ = sign_in("google", link=link)
    err = api("POST", "auth/redeem", {"code": loc.split("/")[-1]}, expect=400)
    assert "already used" in err["error"]
    # 9. Grace has no password: her only sign-in cannot be removed
    api("DELETE", "me/logins/google", token=me["token"], expect=400)
    api("DELETE", "me/logins/google", token=carol)
    # 10. deleting an account
    api("DELETE", "me", {"password": "wrong"}, carol, expect=403)
    api("DELETE", "me", {"password": "password1"}, carol)
    api("GET", "me", token=carol, expect=401)
    api("DELETE", "me", {}, me["token"], expect=400)
    api("DELETE", "me", {"confirm": "DELETE"}, me["token"])
    api("GET", "me", token=again["token"], expect=401)
    # 11. without keys nothing is offered
    plain = srv.Server(("127.0.0.1", 0), store, quiet=True)
    assert plain.oauth.enabled() == []
    # 12. Apple's signed client secret (needs the cryptography package)
    try:
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.hazmat.primitives.asymmetric.utils import \
            encode_dss_signature
    except ImportError:
        print("(Apple check skipped: no cryptography package here)")
    else:
        key = ec.generate_private_key(ec.SECP256R1())
        pem = os.path.join(tmp, "apple.p8")
        with open(pem, "wb") as f:
            f.write(key.private_bytes(serialization.Encoding.PEM,
                                      serialization.PrivateFormat.PKCS8,
                                      serialization.NoEncryption()))
        jwt = sona_oauth.apple_client_secret({
            "client_id": "com.example.web", "team_id": "TEAM123456",
            "key_id": "KEY1234567", "private_key_file": pem})
        head, body, sig = jwt.split(".")
        raw = sona_oauth.unb64url(sig)
        key.public_key().verify(
            encode_dss_signature(int.from_bytes(raw[:32], "big"),
                                 int.from_bytes(raw[32:], "big")),
            f"{head}.{body}".encode(), ec.ECDSA(hashes.SHA256()))
        claims = json.loads(sona_oauth.unb64url(body))
        assert claims["iss"] == "TEAM123456" and claims["sub"] == \
            "com.example.web" and claims["aud"] == "https://appleid.apple.com"
        print("Apple key check passed")
    print("ALL SIGN-IN TESTS PASSED")


if __name__ == "__main__":
    main()
