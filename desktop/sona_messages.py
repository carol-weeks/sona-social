#!/usr/bin/env python3
"""Sona Messages: private chats and group chats with Always Talking With Sona friends,
made for screen readers.

Always Talking With Sona
Copyright (C) 2026 Carol and Josh (jhdrummer3)
License: GNU Affero General Public License, version 3 (AGPL-3.0).

Keys: F6 moves between the conversations, the messages and the box to
write in. Enter sends. Every new message is spoken and has a sound
(both can be turned off in Always Talking With Sona, My profile).

sona-messages --to USERNAME opens a chat with that person.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
for _lib in (os.path.join(HERE, "..", "lib", "sona-social"), HERE):
    if os.path.exists(os.path.join(_lib, "sona_social_client.py")):
        sys.path.insert(0, _lib)
        break
import sona_social_client as sc  # noqa: E402
from sona_social_client import Gdk, GLib, Gtk  # noqa: E402

APP = "Sona Messages"


def conv_text(c):
    unread = f", {c['unread']} new" if c["unread"] else ""
    kind = "group chat, " if c["is_group"] else ""
    if c["last"]:
        last = (f". Last: {c['last']['author']['name']}: "
                f"{c['last']['text'][:80]}, {sc.ago(c['last']['created'])}")
    else:
        last = ". No messages yet"
    return f"{c['title']}, {kind}{len(c['members'])} people{unread}{last}"


class MainWindow(Gtk.Window):
    def __init__(self, client, open_with=None):
        super().__init__(title=APP)
        self.client = client
        self.current = None          # the open conversation
        self.convs = []
        self.set_default_size(820, 600)
        self.connect("destroy", self.on_destroy)
        self.connect("key-press-event", self.on_key)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        outer.set_border_width(8)
        self.add(outer)
        paned = Gtk.Paned()
        outer.pack_start(paned, True, True, 0)

        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        lab = Gtk.Label(label="_Conversations", use_underline=True, xalign=0)
        self.conv_list, scroll = sc.make_list(
            "Conversations", "No conversations yet. Choose New message.")
        lab.set_mnemonic_widget(self.conv_list)
        self.conv_list.connect("row-selected", self.on_conv_selected)
        self.conv_list.connect("row-activated",
                               lambda *_: self.entry.grab_focus())
        left.pack_start(lab, False, False, 0)
        left.pack_start(scroll, True, True, 0)
        left.pack_start(sc.mnemonic_button("_New message", self.on_new,
                                           "Start a chat with one person or "
                                           "a group"), False, False, 0)
        left.pack_start(sc.mnemonic_button("_Leave group chat",
                                           self.on_leave), False, False, 0)
        left.set_size_request(280, -1)
        paned.pack1(left, False, False)

        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.title_label = Gtk.Label(label="Choose a conversation.", xalign=0)
        self.title_label.set_line_wrap(True)
        right.pack_start(self.title_label, False, False, 0)
        lab = Gtk.Label(label="_Messages", use_underline=True, xalign=0)
        self.msg_list, self.msg_scroll = sc.make_list(
            "Messages", "No messages yet. Say hello.")
        self.msg_list.set_selection_mode(Gtk.SelectionMode.SINGLE)
        lab.set_mnemonic_widget(self.msg_list)
        right.pack_start(lab, False, False, 0)
        right.pack_start(self.msg_scroll, True, True, 0)
        self.entry = sc.labelled(right, "_Write a message, then press Enter",
                                 Gtk.Entry(max_length=4000))
        self.entry.connect("activate", lambda *_: self.on_send())
        row = Gtk.Box(spacing=6)
        row.pack_start(sc.mnemonic_button("_Send", self.on_send), False,
                       False, 0)
        row.pack_start(sc.mnemonic_button("_Report message", self.on_report),
                       False, False, 0)
        row.pack_start(sc.mnemonic_button("Open _Always Talking With Sona",
                                          self.open_social), False, False, 0)
        right.pack_start(row, False, False, 0)
        paned.pack2(right, True, False)

        self.status_label = Gtk.Label(xalign=0, selectable=True)
        self.status_label.set_line_wrap(True)
        outer.pack_start(self.status_label, False, False, 0)

        self.live = sc.Live(client, self.on_news)
        self.live.start()
        self.show_all()
        if open_with:
            self.start_chat([open_with], "")
        else:
            self.load_conversations()

    # ---------- helpers ----------
    def status(self, text, speak=True):
        self.status_label.set_text(text)
        if speak:
            sc.say(text, "important")

    def on_destroy(self, *_):
        self.live.stopped = True
        Gtk.main_quit()

    def on_key(self, _w, event):
        if event.keyval == Gdk.KEY_F6:
            order = [self.conv_list, self.msg_list, self.entry]
            focus = self.get_focus()
            idx = 0
            for i, w in enumerate(order):
                if focus is w or (focus is not None and focus.is_ancestor(w)):
                    idx = i + 1
            target = order[idx % len(order)]
            if target is self.conv_list or target is self.msg_list:
                row = target.get_selected_row() or target.get_row_at_index(
                    len(target.get_children()) - 1 if target is self.msg_list
                    else 0)
                (row or target).grab_focus()
            else:
                target.grab_focus()
            return True
        return False

    def open_social(self):
        exe = sc.find_program("sona-social", "sona_social.py")
        if not exe:
            return
        try:
            subprocess.Popen([exe], start_new_session=True,
                             stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
        except OSError:
            pass

    # ---------- conversations ----------
    def load_conversations(self, select=None):
        keep = select or (self.current or {}).get("id")

        def done(out, err):
            if err:
                self.status(str(err))
                return
            self.convs = out["conversations"]
            self.filling = True
            sc.fill(self.conv_list, [(conv_text(c), dict(c, _key=c["id"]))
                                     for c in self.convs], keep)
            self.filling = False
            if select:
                self.on_conv_selected(self.conv_list,
                                      self.conv_list.get_selected_row())
        self.client.run("GET", "conversations", None, done)

    def on_conv_selected(self, _lb, row):
        if getattr(self, "filling", False) or row is None:
            return
        c = row.data
        if self.current and self.current["id"] == c["id"] and \
                self.msg_list.get_children():
            return
        self.current = c
        self.load_messages()

    def load_messages(self):
        c = self.current

        def done(out, err):
            if err:
                self.status(str(err))
                return
            if not self.current or self.current["id"] != c["id"]:
                return
            conv = out["conversation"]
            people = ", ".join(m["name"] for m in conv["members"])
            self.title_label.set_text(
                f"{conv['title']}. {'Group chat with' if conv['is_group'] else 'Chat with'} "
                f"{people}.")
            for child in self.msg_list.get_children():
                child.destroy()
            for m in out["messages"]:
                self.add_message(m)
            self.scroll_down()
            self.client.run("POST", f"conversations/{c['id']}/read", None,
                            lambda o, e: None)
            if c.get("unread"):
                c["unread"] = 0
                row = self.conv_list.get_selected_row()
                if row is not None:
                    row.label.set_text(conv_text(dict(conv, unread=0)))
                    row.get_accessible().set_name(conv_text(dict(conv,
                                                                 unread=0)))
        self.client.run("GET", f"conversations/{c['id']}/messages", None, done)

    def message_text(self, m):
        who = "You" if m["author"]["username"] == self.client.username \
            else m["author"]["name"]
        return f"{who}: {sc.sentence(m['text'])} {sc.ago(m['created'])}"

    def add_message(self, m):
        if any(getattr(r, "data", {}).get("id") == m["id"]
               for r in self.msg_list.get_children()):
            return
        row = sc.row_with_text(self.message_text(m), m)
        self.msg_list.add(row)
        row.show_all()

    def scroll_down(self):
        adj = self.msg_scroll.get_vadjustment()
        GLib.idle_add(lambda: adj.set_value(adj.get_upper()) and False)

    def on_send(self):
        text = self.entry.get_text().strip()
        if not text:
            return
        if not self.current:
            self.status("Choose a conversation first, or New message.")
            return
        c = self.current
        self.entry.set_sensitive(False)

        def done(out, err):
            self.entry.set_sensitive(True)
            self.entry.grab_focus()
            if err:
                self.status(str(err))
                return
            self.entry.set_text("")
            if self.current and self.current["id"] == c["id"]:
                self.add_message(out)
                self.scroll_down()
            sc.play("sent")
            self.load_conversations()
        self.client.run("POST", f"conversations/{c['id']}/messages",
                        {"text": text}, done)

    def on_news(self, messages, _notes):
        mine = self.client.username
        changed = False
        for m in messages:
            if self.current and m["conversation"] == self.current["id"]:
                self.add_message(m)
                self.scroll_down()
                if m["author"]["username"] != mine:
                    self.client.run("POST", f"conversations/{m['conversation']}"
                                    "/read", None, lambda o, e: None)
            if m["author"]["username"] != mine:
                changed = True
                sc.play("message")
                sc.say(f"{m['author']['name']}: {m['text'][:200]}")
        if changed or messages:
            self.load_conversations()

    def start_chat(self, usernames, title):
        def done(out, err):
            if err:
                self.status(str(err))
                return
            self.current = None
            self.load_conversations(select=out["id"])
            self.entry.grab_focus()
            self.status(f"Chat with {out['title']} is open. Write your "
                        "message and press Enter.")
        self.client.run("POST", "conversations", {"usernames": usernames,
                                                  "title": title}, done)

    def on_new(self):
        d = Gtk.Dialog(title="New message", transient_for=self, modal=True)
        d.add_button("_Cancel", Gtk.ResponseType.CANCEL)
        d.add_button("_Start", Gtk.ResponseType.OK)
        d.set_default_response(Gtk.ResponseType.OK)
        area = d.get_content_area()
        area.set_border_width(10)
        area.set_spacing(6)
        friends, scroll = sc.make_list("Friends", "No friends yet. Add "
                                                  "friends in Always Talking With Sona.")
        friends.set_selection_mode(Gtk.SelectionMode.MULTIPLE)
        friends.set_activate_on_single_click(False)
        scroll.set_min_content_height(200)
        lab = Gtk.Label(label="_Friends. Choose one, or hold Control and "
                              "press Space to choose more for a group chat.",
                        use_underline=True, xalign=0)
        lab.set_line_wrap(True)
        lab.set_mnemonic_widget(friends)
        area.pack_start(lab, False, False, 0)
        area.pack_start(scroll, True, True, 0)
        other = sc.labelled(area, "Or _type user names, separated by commas",
                            Gtk.Entry(activates_default=True))
        title = sc.labelled(area, "Group chat _name (optional)",
                            Gtk.Entry(max_length=60, activates_default=True))
        friends.connect("row-activated",
                        lambda *_: d.response(Gtk.ResponseType.OK))

        def got(out, err):
            if not err:
                sc.fill(friends, [(f"{p['name']} ({p['username']})", p)
                                  for p in out["friends"]])
                friends.unselect_all()
                first = friends.get_row_at_index(0)
                if first is not None:
                    friends.select_row(first)
                    first.grab_focus()
        self.client.run("GET", "friends", None, got)
        d.show_all()
        other.grab_focus()
        resp = d.run()
        names = [r.data["username"] for r in friends.get_selected_rows()]
        names += [n.strip().lstrip("@") for n in other.get_text().split(",")
                  if n.strip()]
        group_title = title.get_text().strip()
        d.destroy()
        if resp == Gtk.ResponseType.OK and names:
            self.start_chat(sorted(set(names)), group_title)

    def on_leave(self):
        c = self.current
        if not c or not c["is_group"]:
            self.status("Choose a group chat first.")
            return
        if not sc.ask(self, f"Leave {c['title']}?"):
            return

        def done(_out, err):
            self.status(str(err) if err else f"You left {c['title']}.")
            self.current = None
            for child in self.msg_list.get_children():
                child.destroy()
            self.title_label.set_text("Choose a conversation.")
            self.load_conversations()
        self.client.run("POST", f"conversations/{c['id']}/leave", None, done)

    def on_report(self):
        m = sc.selected(self.msg_list)
        if not m:
            self.status("Choose a message in the list first.")
            return
        reason = sc.ask_text(self, "Report message",
                             "_Why are you reporting this message? The "
                             "administrator will read it.")
        if reason:
            self.client.run("POST", "report", {"kind": "message",
                                               "id": m["id"],
                                               "reason": reason},
                            lambda o, e: self.status(
                                str(e) if e else "Thank you. The report was "
                                                 "sent."))


def main():
    if "--version" in sys.argv:
        print("Sona Messages 1.3.0")
        return
    to = None
    if "--to" in sys.argv:
        i = sys.argv.index("--to")
        to = sys.argv[i + 1] if i + 1 < len(sys.argv) else None
    client = sc.Client()
    if not sc.sign_in_if_needed(client, APP):
        return
    MainWindow(client, to)
    Gtk.main()


if __name__ == "__main__":
    main()
