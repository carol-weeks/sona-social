"""Always Talking With Sona: sign in with Google, Facebook or Apple.

Always Talking With Sona
Copyright (C) 2026 Carol and Josh (jhdrummer3)
License: GNU Affero General Public License, version 3 (AGPL-3.0).

The person who runs the server registers the app with each company and
puts the keys in oauth.json in the data folder (see DEPLOY.md). A
provider without keys is simply not offered.

The flow is OAuth 2 "authorization code" with a one-time state (against
forged replies), PKCE where the company supports it, and a nonce in the
ID token. The code is exchanged here on the server, straight with the
company over HTTPS; as OpenID Connect allows for tokens received that
way, the ID token's issuer, audience, expiry and nonce are checked, and
its signature is not needed. Nothing but the company's account number
for the person and their name are kept; email addresses are not stored.
"""
import base64
import hashlib
import json
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request

NAMES = {"google": "Google", "facebook": "Facebook", "apple": "Apple"}

DEFAULTS = {
    "google": {
        "authorize_url": "https://accounts.google.com/o/oauth2/v2/auth",
        "token_url": "https://oauth2.googleapis.com/token",
        "issuer": ["https://accounts.google.com", "accounts.google.com"],
        "scope": "openid profile",
    },
    "apple": {
        "authorize_url": "https://appleid.apple.com/auth/authorize",
        "token_url": "https://appleid.apple.com/auth/token",
        "issuer": ["https://appleid.apple.com"],
        "scope": "name",
    },
    "facebook": {
        "authorize_url": "https://www.facebook.com/v21.0/dialog/oauth",
        "token_url": "https://graph.facebook.com/v21.0/oauth/access_token",
        "me_url": "https://graph.facebook.com/v21.0/me",
        "scope": "public_profile",
    },
}


class OAuthError(Exception):
    pass


def b64url(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def unb64url(text):
    text += "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text.encode())


def load_config(path):
    """{provider: settings} for the providers that have keys."""
    try:
        with open(path) as f:
            raw = json.load(f)
    except FileNotFoundError:
        return {}, ""
    except (OSError, ValueError) as e:
        raise SystemExit(f"{path} could not be read: {e}") from None
    public = (raw.get("public_url") or "").rstrip("/")
    out = {}
    for name in NAMES:
        conf = raw.get(name)
        if not isinstance(conf, dict) or not conf.get("client_id"):
            continue
        merged = dict(DEFAULTS[name])
        merged.update(conf)
        if name == "apple":
            if not all(conf.get(k) for k in ("team_id", "key_id",
                                              "private_key_file")):
                raise SystemExit("Apple needs client_id, team_id, key_id "
                                 "and private_key_file in " + path)
        elif not conf.get("client_secret"):
            raise SystemExit(f"{NAMES[name]} needs client_id and "
                             f"client_secret in {path}")
        out[name] = merged
    if out and not public:
        raise SystemExit(f"{path} needs public_url, the address people use, "
                         "like https://social.sonalinux.com")
    return out, public


def http_json(url, data=None, timeout=15):
    """GET (or POST a form) and read JSON back."""
    body = urllib.parse.urlencode(data).encode() if data is not None else None
    req = urllib.request.Request(url, data=body, headers={
        "Accept": "application/json", "User-Agent": "AlwaysTalkingWithSona"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            detail = json.loads(e.read())
        except ValueError:
            detail = {}
        raise OAuthError(detail.get("error_description")
                         or detail.get("error") or f"HTTP {e.code}") from None
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise OAuthError(f"could not reach the sign-in service: {e}") from None


def apple_client_secret(conf):
    """Apple wants a short-lived token signed with the developer's key."""
    try:
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.hazmat.primitives.asymmetric.utils import \
            decode_dss_signature
    except ImportError:
        raise OAuthError("Apple sign-in needs the Python cryptography "
                         "package on the server.") from None
    with open(conf["private_key_file"], "rb") as f:
        key = serialization.load_pem_private_key(f.read(), password=None)
    now = int(time.time())
    head = b64url(json.dumps({"alg": "ES256", "kid": conf["key_id"]})
                  .encode())
    body = b64url(json.dumps({"iss": conf["team_id"], "iat": now,
                              "exp": now + 600,
                              "aud": "https://appleid.apple.com",
                              "sub": conf["client_id"]}).encode())
    signed = f"{head}.{body}".encode()
    r, s = decode_dss_signature(key.sign(signed, ec.ECDSA(hashes.SHA256())))
    return f"{head}.{body}." + b64url(r.to_bytes(32, "big") +
                                      s.to_bytes(32, "big"))


class Flow:
    """Starting a sign-in, and finishing it when the company sends the
    person back."""

    def __init__(self, providers, public_url):
        self.providers = providers
        self.public = public_url

    def enabled(self):
        return [{"id": p, "name": NAMES[p]} for p in self.providers]

    def redirect_uri(self, provider):
        return f"{self.public}/auth/{provider}/callback"

    def start(self, provider):
        """(state, verifier, nonce, url to send the person to)."""
        conf = self.providers.get(provider)
        if not conf:
            raise OAuthError(f"Sign in with {NAMES.get(provider, provider)} "
                             "is not set up on this server.")
        state = secrets.token_urlsafe(24)
        verifier = secrets.token_urlsafe(48)
        nonce = secrets.token_urlsafe(16)
        params = {"client_id": conf["client_id"],
                  "redirect_uri": self.redirect_uri(provider),
                  "response_type": "code", "scope": conf["scope"],
                  "state": state}
        if provider in ("google", "apple"):
            params["nonce"] = nonce
            params["code_challenge"] = b64url(
                hashlib.sha256(verifier.encode()).digest())
            params["code_challenge_method"] = "S256"
        if provider == "apple":
            params["response_mode"] = "form_post"
        if provider == "google":
            params["prompt"] = "select_account"
        return state, verifier, nonce, \
            conf["authorize_url"] + "?" + urllib.parse.urlencode(params)

    def finish(self, provider, code, verifier, nonce, extra=None):
        """Exchange the code; returns (account number, name)."""
        conf = self.providers[provider]
        if not code:
            raise OAuthError("no code came back")
        if provider == "facebook":
            tok = http_json(conf["token_url"] + "?" + urllib.parse.urlencode({
                "client_id": conf["client_id"],
                "client_secret": conf["client_secret"],
                "redirect_uri": self.redirect_uri(provider), "code": code}))
            access = tok.get("access_token")
            if not access:
                raise OAuthError("Facebook did not send a token")
            me = http_json(conf["me_url"] + "?" + urllib.parse.urlencode({
                "fields": "id,name", "access_token": access}))
            if not me.get("id"):
                raise OAuthError("Facebook did not say who you are")
            return str(me["id"]), me.get("name") or ""
        secret = apple_client_secret(conf) if provider == "apple" \
            else conf["client_secret"]
        tok = http_json(conf["token_url"], {
            "grant_type": "authorization_code", "code": code,
            "redirect_uri": self.redirect_uri(provider),
            "client_id": conf["client_id"], "client_secret": secret,
            "code_verifier": verifier})
        claims = self.check_id_token(tok.get("id_token"), conf, nonce)
        name = claims.get("name") or ""
        if provider == "apple" and extra:
            # Apple sends the name only the first time, outside the token.
            try:
                n = json.loads(extra).get("name") or {}
                name = " ".join(x for x in (n.get("firstName"),
                                            n.get("lastName")) if x)
            except (ValueError, AttributeError):
                pass
        return str(claims["sub"]), name

    def check_id_token(self, token, conf, nonce):
        if not isinstance(token, str) or token.count(".") != 2:
            raise OAuthError("no ID token came back")
        try:
            claims = json.loads(unb64url(token.split(".")[1]))
        except ValueError:
            raise OAuthError("the ID token could not be read") from None
        aud = claims.get("aud")
        auds = aud if isinstance(aud, list) else [aud]
        if claims.get("iss") not in conf["issuer"]:
            raise OAuthError("the ID token is from someone else")
        if conf["client_id"] not in auds:
            raise OAuthError("the ID token is for another app")
        if not isinstance(claims.get("exp"), (int, float)) or \
                claims["exp"] < time.time() - 60:
            raise OAuthError("the ID token has expired")
        if claims.get("nonce") != nonce:
            raise OAuthError("the ID token does not match this sign-in")
        if not claims.get("sub"):
            raise OAuthError("the ID token does not say who you are")
        return claims


def page(title, text, link=None):
    """A small page for the browser window that came back from the
    company. Plain and readable by any screen reader."""
    esc = (lambda t: t.replace("&", "&amp;").replace("<", "&lt;")
           .replace(">", "&gt;").replace('"', "&quot;"))
    a = f'<p><a href="{esc(link)}">Go to Always Talking With Sona</a></p>' \
        if link else ""
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
            f'<meta name="viewport" content="width=device-width, '
            f'initial-scale=1"><title>{esc(title)}</title>'
            f'<link rel="stylesheet" href="/style.css"></head><body><main>'
            f'<h1>{esc(title)}</h1><p>{esc(text)}</p>{a}</main></body>'
            f'</html>').encode()


def new_ticket():
    return secrets.token_urlsafe(24)


def valid_poll_id(value):
    return isinstance(value, str) and 32 <= len(value) <= 128 and all(
        c.isalnum() or c in "-_" for c in value)


