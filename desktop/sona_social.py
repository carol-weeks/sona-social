#!/usr/bin/env python3
"""Always Talking With Sona desktop app: news feed, friends, groups, notifications and
your profile, made for screen readers.

Always Talking With Sona
Copyright (C) 2026 Carol and Josh (jhdrummer3)
License: GNU Affero General Public License, version 3 (AGPL-3.0).

Every list works the same way: arrow keys move through it, and the buttons
after it work on the chosen line.
"""
import os
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
for _lib in (os.path.join(HERE, "..", "lib", "sona-social"), HERE):
    if os.path.exists(os.path.join(_lib, "sona_social_client.py")):
        sys.path.insert(0, _lib)
        break
import sona_social_client as sc  # noqa: E402
import sona_social_games as games  # noqa: E402
from sona_social_client import GLib, Gtk  # noqa: E402

APP = "Always Talking With Sona"


def post_text(p, with_author=True):
    total = sum(p["reactions"].values())
    parts = [f"{n} {k}" for k, n in p["reactions"].items() if n]
    react = (f"{total} reaction{'s' if total != 1 else ''}: "
             f"{', '.join(parts)}" if total else "no reactions")
    mine = (f", you reacted {sc.REACTION_WORDS[p['my_reaction']]}"
            if p["my_reaction"] else "")
    where = f" in {p['group']['name']}" if p["group"] else ""
    vis = "" if p["group"] else (", everyone" if p["visibility"] == "public"
                                 else ", friends")
    n = p["comment_count"]
    what = {"music": " shared a song", "reel": " shared a reel"}.get(
        p.get("kind"), " shared a post" if p.get("shared") else "")
    who = f"{p['page']['name']} (page)" if p.get("page") else p["author"]["name"]
    head = f"{who}{what}{where}: " if with_author else ""
    body = sc.sentence(p["text"]) + " " if p["text"] else ""
    game = "It has a game: choose Open link, video or game. " \
        if p.get("game") else ""
    return (f"{head}{body}{media_text(p)}{shared_text(p.get('shared'))}{game}"
            f"{sc.ago(p['created'])}{vis}. {react}{mine}. "
            f"{n} comment{'s' if n != 1 else ''}.")


def media_text(p, label=False):
    if p.get("kind") == "music":
        name = p["title"] + (f" by {p['artist']}" if p["artist"] else "")
        how = "Press Play" if p["media"] else "It is a link: press Open"
        return f"{'Song: ' if label else ''}{sc.sentence(name)} {how}. "
    if p.get("kind") == "reel":
        return f"Video. It shows: {sc.sentence(p['description'])} "
    return ""


def shared_text(orig):
    if not orig:
        return ""
    if orig.get("missing"):
        return "The shared post is no longer available. "
    body = sc.sentence(orig["text"]) + " " if orig["text"] else ""
    return (f"Shared from {orig['author']['name']}: {body}"
            f"{media_text(orig, label=True)}")


def playable(p):
    """The post whose song or reel would play: the post or what it shares."""
    if p.get("media"):
        return p
    orig = p.get("shared")
    if orig and not orig.get("missing") and orig.get("media"):
        return orig
    return None


class PostsPanel(Gtk.Box):
    """A list of posts with the buttons for them; used by the feed, a
    group and a profile."""

    def __init__(self, win, source, composer=None, group=None,
                 empty="Nothing here yet.", page=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.win = win
        self.page = page
        self.source = source        # API path that returns {"posts": [...]}
        self.group = group
        self.posts = []
        if composer:
            self.compose = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR)
            self.compose.set_size_request(-1, 70)
            self.compose.set_accepts_tab(False)
            self.compose.get_accessible().set_name(composer)
            sc.labelled(self, composer, self.compose)
            row = Gtk.Box(spacing=6)
            if group is None and page is None:
                self.visibility = Gtk.ComboBoxText()
                self.visibility.append("friends", "Friends can see it")
                self.visibility.append("public", "Everyone can see it")
                self.visibility.set_active_id("friends")
                self.visibility.get_accessible().set_name("Who can see it")
                row.pack_start(self.visibility, False, False, 0)
            row.pack_start(sc.mnemonic_button("P_ublish", self.on_post),
                           False, False, 0)
            self.pack_start(row, False, False, 0)
        lab = Gtk.Label(label="P_osts", use_underline=True, xalign=0)
        self.list, scroll = sc.make_list("Posts", empty)
        lab.set_mnemonic_widget(self.list)
        self.list.connect("row-activated", lambda *_: self.on_comments())
        self.pack_start(lab, False, False, 0)
        self.pack_start(scroll, True, True, 0)
        buttons = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,
                              max_children_per_line=8)
        self.react_combo = Gtk.ComboBoxText()
        self.react_combo.append("", "Choose a reaction")
        for key, word in sc.REACTIONS:
            self.react_combo.append(key, word)
        self.react_combo.append("none", "Remove my reaction")
        self.react_combo.set_active_id("")
        self.react_combo.get_accessible().set_name("Choose a reaction")
        self.react_combo.connect("changed", self.on_react_combo)
        for w in (sc.mnemonic_button("_Like", self.on_like,
                                     "Like the chosen post, or take the "
                                     "like back"),
                  self.react_combo,
                  sc.mnemonic_button("Co_mments", self.on_comments,
                                     "Read and write comments. Enter in "
                                     "the list does the same."),
                  sc.mnemonic_button("S_hare", self.on_share,
                                     "Share the chosen post to your own "
                                     "news feed"),
                  sc.mnemonic_button("Pl_ay or pause", self.on_play,
                                     "Play the song or the sound of the "
                                     "reel in the chosen post"),
                  sc.mnemonic_button("Stop pla_ying", lambda:
                                     self.win.player.stop()),
                  sc.mnemonic_button("Open link, _video or game",
                                     self.on_open,
                                     "Open a song's link in the web "
                                     "browser, a reel in the video player, "
                                     "or play a game from the post"),
                  sc.mnemonic_button("_Refresh", self.refresh),
                  sc.mnemonic_button("Older p_osts", self.on_older),
                  sc.mnemonic_button("Rep_ort", self.on_report),
                  sc.mnemonic_button("_Delete", self.on_delete)):
            buttons.add(w)
        self.pack_start(buttons, False, False, 0)

    def show_posts(self, posts, keep=None):
        self.posts = posts
        sc.fill(self.list, [(post_text(p), dict(p, _key=p["id"]))
                            for p in posts], keep)

    def refresh(self, announce=True):
        keep = (sc.selected(self.list) or {}).get("id")

        def done(out, err):
            if err:
                self.win.status(str(err))
                return
            self.show_posts(out["posts"], keep)
            if announce:
                n = len(out["posts"])
                self.win.status(f"{n} post{'s' if n != 1 else ''}.", speak=False)
        self.win.client.run("GET", self.source, None, done)

    def on_older(self):
        if not self.posts:
            return
        sep = "&" if "?" in self.source else "?"

        def done(out, err):
            if err:
                self.win.status(str(err))
                return
            if not out["posts"]:
                self.win.status("There are no older posts.")
                return
            keep = (sc.selected(self.list) or {}).get("id")
            self.show_posts(self.posts + out["posts"], keep)
            self.win.status(f"{len(out['posts'])} older posts added at the "
                            "end of the list.")
        self.win.client.run("GET", f"{self.source}{sep}before="
                            f"{self.posts[-1]['id']}", None, done)

    def on_post(self):
        text = sc.text_of(self.compose).strip()
        if not text:
            self.win.status("Write something first.")
            self.compose.grab_focus()
            return
        body = {"text": text}
        if self.page is not None:
            body["page"] = self.page
        elif self.group is None:
            body["visibility"] = self.visibility.get_active_id()
        else:
            body["group"] = self.group

        def done(out, err):
            if err:
                self.win.status(str(err))
                return
            self.compose.get_buffer().set_text("")
            self.show_posts([out] + self.posts, out["id"])
            self.win.status("Posted.")
        self.win.client.run("POST", "posts", body, done)

    def chosen(self):
        p = sc.selected(self.list)
        if not p:
            self.win.status("Choose a post in the list first.")
        return p

    def react(self, kind):
        p = self.chosen()
        if not p:
            return

        def done(out, err):
            if err:
                self.win.status(str(err))
                return
            self.posts = [out if x["id"] == out["id"] else x
                          for x in self.posts]
            row = self.list.get_selected_row()
            row.data = dict(out, _key=out["id"])
            row.label.set_text(post_text(out))
            row.get_accessible().set_name(post_text(out))
            self.win.status(f"You reacted with {sc.REACTION_WORDS[kind]}."
                            if kind else "Reaction removed.")
        self.win.client.run("POST", f"posts/{p['id']}/react", {"kind": kind},
                            done)

    def on_like(self):
        p = self.chosen()
        if p:
            self.react(None if p["my_reaction"] else "like")

    def on_react_combo(self, combo):
        key = combo.get_active_id()
        if not key:
            return
        combo.set_active_id("")
        self.react(None if key == "none" else key)

    def on_comments(self):
        p = self.chosen()
        if p:
            CommentsDialog(self.win, p["id"]).run_dialog()
            self.refresh(announce=False)

    def on_report(self):
        p = self.chosen()
        if p:
            self.win.report("post", p["id"])

    def on_share(self):
        p = self.chosen()
        if not p:
            return
        orig = p.get("shared")
        if not (p["can_share"] or (orig and not orig.get("missing")
                                   and orig.get("can_share"))):
            self.win.status("Only posts for everyone can be shared.")
            return
        d = Gtk.Dialog(title="Share", transient_for=self.win, modal=True)
        d.add_button("_Cancel", Gtk.ResponseType.CANCEL)
        d.add_button("_Share now", Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.OK)
        area = d.get_content_area()
        area.set_border_width(10)
        area.set_spacing(6)
        about = Gtk.Label(label=post_text(p), xalign=0, selectable=True)
        about.set_line_wrap(True)
        area.pack_start(about, False, False, 0)
        text = sc.labelled(area, "_Say something about it (optional)",
                           Gtk.Entry(max_length=5000, activates_default=True))
        vis = Gtk.ComboBoxText()
        vis.append("friends", "Friends can see it")
        vis.append("public", "Everyone can see it")
        vis.set_active_id("friends")
        sc.labelled(area, "_Who can see your share", vis)
        d.show_all()
        text.grab_focus()
        resp = d.run()
        body = {"text": text.get_text(), "visibility": vis.get_active_id()}
        d.destroy()
        if resp != Gtk.ResponseType.OK:
            return
        self.win.client.run("POST", f"posts/{p['id']}/share", body,
                            lambda o, e: self.win.status(
                                str(e) if e else "Shared to your news feed."))

    def on_play(self):
        p = self.chosen()
        if not p:
            return
        m = playable(p)
        if not m:
            if (p.get("link") or (p.get("shared") or {}).get("link")):
                self.win.status("This song is a link. Choose Open link or "
                                "video.")
            else:
                self.win.status("This post has no song or video.")
            return
        title = m["title"] or "the reel"
        self.win.player.play(self.win.client.media_url(m), title)

    def on_open(self):
        p = self.chosen()
        if not p:
            return
        if p.get("game"):
            games.GameDialog(self.win, p["game"]).start()
            return
        orig = p.get("shared") if p.get("shared") and \
            not p["shared"].get("missing") else None
        for x in (p, orig):
            if not x:
                continue
            if x.get("kind") == "reel" and x.get("media"):
                sc.open_outside(self.win.client.media_url(x))
                self.win.status("Opening the reel in the video player.")
                return
            if x.get("link"):
                sc.open_outside(x["link"])
                self.win.status("Opening the link in the web browser.")
                return
        self.win.status("This post has no link or video to open.")

    def on_delete(self):
        p = self.chosen()
        if not p:
            return
        if not p["can_delete"]:
            self.win.status("Only the person who wrote it can delete it.")
            return
        if not sc.ask(self.win, "Delete this post?", p["text"][:200]):
            return

        def done(_out, err):
            self.win.status(str(err) if err else "Post deleted.")
            self.refresh(announce=False)
        self.win.client.run("DELETE", f"posts/{p['id']}", None, done)


class CommentsDialog(Gtk.Dialog):
    def __init__(self, win, post_id):
        super().__init__(title="Comments", transient_for=win, modal=True)
        self.win = win
        self.post_id = post_id
        self.set_default_size(560, 500)
        self.add_button("_Close", Gtk.ResponseType.CLOSE)
        area = self.get_content_area()
        area.set_border_width(10)
        area.set_spacing(6)
        self.post_label = Gtk.Label(xalign=0, selectable=True)
        self.post_label.set_line_wrap(True)
        area.pack_start(self.post_label, False, False, 0)
        lab = Gtk.Label(label="Co_mments", use_underline=True, xalign=0)
        self.list, scroll = sc.make_list("Comments", "No comments yet.")
        lab.set_mnemonic_widget(self.list)
        area.pack_start(lab, False, False, 0)
        area.pack_start(scroll, True, True, 0)
        row = Gtk.Box(spacing=6)
        row.pack_start(sc.mnemonic_button("_Delete comment", self.on_delete),
                       False, False, 0)
        row.pack_start(sc.mnemonic_button("Rep_ort comment", self.on_report),
                       False, False, 0)
        area.pack_start(row, False, False, 0)
        self.entry = sc.labelled(area, "_Write a comment, then press Enter",
                                 Gtk.Entry(max_length=2000))
        self.entry.connect("activate", lambda *_: self.on_send())
        self.load()

    def load(self, focus_entry=False):
        def done(out, err):
            if err:
                self.post_label.set_text(str(err))
                return
            self.post_label.set_text(post_text(out))
            sc.fill(self.list, [(f"{c['author']['name']}: "
                                 f"{sc.sentence(c['text'])} "
                                 f"{sc.ago(c['created'])}", c)
                                for c in out["comments"]])
            (self.entry if focus_entry or not out["comments"]
             else self.list.get_row_at_index(0) or self.entry).grab_focus()
        self.win.client.run("GET", f"posts/{self.post_id}", None, done)

    def on_send(self):
        text = self.entry.get_text().strip()
        if not text:
            return

        def done(_out, err):
            if err:
                sc.say(str(err), "important")
                return
            self.entry.set_text("")
            sc.say("Comment added.")
            self.load(focus_entry=True)
        self.win.client.run("POST", f"posts/{self.post_id}/comments",
                            {"text": text}, done)

    def on_delete(self):
        c = sc.selected(self.list)
        if not c:
            return
        if not c["can_delete"]:
            sc.say("You cannot delete this comment.")
            return
        if sc.ask(self, "Delete this comment?", c["text"][:200]):
            self.win.client.run("DELETE", f"comments/{c['id']}", None,
                                lambda o, e: self.load())

    def on_report(self):
        c = sc.selected(self.list)
        if c:
            self.win.report("comment", c["id"], parent=self)

    def run_dialog(self):
        self.show_all()
        self.run()
        self.destroy()


class MainWindow(Gtk.Window):
    def __init__(self, client):
        super().__init__(title=APP)
        self.client = client
        self.set_default_size(760, 680)
        self.connect("destroy", self.on_destroy)
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        outer.set_border_width(8)
        self.add(outer)
        self.who = Gtk.Label(xalign=0)
        outer.pack_start(self.who, False, False, 0)
        self.book = Gtk.Notebook()
        outer.pack_start(self.book, True, True, 0)
        self.status_label = Gtk.Label(xalign=0, selectable=True)
        self.status_label.set_line_wrap(True)
        outer.pack_start(self.status_label, False, False, 0)

        self.feed = PostsPanel(self, "feed", "_What would you like to share?",
                               empty="Nothing here yet. Add friends or join a "
                                     "group, and their posts show up here.")
        self.player = sc.Player(lambda t: self.status(t))
        self.add_tab(self.feed, "_News feed", self.feed.refresh)
        self.add_tab(self.build_create(), "_Create", lambda: None)
        self.add_tab(self.build_friends(), "_Friends", self.load_friends)
        self.add_tab(self.build_pokes(), "Po_kes", self.load_pokes)
        self.music = PostsPanel(self, "music", empty="No songs yet. Share "
                                "the first one with Upload a song.")
        self.music.pack_start(sc.mnemonic_button(
            "_Upload a song", lambda: self.go_create("music")), False,
            False, 0)
        self.add_tab(self.music, "Mus_ic", self.music.refresh)
        self.reels = PostsPanel(self, "reels", empty="No reels yet. Share "
                                "the first one with Upload a reel.")
        self.reels.pack_start(sc.mnemonic_button(
            "_Upload a reel", lambda: self.go_create("reel")), False,
            False, 0)
        self.add_tab(self.reels, "R_eels", self.reels.refresh)
        self.add_tab(self.build_groups(), "Gro_ups", self.load_groups)
        self.add_tab(self.build_pages(), "Page_s", self.load_pages)
        self.games = games.GamesPanel(self)
        self.add_tab(self.games, "_Games", self.games.refresh)
        self.add_tab(self.build_notes(), "No_tifications", self.load_notes)
        self.add_tab(self.build_profile(), "My _profile", self.load_profile)
        self.book.connect("switch-page", self.on_tab)
        self.profile_page = self.book.get_nth_page(self.book.get_n_pages() - 1)

        self.live = sc.Live(client, self.on_news)
        self.live.start()
        self.show_all()
        self.feed.refresh(announce=False)
        self.load_counts()
        if client.settings.pop("new_account", False):
            client.save()
            GLib.idle_add(self.welcome)

    def welcome(self):
        self.book.set_current_page(self.book.page_num(self.profile_page))
        self.status("Welcome to Always Talking With Sona! Create your profile here: your "
                    "picture, birthday, likes and more. All of it is "
                    "optional, and you can skip it.")
        self.p_name.grab_focus()
        return False

    def add_tab(self, page, title, loader):
        page.set_border_width(8)
        label = Gtk.Label(label=title, use_underline=True)
        page.loader = loader
        page.tab_label = label
        page.tab_title = title
        self.book.append_page(page, label)

    def on_tab(self, _book, page, _num):
        page.loader()

    def status(self, text, speak=True):
        self.status_label.set_text(text)
        if speak:
            sc.say(text, "important")

    def on_destroy(self, *_):
        self.live.stopped = True
        self.player.stop(quiet=True)
        Gtk.main_quit()

    def on_news(self, messages, notes):
        mine = self.client.username
        for n in notes:
            kind = n.get("kind") or ""
            sc.play(kind[6:] if kind.startswith("nudge-") else "notification")
            sc.say(n["text"])
        if any(m["author"]["username"] != mine for m in messages) and \
                not sc.messages_running():
            sc.play("message")
            m = [m for m in messages if m["author"]["username"] != mine][-1]
            sc.say(f"New message from {m['author']['name']}. Open Sona "
                   "Messages to read it.")
        if notes:
            self.load_counts()
            page = self.book.get_nth_page(self.book.get_current_page())
            if page is self.notes_page:
                self.load_notes()
            if page is self.pokes_page:
                self.load_pokes()

    def load_counts(self):
        def done(out, err):
            if err:
                return
            n = sum(1 for x in out["notifications"] if not x["read"])
            self.notes_page.tab_label.set_text_with_mnemonic(
                "No_tifications" + (f" ({n} new)" if n else ""))
        self.client.run("GET", "notifications", None, done)

        def friends(out, err):
            if err:
                return
            n = len(out["incoming"])
            self.friends_page.tab_label.set_text_with_mnemonic(
                "_Friends" + (f" ({n} request{'s' if n != 1 else ''})"
                              if n else ""))
        self.client.run("GET", "friends", None, friends)

        def nudges(out, err):
            if err:
                return
            n = len(out["received"])
            self.pokes_page.tab_label.set_text_with_mnemonic(
                "Po_kes" + (f" ({n} new)" if n else ""))
        self.client.run("GET", "nudges", None, nudges)

    def report(self, kind, item_id=None, username=None, parent=None):
        reason = sc.ask_text(parent or self, "Report",
                             "_Why are you reporting this? The "
                             "administrator will read it.")
        if not reason:
            return
        self.client.run("POST", "report", {"kind": kind, "id": item_id,
                                           "username": username,
                                           "reason": reason},
                        lambda o, e: self.status(str(e) if e else
                                                 "Thank you. The report was "
                                                 "sent."))

    # ----- create: a post, a song or a reel -----
    def build_create(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        intro = Gtk.Label(label="What do you want to create?", xalign=0)
        box.pack_start(intro, False, False, 0)
        self.c_kind = {}
        group = None
        for key, text in (("post", "_Write a post"), ("music", "Share a _song"),
                          ("reel", "Make a _reel, a short video")):
            r = Gtk.RadioButton.new_with_mnemonic_from_widget(group, text)
            group = group or r
            r.connect("toggled", lambda *_: self.c_update())
            self.c_kind[key] = r
            box.pack_start(r, False, False, 0)
        self.c_parts = {}

        def part(kinds, label, widget):
            holder = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            sc.labelled(holder, label, widget)
            box.pack_start(holder, False, False, 0)
            self.c_parts.setdefault(kinds, []).append(holder)
            return widget
        self.c_title = part("music", "Song _title", Gtk.Entry(max_length=120))
        self.c_artist = part("music", "Who made or sings it (_optional)",
                             Gtk.Entry(max_length=120))
        self.c_file = None
        self.c_file_button = Gtk.Button.new_with_mnemonic(
            "_Browse for the file")
        self.c_file_button.connect("clicked", lambda *_: self.c_choose())
        self.c_file_label = Gtk.Label(label="No file chosen.", xalign=0)
        holder = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        holder.pack_start(self.c_file_button, False, False, 0)
        holder.pack_start(self.c_file_label, False, False, 0)
        box.pack_start(holder, False, False, 0)
        self.c_parts.setdefault("music reel", []).append(holder)
        self.c_link = part("music", "Or a _link to the song, starting with "
                           "https:// (optional)", Gtk.Entry(max_length=500))
        self.c_desc = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR)
        self.c_desc.set_size_request(-1, 60)
        self.c_desc.set_accepts_tab(False)
        self.c_desc.get_accessible().set_name(
            "Describe what the video shows")
        part("reel", "_Describe what the video shows, for people who cannot "
             "see it", self.c_desc)
        self.c_text = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR)
        self.c_text.set_size_request(-1, 80)
        self.c_text.set_accepts_tab(False)
        self.c_text.get_accessible().set_name("What would you like to say?")
        part("post music reel", "What would you like to _say?", self.c_text)
        self.c_vis = Gtk.ComboBoxText()
        self.c_vis.append("friends", "Friends can see it")
        self.c_vis.append("public", "Everyone can see it")
        self.c_vis.set_active_id("friends")
        part("post music reel", "Who can s_ee it", self.c_vis)
        self.c_note = Gtk.Label(xalign=0)
        self.c_note.set_line_wrap(True)
        box.pack_start(self.c_note, False, False, 0)
        self.c_go = sc.mnemonic_button("S_hare it", self.c_submit)
        box.pack_start(self.c_go, False, False, 0)
        more = Gtk.Label(label="More to create:", xalign=0)
        box.pack_start(more, False, False, 0)
        flow = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,
                           max_children_per_line=4)
        for text, fn in (("Start a _group", self.create_group),
                         ("Make a pa_ge", self.create_page),
                         ("Make a ga_me", lambda: self.games.on_make()),
                         ("Create my _profile", lambda: self.book.set_current_page(
                             self.book.page_num(self.profile_page)))):
            flow.add(sc.mnemonic_button(text, fn))
        box.pack_start(flow, False, False, 0)
        GLib.idle_add(lambda: self.c_update() and False)
        return box

    def c_kind_now(self):
        return next(k for k, r in self.c_kind.items() if r.get_active())

    def c_update(self):
        kind = self.c_kind_now()
        for kinds, holders in self.c_parts.items():
            for h in holders:
                h.set_visible(kind in kinds.split())
        self.c_file = None
        self.c_file_label.set_text("No file chosen.")
        self.c_note.set_text({
            "post": "",
            "music": "Songs can be MP3, OGG, Opus, WAV, FLAC or M4A, up to "
                     "30 MB. Only share music you made or may share.",
            "reel": "Reels can be MP4 or WebM, up to 100 MB."}[kind])

    def go_create(self, kind):
        self.c_kind[kind].set_active(True)
        self.book.set_current_page(1)
        self.c_kind[kind].grab_focus()

    def c_choose(self):
        kind = self.c_kind_now()
        d = Gtk.FileChooserDialog(title="Choose the song" if kind == "music"
                                  else "Choose the video", transient_for=self,
                                  action=Gtk.FileChooserAction.OPEN)
        d.add_button("_Cancel", Gtk.ResponseType.CANCEL)
        d.add_button("_Choose", Gtk.ResponseType.OK)
        f = Gtk.FileFilter()
        exts = ("mp3 ogg opus wav flac m4a" if kind == "music"
                else "mp4 webm").split()
        f.set_name("Songs" if kind == "music" else "Videos")
        for e in exts:
            f.add_pattern("*." + e)
            f.add_pattern("*." + e.upper())
        d.add_filter(f)
        if d.run() == Gtk.ResponseType.OK:
            self.c_file = d.get_filename()
            self.c_file_label.set_text("Chosen: " +
                                       os.path.basename(self.c_file))
        d.destroy()

    def c_submit(self):
        kind = self.c_kind_now()
        body = {"kind": kind, "text": sc.text_of(self.c_text).strip(),
                "visibility": self.c_vis.get_active_id()}
        if kind == "post" and not body["text"]:
            self.status("Write something first.")
            self.c_text.grab_focus()
            return
        if kind == "music":
            body.update(title=self.c_title.get_text().strip(),
                        artist=self.c_artist.get_text().strip(),
                        link=self.c_link.get_text().strip())
            if not body["title"]:
                self.status("Give the song a title.")
                self.c_title.grab_focus()
                return
            if not (self.c_file or body["link"]):
                self.status("Choose a sound file or type a link.")
                return
        if kind == "reel":
            body["description"] = sc.text_of(self.c_desc).strip()
            if not self.c_file:
                self.status("Choose the video file.")
                return
            if not body["description"]:
                self.status("Describe what the video shows.")
                self.c_desc.grab_focus()
                return

        def posted(out, err):
            self.c_go.set_sensitive(True)
            if err:
                self.status(str(err))
                return
            for w in (self.c_title, self.c_artist, self.c_link):
                w.set_text("")
            self.c_text.get_buffer().set_text("")
            self.c_desc.get_buffer().set_text("")
            self.c_update()
            self.status({"post": "Posted.", "music": "Your song is shared.",
                         "reel": "Your reel is shared."}[kind])

        def uploaded(media, err):
            if err:
                self.c_go.set_sensitive(True)
                self.status(str(err))
                return
            body["media"] = media
            self.client.run("POST", "posts", body, posted)

        self.c_go.set_sensitive(False)
        if self.c_file:
            self.status("Uploading. Please wait.")
            self.client.upload(self.c_file, "audio" if kind == "music"
                               else "video", uploaded)
        else:
            self.client.run("POST", "posts", body, posted)

    def create_group(self):
        self.book.set_current_page(self.book.page_num(self.groups_page))
        self.on_new_group()

    def create_page(self):
        self.book.set_current_page(self.book.page_num(self.pages_page))
        self.on_new_page()

    # ----- pages -----
    def build_pages(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.pages_page = box
        intro = Gtk.Label(label="A page is for a club, a business, a band or "
                                "a cause. Follow a page to see its posts in "
                                "your news feed.", xalign=0)
        intro.set_line_wrap(True)
        box.pack_start(intro, False, False, 0)
        lab = Gtk.Label(label="Pages to _follow", use_underline=True, xalign=0)
        self.pages, scroll = sc.make_list("Pages", "No pages yet. Make the "
                                                   "first one.")
        lab.set_mnemonic_widget(self.pages)
        self.pages.connect("row-activated", lambda *_: self.on_open_page())
        box.pack_start(lab, False, False, 0)
        box.pack_start(scroll, True, True, 0)
        row = Gtk.Box(spacing=6)
        for w in (sc.mnemonic_button("_Open page", self.on_open_page),
                  sc.mnemonic_button("Follo_w or unfollow", self.on_follow),
                  sc.mnemonic_button("_Make a page", self.on_new_page),
                  sc.mnemonic_button("_Delete my page", self.on_delete_page)):
            row.pack_start(w, False, False, 0)
        box.pack_start(row, False, False, 0)
        return box

    def load_pages(self):
        keep = (sc.selected(self.pages) or {}).get("id")

        def done(out, err):
            if err:
                self.status(str(err))
                return
            self.page_categories = out["categories"]
            sc.fill(self.pages, [(
                f"{p['name']}, {p['category']}, {p['followers']} follower"
                f"{'s' if p['followers'] != 1 else ''}"
                f"{', your page' if p['is_owner'] else ', you follow it' if p['following'] else ''}"
                f"{'. ' + p['about'] if p['about'] else ''}",
                dict(p, _key=p["id"])) for p in out["pages"]], keep)
        self.client.run("GET", "pages", None, done)

    def on_follow(self):
        p = sc.selected(self.pages)
        if not p or p["is_owner"]:
            return
        act = "unfollow" if p["following"] else "follow"
        self.client.run("POST", f"pages/{p['id']}/{act}", None,
                        lambda o, e: (self.status(str(e) if e else (
                            f"You stopped following {p['name']}." if
                            p["following"] else f"You follow {p['name']}. "
                            "Its posts show in your news feed.")),
                            self.load_pages()))

    def on_open_page(self):
        p = sc.selected(self.pages)
        if not p:
            return
        d = Gtk.Dialog(title=p["name"], transient_for=self, modal=True)
        d.set_default_size(700, 600)
        d.add_button("_Close", Gtk.ResponseType.CLOSE)
        about = Gtk.Label(label=f"{p['name']}. {p['category']}. "
                                f"{p['followers']} followers. Made by "
                                f"{p['owner']['name']}. {p['about']}",
                          xalign=0, selectable=True)
        about.set_line_wrap(True)
        panel = PostsPanel(self, f"pages/{p['id']}",
                           f"_Post as {p['name']}" if p["is_owner"] else None,
                           page=p["id"] if p["is_owner"] else None,
                           empty="No posts on this page yet.")
        panel.set_border_width(8)
        d.get_content_area().pack_start(about, False, False, 0)
        d.get_content_area().pack_start(panel, True, True, 0)
        d.show_all()
        panel.refresh(announce=False)
        d.run()
        d.destroy()

    def on_new_page(self):
        cats = getattr(self, "page_categories", None)
        if not cats:
            try:
                cats = self.client.call("GET", "pages")["categories"]
            except sc.ApiError as e:
                self.status(str(e))
                return
        d = Gtk.Dialog(title="Make a page", transient_for=self, modal=True)
        d.add_button("_Cancel", Gtk.ResponseType.CANCEL)
        d.add_button("_Make the page", Gtk.ResponseType.OK)
        area = d.get_content_area()
        area.set_border_width(10)
        area.set_spacing(6)
        name = sc.labelled(area, "Page _name", Gtk.Entry(max_length=60))
        cat = Gtk.ComboBoxText()
        for c in cats:
            cat.append(c, c)
        cat.set_active(0)
        sc.labelled(area, "What _kind of page is it?", cat)
        about = sc.labelled(area, "What is it _about? (optional)",
                            Gtk.Entry(max_length=500))
        d.show_all()
        name.grab_focus()
        resp = d.run()
        body = {"name": name.get_text(), "category": cat.get_active_id(),
                "about": about.get_text()}
        d.destroy()
        if resp != Gtk.ResponseType.OK:
            return
        self.client.run("POST", "pages", body, lambda o, e: (
            self.status(str(e) if e else f"Your page {o['name']} is ready."),
            self.load_pages()))

    def on_delete_page(self):
        p = sc.selected(self.pages)
        if not p or not p["is_owner"]:
            self.status("Choose a page you made.")
            return
        if sc.ask(self, f"Delete the page {p['name']}?", "Its posts are "
                  "deleted too."):
            self.client.run("DELETE", f"pages/{p['id']}", None, lambda o, e: (
                self.status(str(e) if e else "The page was deleted."),
                self.load_pages()))

    # ----- pokes, kisses and hugs -----
    NUDGES = (("poke", "P_oke"), ("kiss", "_Blow a kiss"), ("hug", "Send a _hug"))
    SENT_WORDS = {"poke": "You poked", "kiss": "You blew a kiss to",
                  "hug": "You sent a hug to"}

    def build_pokes(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.pokes_page = box
        lab = Gtk.Label(label="For _you", use_underline=True, xalign=0)
        self.got, scroll = sc.make_list(
            "For you", "Nothing new. When a friend pokes you, blows you a "
            "kiss or sends you a hug, it shows here.")
        scroll.set_min_content_height(120)
        lab.set_mnemonic_widget(self.got)
        self.got.connect("row-activated", lambda *_: self.on_answer())
        box.pack_start(lab, False, False, 0)
        box.pack_start(scroll, True, True, 0)
        row = Gtk.Box(spacing=6)
        row.pack_start(sc.mnemonic_button("_Answer", self.on_answer,
                                          "Poke back, blow a kiss back or "
                                          "hug back. Enter in the list does "
                                          "the same."), False, False, 0)
        row.pack_start(sc.mnemonic_button("_Dismiss", self.on_dismiss),
                       False, False, 0)
        box.pack_start(row, False, False, 0)
        self.nudge_friend = Gtk.ComboBoxText()
        sc.labelled(box, "Send one to a friend. _Which friend:",
                    self.nudge_friend)
        row = Gtk.Box(spacing=6)
        for kind, text in self.NUDGES:
            row.pack_start(sc.mnemonic_button(
                text, lambda k=kind: self.on_nudge(k)), False, False, 0)
        box.pack_start(row, False, False, 0)
        self.sent_label = Gtk.Label(xalign=0, selectable=True)
        self.sent_label.set_line_wrap(True)
        box.pack_start(self.sent_label, False, False, 0)
        return box

    def load_pokes(self):
        def done(out, err):
            if err:
                self.status(str(err))
                return
            sc.fill(self.got, [(f"{n['person']['name']} {n['words']}. "
                                f"{sc.ago(n['created'])}. {n['answer']}?", n)
                               for n in out["received"]])
            sent = [f"{self.SENT_WORDS[n['kind']]} {n['person']['name']}"
                    for n in out["sent"]]
            self.sent_label.set_text(
                "Waiting for an answer: " + "; ".join(sent) + "."
                if sent else "Nothing you sent is waiting for an answer.")
            n = len(out["received"])
            self.pokes_page.tab_label.set_text_with_mnemonic(
                "Po_kes" + (f" ({n} new)" if n else ""))
        self.client.run("GET", "nudges", None, done)

        def friends(out, err):
            if err:
                return
            keep = self.nudge_friend.get_active_id()
            self.nudge_friend.remove_all()
            for f in out["friends"]:
                self.nudge_friend.append(f["username"], f["name"])
            if keep:
                self.nudge_friend.set_active_id(keep)
            if self.nudge_friend.get_active() < 0 and out["friends"]:
                self.nudge_friend.set_active(0)
        self.client.run("GET", "friends", None, friends)

    def send_nudge(self, username, name, kind):
        words = {"poke": f"You poked {name}.",
                 "kiss": f"You blew {name} a kiss.",
                 "hug": f"You sent {name} a hug."}[kind]

        def done(_out, err):
            if err:
                self.status(str(err))
                return
            sc.play(kind)
            self.status(words)
            self.load_pokes()
        self.client.run("POST", "nudges", {"username": username,
                                           "kind": kind}, done)

    def on_nudge(self, kind):
        username = self.nudge_friend.get_active_id()
        if not username:
            self.status("Choose a friend first. You can do this with "
                        "friends.")
            return
        self.send_nudge(username, self.nudge_friend.get_active_text(), kind)

    def on_answer(self):
        n = sc.selected(self.got)
        if not n:
            self.status("Nothing to answer.")
            return
        self.send_nudge(n["person"]["username"], n["person"]["name"],
                        n["kind"])

    def on_dismiss(self):
        n = sc.selected(self.got)
        if not n:
            return
        self.client.run("POST", f"nudges/{n['id']}/dismiss", None,
                        lambda o, e: (self.status(str(e) if e else
                                                  "Dismissed."),
                                      self.load_pokes()))

    # ----- friends -----
    def build_friends(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.friends_page = box
        row = Gtk.Box(spacing=6)
        self.search = Gtk.SearchEntry()
        self.search.get_accessible().set_name("Find people by name or user "
                                              "name")
        lab = Gtk.Label(label="Find _people:", use_underline=True)
        lab.set_mnemonic_widget(self.search)
        self.search.connect("activate", lambda *_: self.on_search())
        row.pack_start(lab, False, False, 0)
        row.pack_start(self.search, True, True, 0)
        row.pack_start(sc.mnemonic_button("_Search", self.on_search), False,
                       False, 0)
        box.pack_start(row, False, False, 0)
        lab = Gtk.Label(label="P_eople", use_underline=True, xalign=0)
        self.people, scroll = sc.make_list(
            "People", "No friends yet. Find people above.")
        lab.set_mnemonic_widget(self.people)
        self.people.connect("row-activated", lambda *_: self.on_profile())
        box.pack_start(lab, False, False, 0)
        box.pack_start(scroll, True, True, 0)
        buttons = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE,
                              max_children_per_line=6)
        for w in (sc.mnemonic_button("_Add friend or accept", self.on_add),
                  sc.mnemonic_button("_Decline, cancel or unfriend",
                                     self.on_remove),
                  sc.mnemonic_button("Send a _message", self.on_message),
                  sc.mnemonic_button("_View profile", self.on_profile),
                  sc.mnemonic_button("_Block or unblock", self.on_block),
                  sc.mnemonic_button("Show my _friends", self.load_friends)):
            buttons.add(w)
        box.pack_start(buttons, False, False, 0)
        return box

    def person_rows(self, people):
        words = {"friends": "friend", "request received":
                 "sent you a friend request", "request sent":
                 "you sent a friend request", "none": "not friends",
                 "blocked": "blocked", "you": "you"}
        return [(f"{p['name']} ({p['username']}), {words[p['relation']]}",
                 dict(p, _key=p["username"])) for p in people]

    def load_friends(self):
        keep = (sc.selected(self.people) or {}).get("username")

        def done(out, err):
            if err:
                self.status(str(err))
                return
            people = ([dict(p, relation="request received")
                       for p in out["incoming"]]
                      + [dict(p, relation="friends") for p in out["friends"]]
                      + [dict(p, relation="request sent")
                         for p in out["outgoing"]])
            sc.fill(self.people, self.person_rows(people), keep)
            self.status(f"{len(out['friends'])} friends, "
                        f"{len(out['incoming'])} friend requests.",
                        speak=False)
        self.client.run("GET", "friends", None, done)

    def on_search(self):
        q = self.search.get_text().strip()
        if not q:
            self.load_friends()
            return

        def done(out, err):
            if err:
                self.status(str(err))
                return
            sc.fill(self.people, self.person_rows(out["users"]))
            n = len(out["users"])
            self.status(f"{n} found." if n else "Nobody found.")
            if n:
                self.people.get_row_at_index(0).grab_focus()
        self.client.run("GET", "users?q=" + sc.quote(q), None, done)

    def chosen_person(self):
        p = sc.selected(self.people)
        if not p:
            self.status("Choose a person in the list first.")
        return p

    def friend_action(self, path, words):
        def done(_out, err):
            self.status(str(err) if err else words)
            if self.search.get_text().strip():
                self.on_search()
            else:
                self.load_friends()
            self.load_counts()
        self.client.run("POST", path, None, done)

    def on_add(self):
        p = self.chosen_person()
        if not p:
            return
        if p["relation"] == "request received":
            self.friend_action(f"friends/{p['username']}/accept",
                               f"You and {p['name']} are now friends.")
        elif p["relation"] == "none":
            self.friend_action(f"friends/{p['username']}/request",
                               f"Friend request sent to {p['name']}.")
        else:
            self.status(f"{p['name']}: already {p['relation']}.")

    def on_remove(self):
        p = self.chosen_person()
        if not p or p["relation"] in ("none", "you", "blocked"):
            return
        if p["relation"] == "friends" and not sc.ask(
                self, f"Unfriend {p['name']}?"):
            return
        self.friend_action(f"friends/{p['username']}/remove", "Done.")

    def on_message(self):
        p = self.chosen_person()
        if p:
            sc.open_messages(p["username"])
            self.status(f"Opening Sona Messages for {p['name']}.")

    def on_block(self):
        p = self.chosen_person()
        if not p or p["relation"] == "you":
            return
        if p["relation"] == "blocked":
            self.client.run("DELETE", f"block/{p['username']}", None,
                            lambda o, e: (self.status(str(e) if e else
                                                      "Unblocked."),
                                          self.load_friends()))
            return
        if sc.ask(self, f"Block {p['name']}?", "You will not see each "
                  "other's posts or messages, and you stop being friends."):
            self.client.run("POST", f"block/{p['username']}", None,
                            lambda o, e: (self.status(str(e) if e else
                                                      "Blocked."),
                                          self.load_friends()))

    def on_profile(self):
        p = self.chosen_person()
        if p:
            ProfileDialog(self, p["username"]).run_dialog()

    # ----- groups -----
    def build_groups(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.groups_page = box
        lab = Gtk.Label(label="_Groups", use_underline=True, xalign=0)
        self.groups, scroll = sc.make_list("Groups", "No groups yet. Start "
                                                     "the first one.")
        lab.set_mnemonic_widget(self.groups)
        self.groups.connect("row-activated", lambda *_: self.on_open_group())
        box.pack_start(lab, False, False, 0)
        box.pack_start(scroll, True, True, 0)
        row = Gtk.Box(spacing=6)
        for w in (sc.mnemonic_button("_Open group", self.on_open_group),
                  sc.mnemonic_button("_Join or leave", self.on_join),
                  sc.mnemonic_button("_Start a group", self.on_new_group)):
            row.pack_start(w, False, False, 0)
        box.pack_start(row, False, False, 0)
        return box

    def load_groups(self):
        keep = (sc.selected(self.groups) or {}).get("id")

        def done(out, err):
            if err:
                self.status(str(err))
                return
            sc.fill(self.groups, [(
                f"{g['name']}, {g['members']} member"
                f"{'s' if g['members'] != 1 else ''}"
                f"{', you are a member' if g['joined'] else ''}"
                f"{'. ' + g['about'] if g['about'] else ''}",
                dict(g, _key=g["id"])) for g in out["groups"]], keep)
        self.client.run("GET", "groups", None, done)

    def on_join(self):
        g = sc.selected(self.groups)
        if not g:
            return
        action = "leave" if g["joined"] else "join"
        self.client.run("POST", f"groups/{g['id']}/{action}", None,
                        lambda o, e: (self.status(str(e) if e else
                                                  f"You {'left' if g['joined'] else 'joined'} {g['name']}."),
                                      self.load_groups()))

    def on_open_group(self):
        g = sc.selected(self.groups)
        if not g:
            return
        if not g["joined"]:
            self.status("Join the group first to see its posts.")
            return
        d = Gtk.Dialog(title=g["name"], transient_for=self, modal=True)
        d.set_default_size(700, 600)
        d.add_button("_Close", Gtk.ResponseType.CLOSE)
        panel = PostsPanel(self, f"groups/{g['id']}", "_Post in this group",
                           group=g["id"], empty="No posts yet. Be the first.")
        panel.set_border_width(8)
        d.get_content_area().pack_start(panel, True, True, 0)
        d.show_all()
        panel.refresh(announce=False)
        d.run()
        d.destroy()

    def on_new_group(self):
        name = sc.ask_text(self, "Start a group", "Group _name")
        if not name:
            return
        about = sc.ask_text(self, "Start a group", "_What is it about? "
                            "(optional)", multiline=True) or ""
        self.client.run("POST", "groups", {"name": name, "about": about},
                        lambda o, e: (self.status(str(e) if e else
                                                  f"Group {name} started."),
                                      self.load_groups()))

    # ----- notifications -----
    def build_notes(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.notes_page = box
        lab = Gtk.Label(label="No_tifications", use_underline=True, xalign=0)
        self.notes, scroll = sc.make_list("Notifications",
                                          "No notifications yet.")
        lab.set_mnemonic_widget(self.notes)
        self.notes.connect("row-activated", lambda *_: self.on_open_note())
        box.pack_start(lab, False, False, 0)
        box.pack_start(scroll, True, True, 0)
        box.pack_start(sc.mnemonic_button("_Open", self.on_open_note), False,
                       False, 0)
        return box

    def load_notes(self):
        def done(out, err):
            if err:
                self.status(str(err))
                return
            sc.fill(self.notes, [(f"{n['text']} {sc.ago(n['created'])}"
                                  f"{'' if n['read'] else ', new'}", n)
                                 for n in out["notifications"]])
            self.client.run("POST", "notifications/read", None,
                            lambda o, e: self.load_counts())
        self.client.run("GET", "notifications", None, done)

    def on_open_note(self):
        n = sc.selected(self.notes)
        if not n:
            return
        link = n["link"]
        if link.startswith("#/post/"):
            CommentsDialog(self, int(link.split("/")[2])).run_dialog()
        elif link.startswith("#/profile/"):
            ProfileDialog(self, link.split("/")[2]).run_dialog()
        elif link == "#/admin":
            self.status("Open Always Talking With Sona in a web browser to handle reports.")

    # ----- profile and settings -----
    def build_profile(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        box.set_border_width(4)
        intro = Gtk.Label(label="Create your profile. Everything is optional "
                                "except your name.", xalign=0)
        intro.set_line_wrap(True)
        box.pack_start(intro, False, False, 0)
        self.p_photo = ""          # the picture on the server
        self.p_photo_file = None   # a new picture chosen here
        self.p_photo_label = Gtk.Label(label="No picture.", xalign=0)
        self.p_photo_label.set_line_wrap(True)
        box.pack_start(self.p_photo_label, False, False, 0)
        row = Gtk.Box(spacing=6)
        row.pack_start(sc.mnemonic_button("Choose a pi_cture",
                                          self.on_choose_photo), False,
                       False, 0)
        row.pack_start(sc.mnemonic_button("Remove my picture",
                                          self.on_remove_photo), False,
                       False, 0)
        box.pack_start(row, False, False, 0)
        self.p_alt = sc.labelled(box, "_Describe your picture, for people "
                                      "who cannot see it",
                                 Gtk.Entry(max_length=300))
        self.p_name = sc.labelled(box, "_Name", Gtk.Entry(max_length=60))
        self.p_town = sc.labelled(box, "_Where you live (optional)",
                                  Gtk.Entry(max_length=60))
        self.p_work = sc.labelled(box, "Where you wor_k (optional)",
                                  Gtk.Entry(max_length=120))
        self.p_school = sc.labelled(box, "Where you went to sc_hool "
                                         "(optional)",
                                    Gtk.Entry(max_length=120))
        self.p_month = Gtk.ComboBoxText()
        self.p_month.append("", "Not shown")
        for i, m in enumerate(("January", "February", "March", "April", "May",
                               "June", "July", "August", "September",
                               "October", "November", "December"), 1):
            self.p_month.append(f"{i:02d}", m)
        self.p_day = Gtk.ComboBoxText()
        self.p_day.append("", "Not shown")
        for d in range(1, 32):
            self.p_day.append(f"{d:02d}", str(d))
        sc.labelled(box, "_Birthday month (optional)", self.p_month)
        sc.labelled(box, "Birthday da_y", self.p_day)
        self.p_likes = sc.labelled(box, "Things you _like (optional)",
                                   Gtk.Entry(max_length=500))
        self.p_site = sc.labelled(box, "Your _website (optional)",
                                  Gtk.Entry(max_length=300))
        self.p_bio = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR)
        self.p_bio.set_size_request(-1, 80)
        self.p_bio.set_accepts_tab(False)
        self.p_bio.get_accessible().set_name("About you")
        sc.labelled(box, "_About you (optional)", self.p_bio)
        box.pack_start(sc.mnemonic_button("_Save my profile",
                                          self.on_save_profile), False,
                       False, 0)
        box.pack_start(sc.mnemonic_button("See my _posts", lambda:
                                          ProfileDialog(self,
                                                        self.client.username)
                                          .run_dialog()), False, False, 0)
        self.speak_check = Gtk.CheckButton.new_with_mnemonic(
            "Spea_k new messages and notifications")
        self.sound_check = Gtk.CheckButton.new_with_mnemonic(
            "Play so_unds for new messages and notifications")
        self.speak_check.set_active(self.client.settings.get("speak", True))
        self.sound_check.set_active(self.client.settings.get("sounds", True))
        self.speak_check.connect("toggled", self.on_checks)
        self.sound_check.connect("toggled", self.on_checks)
        box.pack_start(self.speak_check, False, False, 0)
        box.pack_start(self.sound_check, False, False, 0)
        self.server_label = Gtk.Label(xalign=0, selectable=True)
        self.server_label.set_line_wrap(True)
        box.pack_start(self.server_label, False, False, 0)
        box.pack_start(sc.mnemonic_button("Open Sona _Messages",
                                          sc.open_messages), False, False, 0)
        box.pack_start(sc.mnemonic_button("Sign _out", self.on_sign_out),
                       False, False, 0)
        box.pack_start(sc.mnemonic_button(
            "Open _Facebook", lambda: (sc.open_outside(
                "https://www.facebook.com/"), self.status(
                "Opening Facebook in your web browser.")),
            "Opens your Facebook account in the web browser. Facebook does "
            "not let other apps show your Facebook news feed or messages."),
            False, False, 0)
        box.pack_start(sc.mnemonic_button(
            "Connect Google, Facebook or Apple", self.on_connect_logins),
            False, False, 0)
        box.pack_start(sc.mnemonic_button("Delete my account",
                                          self.on_delete_account),
                       False, False, 0)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.add(box)
        return scroll

    def on_connect_logins(self):
        try:
            info = self.client.call("GET", "me/logins")
        except sc.ApiError as e:
            self.status(str(e))
            return
        linked = [p["id"] for p in info["linked"]]
        d = Gtk.Dialog(title="Connected sign-ins", transient_for=self,
                       modal=True)
        d.add_button("_Close", Gtk.ResponseType.CLOSE)
        area = d.get_content_area()
        area.set_border_width(10)
        area.set_spacing(6)
        if not info["available"]:
            text = ("Signing in with Google, Facebook or Apple is not set up "
                    "on this server yet.")
        elif linked:
            text = "Connected: " + ", ".join(p["name"] for p in
                                             info["linked"]) + "."
        else:
            text = "Nothing is connected yet."
        lab = Gtk.Label(label=text, xalign=0)
        lab.set_line_wrap(True)
        area.pack_start(lab, False, False, 0)
        first = None

        def connect(pid, name):
            try:
                t = self.client.call("POST", "auth/link-ticket",
                                     {"provider": pid, "app": "desktop"})
            except sc.ApiError as e:
                self.status(str(e))
                return
            sc.open_outside(self.client.server + t["url"])
            d.response(Gtk.ResponseType.CLOSE)
            self.status(f"Your web browser opened {name}. Sign in there to "
                        "connect it.")

        def disconnect(pid, name):
            try:
                self.client.call("DELETE", f"me/logins/{pid}")
                self.status(f"{name} is disconnected.")
            except sc.ApiError as e:
                self.status(str(e))
            d.response(Gtk.ResponseType.CLOSE)
        for p in info["available"]:
            if p["id"] in linked:
                b = Gtk.Button(label=f"Disconnect {p['name']}")
                b.connect("clicked", lambda _b, i=p["id"], n=p["name"]:
                          disconnect(i, n))
            else:
                b = Gtk.Button(label=f"Connect {p['name']}")
                b.connect("clicked", lambda _b, i=p["id"], n=p["name"]:
                          connect(i, n))
            area.pack_start(b, False, False, 0)
            first = first or b
        d.show_all()
        if first:
            first.grab_focus()
        d.run()
        d.destroy()

    def on_delete_account(self):
        try:
            info = self.client.call("GET", "me/logins")
        except sc.ApiError as e:
            self.status(str(e))
            return
        if not sc.ask(self, "Delete your account for good?",
                      "Your posts, comments, messages, songs, reels, pages "
                      "and games are deleted too. This cannot be undone."):
            return
        if info["has_password"]:
            d = Gtk.Dialog(title="Confirm with your password",
                           transient_for=self, modal=True)
            d.add_button("_Cancel", Gtk.ResponseType.CANCEL)
            d.add_button("_Delete my account", Gtk.ResponseType.OK)
            area = d.get_content_area()
            area.set_border_width(10)
            entry = sc.labelled(area, "Your _password",
                                Gtk.Entry(visibility=False))
            d.show_all()
            entry.grab_focus()
            ok = d.run() == Gtk.ResponseType.OK
            body = {"password": entry.get_text()}
            d.destroy()
            if not ok:
                return
        else:
            word = sc.ask_text(self, "Confirm", "Type the word _DELETE to "
                               "confirm")
            if not word:
                return
            body = {"confirm": word.strip().upper()}
        try:
            self.client.call("DELETE", "me", body)
        except sc.ApiError as e:
            self.status(str(e))
            return
        sc.say("Your account is deleted.", "important")
        self.client.settings.pop("token", None)
        self.client.save()
        self.destroy()

    def on_choose_photo(self):
        d = Gtk.FileChooserDialog(title="Choose a picture", transient_for=self,
                                  action=Gtk.FileChooserAction.OPEN)
        d.add_button("_Cancel", Gtk.ResponseType.CANCEL)
        d.add_button("_Choose", Gtk.ResponseType.OK)
        f = Gtk.FileFilter()
        f.set_name("Pictures")
        for e in ("png", "jpg", "jpeg", "webp", "gif"):
            f.add_pattern("*." + e)
            f.add_pattern("*." + e.upper())
        d.add_filter(f)
        if d.run() == Gtk.ResponseType.OK:
            self.p_photo_file = d.get_filename()
            self.p_photo_label.set_text(
                "New picture: " + os.path.basename(self.p_photo_file) +
                ". Describe it below, then save.")
            d.destroy()
            self.p_alt.grab_focus()
            self.status("Picture chosen. Now describe it.")
            return
        d.destroy()

    def on_remove_photo(self):
        self.p_photo = ""
        self.p_photo_file = None
        self.p_alt.set_text("")
        self.p_photo_label.set_text("No picture. Save to remove it.")
        self.status("Your picture will be removed when you save.")

    def load_profile(self):
        self.server_label.set_text(f"Signed in as {self.client.username} on "
                                   f"{self.client.server}.")

        def done(out, err):
            if err:
                self.status(str(err))
                return
            self.p_name.set_text(out["name"])
            self.p_town.set_text(out["hometown"])
            self.p_bio.get_buffer().set_text(out["bio"])
            self.p_work.set_text(out["work"])
            self.p_school.set_text(out["school"])
            self.p_likes.set_text(out["interests"])
            self.p_site.set_text(out["website"])
            m, _, d = (out["birthday"] or "-").partition("-")
            self.p_month.set_active_id(m)
            self.p_day.set_active_id(d)
            self.p_photo = out["photo"].replace("/media/", "")
            self.p_photo_file = None
            self.p_alt.set_text(out["photo_alt"])
            self.p_photo_label.set_text(
                f"Your picture: {out['photo_alt']}." if out["photo"]
                else "No picture.")
            self.who.set_text(f"Signed in as {out['name']}.")
        self.client.run("GET", "me", None, done)

    def on_save_profile(self):
        m, d = self.p_month.get_active_id() or "", self.p_day.get_active_id() or ""
        if bool(m) != bool(d):
            self.status("Choose both the month and the day of your birthday, "
                        "or neither.")
            return
        if (self.p_photo or self.p_photo_file) and \
                not self.p_alt.get_text().strip():
            self.status("Describe your picture, for people who cannot see "
                        "it.")
            self.p_alt.grab_focus()
            return
        body = {"name": self.p_name.get_text(),
                "hometown": self.p_town.get_text(),
                "work": self.p_work.get_text(),
                "school": self.p_school.get_text(),
                "birthday": f"{m}-{d}" if m else "",
                "interests": self.p_likes.get_text(),
                "website": self.p_site.get_text(),
                "bio": sc.text_of(self.p_bio),
                "photo": self.p_photo, "photo_alt": self.p_alt.get_text()}

        def saved(o, e):
            self.status(str(e) if e else "Your profile is saved.")
            if not e:
                self.load_profile()

        def uploaded(media, err):
            if err:
                self.status(str(err))
                return
            body["photo"] = media
            self.client.run("PUT", "me", body, saved)
        if self.p_photo_file:
            self.status("Uploading your picture.")
            self.client.upload(self.p_photo_file, "image", uploaded)
        else:
            self.client.run("PUT", "me", body, saved)

    def on_checks(self, *_):
        self.client.settings["speak"] = self.speak_check.get_active()
        self.client.settings["sounds"] = self.sound_check.get_active()
        self.client.save()

    def on_sign_out(self):
        if not sc.ask(self, "Sign out of Always Talking With Sona?",
                      "Sona Messages is signed out too."):
            return
        self.client.sign_out()
        self.destroy()


class ProfileDialog(Gtk.Dialog):
    def __init__(self, win, username):
        super().__init__(title="Profile", transient_for=win, modal=True)
        self.win = win
        self.set_default_size(680, 600)
        self.add_button("_Close", Gtk.ResponseType.CLOSE)
        area = self.get_content_area()
        area.set_border_width(8)
        self.about = Gtk.Label(xalign=0, selectable=True)
        self.about.set_line_wrap(True)
        area.pack_start(self.about, False, False, 0)
        mine = username == win.client.username
        self.panel = PostsPanel(win, f"users/{sc.quote(username)}",
                                "_What would you like to share?" if mine
                                else None, empty="No posts to show.")
        area.pack_start(self.panel, True, True, 0)

        def done(out, err):
            if err:
                self.about.set_text(str(err))
                return
            u = out["user"]
            rel = {"you": "This is you.", "friends": "You are friends.",
                   "none": "You are not friends yet.",
                   "request sent": "You sent a friend request.",
                   "request received": "They sent you a friend request.",
                   "blocked": "You blocked this person."}[u["relation"]]
            town = f" Lives in {u['hometown']}." if u["hometown"] else ""
            bio = f" {u['bio']}" if u["bio"] else ""
            self.about.set_text(f"{u['name']} ({u['username']}). {u['friends']}"
                                f" friends.{town}{bio} {rel}")
            self.set_title(u["name"])
            self.panel.show_posts(out["posts"])
        win.client.run("GET", f"users/{sc.quote(username)}", None, done)

    def run_dialog(self):
        self.show_all()
        self.run()
        self.destroy()


def main():
    if "--version" in sys.argv:
        print("Always Talking With Sona 1.3.0")
        return
    client = sc.Client()
    while True:
        if not sc.sign_in_if_needed(client, APP):
            return
        MainWindow(client)
        Gtk.main()
        if client.token:     # closed, not signed out
            return


if __name__ == "__main__":
    main()
