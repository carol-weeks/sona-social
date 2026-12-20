"""Tests for the Sona Social server. Run: python3 tests/test_server.py

Starts the server on a free port with a temporary database, then tries
every feature through the API, like the apps do.
"""
import json
import os
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "server"))
import sona_social_server as srv  # noqa: E402

srv.WAIT_SECONDS = 2


def start():
    tmp = tempfile.mkdtemp(prefix="sona-social-test-")
    store = srv.Store(os.path.join(tmp, "db"))
    httpd = srv.Server(("127.0.0.1", 0), store, quiet=True)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, f"http://127.0.0.1:{httpd.server_address[1]}"


HTTPD, BASE = start()


def call(method, path, body=None, token=None, expect=200):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            status, out = r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        status, out = e.code, json.loads(e.read())
    assert status == expect, (method, path, status, out)
    return out


def main():
    info = call("GET", "/api/info")
    assert info["users"] == 0
    # accounts
    a = call("POST", "/api/signup", {"username": "Carol", "name": "Carol",
                                     "password": "goodpass1"})
    assert a["is_admin"] and a["username"] == "carol"
    b = call("POST", "/api/signup", {"username": "josh", "name": "Josh",
                                     "password": "goodpass2"})
    c = call("POST", "/api/signup", {"username": "sam", "name": "Sam",
                                     "password": "goodpass3"})
    assert not b["is_admin"]
    call("POST", "/api/signup", {"username": "josh", "name": "J",
                                 "password": "goodpass2"}, expect=409)
    call("POST", "/api/signup", {"username": "x", "name": "J",
                                 "password": "goodpass2"}, expect=400)
    call("POST", "/api/signup", {"username": "shorty", "name": "J",
                                 "password": "short"}, expect=400)
    call("POST", "/api/login", {"username": "josh", "password": "bad"},
         expect=401)
    tb = call("POST", "/api/login", {"username": "JOSH",
                                     "password": "goodpass2"})["token"]
    ta, tc = a["token"], c["token"]
    call("GET", "/api/me", expect=401)
    me = call("PUT", "/api/me", {"name": "Carol W", "bio": "Hi",
                                 "hometown": "Home"}, ta)
    assert me["bio"] == "Hi"
    # friends
    assert call("POST", "/api/friends/josh/request", token=ta)["relation"] \
        == "request sent"
    f = call("GET", "/api/friends", token=tb)
    assert [p["username"] for p in f["incoming"]] == ["carol"]
    assert call("POST", "/api/friends/carol/accept", token=tb)["relation"] \
        == "friends"
    assert call("GET", "/api/users/josh", token=ta)["user"]["relation"] \
        == "friends"
    assert call("GET", "/api/users?q=jo", token=ta)["users"][0]["username"] \
        == "josh"
    # posts and privacy
    p1 = call("POST", "/api/posts", {"text": "Hello friends"}, ta)
    p2 = call("POST", "/api/posts", {"text": "Hello world",
                                     "visibility": "public"}, ta)
    feed_b = call("GET", "/api/feed", token=tb)["posts"]
    assert [p["id"] for p in feed_b] == [p2["id"], p1["id"]]
    assert call("GET", "/api/feed", token=tc)["posts"] == []
    call("GET", f"/api/posts/{p1['id']}", token=tc, expect=404)
    call("GET", f"/api/posts/{p2['id']}", token=tc)
    prof = call("GET", "/api/users/carol", token=tc)
    assert [p["id"] for p in prof["posts"]] == [p2["id"]]
    # reactions and comments
    r = call("POST", f"/api/posts/{p1['id']}/react", {"kind": "love"}, tb)
    assert r["reactions"]["love"] == 1 and r["my_reaction"] == "love"
    call("POST", f"/api/posts/{p1['id']}/react", {"kind": "nope"}, tb,
         expect=400)
    r = call("POST", f"/api/posts/{p1['id']}/comments", {"text": "Nice"}, tb)
    assert r["comments"][0]["text"] == "Nice"
    notes = call("GET", "/api/notifications", token=ta)["notifications"]
    texts = [n["text"] for n in notes]
    assert any("commented" in t for t in texts), texts
    assert any("reacted with love" in t for t in texts), texts
    assert any("accepted" in t for t in texts), texts
    call("DELETE", f"/api/posts/{p1['id']}", token=tb, expect=403)
    # groups
    g = call("POST", "/api/groups", {"name": "Braille readers",
                                     "about": "Tips"}, tc)
    call("POST", "/api/posts", {"text": "In group", "group": g["id"]}, ta,
         expect=403)
    call("POST", f"/api/groups/{g['id']}/join", token=ta)
    gp = call("POST", "/api/posts", {"text": "In group", "group": g["id"]}, ta)
    assert gp["group"]["name"] == "Braille readers"
    assert gp["id"] in [p["id"] for p in call("GET", "/api/feed",
                                              token=tc)["posts"]]
    assert call("GET", f"/api/groups/{g['id']}", token=tb)["posts"] == []
    groups = call("GET", "/api/groups", token=ta)["groups"]
    assert groups[0]["joined"] and groups[0]["members"] == 2
    # messages, with long polling
    conv = call("POST", "/api/conversations", {"usernames": ["josh"]}, ta)
    again = call("POST", "/api/conversations", {"usernames": ["josh"]}, ta)
    assert conv["id"] == again["id"] and not conv["is_group"]
    got = {}

    def waiter():
        got["w"] = call("GET", "/api/wait?after_message=0&after_notification="
                        "999999", token=tb)
    t = threading.Thread(target=waiter)
    t.start()
    time.sleep(0.3)
    m = call("POST", f"/api/conversations/{conv['id']}/messages",
             {"text": "Hi Josh"}, ta)
    t.join(5)
    assert got["w"]["messages"][0]["text"] == "Hi Josh", got
    lst = call("GET", "/api/conversations", token=tb)["conversations"]
    assert lst[0]["unread"] == 1 and lst[0]["title"] == "Carol W"
    call("POST", f"/api/conversations/{conv['id']}/read", token=tb)
    assert call("GET", "/api/conversations",
                token=tb)["conversations"][0]["unread"] == 0
    call("GET", f"/api/conversations/{conv['id']}/messages", token=tc,
         expect=404)
    msgs = call("GET", f"/api/conversations/{conv['id']}/messages?after=0",
                token=tb)["messages"]
    assert [x["id"] for x in msgs] == [m["id"]]
    grp = call("POST", "/api/conversations", {"usernames": ["josh", "sam"],
                                              "title": "Family"}, ta)
    assert grp["is_group"] and grp["title"] == "Family"
    empty = call("GET", "/api/wait?after_message=999999&after_notification="
                 "999999", token=tc)
    assert empty["messages"] == []
    # blocking
    call("POST", "/api/block/carol", token=tc)
    call("POST", "/api/conversations", {"usernames": ["sam"]}, ta, expect=403)
    call("GET", "/api/users/sam", token=ta, expect=404)
    call("DELETE", "/api/block/carol", token=tc)
    # reports and admin
    call("POST", "/api/report", {"kind": "post", "id": p2["id"],
                                 "reason": "Test"}, tc)
    reps = call("GET", "/api/admin/reports", token=ta)["reports"]
    assert reps[0]["text"] == "Hello world"
    call("GET", "/api/admin/reports", token=tb, expect=403)
    call("POST", f"/api/admin/reports/{reps[0]['id']}", token=ta)
    call("DELETE", f"/api/posts/{p2['id']}", token=ta)
    call("DELETE", "/api/admin/users/sam", token=ta)
    call("GET", "/api/users/sam", token=ta, expect=404)
    # web page and safety headers
    with urllib.request.urlopen(BASE + "/") as r:
        assert b"Sona Social" in r.read()
        assert "default-src 'self'" in r.headers["Content-Security-Policy"]
    try:
        urllib.request.urlopen(BASE + "/../server/sona_social_server.py")
        raise AssertionError("served a file outside web/")
    except urllib.error.HTTPError as e:
        assert e.code == 404
    # sign out
    call("POST", "/api/logout", token=tb)
    call("GET", "/api/me", token=tb, expect=401)
    # too many sign-in tries
    for _ in range(10):
        try:
            call("POST", "/api/login", {"username": "carol", "password": "x"},
                 expect=401)
        except AssertionError:
            break
    call("POST", "/api/login", {"username": "carol", "password": "x"},
         expect=429)
    print("ALL SERVER TESTS PASSED")


if __name__ == "__main__":
    main()
