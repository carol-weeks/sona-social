"""Shared parts of the Always Talking With Sona and Sona Messages desktop apps: the
server connection, settings, sign-in window, speech and sounds.

Always Talking With Sona
Copyright (C) 2026 Carol and Josh (jhdrummer3)
License: GNU Affero General Public License, version 3 (AGPL-3.0).
"""
import json
import os
import secrets
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402,F401

LOCAL = "http://127.0.0.1:8470"
HERE = os.path.dirname(os.path.realpath(__file__))
CONFIG = os.path.join(os.environ.get("XDG_CONFIG_HOME")
                      or os.path.expanduser("~/.config"), "sona-social")
SETTINGS = os.path.join(CONFIG, "settings.json")
REACTIONS = [("like", "Like"), ("love", "Love"), ("laugh", "Laugh"),
             ("wow", "Wow"), ("sad", "Sad"), ("care", "Care")]
REACTION_WORDS = dict(REACTIONS)


def sound_dirs():
    return [os.path.join(HERE, "..", "web", "sounds"),
            os.path.join(HERE, "..", "..", "share", "sona-social", "web",
                         "sounds")]


def find_program(installed, script):
    """The installed command (next to us in bin/), or the source script."""
    for path in (os.path.join(HERE, "..", "..", "bin", installed),
                 os.path.join(HERE, script),
                 os.path.join(HERE, "..", "server", script)):
        if os.path.exists(path):
            return os.path.realpath(path)
    return None


# ---------- settings ----------
def load_settings():
    try:
        with open(SETTINGS) as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data
    except (OSError, ValueError):
        pass
    return {}


def save_settings(data):
    os.makedirs(CONFIG, mode=0o700, exist_ok=True)
    tmp = SETTINGS + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=1)
    os.replace(tmp, SETTINGS)


# ---------- speech and sound ----------
def say(text, priority="message"):
    """Speak through speech-dispatcher, so news is heard even while the
    screen reader is reading something else."""
    if not load_settings().get("speak", True):
        return
    try:
        subprocess.Popen(["spd-say", "-P", priority, text],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


def play(name):
    if not load_settings().get("sounds", True):
        return
    player = shutil.which("pw-play") or shutil.which("paplay")
    if not player:
        return
    for d in sound_dirs():
        path = os.path.join(d, name + ".wav")
        if os.path.exists(path):
            try:
                subprocess.Popen([player, path], stdout=subprocess.DEVNULL,
                                 stderr=subprocess.DEVNULL)
            except OSError:
                pass
            return


def sentence(text):
    """Text ending with a full stop, unless it already ends with one, a
    question mark or the like, so speech does not say "question mark dot"."""
    text = text.rstrip()
    return text if text[-1:] in ".!?:;" else text + "."


def ago(seconds):
    s = max(0, time.time() - seconds)
    if s < 60:
        return "just now"
    if s < 3600:
        m = int(s // 60)
        return f"{m} minute{'s' if m > 1 else ''} ago"
    if s < 86400:
        h = int(s // 3600)
        return f"{h} hour{'s' if h > 1 else ''} ago"
    return time.strftime("%B %-d, %Y", time.localtime(seconds))


# ---------- playing songs and reels ----------
class Player:
    """Plays one song or the sound of one reel at a time, with GStreamer.
    Video is not shown here; "Open in video player" does that."""

    def __init__(self, on_status):
        self.on_status = on_status
        self.bin = None
        self.title = ""
        try:
            gi.require_version("Gst", "1.0")
            from gi.repository import Gst
            Gst.init(None)
            self.Gst = Gst
        except (ValueError, ImportError):
            self.Gst = None

    @property
    def playing(self):
        if not self.bin:
            return False
        return self.bin.get_state(0)[1] == self.Gst.State.PLAYING

    def play(self, url, title):
        if self.Gst is None:
            self.on_status("Playing needs GStreamer, which was not found.")
            return
        if self.bin and self.title == title:     # same one: pause or go on
            Gst = self.Gst
            if self.playing:
                self.bin.set_state(Gst.State.PAUSED)
                self.on_status(f"Paused {title}.")
            else:
                self.bin.set_state(Gst.State.PLAYING)
                self.on_status(f"Playing {title}.")
            return
        self.stop(quiet=True)
        Gst = self.Gst
        self.bin = Gst.ElementFactory.make("playbin", "player")
        if self.bin is None:
            self.on_status("Playing is not possible: GStreamer's playbin is "
                           "missing.")
            return
        sink = Gst.ElementFactory.make("fakesink", "novideo")
        if sink is not None:
            self.bin.set_property("video-sink", sink)
        self.bin.set_property("uri", url)
        bus = self.bin.get_bus()
        bus.add_signal_watch()
        bus.connect("message::eos", lambda *_: self.finished())
        bus.connect("message::error", self.failed)
        self.title = title
        self.bin.set_state(Gst.State.PLAYING)
        self.on_status(f"Playing {title}. Press the same button to pause.")

    def finished(self):
        self.stop(quiet=True)
        self.on_status("Finished playing.")

    def failed(self, _bus, msg):
        err, _dbg = msg.parse_error()
        self.stop(quiet=True)
        self.on_status(f"It could not be played: {err.message}")

    def stop(self, quiet=False):
        if self.bin:
            self.bin.set_state(self.Gst.State.NULL)
            self.bin.get_bus().remove_signal_watch()
            self.bin = None
            self.title = ""
            if not quiet:
                self.on_status("Stopped.")


def open_outside(url):
    """Open a link in the web browser, or a reel in a video player."""
    vlc = shutil.which("vlc")
    is_media = "/media/" in url
    cmd = [vlc, url] if (vlc and is_media) else ["xdg-open", url]
    try:
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass


# ---------- the server ----------
class ApiError(Exception):
    def __init__(self, message, status=0):
        super().__init__(message)
        self.status = status


class Client:
    def __init__(self):
        self.settings = load_settings()

    @property
    def server(self):
        return (self.settings.get("server") or LOCAL).rstrip("/")

    @property
    def token(self):
        return self.settings.get("token")

    @property
    def username(self):
        return self.settings.get("username")

    def save(self):
        save_settings(self.settings)

    def call(self, method, path, body=None, timeout=15):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.server + "/api/" + path, data=data,
                                     method=method)
        req.add_header("Content-Type", "application/json")
        if self.token:
            req.add_header("Authorization", "Bearer " + self.token)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read()).get("error")
            except ValueError:
                msg = None
            raise ApiError(msg or f"The server said {e.code}.", e.code) from None
        except (urllib.error.URLError, OSError, TimeoutError):
            raise ApiError("Always Talking With Sona cannot be reached. Check the internet "
                           "connection and the server address.") from None

    def run(self, method, path, body, done, timeout=15):
        """Call in a thread; done(result, error_text) in the main loop."""
        def work():
            try:
                out, err = self.call(method, path, body, timeout), None
            except ApiError as e:
                out, err = None, e
            GLib.idle_add(lambda: done(out, err) and False)
        threading.Thread(target=work, daemon=True).start()

    def upload(self, path, kind, done):
        """Upload a song (kind "audio") or a reel's video ("video") in a
        thread; done(media_name, error) in the main loop."""
        def work():
            try:
                size = os.path.getsize(path)
                ext = os.path.splitext(path)[1].lstrip(".").lower()
                with open(path, "rb") as f:
                    req = urllib.request.Request(
                        f"{self.server}/api/media?type={kind}&ext="
                        f"{urllib.parse.quote(ext)}", data=f, method="POST")
                    req.add_header("Content-Length", str(size))
                    req.add_header("Authorization", "Bearer " + self.token)
                    with urllib.request.urlopen(req, timeout=600) as r:
                        out, err = json.loads(r.read())["media"], None
            except urllib.error.HTTPError as e:
                try:
                    msg = json.loads(e.read()).get("error")
                except ValueError:
                    msg = None
                out, err = None, ApiError(msg or "The upload did not work.")
            except (OSError, ValueError, KeyError):
                out, err = None, ApiError("The file could not be uploaded. "
                                          "Check the connection.")
            GLib.idle_add(lambda: done(out, err) and False)
        threading.Thread(target=work, daemon=True).start()

    def media_url(self, post):
        return self.server + post["media"] if post.get("media") else None

    def signed_in(self, result):
        self.settings.update(token=result["token"], username=result["username"])
        self.save()

    def sign_out(self):
        try:
            self.call("POST", "logout", timeout=5)
        except ApiError:
            pass
        self.settings.pop("token", None)
        self.save()

    def ensure_local_server(self):
        """When the server is this computer, start it if it is not running."""
        if self.server != LOCAL:
            return
        try:
            urllib.request.urlopen(LOCAL + "/api/info", timeout=2).read()
            return
        except (urllib.error.URLError, OSError):
            pass
        exe = find_program("sona-social-server", "sona_social_server.py")
        if not exe:
            return
        try:
            subprocess.Popen(["setsid", "-f", exe, "--quiet"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            return
        for _ in range(30):
            time.sleep(0.2)
            try:
                urllib.request.urlopen(LOCAL + "/api/info", timeout=1).read()
                return
            except (urllib.error.URLError, OSError):
                pass


class Live:
    """Waits for new messages and notifications (long polling) in a thread,
    and hands them to on_news(messages, notifications) in the main loop."""

    def __init__(self, client, on_news):
        self.client = client
        self.on_news = on_news
        self.last_message = None
        self.last_note = None
        self.stopped = False

    def start(self):
        threading.Thread(target=self.loop, daemon=True).start()

    def loop(self):
        while not self.stopped and self.client.token:
            try:
                if self.last_message is None:
                    # Only learn where we are: start from the newest.
                    convs = self.client.call("GET", "conversations")
                    notes = self.client.call("GET", "notifications")
                    self.last_message = max(
                        [c["last"]["id"] for c in convs["conversations"]
                         if c["last"]] or [0])
                    self.last_note = max([n["id"] for n in
                                          notes["notifications"]] or [0])
                    continue
                r = self.client.call(
                    "GET", f"wait?after_message={self.last_message}&"
                    f"after_notification={self.last_note}", timeout=40)
            except ApiError:
                time.sleep(5)
                continue
            msgs, notes = r["messages"], r["notifications"]
            for m in msgs:
                self.last_message = max(self.last_message, m["id"])
            for n in notes:
                self.last_note = max(self.last_note, n["id"])
            if msgs or notes:
                GLib.idle_add(lambda m=msgs, n=notes: self.on_news(m, n)
                              and False)


# ---------- windows ----------
def labelled(box, text, widget):
    label = Gtk.Label(label=text, use_underline=True, xalign=0)
    label.set_line_wrap(True)
    label.set_mnemonic_widget(widget)
    box.pack_start(label, False, False, 0)
    box.pack_start(widget, False, False, 0)
    return widget


def message(parent, title, text, kind=Gtk.MessageType.INFO):
    d = Gtk.MessageDialog(transient_for=parent, modal=True, message_type=kind,
                          buttons=Gtk.ButtonsType.OK, text=title)
    d.format_secondary_text(text)
    d.run()
    d.destroy()


def ask(parent, question, detail=""):
    d = Gtk.MessageDialog(transient_for=parent, modal=True,
                          message_type=Gtk.MessageType.QUESTION,
                          buttons=Gtk.ButtonsType.NONE, text=question)
    if detail:
        d.format_secondary_text(detail)
    d.add_button("_No", Gtk.ResponseType.NO)
    d.add_button("_Yes", Gtk.ResponseType.YES)
    d.set_default_response(Gtk.ResponseType.YES)
    resp = d.run()
    d.destroy()
    return resp == Gtk.ResponseType.YES


def ask_text(parent, title, label, default="", multiline=False):
    """Ask for some text. Returns it, or None if cancelled."""
    d = Gtk.Dialog(title=title, transient_for=parent, modal=True)
    d.add_button("_Cancel", Gtk.ResponseType.CANCEL)
    d.add_button("_OK", Gtk.ResponseType.OK)
    d.set_default_response(Gtk.ResponseType.OK)
    area = d.get_content_area()
    area.set_border_width(10)
    area.set_spacing(6)
    if multiline:
        view = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR)
        view.get_buffer().set_text(default)
        view.set_size_request(400, 120)
        view.get_accessible().set_name(label.replace("_", ""))
        labelled(area, label, view)
    else:
        view = Gtk.Entry(text=default, activates_default=True)
        labelled(area, label, view)
    d.show_all()
    view.grab_focus()
    resp = d.run()
    if multiline:
        buf = view.get_buffer()
        text = buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)
    else:
        text = view.get_text()
    d.destroy()
    return text.strip() if resp == Gtk.ResponseType.OK else None


class SignIn(Gtk.Dialog):
    """Sign in or create an account. run() returns True when signed in."""

    def __init__(self, client, app_name):
        super().__init__(title=f"Sign in to {app_name}")
        self.client = client
        self.set_default_size(460, -1)
        self.add_button("_Quit", Gtk.ResponseType.CANCEL)
        area = self.get_content_area()
        area.set_border_width(12)
        area.set_spacing(6)
        intro = Gtk.Label(label="Always Talking With Sona and Sona Messages use the same "
                                "account. Sign in, or create a new account.",
                          xalign=0)
        intro.set_line_wrap(True)
        area.pack_start(intro, False, False, 0)
        self.mode_in = Gtk.RadioButton.new_with_mnemonic(
            None, "I _have an account")
        self.mode_new = Gtk.RadioButton.new_with_mnemonic_from_widget(
            self.mode_in, "_Create a new account")
        area.pack_start(self.mode_in, False, False, 0)
        area.pack_start(self.mode_new, False, False, 0)
        self.name = Gtk.Entry(max_length=60)
        self.name_label = Gtk.Label(label="Your _name, as friends will see it",
                                    use_underline=True, xalign=0)
        self.name_label.set_mnemonic_widget(self.name)
        area.pack_start(self.name_label, False, False, 0)
        area.pack_start(self.name, False, False, 0)
        self.user = labelled(area, "_User name (3 to 30 small letters, "
                                   "numbers, dots or underscores)",
                             Gtk.Entry(max_length=30, activates_default=True))
        self.user.set_text(client.username or "")
        self.password = labelled(area, "_Password (at least 8 letters)",
                                 Gtk.Entry(visibility=False,
                                           activates_default=True))
        self.server = labelled(area, "_Server address",
                               Gtk.Entry(text=client.server,
                                         activates_default=True))
        self.server.get_accessible().set_description(
            "Leave it as it is to use Always Talking With Sona on this computer")
        self.others = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.others.set_no_show_all(True)
        area.pack_start(self.others, False, False, 0)
        self.status = Gtk.Label(xalign=0, selectable=True)
        self.status.set_line_wrap(True)
        area.pack_start(self.status, False, False, 0)
        self.server.connect("focus-out-event", lambda *_: self.find_others())
        self.polling = None
        self.go = self.add_button("_Sign in", Gtk.ResponseType.OK)
        self.set_default_response(Gtk.ResponseType.OK)
        self.mode_in.connect("toggled", self.on_mode)
        self.connect("response", self.on_response)
        self.done = False
        self.show_all()
        self.on_mode()
        self.find_others()
        (self.password if client.username else self.user).grab_focus()

    def find_others(self):
        """Ask the server which other sign-ins it offers, and show them."""
        server = self.server.get_text().strip().rstrip("/") or LOCAL
        if not server.startswith(("http://", "https://")):
            server = "https://" + server

        def work():
            self.client.settings["server"] = server
            self.client.ensure_local_server()
            try:
                info = self.client.call("GET", "info", timeout=8)
            except ApiError:
                info = {}
            GLib.idle_add(lambda: self.show_others(
                info.get("sign_in_with") or []) and False)
        threading.Thread(target=work, daemon=True).start()

    def show_others(self, providers):
        for child in self.others.get_children():
            child.destroy()
        if not providers:
            self.others.hide()
            return
        label = Gtk.Label(label="Or sign in with another account. Your web "
                                "browser opens; sign in there, then come "
                                "back here.", xalign=0)
        label.set_line_wrap(True)
        self.others.pack_start(label, False, False, 0)
        for p in providers:
            b = Gtk.Button(label=f"Sign in with {p['name']}")
            b.connect("clicked", lambda _b, pid=p["id"], n=p["name"]:
                      self.sign_in_with(pid, n))
            self.others.pack_start(b, False, False, 0)
        self.others.show_all()
        self.others.show()

    def sign_in_with(self, provider, name):
        poll = secrets.token_urlsafe(32)
        url = (f"{self.client.server}/auth/{provider}/start?" +
               urllib.parse.urlencode({"app": "desktop", "poll": poll}))
        open_outside(url)
        self.status.set_text(f"Your web browser opened {name}. Sign in "
                             "there, then come back here. Waiting.")
        say(f"Your web browser opened {name}. Sign in there, then come back "
            "here.", "important")
        self.polling = poll
        started = time.time()

        def work():
            while self.polling == poll and time.time() - started < 600:
                try:
                    out = self.client.call("POST", "auth/poll", {"id": poll})
                except ApiError as e:
                    GLib.idle_add(lambda e=e: self.finished(None, e) and
                                  False)
                    return
                if not out.get("waiting"):
                    GLib.idle_add(lambda o=out: self.finished(o, None) and
                                  False)
                    return
                time.sleep(2)
            if self.polling == poll:
                GLib.idle_add(lambda: self.status.set_text(
                    "The sign-in took too long. Try again.") and False)
        threading.Thread(target=work, daemon=True).start()

    def on_mode(self, *_):
        new = self.mode_new.get_active()
        self.name.set_visible(new)
        self.name_label.set_visible(new)
        self.go.set_label("_Create account" if new else "_Sign in")

    def on_response(self, _d, resp):
        if resp != Gtk.ResponseType.OK:
            return
        self.stop_emission_by_name("response")
        server = self.server.get_text().strip().rstrip("/") or LOCAL
        if not server.startswith(("http://", "https://")):
            server = "https://" + server
        self.client.settings["server"] = server
        self.client.settings.pop("token", None)
        new = self.mode_new.get_active()
        body = {"username": self.user.get_text().strip(),
                "password": self.password.get_text()}
        if new:
            body["name"] = self.name.get_text().strip()
        self.go.set_sensitive(False)
        self.status.set_text("Please wait.")

        def work():
            self.client.ensure_local_server()
            try:
                out, err = self.client.call("POST", "signup" if new else
                                            "login", body), None
            except ApiError as e:
                out, err = None, e
            GLib.idle_add(lambda: self.finished(out, err) and False)
        threading.Thread(target=work, daemon=True).start()

    def finished(self, out, err):
        self.go.set_sensitive(True)
        self.polling = None
        if err:
            self.status.set_text(str(err))
            say(str(err), "important")
            return
        self.client.signed_in(out)
        if self.mode_new.get_active() or out.get("new"):
            self.client.settings["new_account"] = True
            self.client.save()
        self.done = True
        self.response(Gtk.ResponseType.ACCEPT)


def sign_in_if_needed(client, app_name):
    """True when there is a working sign-in."""
    if client.token:
        client.ensure_local_server()
        try:
            client.call("GET", "me")
            return True
        except ApiError as e:
            if e.status != 401:
                message(None, "Always Talking With Sona cannot be reached", str(e),
                        Gtk.MessageType.WARNING)
                return False
    d = SignIn(client, app_name)
    while True:
        resp = d.run()
        if resp in (Gtk.ResponseType.ACCEPT,) or d.done:
            break
        if resp in (Gtk.ResponseType.CANCEL, Gtk.ResponseType.DELETE_EVENT):
            break
    ok = d.done
    d.destroy()
    return ok


def row_with_text(text, data=None):
    row = Gtk.ListBoxRow()
    label = Gtk.Label(label=text, xalign=0)
    label.set_line_wrap(True)
    label.set_margin_start(6)
    label.set_margin_end(6)
    label.set_margin_top(4)
    label.set_margin_bottom(4)
    row.add(label)
    row.get_accessible().set_name(text)
    row.data = data
    row.label = label
    return row


def make_list(name, placeholder):
    lb = Gtk.ListBox()
    lb.set_selection_mode(Gtk.SelectionMode.BROWSE)
    lb.get_accessible().set_name(name)
    ph = Gtk.Label(label=placeholder)
    ph.set_line_wrap(True)
    ph.show()
    lb.set_placeholder(ph)
    scroll = Gtk.ScrolledWindow()
    scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    scroll.set_shadow_type(Gtk.ShadowType.IN)
    scroll.add(lb)
    return lb, scroll


def fill(lb, rows, keep_key=None):
    """Replace the rows; select the row whose data key matches keep_key."""
    for child in lb.get_children():
        child.destroy()
    chosen = None
    for text, data in rows:
        row = row_with_text(text, data)
        lb.add(row)
        if keep_key is not None and isinstance(data, dict) and \
                data.get("_key") == keep_key:
            chosen = row
    lb.show_all()
    first = chosen or lb.get_row_at_index(0)
    if first is not None:
        lb.select_row(first)


def selected(lb):
    row = lb.get_selected_row()
    return getattr(row, "data", None)


def mnemonic_button(text, callback, description=None):
    b = Gtk.Button.new_with_mnemonic(text)
    b.connect("clicked", lambda *_: callback())
    if description:
        b.get_accessible().set_description(description)
    return b


def text_of(view):
    buf = view.get_buffer()
    return buf.get_text(buf.get_start_iter(), buf.get_end_iter(), False)


def open_messages(to=None):
    """Start Sona Messages, opening a chat with a user name if given."""
    exe = find_program("sona-messages", "sona_messages.py")
    if not exe:
        return
    args = [exe] + (["--to", to] if to else [])
    try:
        subprocess.Popen(args, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        pass


def messages_running():
    """True when Sona Messages is open, so Always Talking With Sona leaves the news of
    new messages to it instead of saying them twice."""
    me = os.getuid()
    for pid in os.listdir("/proc"):
        if not pid.isdigit() or pid == str(os.getpid()):
            continue
        try:
            if os.stat(f"/proc/{pid}").st_uid != me:
                continue
            with open(f"/proc/{pid}/cmdline", "rb") as f:
                cmd = f.read().decode(errors="replace")
        except OSError:
            continue
        if "sona-messages" in cmd or "sona_messages.py" in cmd:
            return True
    return False


def quote(text):
    return urllib.parse.quote(text, safe="")
