"""Tests for the Always Talking With Sona server. Run: python3 tests/test_server.py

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
    # pokes, kisses and hugs (Josh and Carol are friends; Sam is not)
    call("POST", "/api/nudges", {"username": "josh", "kind": "poke"}, ta)
    call("POST", "/api/nudges", {"username": "josh", "kind": "poke"}, ta,
         expect=409)
    call("POST", "/api/nudges", {"username": "josh", "kind": "hug"}, ta)
    td = call("POST", "/api/signup", {"username": "dana", "name": "Dana",
                                      "password": "goodpass4"})["token"]
    call("POST", "/api/nudges", {"username": "dana", "kind": "kiss"}, ta,
         expect=403)
    call("POST", "/api/nudges", {"username": "josh", "kind": "slap"}, ta,
         expect=400)
    n = call("GET", "/api/nudges", token=tb)
    assert sorted(x["kind"] for x in n["received"]) == ["hug", "poke"], n
    assert n["received"][0]["answer"] in ("Poke back", "Hug back")
    notes = call("GET", "/api/notifications", token=tb)["notifications"]
    assert notes[0]["kind"] == "nudge-hug" and notes[0]["text"] == \
        "Carol W sent you a hug.", notes[0]
    call("POST", "/api/nudges", {"username": "carol", "kind": "poke"}, tb)
    n = call("GET", "/api/nudges", token=tb)
    assert [x["kind"] for x in n["received"]] == ["hug"]
    assert [x["kind"] for x in n["sent"]] == ["poke"]
    call("POST", "/api/nudges", {"username": "josh", "kind": "poke"}, ta)
    call("POST", f"/api/nudges/{n['received'][0]['id']}/dismiss", token=tb)
    assert [x["kind"] for x in call("GET", "/api/nudges", token=tb)["received"]] == ["poke"]
    # sharing
    pub = call("POST", "/api/posts", {"text": "Share me",
                                      "visibility": "public"}, tb)
    sh = call("POST", f"/api/posts/{pub['id']}/share", {"text": "Look!"}, ta)
    assert sh["shared"]["text"] == "Share me" and sh["text"] == "Look!"
    sh2 = call("POST", f"/api/posts/{sh['id']}/share", {}, tb)
    assert sh2["shared"]["id"] == pub["id"]
    priv = call("POST", "/api/posts", {"text": "Friends only"}, tb)
    call("POST", f"/api/posts/{priv['id']}/share", {}, ta, expect=403)
    assert call("GET", f"/api/posts/{pub['id']}", token=ta)["share_count"] == 2
    # uploads, music and reels
    def upload(kind, ext, data, expect=200):
        req = urllib.request.Request(f"{BASE}/api/media?type={kind}&ext={ext}",
                                     data=data, method="POST")
        req.add_header("Authorization", "Bearer " + ta)
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            assert e.code == expect, (e.code, e.read())
            return e.code, None
    wav = b"RIFF\x24\x00\x00\x00WAVEfmt " + bytes(5000)
    code, up = upload("audio", "wav", wav)
    assert code == 200
    upload("audio", "wav", b"not really a wav file", expect=400)
    upload("audio", "exe", wav, expect=400)
    upload("video", "wav", wav, expect=400)
    call("POST", "/api/posts", {"kind": "music"}, ta, expect=400)
    song = call("POST", "/api/posts", {"kind": "music", "title": "My Song",
                                       "artist": "Carol", "media": up["media"],
                                       "visibility": "public"}, ta)
    assert song["media"].startswith("/media/") and song["media_type"] == "audio/wav"
    call("POST", "/api/posts", {"kind": "music", "title": "Again",
                                "media": up["media"]}, ta, expect=400)
    linked = call("POST", "/api/posts", {"kind": "music", "title": "Link",
                                         "link": "https://example.org/x"}, ta)
    call("POST", "/api/posts", {"kind": "music", "title": "Bad",
                                "link": "javascript:alert(1)"}, ta, expect=400)
    music = call("GET", "/api/music", token=td)["posts"]
    assert [p["id"] for p in music] == [song["id"]]      # dana: public only
    assert [p["id"] for p in call("GET", "/api/music", token=tb)["posts"]] \
        == [linked["id"], song["id"]]
    with urllib.request.urlopen(BASE + song["media"]) as r:
        assert r.read() == wav and r.headers["Accept-Ranges"] == "bytes"
    req = urllib.request.Request(BASE + song["media"],
                                 headers={"Range": "bytes=4-11"})
    with urllib.request.urlopen(req) as r:
        assert r.status == 206 and r.read() == b"\x24\x00\x00\x00WAVE"
    webm = b"\x1a\x45\xdf\xa3" + bytes(3000)
    code, vid = upload("video", "webm", webm)
    call("POST", "/api/posts", {"kind": "reel", "media": vid["media"]}, ta,
         expect=400)                                       # no description
    reel = call("POST", "/api/posts", {"kind": "reel", "media": vid["media"],
                                       "text": "Snow!",
                                       "description": "Snow falls on a "
                                       "red car.", "visibility": "public"}, ta)
    assert call("GET", "/api/reels", token=tb)["posts"][0]["description"] \
        .startswith("Snow falls")
    call("DELETE", f"/api/posts/{reel['id']}", token=ta)
    try:
        urllib.request.urlopen(BASE + reel["media"])
        raise AssertionError("deleted reel still served")
    except urllib.error.HTTPError as e:
        assert e.code == 404
    # creating a profile, with a picture
    png = b"\x89PNG\r\n\x1a\n" + bytes(200)
    code, pic = upload("image", "png", png)
    call("PUT", "/api/me", {"name": "Carol W", "photo": pic["media"]}, ta,
         expect=400)                                   # needs a description
    me = call("PUT", "/api/me", {"name": "Carol W", "photo": pic["media"],
                                 "photo_alt": "Carol smiling in a garden",
                                 "work": "Sona", "school": "Night school",
                                 "birthday": "04-15", "interests": "Music",
                                 "website": "example.org"}, ta)
    assert me["profile_done"] and me["birthday_words"] == "April 15"
    assert me["website"] == "https://example.org" and me["photo"]
    call("PUT", "/api/me", {"name": "Carol W", "birthday": "13-40"}, ta,
         expect=400)
    prof = call("GET", "/api/users/carol", token=tb)["user"]
    assert prof["photo_alt"] == "Carol smiling in a garden"
    assert prof["work"] == "Sona"
    # pages
    pg = call("POST", "/api/pages", {"name": "Sona Bakers",
                                     "category": "Club or group of friends",
                                     "about": "We bake."}, ta)
    call("POST", "/api/pages", {"name": "X", "category": "Nope"}, ta,
         expect=400)
    call("POST", "/api/posts", {"text": "Not mine", "page": pg["id"]}, tb,
         expect=403)
    pp = call("POST", "/api/posts", {"text": "Bread day!",
                                     "page": pg["id"]}, ta)
    assert pp["page"]["name"] == "Sona Bakers" and pp["visibility"] == "public"
    assert pp["id"] not in [p["id"] for p in call("GET", "/api/feed",
                                                  token=td)["posts"]]
    f = call("POST", f"/api/pages/{pg['id']}/follow", token=td)
    assert f["following"] and f["followers"] == 2
    assert pp["id"] in [p["id"] for p in call("GET", "/api/feed",
                                              token=td)["posts"]]
    page = call("GET", f"/api/pages/{pg['id']}", token=td)
    assert page["posts"][0]["text"] == "Bread day!"
    call("PUT", f"/api/pages/{pg['id']}", {"about": "x"}, td, expect=403)
    # built-in games: play trivia to the end, get a best score, share it
    games = call("GET", "/api/games", token=tb)
    keys = [g["key"] for c in games["categories"] for g in c["games"]]
    assert "trivia-animals" in keys and "lemonade" in keys and "farm" in keys
    v = call("POST", "/api/games/play", {"key": "trivia-animals"}, tb)
    while not v["done"]:
        v = call("POST", f"/api/games/session/{v['session']}",
                 {"answer": v["choices"][0]["value"]}, tb)
    assert v["total"] == 10 and v["best"].startswith("Your best")
    shared = call("POST", f"/api/games/session/{v['session']}/share", {}, tb)
    assert shared["game"] == "trivia-animals" and "Animal Trivia" in shared["text"]
    v = call("POST", "/api/games/play", {"key": "superhero"}, tb)
    v = call("POST", f"/api/games/session/{v['session']}", {"answer": "Josh"},
             tb)
    v = call("POST", f"/api/games/session/{v['session']}", {"answer": "2"},
             tb)
    assert v["done"] and "The Jolly Spark" in v["text"], v["text"]
    call("POST", "/api/games/play", {"key": "nope"}, tb, expect=404)
    call("POST", "/api/games/session/nope", {"answer": "1"}, tb, expect=404)
    # games people make
    call("POST", "/api/games", {"kind": "trivia", "title": "Bad",
                                "data": {"questions": [{"q": "Q?",
                                         "choices": ["a"], "answer": 0}]}},
         ta, expect=400)
    made = call("POST", "/api/games", {
        "kind": "trivia", "title": "Carol's Quiz", "visibility": "friends",
        "data": {"questions": [{"q": "Carol's favorite color?",
                                "choices": ["Purple", "Green"], "answer": 0}]}},
        ta)
    v = call("POST", "/api/games/play", {"key": made["key"]}, tb)
    assert v["title"] == "Carol's Quiz" and len(v["choices"]) == 2
    right = [c["value"] for c in v["choices"] if c["label"] == "Purple"][0]
    v = call("POST", f"/api/games/session/{v['session']}", {"answer": right},
             tb)
    assert v["done"] and v["score"] == 1
    call("POST", "/api/games/play", {"key": made["key"]}, td, expect=404)
    pt = call("POST", "/api/games", {
        "kind": "personality", "title": "Which Dessert Are You?",
        "visibility": "public", "data": {
            "results": [{"name": "Pie", "about": "Warm."},
                        {"name": "Ice cream", "about": "Cool."}],
            "questions": [{"q": "Pick one", "choices": [
                {"text": "Sun", "result": 1}, {"text": "Fire",
                                               "result": 0}]}]}}, ta)
    v = call("POST", "/api/games/play", {"key": pt["key"]}, td)
    v = call("POST", f"/api/games/session/{v['session']}", {"answer": "0"},
             td)
    assert v["done"] and v["text"].startswith("You are Ice cream"), v
    made_list = call("GET", "/api/games", token=tb)["made"]
    assert {m["title"] for m in made_list} == {"Carol's Quiz",
                                               "Which Dessert Are You?"}
    feed = call("GET", "/api/feed", token=tb)["posts"]
    assert any(p["game"] == made["key"] for p in feed)
    call("DELETE", f"/api/games/{made['key']}", token=tb, expect=403)
    call("DELETE", f"/api/games/{made['key']}", token=ta)
    assert not any(p["game"] == made["key"] for p in call(
        "GET", "/api/feed", token=tb)["posts"])
    # web page and safety headers
    with urllib.request.urlopen(BASE + "/") as r:
        assert b"Always Talking With Sona" in r.read()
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
