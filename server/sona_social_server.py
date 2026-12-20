#!/usr/bin/env python3
"""Always Talking With Sona server: the shared home of Always Talking With Sona and Sona Messages.

Always Talking With Sona
Copyright (C) 2026 Carol and Josh (jhdrummer3)
License: GNU Affero General Public License, version 3 (AGPL-3.0).

One small program with no extra libraries: Python's own web server and
SQLite. It serves the web page (web/) and a JSON API that the web page and
the desktop apps use. Messages and notifications arrive at once through
"long polling" (/api/wait), so no extra connection type is needed.

Run:  sona-social-server --port 8470 --data ~/.local/share/sona-social-server
Then open http://127.0.0.1:8470/ in a browser.

The first account made on a new server is its administrator, who can see
reports and remove posts, comments and accounts.
"""
import argparse
import hashlib
import hmac
import json
import mimetypes
import os
import re
import secrets
import sqlite3
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlparse

sys.path.insert(0, os.path.dirname(os.path.realpath(__file__)))
import sona_games  # noqa: E402
import sona_oauth  # noqa: E402

VERSION = "1.3.0"
HERE = os.path.dirname(os.path.realpath(__file__))
WEB_DIRS = [os.path.join(HERE, "..", "web"),
            os.path.join(HERE, "..", "..", "share", "sona-social", "web")]

REACTIONS = ("like", "love", "laugh", "wow", "sad", "care")
USERNAME = re.compile(r"[a-z0-9_.]{3,30}")
MAX_POST = 5000
MAX_COMMENT = 2000
MAX_MESSAGE = 4000
MAX_NAME = 60
MAX_BIO = 500
MAX_DESCRIPTION = 1000
POST_KINDS = ("post", "music", "reel")
# Poke, blow a kiss, send a hug: (what the other person hears, the button
# to answer).
NUDGES = {"poke": ("poked you", "Poke back"),
          "kiss": ("blew you a kiss", "Blow a kiss back"),
          "hug": ("sent you a hug", "Hug back")}
# Uploads: the kinds allowed, how to recognise them, and the largest size.
AUDIO_LIMIT = 30 * 1024 * 1024
VIDEO_LIMIT = 100 * 1024 * 1024
MEDIA_TYPES = {"mp3": "audio/mpeg", "ogg": "audio/ogg", "opus": "audio/ogg",
               "wav": "audio/wav", "flac": "audio/flac", "m4a": "audio/mp4",
               "mp4": "video/mp4", "webm": "video/webm",
               "png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg",
               "webp": "image/webp", "gif": "image/gif"}
IMAGE_LIMIT = 5 * 1024 * 1024
PAGE_CATEGORIES = ("Club or group of friends", "Business or shop",
                   "Music or band", "Cause or charity", "School or class",
                   "Church or faith group", "Games", "Fan page", "Other")
MONTH_NAMES = ["January", "February", "March", "April", "May", "June",
               "July", "August", "September", "October", "November",
               "December"]
PAGE = 20
WAIT_SECONDS = 25
SESSION_DAYS = 90

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, name TEXT NOT NULL,
  pw_hash BLOB NOT NULL, pw_salt BLOB NOT NULL, bio TEXT NOT NULL DEFAULT '',
  hometown TEXT NOT NULL DEFAULT '', is_admin INTEGER NOT NULL DEFAULT 0,
  created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS sessions (
  token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS friendships (
  requester INTEGER NOT NULL, addressee INTEGER NOT NULL,
  status TEXT NOT NULL, created REAL NOT NULL,
  PRIMARY KEY (requester, addressee));
CREATE TABLE IF NOT EXISTS blocks (
  blocker INTEGER NOT NULL, blocked INTEGER NOT NULL,
  PRIMARY KEY (blocker, blocked));
CREATE TABLE IF NOT EXISTS groups (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, about TEXT NOT NULL DEFAULT '',
  owner INTEGER NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS group_members (
  group_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
  PRIMARY KEY (group_id, user_id));
CREATE TABLE IF NOT EXISTS posts (
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, group_id INTEGER,
  text TEXT NOT NULL, visibility TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS comments (
  id INTEGER PRIMARY KEY, post_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
  text TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS reactions (
  post_id INTEGER NOT NULL, user_id INTEGER NOT NULL, kind TEXT NOT NULL,
  PRIMARY KEY (post_id, user_id));
CREATE TABLE IF NOT EXISTS notifications (
  id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, text TEXT NOT NULL,
  link TEXT NOT NULL DEFAULT '', is_read INTEGER NOT NULL DEFAULT 0,
  created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS conversations (
  id INTEGER PRIMARY KEY, title TEXT NOT NULL DEFAULT '',
  is_group INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS conv_members (
  conv_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
  last_read INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (conv_id, user_id));
CREATE TABLE IF NOT EXISTS messages (
  id INTEGER PRIMARY KEY, conv_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
  text TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS reports (
  id INTEGER PRIMARY KEY, reporter INTEGER NOT NULL, kind TEXT NOT NULL,
  item_id INTEGER NOT NULL, reason TEXT NOT NULL, created REAL NOT NULL,
  done INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS nudges (
  id INTEGER PRIMARY KEY, sender INTEGER NOT NULL, receiver INTEGER NOT NULL,
  kind TEXT NOT NULL, created REAL NOT NULL,
  answered INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS media (
  name TEXT PRIMARY KEY, owner INTEGER NOT NULL, kind TEXT NOT NULL,
  size INTEGER NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS pages (
  id INTEGER PRIMARY KEY, name TEXT NOT NULL, category TEXT NOT NULL,
  about TEXT NOT NULL DEFAULT '', owner INTEGER NOT NULL,
  created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS page_followers (
  page_id INTEGER NOT NULL, user_id INTEGER NOT NULL,
  PRIMARY KEY (page_id, user_id));
CREATE TABLE IF NOT EXISTS made_games (
  id INTEGER PRIMARY KEY, owner INTEGER NOT NULL, kind TEXT NOT NULL,
  title TEXT NOT NULL, about TEXT NOT NULL DEFAULT '', data TEXT NOT NULL,
  visibility TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS game_sessions (
  id TEXT PRIMARY KEY, user_id INTEGER NOT NULL, game TEXT NOT NULL,
  state TEXT NOT NULL, scored INTEGER NOT NULL DEFAULT 0,
  updated REAL NOT NULL);
CREATE TABLE IF NOT EXISTS game_scores (
  user_id INTEGER NOT NULL, game TEXT NOT NULL, score INTEGER NOT NULL,
  total INTEGER, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS external_logins (
  provider TEXT NOT NULL, subject TEXT NOT NULL, user_id INTEGER NOT NULL,
  created REAL NOT NULL, PRIMARY KEY (provider, subject));
CREATE TABLE IF NOT EXISTS auth_states (
  state TEXT PRIMARY KEY, provider TEXT NOT NULL, verifier TEXT NOT NULL,
  nonce TEXT NOT NULL, app TEXT NOT NULL, poll TEXT NOT NULL DEFAULT '',
  link_user INTEGER, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS auth_results (
  id TEXT PRIMARY KEY, token TEXT NOT NULL DEFAULT '',
  user_id INTEGER, is_new INTEGER NOT NULL DEFAULT 0,
  error TEXT NOT NULL DEFAULT '', created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS link_tickets (
  ticket TEXT PRIMARY KEY, user_id INTEGER NOT NULL, created REAL NOT NULL);
CREATE INDEX IF NOT EXISTS posts_user ON posts(user_id, id);
CREATE INDEX IF NOT EXISTS posts_group ON posts(group_id, id);
CREATE INDEX IF NOT EXISTS comments_post ON comments(post_id, id);
CREATE INDEX IF NOT EXISTS messages_conv ON messages(conv_id, id);
CREATE INDEX IF NOT EXISTS notes_user ON notifications(user_id, id);
"""


class ApiError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status
        self.message = message


def hash_password(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2 ** 14, r=8, p=1,
                          dklen=32)


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def text_field(body, key, limit, required=True):
    value = body.get(key, "")
    if not isinstance(value, str):
        raise ApiError(400, f"{key} must be text.")
    value = value.strip()
    if required and not value:
        raise ApiError(400, f"Please write something in {key}.")
    if len(value) > limit:
        raise ApiError(400, f"{key} is too long. The most is {limit} letters.")
    return value


class Store:
    """The database, and the waiting room for long polling."""

    def __init__(self, path):
        self.path = path
        self.lock = threading.RLock()
        self.changed = threading.Condition(self.lock)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript(SCHEMA)
        self.add_columns()
        self.db.commit()
        self.login_tries = {}   # address -> [times]
        self.media_dir = os.path.join(os.path.dirname(os.path.abspath(path)),
                                      "media")
        os.makedirs(self.media_dir, mode=0o700, exist_ok=True)

    def add_columns(self):
        """Columns newer than version 1.0.0, added to an older database."""
        new = {"posts": [("kind", "TEXT NOT NULL DEFAULT 'post'"),
                         ("title", "TEXT NOT NULL DEFAULT ''"),
                         ("artist", "TEXT NOT NULL DEFAULT ''"),
                         ("description", "TEXT NOT NULL DEFAULT ''"),
                         ("media", "TEXT NOT NULL DEFAULT ''"),
                         ("link", "TEXT NOT NULL DEFAULT ''"),
                         ("shared_id", "INTEGER")],
               "notifications": [("kind", "TEXT NOT NULL DEFAULT ''")]}
        new["posts"] += [("page_id", "INTEGER"),
                         ("game", "TEXT NOT NULL DEFAULT ''")]
        new["users"] = [(c, "TEXT NOT NULL DEFAULT ''") for c in (
            "work", "school", "birthday", "interests", "website", "photo",
            "photo_alt")] + [("profile_done", "INTEGER NOT NULL DEFAULT 0")]
        for table, cols in new.items():
            have = {r[1] for r in self.db.execute(f"PRAGMA table_info({table})")}
            for name, decl in cols:
                if name not in have:
                    self.db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {decl}")
        self.db.execute("CREATE INDEX IF NOT EXISTS posts_kind ON posts(kind, id)")

    def q(self, sql, args=()):
        return self.db.execute(sql, args).fetchall()

    def one(self, sql, args=()):
        return self.db.execute(sql, args).fetchone()

    def run(self, sql, args=()):
        cur = self.db.execute(sql, args)
        return cur.lastrowid

    def commit(self):
        self.db.commit()
        self.changed.notify_all()

    # ---------- people ----------
    def user_by_name(self, username):
        row = self.one("SELECT * FROM users WHERE username=?",
                       ((username or "").lower(),))
        if not row:
            raise ApiError(404, "There is nobody with that user name.")
        return row

    def user_by_id(self, uid):
        return self.one("SELECT * FROM users WHERE id=?", (uid,))

    def person(self, row):
        return {"username": row["username"], "name": row["name"],
                "photo": f"/media/{row['photo']}" if row["photo"] else ""}

    def profile(self, row):
        """Everything a profile shows."""
        bday = ""
        if row["birthday"]:
            m, d = row["birthday"].split("-")
            bday = f"{MONTH_NAMES[int(m) - 1]} {int(d)}"
        return dict(self.person(row), bio=row["bio"], hometown=row["hometown"],
                    work=row["work"], school=row["school"],
                    birthday=row["birthday"], birthday_words=bday,
                    interests=row["interests"], website=row["website"],
                    photo_alt=row["photo_alt"],
                    profile_done=bool(row["profile_done"]))

    def is_friend(self, a, b):
        if a == b:
            return True
        return self.one(
            "SELECT 1 FROM friendships WHERE status='friends' AND "
            "((requester=? AND addressee=?) OR (requester=? AND addressee=?))",
            (a, b, b, a)) is not None

    def friend_ids(self, uid):
        return [r[0] for r in self.q(
            "SELECT CASE WHEN requester=? THEN addressee ELSE requester END "
            "FROM friendships WHERE status='friends' AND (requester=? OR "
            "addressee=?)", (uid, uid, uid))]

    def blocked_between(self, a, b):
        return self.one("SELECT 1 FROM blocks WHERE (blocker=? AND blocked=?) "
                        "OR (blocker=? AND blocked=?)", (a, b, b, a)) is not None

    def relation(self, me, other):
        if me == other:
            return "you"
        if self.one("SELECT 1 FROM blocks WHERE blocker=? AND blocked=?",
                    (me, other)):
            return "blocked"
        row = self.one("SELECT requester, status FROM friendships WHERE "
                       "(requester=? AND addressee=?) OR (requester=? AND "
                       "addressee=?)", (me, other, other, me))
        if not row:
            return "none"
        if row["status"] == "friends":
            return "friends"
        return "request sent" if row["requester"] == me else "request received"

    def notify(self, uid, text, link="", kind=""):
        self.run("INSERT INTO notifications (user_id, text, link, created, "
                 "kind) VALUES (?,?,?,?,?)",
                 (uid, text, link, time.time(), kind))

    # ---------- posts ----------
    def can_see_post(self, me, post):
        if self.blocked_between(me, post["user_id"]):
            return False
        if post["group_id"]:
            return self.one("SELECT 1 FROM group_members WHERE group_id=? AND "
                            "user_id=?", (post["group_id"], me)) is not None
        if post["visibility"] == "public" or post["page_id"]:
            return True
        return self.is_friend(me, post["user_id"])

    def post_json(self, me, post, depth=0):
        author = self.user_by_id(post["user_id"])
        counts = {k: 0 for k in REACTIONS}
        for r in self.q("SELECT kind, COUNT(*) n FROM reactions WHERE "
                        "post_id=? GROUP BY kind", (post["id"],)):
            counts[r["kind"]] = r["n"]
        mine = self.one("SELECT kind FROM reactions WHERE post_id=? AND "
                        "user_id=?", (post["id"], me))
        ncomments = self.one("SELECT COUNT(*) FROM comments WHERE post_id=?",
                             (post["id"],))[0]
        group = None
        if post["group_id"]:
            g = self.one("SELECT id, name FROM groups WHERE id=?",
                         (post["group_id"],))
            group = {"id": g["id"], "name": g["name"]} if g else None
        return {"id": post["id"], "author": self.person(author),
                "text": post["text"], "visibility": post["visibility"],
                "group": group, "created": post["created"],
                "reactions": counts, "my_reaction": mine["kind"] if mine else None,
                "comment_count": ncomments,
                "can_delete": post["user_id"] == me or self.is_admin(me),
                "kind": post["kind"], "title": post["title"],
                "artist": post["artist"], "description": post["description"],
                "media": f"/media/{post['media']}" if post["media"] else "",
                "media_type": MEDIA_TYPES.get(post["media"].rsplit(".", 1)[-1],
                                              "") if post["media"] else "",
                "link": post["link"],
                "shared": self.shared_json(me, post, depth),
                "share_count": self.one("SELECT COUNT(*) FROM posts WHERE "
                                        "shared_id=?", (post["id"],))[0],
                "can_share": self.can_share(me, post),
                "page": self.page_brief(post["page_id"]),
                "game": post["game"]}

    def page_brief(self, page_id):
        if not page_id:
            return None
        p = self.one("SELECT id, name FROM pages WHERE id=?", (page_id,))
        return {"id": p["id"], "name": p["name"]} if p else None

    def page_json(self, me, p):
        n = self.one("SELECT COUNT(*) FROM page_followers WHERE page_id=?",
                     (p["id"],))[0]
        following = self.one("SELECT 1 FROM page_followers WHERE page_id=? "
                             "AND user_id=?", (p["id"], me)) is not None
        return {"id": p["id"], "name": p["name"], "category": p["category"],
                "about": p["about"], "followers": n, "following": following,
                "is_owner": p["owner"] == me,
                "owner": self.person(self.user_by_id(p["owner"]))}

    # ---------- games ----------
    def find_game(self, me, key):
        """The game for a key: a built-in one, or one someone made that
        this person may see. Raises ApiError if there is none."""
        if key in sona_games.BUILT_IN:
            return sona_games.BUILT_IN[key], None
        if key.startswith("made-") and key[5:].isdigit():
            row = self.one("SELECT * FROM made_games WHERE id=?", (int(key[5:]),))
            if row and (row["visibility"] == "public" or
                        self.is_friend(me, row["owner"])) and \
                    not self.blocked_between(me, row["owner"]):
                return sona_games.made_game(row["id"], row["kind"],
                                            row["title"], row["about"],
                                            json.loads(row["data"])), row
        raise ApiError(404, "That game was not found.")

    def best(self, me, key):
        row = self.one("SELECT score, total FROM game_scores WHERE user_id=? "
                       "AND game=? ORDER BY CASE WHEN total IS NULL THEN 0 "
                       "ELSE 1 END, score DESC LIMIT 1", (me, key))
        if not row:
            return ""
        if key == "number":
            row = self.one("SELECT MIN(score) FROM game_scores WHERE "
                           "user_id=? AND game=?", (me, key))
            return f"Your best: {row[0]} tries"
        if row["total"]:
            return f"Your best: {row['score']} of {row['total']}"
        return f"Your best: {row['score']}"

    def shared_json(self, me, post, depth):
        if not post["shared_id"]:
            return None
        orig = self.one("SELECT * FROM posts WHERE id=?", (post["shared_id"],))
        if not orig or not self.can_see_post(me, orig) or depth > 0:
            return {"missing": True}
        return self.post_json(me, orig, depth + 1)

    def can_share(self, me, post):
        """Public posts can be shared by anyone; your own by you, except
        posts in groups, which stay in the group."""
        if post["group_id"]:
            return False
        return post["visibility"] == "public" or post["user_id"] == me

    def delete_post(self, pid):
        row = self.one("SELECT media FROM posts WHERE id=?", (pid,))
        for sql in ("DELETE FROM comments WHERE post_id=?",
                    "DELETE FROM reactions WHERE post_id=?",
                    "DELETE FROM posts WHERE id=?"):
            self.run(sql, (pid,))
        if row and row["media"]:
            self.run("DELETE FROM media WHERE name=?", (row["media"],))
            try:
                os.remove(os.path.join(self.media_dir, row["media"]))
            except OSError:
                pass

    def is_admin(self, uid):
        row = self.user_by_id(uid)
        return bool(row and row["is_admin"])

    def comments_json(self, me, post_id):
        out = []
        for c in self.q("SELECT * FROM comments WHERE post_id=? ORDER BY id",
                        (post_id,)):
            if self.blocked_between(me, c["user_id"]):
                continue
            out.append({"id": c["id"], "author": self.person(
                self.user_by_id(c["user_id"])), "text": c["text"],
                "created": c["created"],
                "can_delete": c["user_id"] == me or self.is_admin(me)})
        return out

    # ---------- messages ----------
    def member(self, conv_id, uid):
        if not self.one("SELECT 1 FROM conv_members WHERE conv_id=? AND "
                        "user_id=?", (conv_id, uid)):
            raise ApiError(404, "That conversation was not found.")

    def conv_json(self, me, conv):
        members = [self.person(self.user_by_id(r["user_id"])) for r in self.q(
            "SELECT user_id FROM conv_members WHERE conv_id=? ORDER BY user_id",
            (conv["id"],))]
        others = [m for m in members if m["username"] !=
                  self.user_by_id(me)["username"]]
        title = conv["title"] or ", ".join(m["name"] for m in others) or \
            "Just you"
        last = self.one("SELECT * FROM messages WHERE conv_id=? ORDER BY id "
                        "DESC LIMIT 1", (conv["id"],))
        read = self.one("SELECT last_read FROM conv_members WHERE conv_id=? "
                        "AND user_id=?", (conv["id"], me))[0]
        unread = self.one("SELECT COUNT(*) FROM messages WHERE conv_id=? AND "
                          "id>? AND user_id<>?", (conv["id"], read, me))[0]
        return {"id": conv["id"], "title": title,
                "is_group": bool(conv["is_group"]), "members": members,
                "unread": unread,
                "last": self.message_json(last) if last else None}

    def message_json(self, m):
        return {"id": m["id"], "conversation": m["conv_id"],
                "author": self.person(self.user_by_id(m["user_id"])),
                "text": m["text"], "created": m["created"]}


class Handler(BaseHTTPRequestHandler):
    server_version = "SonaSocial/" + VERSION
    protocol_version = "HTTP/1.1"

    @property
    def store(self):
        return self.server.store

    def log_message(self, fmt, *args):
        if not self.server.quiet:
            sys.stderr.write("%s - %s\n" % (self.address_string(), fmt % args))

    # ---------- plumbing ----------
    def send_json(self, status, data):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.common_headers()
        self.end_headers()
        self.wfile.write(body)

    def common_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self' data:; "
                         "style-src 'self'; script-src 'self'; "
                         "media-src 'self'; frame-ancestors 'none'")

    def body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > 64 * 1024:
            raise ApiError(413, "That is too much text at once.")
        if not length:
            return {}
        try:
            data = json.loads(self.rfile.read(length))
        except ValueError:
            raise ApiError(400, "The request was not understood.") from None
        if not isinstance(data, dict):
            raise ApiError(400, "The request was not understood.")
        return data

    def me(self):
        auth = self.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            raise ApiError(401, "Please sign in.")
        row = self.store.one(
            "SELECT user_id, created FROM sessions WHERE token_hash=?",
            (token_hash(auth[7:].strip()),))
        if not row or row["created"] < time.time() - SESSION_DAYS * 86400:
            raise ApiError(401, "Please sign in again.")
        return row["user_id"]

    def do_GET(self):
        self.route("GET")

    def do_POST(self):
        self.route("POST")

    def do_PUT(self):
        self.route("PUT")

    def do_DELETE(self):
        self.route("DELETE")

    def route(self, method):
        url = urlparse(self.path)
        path = url.path
        query = {k: v[-1] for k, v in parse_qs(url.query).items()}
        try:
            if path.startswith("/auth/"):
                self.auth_page(method, path, query)
                return
            if not path.startswith("/api/"):
                if method != "GET":
                    raise ApiError(405, "Not allowed.")
                if path.startswith("/media/"):
                    self.media_file(path[7:])
                else:
                    self.static(path)
                return
            parts = [unquote(p) for p in path[5:].strip("/").split("/")]
            if parts == ["media"] and method == "POST":
                self.upload(query)
                return
            if parts == ["wait"] and method == "GET":
                self.wait(query)
                return
            with self.store.lock:
                result = self.api(method, parts, query)
            self.send_json(200, result)
        except ApiError as e:
            self.send_json(e.status, {"error": e.message})
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:  # noqa: BLE001 - keep serving others
            print("error:", repr(e), file=sys.stderr)
            try:
                self.send_json(500, {"error": "Something went wrong on the "
                                              "server."})
            except OSError:
                pass

    def static(self, path):
        if path == "/":
            path = "/index.html"
        for base in WEB_DIRS:
            base = os.path.realpath(base)
            full = os.path.realpath(os.path.join(base, path.lstrip("/")))
            if full.startswith(base + os.sep) and os.path.isfile(full):
                with open(full, "rb") as f:
                    data = f.read()
                ctype = mimetypes.guess_type(full)[0] or "application/octet-stream"
                if ctype.startswith("text/") or ctype.endswith("javascript"):
                    ctype += "; charset=utf-8"
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.common_headers()
                self.end_headers()
                self.wfile.write(data)
                return
        raise ApiError(404, "Not found.")

    # ---------- uploads ----------
    def upload(self, query):
        """POST /api/media?type=audio|video&ext=mp3 with the file as the
        body. Returns {"media": name} to use in a new post."""
        with self.store.lock:
            me = self.me()
        kind = query.get("type")
        ext = (query.get("ext") or "").lower().lstrip(".")
        if kind not in ("audio", "video", "image") or ext not in MEDIA_TYPES \
                or not MEDIA_TYPES[ext].startswith(kind):
            raise ApiError(400, "Songs can be MP3, OGG, Opus, WAV, FLAC or "
                                "M4A. Reels can be MP4 or WebM. Pictures "
                                "can be PNG, JPEG, WebP or GIF.")
        length = int(self.headers.get("Content-Length") or 0)
        limit = {"audio": AUDIO_LIMIT, "video": VIDEO_LIMIT,
                 "image": IMAGE_LIMIT}[kind]
        if length <= 0:
            raise ApiError(400, "The file is empty.")
        if length > limit:
            raise ApiError(413, f"The file is too big. The most is "
                                f"{limit // (1024 * 1024)} MB.")
        name = secrets.token_urlsafe(18) + "." + ext
        full = os.path.join(self.store.media_dir, name)
        left = length
        with open(full + ".part", "wb") as f:
            first = b""
            while left > 0:
                chunk = self.rfile.read(min(left, 256 * 1024))
                if not chunk:
                    break
                if len(first) < 16:
                    first += chunk[:16]
                f.write(chunk)
                left -= len(chunk)
        if left > 0 or not looks_like(ext, first):
            os.remove(full + ".part")
            raise ApiError(400, "That file is not a song or video this app "
                                "can play." if left <= 0 else
                           "The upload stopped before the end.")
        os.replace(full + ".part", full)
        with self.store.lock:
            self.store.run("INSERT INTO media VALUES (?,?,?,?,?)",
                           (name, me, kind, length, time.time()))
            self.store.commit()
        self.send_json(200, {"media": name})

    def media_file(self, name):
        """Songs and reels. Their names are long and random, so only people
        who were shown a post know them (audio and video players cannot
        send the sign-in). Supports Range, for skipping."""
        if not re.fullmatch(r"[A-Za-z0-9_-]{20,40}\.[a-z0-9]{2,4}", name):
            raise ApiError(404, "Not found.")
        full = os.path.join(self.store.media_dir, name)
        try:
            size = os.path.getsize(full)
        except OSError:
            raise ApiError(404, "Not found.") from None
        start, end = 0, size - 1
        rng = self.headers.get("Range", "")
        m = re.fullmatch(r"bytes=(\d*)-(\d*)", rng.strip())
        partial = bool(m and (m.group(1) or m.group(2)))
        if partial:
            if m.group(1):
                start = int(m.group(1))
                if m.group(2):
                    end = min(int(m.group(2)), size - 1)
            else:
                start = max(0, size - int(m.group(2)))
            if start > end:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
        self.send_response(206 if partial else 200)
        self.send_header("Content-Type", MEDIA_TYPES.get(
            name.rsplit(".", 1)[-1], "application/octet-stream"))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if partial:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Cache-Control", "private, max-age=86400")
        self.common_headers()
        self.end_headers()
        with open(full, "rb") as f:
            f.seek(start)
            left = end - start + 1
            while left > 0:
                chunk = f.read(min(left, 256 * 1024))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)

    # ---------- long polling ----------
    def wait(self, query):
        """Return when there is a message or notification newer than the
        numbers given, or after WAIT_SECONDS with nothing."""
        with self.store.lock:
            me = self.me()
        try:
            after_m = int(query.get("after_message", 0))
            after_n = int(query.get("after_notification", 0))
        except ValueError:
            raise ApiError(400, "Bad numbers.") from None
        end = time.time() + WAIT_SECONDS
        with self.store.changed:
            while True:
                msgs = self.store.q(
                    "SELECT m.* FROM messages m JOIN conv_members c ON "
                    "c.conv_id=m.conv_id AND c.user_id=? WHERE m.id>? "
                    "ORDER BY m.id LIMIT 50", (me, after_m))
                notes = self.store.q(
                    "SELECT * FROM notifications WHERE user_id=? AND id>? "
                    "ORDER BY id LIMIT 50", (me, after_n))
                left = end - time.time()
                if msgs or notes or left <= 0:
                    result = {
                        "messages": [self.store.message_json(m) for m in msgs],
                        "notifications": [note_json(n) for n in notes],
                        "unread_notifications": self.store.one(
                            "SELECT COUNT(*) FROM notifications WHERE "
                            "user_id=? AND is_read=0", (me,))[0]}
                    break
                self.store.changed.wait(left)
        self.send_json(200, result)

    # ---------- the API ----------
    def api(self, method, parts, query):
        s = self.store
        head = parts[0]

        if head == "info" and method == "GET":
            return {"name": "Always Talking With Sona", "version": VERSION,
                    "reactions": list(REACTIONS),
                    "users": s.one("SELECT COUNT(*) FROM users")[0],
                    "sign_in_with": self.server.oauth.enabled()}

        if head == "auth" and parts[1:] in (["redeem"], ["poll"]) and \
                method == "POST":
            b = self.body()
            key = b.get("code") if parts[1] == "redeem" else b.get("id")
            if not isinstance(key, str) or not key:
                raise ApiError(400, "Which sign-in?")
            s.run("DELETE FROM auth_results WHERE created<?",
                  (time.time() - 600,))
            row = s.one("SELECT * FROM auth_results WHERE id=?", (key,))
            if not row:
                if parts[1] == "poll":
                    return {"waiting": True}
                raise ApiError(400, "That sign-in has expired. Try again.")
            s.run("DELETE FROM auth_results WHERE id=?", (key,))
            s.commit()
            if row["error"]:
                raise ApiError(400, row["error"])
            u = s.user_by_id(row["user_id"])
            return {"token": row["token"], "username": u["username"],
                    "name": u["name"], "is_admin": bool(u["is_admin"]),
                    "new": bool(row["is_new"])}

        if head == "signup" and method == "POST":
            b = self.body()
            username = text_field(b, "username", 30).lower()
            if not USERNAME.fullmatch(username):
                raise ApiError(400, "A user name has 3 to 30 small letters, "
                                    "numbers, dots or underscores.")
            name = text_field(b, "name", MAX_NAME)
            password = b.get("password", "")
            if not isinstance(password, str) or len(password) < 8:
                raise ApiError(400, "The password needs at least 8 letters.")
            if s.one("SELECT 1 FROM users WHERE username=?", (username,)):
                raise ApiError(409, "That user name is taken. Try another.")
            salt = secrets.token_bytes(16)
            first = s.one("SELECT COUNT(*) FROM users")[0] == 0
            uid = s.run("INSERT INTO users (username, name, pw_hash, pw_salt, "
                        "is_admin, created) VALUES (?,?,?,?,?,?)",
                        (username, name, hash_password(password, salt), salt,
                         1 if first else 0, time.time()))
            return self.new_session(uid)

        if head == "login" and method == "POST":
            b = self.body()
            self.check_login_rate()
            row = s.one("SELECT * FROM users WHERE username=?",
                        (str(b.get("username", "")).strip().lower(),))
            password = str(b.get("password", ""))
            if not row or not hmac.compare_digest(
                    row["pw_hash"], hash_password(password, row["pw_salt"])):
                raise ApiError(401, "The user name or password is wrong.")
            return self.new_session(row["id"])

        me = self.me()

        if head == "auth" and parts[1:] == ["link-ticket"] and method == "POST":
            b = self.body()
            provider = b.get("provider")
            self.body_app = b.get("app")
            if provider not in self.server.oauth.providers:
                raise ApiError(400, "That sign-in is not set up on this "
                                    "server.")
            ticket = sona_oauth.new_ticket()
            s.run("DELETE FROM link_tickets WHERE created<?",
                  (time.time() - 600,))
            s.run("INSERT INTO link_tickets VALUES (?,?,?)",
                  (ticket, me, time.time()))
            s.commit()
            app = "desktop" if self.body_app == "desktop" else "web"
            return {"url": f"/auth/{provider}/start?app={app}&link={ticket}"}

        if head == "me" and parts[1:] == ["logins"] and method == "GET":
            row = s.user_by_id(me)
            linked = [r["provider"] for r in s.q(
                "SELECT provider FROM external_logins WHERE user_id=?", (me,))]
            return {"linked": [{"id": p, "name": sona_oauth.NAMES[p]}
                               for p in linked if p in sona_oauth.NAMES],
                    "available": self.server.oauth.enabled(),
                    "has_password": bool(row["pw_salt"])}

        if head == "me" and len(parts) == 3 and parts[1] == "logins" and \
                method == "DELETE":
            row = s.user_by_id(me)
            n = s.one("SELECT COUNT(*) FROM external_logins WHERE user_id=?",
                      (me,))[0]
            if not row["pw_salt"] and n <= 1:
                raise ApiError(400, "This is the only way you sign in, so it "
                                    "cannot be removed.")
            s.run("DELETE FROM external_logins WHERE user_id=? AND provider=?",
                  (me, parts[2]))
            s.commit()
            return {"ok": True}

        if head == "me" and len(parts) == 1 and method == "DELETE":
            b = self.body()
            row = s.user_by_id(me)
            if row["pw_salt"]:
                if not hmac.compare_digest(row["pw_hash"], hash_password(
                        str(b.get("password", "")), row["pw_salt"])):
                    raise ApiError(403, "The password is wrong. Your account "
                                        "was not deleted.")
            elif b.get("confirm") != "DELETE":
                raise ApiError(400, "Type DELETE to confirm.")
            remove_user(s, me)
            s.commit()
            return {"ok": True}

        if head == "logout" and method == "POST":
            s.run("DELETE FROM sessions WHERE token_hash=?", (token_hash(
                self.headers["Authorization"][7:].strip()),))
            s.commit()
            return {"ok": True}

        if head == "me":
            if method == "PUT":
                self.save_profile(self.body(), me)
            row = s.user_by_id(me)
            return dict(s.profile(row), is_admin=bool(row["is_admin"]))

        if head == "users" and method == "GET" and len(parts) == 1:
            text = query.get("q", "").strip().lower()
            if not text:
                return {"users": []}
            like = "%" + text.replace("%", "").replace("_", r"\_") + "%"
            rows = s.q("SELECT * FROM users WHERE (username LIKE ? ESCAPE '\\' "
                       "OR lower(name) LIKE ? ESCAPE '\\') ORDER BY name "
                       "LIMIT 30", (like, like))
            return {"users": [dict(s.person(r), relation=s.relation(me, r["id"]))
                              for r in rows if not s.blocked_between(me, r["id"])
                              or s.relation(me, r["id"]) == "blocked"]}

        if head == "users" and len(parts) == 2 and method == "GET":
            row = s.user_by_name(parts[1])
            rel = s.relation(me, row["id"])
            if s.one("SELECT 1 FROM blocks WHERE blocker=? AND blocked=?",
                     (row["id"], me)):
                raise ApiError(404, "There is nobody with that user name.")
            posts = [] if rel == "blocked" else [
                s.post_json(me, p) for p in s.q(
                    "SELECT * FROM posts WHERE user_id=? AND group_id IS NULL "
                    "ORDER BY id DESC LIMIT ?", (row["id"], PAGE))
                if s.can_see_post(me, p)]
            return {"user": dict(s.profile(row),
                                 friends=len(s.friend_ids(row["id"])),
                                 relation=rel), "posts": posts}

        if head == "friends":
            if method == "GET" and len(parts) == 1:
                rows = s.q("SELECT * FROM friendships WHERE requester=? OR "
                           "addressee=?", (me, me))
                out = {"friends": [], "incoming": [], "outgoing": []}
                for r in rows:
                    other = r["addressee"] if r["requester"] == me else r["requester"]
                    p = s.person(s.user_by_id(other))
                    if r["status"] == "friends":
                        out["friends"].append(p)
                    elif r["requester"] == me:
                        out["outgoing"].append(p)
                    else:
                        out["incoming"].append(p)
                for k in out:
                    out[k].sort(key=lambda p: p["name"].lower())
                return out
            if method == "POST" and len(parts) == 3:
                other = s.user_by_name(parts[1])
                oid = other["id"]
                action = parts[2]
                rel = s.relation(me, oid)
                mine = s.user_by_id(me)
                if action == "request":
                    if oid == me:
                        raise ApiError(400, "You cannot add yourself.")
                    if s.blocked_between(me, oid):
                        raise ApiError(403, "You cannot add this person.")
                    if rel == "request received":
                        action = "accept"
                    elif rel == "none":
                        s.run("INSERT INTO friendships VALUES (?,?,?,?)",
                              (me, oid, "pending", time.time()))
                        s.notify(oid, f"{mine['name']} sent you a friend "
                                      "request.", f"#/profile/{mine['username']}")
                        s.commit()
                        return {"relation": "request sent"}
                    else:
                        return {"relation": rel}
                if action == "accept":
                    if rel != "request received":
                        raise ApiError(400, "There is no friend request to "
                                            "accept.")
                    s.run("UPDATE friendships SET status='friends' WHERE "
                          "requester=? AND addressee=?", (oid, me))
                    s.notify(oid, f"{mine['name']} accepted your friend "
                                  "request.", f"#/profile/{mine['username']}")
                    s.commit()
                    return {"relation": "friends"}
                if action == "remove":
                    s.run("DELETE FROM friendships WHERE (requester=? AND "
                          "addressee=?) OR (requester=? AND addressee=?)",
                          (me, oid, oid, me))
                    s.commit()
                    return {"relation": "none"}
            raise ApiError(404, "Not found.")

        if head == "block" and len(parts) == 2:
            other = s.user_by_name(parts[1])
            if method == "POST":
                if other["id"] == me:
                    raise ApiError(400, "You cannot block yourself.")
                s.run("INSERT OR IGNORE INTO blocks VALUES (?,?)",
                      (me, other["id"]))
                s.run("DELETE FROM friendships WHERE (requester=? AND "
                      "addressee=?) OR (requester=? AND addressee=?)",
                      (me, other["id"], other["id"], me))
                s.commit()
                return {"relation": "blocked"}
            if method == "DELETE":
                s.run("DELETE FROM blocks WHERE blocker=? AND blocked=?",
                      (me, other["id"]))
                s.commit()
                return {"relation": "none"}

        if head == "feed" and method == "GET":
            before = int(query.get("before") or 2 ** 62)
            ids = s.friend_ids(me) + [me]
            marks = ",".join("?" * len(ids))
            rows = s.q(
                f"SELECT * FROM posts WHERE id<? AND ((group_id IS NULL AND "
                f"user_id IN ({marks})) OR group_id IN (SELECT group_id FROM "
                f"group_members WHERE user_id=?) OR page_id IN (SELECT "
                f"page_id FROM page_followers WHERE user_id=?)) ORDER BY id "
                f"DESC LIMIT ?", (before, *ids, me, me, PAGE))
            return {"posts": [s.post_json(me, p) for p in rows
                              if s.can_see_post(me, p)]}

        if head == "posts":
            if method == "POST" and len(parts) == 1:
                b = self.body()
                kind = b.get("kind", "post")
                if kind not in POST_KINDS:
                    raise ApiError(400, "A post, a song or a reel.")
                extra = self.post_extras(kind, b, me)
                text = text_field(b, "text", MAX_POST, required=kind == "post")
                vis = b.get("visibility", "friends")
                if vis not in ("friends", "public"):
                    raise ApiError(400, "Visibility is friends or public.")
                gid = b.get("group")
                if gid is not None:
                    if not isinstance(gid, int):
                        raise ApiError(400, "Which group?")
                    if not s.one("SELECT 1 FROM group_members WHERE group_id=? "
                                 "AND user_id=?", (gid, me)):
                        raise ApiError(403, "Join the group to post in it.")
                    vis = "group"
                page = b.get("page")
                if page is not None:
                    if gid is not None or not isinstance(page, int) or \
                            not s.one("SELECT 1 FROM pages WHERE id=? AND "
                                      "owner=?", (page, me)):
                        raise ApiError(403, "Only the page's owner can post "
                                            "on it.")
                    vis = "public"
                pid = s.run("INSERT INTO posts (user_id, group_id, text, "
                            "visibility, created, kind, title, artist, "
                            "description, media, link) VALUES "
                            "(?,?,?,?,?,?,?,?,?,?,?)",
                            (me, gid, text, vis, time.time(), kind,
                             extra["title"], extra["artist"],
                             extra["description"], extra["media"],
                             extra["link"]))
                if page is not None:
                    s.run("UPDATE posts SET page_id=? WHERE id=?", (page, pid))
                s.commit()
                return s.post_json(me, s.one("SELECT * FROM posts WHERE id=?",
                                             (pid,)))
            if len(parts) >= 2:
                post = s.one("SELECT * FROM posts WHERE id=?", (parts[1],))
                if not post or not s.can_see_post(me, post):
                    raise ApiError(404, "That post was not found.")
                pid = post["id"]
                if len(parts) == 2 and method == "GET":
                    return dict(s.post_json(me, post),
                                comments=s.comments_json(me, pid))
                if len(parts) == 2 and method == "DELETE":
                    if post["user_id"] != me and not s.is_admin(me):
                        raise ApiError(403, "Only the author can delete it.")
                    s.delete_post(pid)
                    s.commit()
                    return {"ok": True}
                if parts[2:] == ["share"] and method == "POST":
                    if post["shared_id"]:      # share the original
                        orig = s.one("SELECT * FROM posts WHERE id=?",
                                     (post["shared_id"],))
                        if not orig or not s.can_see_post(me, orig):
                            raise ApiError(404, "The original post is gone.")
                        post = orig
                    if not s.can_share(me, post):
                        raise ApiError(403, "Only posts for everyone can be "
                                            "shared.")
                    b = self.body()
                    text = text_field(b, "text", MAX_POST, required=False)
                    vis = b.get("visibility", "friends")
                    if vis not in ("friends", "public"):
                        raise ApiError(400, "Visibility is friends or public.")
                    new = s.run("INSERT INTO posts (user_id, text, visibility, "
                                "created, kind, shared_id) VALUES "
                                "(?,?,?,?,'post',?)",
                                (me, text, vis, time.time(), post["id"]))
                    if post["user_id"] != me:
                        s.notify(post["user_id"], f"{s.user_by_id(me)['name']}"
                                 " shared your post.", f"#/post/{new}")
                    s.commit()
                    return s.post_json(me, s.one("SELECT * FROM posts WHERE "
                                                 "id=?", (new,)))
                if parts[2:] == ["react"] and method == "POST":
                    kind = self.body().get("kind")
                    if kind is None:
                        s.run("DELETE FROM reactions WHERE post_id=? AND "
                              "user_id=?", (pid, me))
                    elif kind in REACTIONS:
                        new = not s.one("SELECT 1 FROM reactions WHERE "
                                        "post_id=? AND user_id=?", (pid, me))
                        s.run("INSERT OR REPLACE INTO reactions VALUES (?,?,?)",
                              (pid, me, kind))
                        if new and post["user_id"] != me:
                            s.notify(post["user_id"],
                                     f"{s.user_by_id(me)['name']} reacted "
                                     f"with {kind} to your post.",
                                     f"#/post/{pid}")
                    else:
                        raise ApiError(400, "Unknown reaction.")
                    s.commit()
                    return s.post_json(me, post)
                if parts[2:] == ["comments"] and method == "POST":
                    text = text_field(self.body(), "text", MAX_COMMENT)
                    s.run("INSERT INTO comments (post_id, user_id, text, "
                          "created) VALUES (?,?,?,?)",
                          (pid, me, text, time.time()))
                    name = s.user_by_id(me)["name"]
                    told = {me}
                    if post["user_id"] not in told:
                        s.notify(post["user_id"], f"{name} commented on your "
                                 "post.", f"#/post/{pid}")
                        told.add(post["user_id"])
                    for r in s.q("SELECT DISTINCT user_id FROM comments WHERE "
                                 "post_id=?", (pid,)):
                        if r[0] not in told:
                            s.notify(r[0], f"{name} also commented on a post "
                                     "you commented on.", f"#/post/{pid}")
                            told.add(r[0])
                    s.commit()
                    return dict(s.post_json(me, post),
                                comments=s.comments_json(me, pid))
            raise ApiError(404, "Not found.")

        if head in ("music", "reels") and method == "GET" and len(parts) == 1:
            kind = "music" if head == "music" else "reel"
            before = int(query.get("before") or 2 ** 62)
            ids = s.friend_ids(me) + [me]
            marks = ",".join("?" * len(ids))
            rows = s.q(
                f"SELECT * FROM posts WHERE kind=? AND id<? AND group_id IS "
                f"NULL AND (visibility='public' OR user_id IN ({marks})) "
                f"ORDER BY id DESC LIMIT ?", (kind, before, *ids, PAGE))
            return {"posts": [s.post_json(me, p) for p in rows
                              if s.can_see_post(me, p)]}

        if head == "pages":
            if method == "GET" and len(parts) == 1:
                rows = s.q("SELECT p.* FROM pages p ORDER BY EXISTS(SELECT 1 "
                           "FROM page_followers f WHERE f.page_id=p.id AND "
                           "f.user_id=?) DESC, lower(p.name)", (me,))
                return {"pages": [s.page_json(me, p) for p in rows
                                  if not s.blocked_between(me, p["owner"])],
                        "categories": list(PAGE_CATEGORIES)}
            if method == "POST" and len(parts) == 1:
                b = self.body()
                name = text_field(b, "name", MAX_NAME)
                cat = b.get("category")
                if cat not in PAGE_CATEGORIES:
                    raise ApiError(400, "Choose what kind of page it is.")
                about = text_field(b, "about", MAX_BIO, required=False)
                pid = s.run("INSERT INTO pages (name, category, about, owner, "
                            "created) VALUES (?,?,?,?,?)",
                            (name, cat, about, me, time.time()))
                s.run("INSERT INTO page_followers VALUES (?,?)", (pid, me))
                s.commit()
                return s.page_json(me, s.one("SELECT * FROM pages WHERE id=?",
                                             (pid,)))
            if len(parts) >= 2:
                pg = s.one("SELECT * FROM pages WHERE id=?", (parts[1],))
                if not pg or s.blocked_between(me, pg["owner"]):
                    raise ApiError(404, "That page was not found.")
                if len(parts) == 2 and method == "GET":
                    before = int(query.get("before") or 2 ** 62)
                    posts = [s.post_json(me, p) for p in s.q(
                        "SELECT * FROM posts WHERE page_id=? AND id<? ORDER "
                        "BY id DESC LIMIT ?", (pg["id"], before, PAGE))]
                    return {"page": s.page_json(me, pg), "posts": posts}
                if len(parts) == 2 and method == "PUT":
                    if pg["owner"] != me:
                        raise ApiError(403, "Only the page's owner can change "
                                            "it.")
                    b = self.body()
                    s.run("UPDATE pages SET about=? WHERE id=?",
                          (text_field(b, "about", MAX_BIO, required=False),
                           pg["id"]))
                    s.commit()
                    return s.page_json(me, s.one("SELECT * FROM pages WHERE "
                                                 "id=?", (pg["id"],)))
                if len(parts) == 2 and method == "DELETE":
                    if pg["owner"] != me and not s.is_admin(me):
                        raise ApiError(403, "Only the page's owner can delete "
                                            "it.")
                    for r in s.q("SELECT id FROM posts WHERE page_id=?",
                                 (pg["id"],)):
                        s.delete_post(r["id"])
                    s.run("DELETE FROM page_followers WHERE page_id=?",
                          (pg["id"],))
                    s.run("DELETE FROM pages WHERE id=?", (pg["id"],))
                    s.commit()
                    return {"ok": True}
                if parts[2:] in (["follow"], ["unfollow"]) and method == "POST":
                    if parts[2] == "follow":
                        s.run("INSERT OR IGNORE INTO page_followers VALUES "
                              "(?,?)", (pg["id"], me))
                    else:
                        s.run("DELETE FROM page_followers WHERE page_id=? AND "
                              "user_id=?", (pg["id"], me))
                    s.commit()
                    return s.page_json(me, pg)
            raise ApiError(404, "Not found.")

        if head == "games":
            return self.games_api(method, parts, me)

        if head == "nudges":
            if method == "GET" and len(parts) == 1:
                def nj(r, who):
                    return {"id": r["id"], "kind": r["kind"],
                            "person": s.person(s.user_by_id(r[who])),
                            "words": NUDGES[r["kind"]][0],
                            "answer": NUDGES[r["kind"]][1],
                            "created": r["created"]}
                got = [nj(r, "sender") for r in s.q(
                    "SELECT * FROM nudges WHERE receiver=? AND answered=0 "
                    "ORDER BY id DESC", (me,))
                    if not s.blocked_between(me, r["sender"])]
                sent = [nj(r, "receiver") for r in s.q(
                    "SELECT * FROM nudges WHERE sender=? AND answered=0 "
                    "ORDER BY id DESC", (me,))]
                return {"received": got, "sent": sent,
                        "kinds": {k: {"words": v[0], "answer": v[1]}
                                  for k, v in NUDGES.items()}}
            if method == "POST" and len(parts) == 1:
                b = self.body()
                kind = b.get("kind")
                if kind not in NUDGES:
                    raise ApiError(400, "Poke, kiss or hug.")
                other = s.user_by_name(str(b.get("username", "")))
                if other["id"] == me:
                    raise ApiError(400, "You cannot do that to yourself.")
                if not s.is_friend(me, other["id"]) or \
                        s.blocked_between(me, other["id"]):
                    raise ApiError(403, "You can only do this with friends.")
                if s.one("SELECT 1 FROM nudges WHERE sender=? AND receiver=? "
                         "AND kind=? AND answered=0", (me, other["id"], kind)):
                    raise ApiError(409, f"{other['name']} has not answered "
                                        "your last one yet.")
                # Answering one they sent you.
                s.run("UPDATE nudges SET answered=1 WHERE sender=? AND "
                      "receiver=? AND kind=?", (other["id"], me, kind))
                s.run("INSERT INTO nudges (sender, receiver, kind, created) "
                      "VALUES (?,?,?,?)", (me, other["id"], kind, time.time()))
                s.notify(other["id"], f"{s.user_by_id(me)['name']} "
                         f"{NUDGES[kind][0]}.", "#/pokes", "nudge-" + kind)
                s.commit()
                return {"ok": True}
            if method == "POST" and len(parts) == 3 and parts[2] == "dismiss":
                s.run("UPDATE nudges SET answered=1 WHERE id=? AND receiver=?",
                      (parts[1], me))
                s.commit()
                return {"ok": True}
            raise ApiError(404, "Not found.")

        if head == "comments" and len(parts) == 2 and method == "DELETE":
            c = s.one("SELECT * FROM comments WHERE id=?", (parts[1],))
            if not c:
                raise ApiError(404, "That comment was not found.")
            post = s.one("SELECT * FROM posts WHERE id=?", (c["post_id"],))
            if c["user_id"] != me and post["user_id"] != me and \
                    not s.is_admin(me):
                raise ApiError(403, "You cannot delete this comment.")
            s.run("DELETE FROM comments WHERE id=?", (c["id"],))
            s.commit()
            return {"ok": True}

        if head == "groups":
            if method == "GET" and len(parts) == 1:
                rows = s.q("SELECT g.*, (SELECT COUNT(*) FROM group_members m "
                           "WHERE m.group_id=g.id) members, EXISTS(SELECT 1 "
                           "FROM group_members m WHERE m.group_id=g.id AND "
                           "m.user_id=?) joined FROM groups g ORDER BY "
                           "joined DESC, lower(name)", (me,))
                return {"groups": [group_json(r) for r in rows]}
            if method == "POST" and len(parts) == 1:
                b = self.body()
                name = text_field(b, "name", MAX_NAME)
                about = text_field(b, "about", MAX_BIO, required=False)
                gid = s.run("INSERT INTO groups (name, about, owner, created) "
                            "VALUES (?,?,?,?)", (name, about, me, time.time()))
                s.run("INSERT INTO group_members VALUES (?,?)", (gid, me))
                s.commit()
                return {"id": gid}
            if len(parts) >= 2:
                g = s.one("SELECT g.*, (SELECT COUNT(*) FROM group_members m "
                          "WHERE m.group_id=g.id) members, EXISTS(SELECT 1 FROM "
                          "group_members m WHERE m.group_id=g.id AND "
                          "m.user_id=?) joined FROM groups g WHERE id=?",
                          (me, parts[1]))
                if not g:
                    raise ApiError(404, "That group was not found.")
                if len(parts) == 2 and method == "GET":
                    posts = [s.post_json(me, p) for p in s.q(
                        "SELECT * FROM posts WHERE group_id=? ORDER BY id DESC "
                        "LIMIT ?", (g["id"], PAGE))
                        if s.can_see_post(me, p)] if g["joined"] else []
                    return {"group": group_json(g), "posts": posts}
                if parts[2:] == ["join"] and method == "POST":
                    s.run("INSERT OR IGNORE INTO group_members VALUES (?,?)",
                          (g["id"], me))
                    s.commit()
                    return {"joined": True}
                if parts[2:] == ["leave"] and method == "POST":
                    s.run("DELETE FROM group_members WHERE group_id=? AND "
                          "user_id=?", (g["id"], me))
                    s.commit()
                    return {"joined": False}
            raise ApiError(404, "Not found.")

        if head == "notifications":
            if method == "GET":
                rows = s.q("SELECT * FROM notifications WHERE user_id=? ORDER "
                           "BY id DESC LIMIT 50", (me,))
                return {"notifications": [note_json(n) for n in rows]}
            if method == "POST" and parts[1:] == ["read"]:
                s.run("UPDATE notifications SET is_read=1 WHERE user_id=?",
                      (me,))
                s.commit()
                return {"ok": True}

        if head == "conversations":
            if method == "GET" and len(parts) == 1:
                rows = s.q("SELECT c.* FROM conversations c JOIN conv_members m "
                           "ON m.conv_id=c.id AND m.user_id=? ORDER BY "
                           "COALESCE((SELECT MAX(id) FROM messages WHERE "
                           "conv_id=c.id), 0) DESC, c.id DESC", (me,))
                return {"conversations": [s.conv_json(me, c) for c in rows]}
            if method == "POST" and len(parts) == 1:
                b = self.body()
                names = b.get("usernames")
                if not isinstance(names, list) or not names or len(names) > 50:
                    raise ApiError(400, "Choose who to talk with.")
                ids = set()
                for n in names:
                    u = s.user_by_name(str(n))
                    if u["id"] == me:
                        continue
                    if s.blocked_between(me, u["id"]):
                        raise ApiError(403, f"You cannot message {u['name']}.")
                    ids.add(u["id"])
                if not ids:
                    raise ApiError(400, "Choose someone other than yourself.")
                title = text_field(b, "title", MAX_NAME, required=False)
                if len(ids) == 1 and not title:
                    other = next(iter(ids))
                    row = s.one(
                        "SELECT c.id FROM conversations c WHERE c.is_group=0 "
                        "AND EXISTS(SELECT 1 FROM conv_members WHERE conv_id="
                        "c.id AND user_id=?) AND EXISTS(SELECT 1 FROM "
                        "conv_members WHERE conv_id=c.id AND user_id=?)",
                        (me, other))
                    if row:
                        return s.conv_json(me, s.one(
                            "SELECT * FROM conversations WHERE id=?", (row[0],)))
                group = len(ids) > 1 or bool(title)
                cid = s.run("INSERT INTO conversations (title, is_group, "
                            "created) VALUES (?,?,?)",
                            (title, 1 if group else 0, time.time()))
                for uid in ids | {me}:
                    s.run("INSERT INTO conv_members (conv_id, user_id) VALUES "
                          "(?,?)", (cid, uid))
                s.commit()
                return s.conv_json(me, s.one("SELECT * FROM conversations "
                                             "WHERE id=?", (cid,)))
            if len(parts) >= 2:
                try:
                    cid = int(parts[1])
                except ValueError:
                    raise ApiError(404, "Not found.") from None
                s.member(cid, me)
                conv = s.one("SELECT * FROM conversations WHERE id=?", (cid,))
                if parts[2:] == ["messages"] and method == "GET":
                    after = int(query.get("after") or 0)
                    before = int(query.get("before") or 2 ** 62)
                    rows = s.q("SELECT * FROM (SELECT * FROM messages WHERE "
                               "conv_id=? AND id>? AND id<? ORDER BY id DESC "
                               "LIMIT 100) ORDER BY id", (cid, after, before))
                    return {"conversation": s.conv_json(me, conv),
                            "messages": [s.message_json(m) for m in rows]}
                if parts[2:] == ["messages"] and method == "POST":
                    text = text_field(self.body(), "text", MAX_MESSAGE)
                    if not conv["is_group"]:
                        for r in s.q("SELECT user_id FROM conv_members WHERE "
                                     "conv_id=? AND user_id<>?", (cid, me)):
                            if s.blocked_between(me, r[0]):
                                raise ApiError(403, "You cannot message this "
                                                    "person.")
                    mid = s.run("INSERT INTO messages (conv_id, user_id, text, "
                                "created) VALUES (?,?,?,?)",
                                (cid, me, text, time.time()))
                    s.run("UPDATE conv_members SET last_read=? WHERE conv_id=? "
                          "AND user_id=?", (mid, cid, me))
                    s.commit()
                    return s.message_json(s.one("SELECT * FROM messages WHERE "
                                                "id=?", (mid,)))
                if parts[2:] == ["read"] and method == "POST":
                    last = s.one("SELECT MAX(id) FROM messages WHERE conv_id=?",
                                 (cid,))[0] or 0
                    s.run("UPDATE conv_members SET last_read=? WHERE conv_id=? "
                          "AND user_id=?", (last, cid, me))
                    s.commit()
                    return {"ok": True}
                if parts[2:] == ["leave"] and method == "POST":
                    s.run("DELETE FROM conv_members WHERE conv_id=? AND "
                          "user_id=?", (cid, me))
                    s.commit()
                    return {"ok": True}
            raise ApiError(404, "Not found.")

        if head == "report" and method == "POST":
            b = self.body()
            kind = b.get("kind")
            if kind not in ("post", "comment", "message", "user"):
                raise ApiError(400, "Report a post, comment, message or user.")
            reason = text_field(b, "reason", MAX_BIO)
            item = b.get("id")
            if kind == "user":
                item = s.user_by_name(str(b.get("username", "")))["id"]
            elif not isinstance(item, int):
                raise ApiError(400, "Which one?")
            s.run("INSERT INTO reports (reporter, kind, item_id, reason, "
                  "created) VALUES (?,?,?,?,?)",
                  (me, kind, item, reason, time.time()))
            for a in s.q("SELECT id FROM users WHERE is_admin=1"):
                s.notify(a[0], f"New report about a {kind}.", "#/admin")
            s.commit()
            return {"ok": True}

        if head == "admin":
            if not s.is_admin(me):
                raise ApiError(403, "Only the administrator can do this.")
            if parts[1:] == ["reports"] and method == "GET":
                out = []
                for r in s.q("SELECT * FROM reports WHERE done=0 ORDER BY id"):
                    out.append({"id": r["id"], "kind": r["kind"],
                                "item": r["item_id"], "reason": r["reason"],
                                "text": report_text(s, r),
                                "reporter": s.person(s.user_by_id(r["reporter"]))})
                return {"reports": out}
            if len(parts) == 3 and parts[1] == "reports" and method == "POST":
                s.run("UPDATE reports SET done=1 WHERE id=?", (parts[2],))
                s.commit()
                return {"ok": True}
            if len(parts) == 3 and parts[1] == "messages" and method == "DELETE":
                s.run("DELETE FROM messages WHERE id=?", (parts[2],))
                s.commit()
                return {"ok": True}
            if len(parts) == 3 and parts[1] == "users" and method == "DELETE":
                u = s.user_by_name(parts[2])
                if u["id"] == me:
                    raise ApiError(400, "You cannot remove yourself.")
                remove_user(s, u["id"])
                s.commit()
                return {"ok": True}
            raise ApiError(404, "Not found.")

        raise ApiError(404, "Not found.")

    def save_profile(self, b, me):
        s = self.store
        row = s.user_by_id(me)
        name = text_field(b, "name", MAX_NAME)
        fields = {"bio": MAX_BIO, "hometown": MAX_NAME, "work": MAX_NAME * 2,
                  "school": MAX_NAME * 2, "interests": MAX_BIO}
        values = {k: text_field(b, k, n, required=False) if k in b
                  else row[k] for k, n in fields.items()}
        bday = b.get("birthday", row["birthday"]) or ""
        if bday:
            m = re.fullmatch(r"(\d{2})-(\d{2})", str(bday))
            if not m or not 1 <= int(m.group(1)) <= 12 or \
                    not 1 <= int(m.group(2)) <= 31:
                raise ApiError(400, "Choose the month and day of your "
                                    "birthday.")
        site = text_field(b, "website", 300, required=False) \
            if "website" in b else row["website"]
        if site and not site.startswith(("https://", "http://")):
            site = "https://" + site
        photo, alt = row["photo"], row["photo_alt"]
        if "photo" in b:
            new = b.get("photo") or ""
            if new and new != photo:
                m = s.one("SELECT * FROM media WHERE name=? AND owner=? AND "
                          "kind='image'", (new, me))
                if not m:
                    raise ApiError(400, "That picture was not found. Choose "
                                        "it again.")
            if photo and photo != new:
                s.run("DELETE FROM media WHERE name=?", (photo,))
                try:
                    os.remove(os.path.join(s.media_dir, photo))
                except OSError:
                    pass
            photo = new
        if "photo_alt" in b:
            alt = text_field(b, "photo_alt", 300, required=False)
        if photo and not alt:
            raise ApiError(400, "Describe your picture, for people who cannot "
                                "see it.")
        s.run("UPDATE users SET name=?, bio=?, hometown=?, work=?, school=?, "
              "interests=?, birthday=?, website=?, photo=?, photo_alt=?, "
              "profile_done=1 WHERE id=?",
              (name, values["bio"], values["hometown"], values["work"],
               values["school"], values["interests"], bday, site, photo,
               alt if photo else "", me))
        s.commit()

    def games_api(self, method, parts, me):
        s = self.store
        if method == "GET" and len(parts) == 1:
            cats = []
            for cat in sona_games.CATEGORY_ORDER:
                games = [{"key": g.key, "title": g.title, "about": g.about,
                          "best": s.best(me, g.key)}
                         for g in sona_games.BUILT_IN.values()
                         if g.category == cat]
                cats.append({"name": cat, "games": games})
            ids = s.friend_ids(me) + [me]
            marks = ",".join("?" * len(ids))
            made = [{"key": f"made-{r['id']}", "title": r["title"],
                     "about": r["about"], "kind": r["kind"],
                     "author": s.person(s.user_by_id(r["owner"])),
                     "best": s.best(me, f"made-{r['id']}"),
                     "can_delete": r["owner"] == me or s.is_admin(me)}
                    for r in s.q(f"SELECT * FROM made_games WHERE "
                                 f"visibility='public' OR owner IN ({marks}) "
                                 f"ORDER BY id DESC LIMIT 100", ids)
                    if not s.blocked_between(me, r["owner"])]
            return {"categories": cats, "made": made}
        if method == "POST" and len(parts) == 1:
            b = self.body()
            kind = b.get("kind")
            if kind not in ("trivia", "personality"):
                raise ApiError(400, "Make a trivia quiz or a personality "
                                    "test.")
            title = text_field(b, "title", 100)
            about = text_field(b, "about", MAX_BIO, required=False)
            vis = b.get("visibility", "friends")
            if vis not in ("friends", "public"):
                raise ApiError(400, "Visibility is friends or public.")
            try:
                data = sona_games.check_made(kind, b.get("data"))
            except ValueError as e:
                raise ApiError(400, str(e)) from None
            gid = s.run("INSERT INTO made_games (owner, kind, title, about, "
                        "data, visibility, created) VALUES (?,?,?,?,?,?,?)",
                        (me, kind, title, about, json.dumps(data), vis,
                         time.time()))
            what = "trivia quiz" if kind == "trivia" else "personality test"
            s.run("INSERT INTO posts (user_id, text, visibility, created, "
                  "kind, game) VALUES (?,?,?,?, 'post', ?)",
                  (me, f"I made a new {what}: {title}. Can you play it?",
                   vis, time.time(), f"made-{gid}"))
            s.commit()
            return {"key": f"made-{gid}"}
        if method == "DELETE" and len(parts) == 2 and \
                parts[1].startswith("made-") and parts[1][5:].isdigit():
            row = s.one("SELECT * FROM made_games WHERE id=?",
                        (int(parts[1][5:]),))
            if not row:
                raise ApiError(404, "That game was not found.")
            if row["owner"] != me and not s.is_admin(me):
                raise ApiError(403, "Only the person who made it can delete "
                                    "it.")
            for r in s.q("SELECT id FROM posts WHERE game=?", (parts[1],)):
                s.delete_post(r["id"])
            s.run("DELETE FROM made_games WHERE id=?", (row["id"],))
            s.commit()
            return {"ok": True}
        if method == "POST" and parts[1:] == ["play"]:
            key = str(self.body().get("key", ""))
            game, _row = s.find_game(me, key)
            rng = sona_games.new_rng()
            state = game.start(rng, s.user_by_id(me)["name"])
            sid = secrets.token_urlsafe(12)
            s.run("DELETE FROM game_sessions WHERE updated<?",
                  (time.time() - 86400,))
            s.run("INSERT INTO game_sessions (id, user_id, game, state, "
                  "updated) VALUES (?,?,?,?,?)",
                  (sid, me, key, json.dumps(state), time.time()))
            s.commit()
            return self.game_view(game, sid, key, state)
        if len(parts) >= 3 and parts[1] == "session":
            row = s.one("SELECT * FROM game_sessions WHERE id=? AND user_id=?",
                        (parts[2], me))
            if not row:
                raise ApiError(404, "That game has ended. Start it again.")
            game, _r = s.find_game(me, row["game"])
            state = json.loads(row["state"])
            if parts[3:] == [] and method == "POST":
                view = game.view(state)
                if not view["done"]:
                    game.answer(state, self.body().get("answer"),
                                sona_games.new_rng())
                view = game.view(state)
                scored = row["scored"]
                if view["done"] and not scored and view.get("score") is not None:
                    s.run("INSERT INTO game_scores VALUES (?,?,?,?,?)",
                          (me, row["game"], view["score"], view.get("total"),
                           time.time()))
                    scored = 1
                s.run("UPDATE game_sessions SET state=?, scored=?, updated=? "
                      "WHERE id=?", (json.dumps(state), scored, time.time(),
                                     row["id"]))
                s.commit()
                return self.game_view(game, row["id"], row["game"], state)
            if parts[3:] == ["share"] and method == "POST":
                view = game.view(state)
                if not view["done"] or not view.get("share"):
                    raise ApiError(400, "Finish the game first.")
                vis = self.body().get("visibility", "friends")
                if vis not in ("friends", "public"):
                    vis = "friends"
                pid = s.run("INSERT INTO posts (user_id, text, visibility, "
                            "created, kind, game) VALUES (?,?,?,?, 'post', ?)",
                            (me, view["share"], vis, time.time(), row["game"]))
                s.commit()
                return s.post_json(me, s.one("SELECT * FROM posts WHERE id=?",
                                             (pid,)))
        raise ApiError(404, "Not found.")

    def game_view(self, game, sid, key, state):
        view = game.view(state)
        return dict(view, session=sid, key=key, title=game.title,
                    category=game.category,
                    best=self.store.best(self.me(), key) if view["done"]
                    else "")

    def post_extras(self, kind, b, me):
        """Check the parts a song or a reel needs."""
        s = self.store
        out = {"title": "", "artist": "", "description": "", "media": "",
               "link": ""}
        if kind == "post":
            return out
        media = b.get("media") or ""
        if media:
            row = s.one("SELECT * FROM media WHERE name=? AND owner=?",
                        (media, me))
            if not row or s.one("SELECT 1 FROM posts WHERE media=?", (media,)):
                raise ApiError(400, "That upload was not found. Choose the "
                                    "file again.")
            want = "audio" if kind == "music" else "video"
            if row["kind"] != want:
                raise ApiError(400, "A song needs a sound file; a reel needs "
                                    "a video file.")
            out["media"] = media
        if kind == "music":
            out["title"] = text_field(b, "title", MAX_NAME * 2)
            out["artist"] = text_field(b, "artist", MAX_NAME * 2,
                                       required=False)
            link = text_field(b, "link", 500, required=False)
            if link and not link.startswith("https://"):
                raise ApiError(400, "A link starts with https://")
            if not (link or media):
                raise ApiError(400, "Add the song: a sound file or a link.")
            out["link"] = link
        else:
            if not media:
                raise ApiError(400, "Choose the video for the reel.")
            out["description"] = text_field(
                b, "description", MAX_DESCRIPTION)
        return out

    # ---------- signing in with Google, Facebook or Apple ----------
    def send_page(self, status, body, location=None):
        self.send_response(status)
        if location:
            self.send_header("Location", location)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.common_headers()
        self.end_headers()
        self.wfile.write(body)

    def auth_page(self, method, path, query):
        parts = path.strip("/").split("/")
        flow = self.server.oauth
        if len(parts) != 3 or parts[1] not in sona_oauth.NAMES:
            raise ApiError(404, "Not found.")
        provider, step = parts[1], parts[2]
        name = sona_oauth.NAMES[provider]
        s = self.store
        if step == "start" and method == "GET":
            app = query.get("app", "web")
            poll = query.get("poll", "")
            link_user = None
            if app == "desktop" and not query.get("link") and \
                    not sona_oauth.valid_poll_id(poll):
                raise ApiError(400, "Not allowed.")
            if app not in ("web", "desktop"):
                raise ApiError(400, "Not allowed.")
            try:
                state, verifier, nonce, url = flow.start(provider)
            except sona_oauth.OAuthError as e:
                self.send_page(400, sona_oauth.page("Sign-in is not "
                                                    "available", str(e), "/"))
                return
            with s.lock:
                if query.get("link"):
                    row = s.one("SELECT * FROM link_tickets WHERE ticket=? "
                                "AND created>?", (query["link"],
                                                  time.time() - 600))
                    if not row:
                        raise ApiError(400, "That link has expired. Try "
                                            "again from Settings.")
                    s.run("DELETE FROM link_tickets WHERE ticket=?",
                          (query["link"],))
                    link_user = row["user_id"]
                s.run("DELETE FROM auth_states WHERE created<?",
                      (time.time() - 900,))
                s.run("INSERT INTO auth_states VALUES (?,?,?,?,?,?,?,?)",
                      (state, provider, verifier, nonce, app, poll,
                       link_user, time.time()))
                s.commit()
            self.send_page(302, b"", url)
            return
        if step != "callback":
            raise ApiError(404, "Not found.")
        if method == "POST":            # Apple sends the answer as a form
            length = int(self.headers.get("Content-Length") or 0)
            if length > 64 * 1024:
                raise ApiError(413, "Too much.")
            form = {k: v[-1] for k, v in parse_qs(
                self.rfile.read(length).decode(errors="replace")).items()}
        elif method == "GET":
            form = query
        else:
            raise ApiError(405, "Not allowed.")
        with s.lock:
            st = s.one("SELECT * FROM auth_states WHERE state=? AND "
                       "provider=? AND created>?",
                       (form.get("state", ""), provider, time.time() - 900))
            if st:
                s.run("DELETE FROM auth_states WHERE state=?", (st["state"],))
                s.commit()
        if not st:
            self.send_page(400, sona_oauth.page(
                "This sign-in has expired", f"Please start the sign-in with "
                f"{name} again.", "/"))
            return
        error = ""
        sub = who = None
        if form.get("error"):
            error = f"Signing in with {name} was cancelled."
        else:
            try:
                sub, who = flow.finish(provider, form.get("code"),
                                       st["verifier"], st["nonce"],
                                       form.get("user"))
            except sona_oauth.OAuthError as e:
                error = f"Signing in with {name} did not work: {e}."
        with s.lock:
            uid, is_new = None, False
            if not error:
                found = s.one("SELECT user_id FROM external_logins WHERE "
                              "provider=? AND subject=?", (provider, sub))
                if st["link_user"]:
                    if found and found[0] != st["link_user"]:
                        error = (f"That {name} account is already used by "
                                 "another account here.")
                    else:
                        s.run("INSERT OR IGNORE INTO external_logins VALUES "
                              "(?,?,?,?)", (provider, sub, st["link_user"],
                                            time.time()))
                        s.commit()
                        if st["app"] == "desktop":
                            self.send_page(200, sona_oauth.page(
                                f"{name} is connected", f"You can now sign "
                                f"in to Always Talking With Sona with {name}"
                                ". Go back to the app; you can close this "
                                "browser tab."))
                        else:
                            self.send_page(302, b"", f"/#/settings/linked-"
                                                     f"{provider}")
                        return
                elif found:
                    uid = found[0]
                else:
                    uid = self.new_external_user(provider, sub, who)
                    is_new = True
            token = ""
            if uid:
                token = secrets.token_urlsafe(32)
                s.run("INSERT INTO sessions VALUES (?,?,?)",
                      (token_hash(token), uid, time.time()))
            key = st["poll"] if st["app"] == "desktop" else \
                secrets.token_urlsafe(24)
            s.run("INSERT OR REPLACE INTO auth_results VALUES (?,?,?,?,?,?)",
                  (key, token, uid, 1 if is_new else 0, error, time.time()))
            s.commit()
        if st["app"] == "desktop":
            if error:
                self.send_page(400, sona_oauth.page("Sign-in did not work",
                                                    error))
            else:
                self.send_page(200, sona_oauth.page(
                    "You are signed in", "Go back to Always Talking With "
                    "Sona. You can close this browser tab."))
            return
        self.send_page(302, b"", f"/#/oauth/{key}")

    def new_external_user(self, provider, sub, who):
        s = self.store
        name = (who or "").strip()[:MAX_NAME] or "New friend"
        base = re.sub(r"[^a-z0-9_.]", "", name.lower().replace(" ", "."))
        base = base.strip(".")[:24] or provider
        if len(base) < 3:
            base = (base + "friend")[:24]
        username = base
        while s.one("SELECT 1 FROM users WHERE username=?", (username,)):
            username = f"{base}{secrets.randbelow(9000) + 1000}"
        first = s.one("SELECT COUNT(*) FROM users")[0] == 0
        uid = s.run("INSERT INTO users (username, name, pw_hash, pw_salt, "
                    "is_admin, created) VALUES (?,?,?,?,?,?)",
                    (username, name, secrets.token_bytes(32), b"",
                     1 if first else 0, time.time()))
        s.run("INSERT INTO external_logins VALUES (?,?,?,?)",
              (provider, sub, uid, time.time()))
        return uid

    def new_session(self, uid):
        token = secrets.token_urlsafe(32)
        self.store.run("INSERT INTO sessions VALUES (?,?,?)",
                       (token_hash(token), uid, time.time()))
        self.store.commit()
        row = self.store.user_by_id(uid)
        return {"token": token, "username": row["username"],
                "name": row["name"], "is_admin": bool(row["is_admin"])}

    def check_login_rate(self):
        """At most 10 sign-in tries a minute from one address."""
        addr = self.client_address[0]
        if self.server.behind_proxy and self.headers.get("X-Forwarded-For"):
            # The proxy adds the real address last; earlier ones can be
            # made up by the person asking.
            addr = self.headers["X-Forwarded-For"].split(",")[-1].strip()
        now = time.time()
        tries = [t for t in self.store.login_tries.get(addr, []) if t > now - 60]
        if len(tries) >= 10:
            raise ApiError(429, "Too many tries. Wait a minute, then try again.")
        tries.append(now)
        self.store.login_tries[addr] = tries


def note_json(n):
    return {"id": n["id"], "text": n["text"], "link": n["link"],
            "kind": n["kind"],
            "read": bool(n["is_read"]), "created": n["created"]}


def group_json(g):
    return {"id": g["id"], "name": g["name"], "about": g["about"],
            "members": g["members"], "joined": bool(g["joined"])}


def report_text(s, r):
    table = {"post": "posts", "comment": "comments", "message": "messages"}
    if r["kind"] == "user":
        u = s.user_by_id(r["item_id"])
        return f"User {u['name']} ({u['username']})" if u else "(removed)"
    row = s.one(f"SELECT text FROM {table[r['kind']]} WHERE id=?",
                (r["item_id"],))
    return row["text"] if row else "(already removed)"


def remove_user(s, uid):
    for row in s.q("SELECT id FROM posts WHERE user_id=? OR page_id IN "
                   "(SELECT id FROM pages WHERE owner=?)", (uid, uid)):
        s.delete_post(row["id"])
    for sql in ("DELETE FROM page_followers WHERE user_id=? OR page_id IN "
                "(SELECT id FROM pages WHERE owner=?)",
                "DELETE FROM pages WHERE owner=?",
                "DELETE FROM made_games WHERE owner=?",
                "DELETE FROM game_sessions WHERE user_id=?",
                "DELETE FROM game_scores WHERE user_id=?"):
        s.run(sql, (uid,) * sql.count("?"))
    photo = s.user_by_id(uid)["photo"]
    if photo:
        try:
            os.remove(os.path.join(s.media_dir, photo))
        except OSError:
            pass
    for sql in (
            "DELETE FROM reactions WHERE post_id IN (SELECT id FROM posts "
            "WHERE user_id=?)",
            "DELETE FROM comments WHERE post_id IN (SELECT id FROM posts "
            "WHERE user_id=?)",
            "DELETE FROM posts WHERE user_id=?",
            "DELETE FROM nudges WHERE sender=? OR receiver=?",
            "DELETE FROM comments WHERE user_id=?",
            "DELETE FROM reactions WHERE user_id=?",
            "DELETE FROM messages WHERE user_id=?",
            "DELETE FROM conv_members WHERE user_id=?",
            "DELETE FROM group_members WHERE user_id=?",
            "DELETE FROM friendships WHERE requester=? OR addressee=?",
            "DELETE FROM blocks WHERE blocker=? OR blocked=?",
            "DELETE FROM notifications WHERE user_id=?",
            "DELETE FROM sessions WHERE user_id=?",
            "DELETE FROM external_logins WHERE user_id=?",
            "DELETE FROM link_tickets WHERE user_id=?",
            "DELETE FROM users WHERE id=?"):
        s.run(sql, (uid,) * sql.count("?"))


def looks_like(ext, head):
    """Is the start of the file what its name says?"""
    if ext == "mp3":
        return head.startswith(b"ID3") or (len(head) > 1 and head[0] == 0xFF
                                           and head[1] & 0xE0 == 0xE0)
    if ext in ("ogg", "opus"):
        return head.startswith(b"OggS")
    if ext == "wav":
        return head.startswith(b"RIFF") and head[8:12] == b"WAVE"
    if ext == "flac":
        return head.startswith(b"fLaC")
    if ext in ("m4a", "mp4"):
        return head[4:8] == b"ftyp"
    if ext == "webm":
        return head.startswith(b"\x1a\x45\xdf\xa3")
    if ext == "png":
        return head.startswith(b"\x89PNG")
    if ext in ("jpg", "jpeg"):
        return head.startswith(b"\xff\xd8\xff")
    if ext == "gif":
        return head.startswith(b"GIF8")
    if ext == "webp":
        return head.startswith(b"RIFF") and head[8:12] == b"WEBP"
    return False


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, addr, store, quiet=False, behind_proxy=False,
                 oauth=None):
        super().__init__(addr, Handler)
        self.store = store
        self.oauth = oauth or sona_oauth.Flow({}, "")
        self.quiet = quiet
        self.behind_proxy = behind_proxy

    def handle_error(self, request, client_address):
        """A browser that closes a connection early (a song skipped, a
        page closed) is normal, not an error worth printing."""
        if isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError)):
            return
        super().handle_error(request, client_address)


def main(argv=None):
    p = argparse.ArgumentParser(description="Always Talking With Sona server")
    p.add_argument("--host", default="127.0.0.1",
                   help="address to listen on (default 127.0.0.1)")
    p.add_argument("--port", type=int, default=8470)
    p.add_argument("--data", default=os.path.join(
        os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"),
        "sona-social-server"), help="folder for the database")
    p.add_argument("--behind-proxy", action="store_true",
                   help="trust X-Forwarded-For (when behind nginx)")
    p.add_argument("--quiet", action="store_true")
    p.add_argument("--oauth-config", help="keys for signing in with Google, "
                   "Facebook or Apple (default: oauth.json in the data "
                   "folder; see DEPLOY.md)")
    args = p.parse_args(argv)
    os.makedirs(args.data, mode=0o700, exist_ok=True)
    store = Store(os.path.join(args.data, "sona-social.db"))
    providers, public = sona_oauth.load_config(
        args.oauth_config or os.path.join(args.data, "oauth.json"))
    httpd = Server((args.host, args.port), store, args.quiet, args.behind_proxy,
                   sona_oauth.Flow(providers, public))
    if providers:
        print("Sign in with: " + ", ".join(sona_oauth.NAMES[p]
                                           for p in providers),
              file=sys.stderr, flush=True)
    print(f"Always Talking With Sona server {VERSION} on http://{args.host}:{args.port}/",
          file=sys.stderr, flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
