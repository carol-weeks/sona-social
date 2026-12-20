"""Always Talking With Sona desktop: the Games tab, the game window, and Make a game.

Always Talking With Sona
Copyright (C) 2026 Carol and Josh (jhdrummer3)
License: GNU Affero General Public License, version 3 (AGPL-3.0).

The games run on the server; this window only shows the text and the
choices. After each answer the new text is spoken and put in a text box
that braille displays can read, and focus goes to the first choice (or
the box to type in). There are no timers.
"""
import sona_social_client as sc
from sona_social_client import Gtk


class GamesPanel(Gtk.Box):
    def __init__(self, win):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.win = win
        intro = Gtk.Label(label="Every game is words and choices, with no "
                                "timers. Choose a game and press Enter, or "
                                "Play game.", xalign=0)
        intro.set_line_wrap(True)
        self.pack_start(intro, False, False, 0)
        lab = Gtk.Label(label="Games to _choose from", use_underline=True,
                        xalign=0)
        self.list, scroll = sc.make_list("Games", "Loading the games.")
        lab.set_mnemonic_widget(self.list)
        self.list.connect("row-activated", lambda *_: self.on_play())
        self.pack_start(lab, False, False, 0)
        self.pack_start(scroll, True, True, 0)
        row = Gtk.Box(spacing=6)
        for w in (sc.mnemonic_button("Pla_y game", self.on_play),
                  sc.mnemonic_button("_Make a game", self.on_make,
                                     "Make a trivia quiz or a \"Which one "
                                     "are you?\" test for your friends"),
                  sc.mnemonic_button("_Delete my game", self.on_delete)):
            row.pack_start(w, False, False, 0)
        self.pack_start(row, False, False, 0)

    def refresh(self):
        keep = (sc.selected(self.list) or {}).get("key")

        def done(out, err):
            if err:
                self.win.status(str(err))
                return
            rows = []
            for cat in out["categories"]:
                for g in cat["games"]:
                    rows.append((f"{g['title']}. {cat['name']}. {g['about']}"
                                 f"{' ' + g['best'] + '.' if g['best'] else ''}",
                                 dict(g, _key=g["key"], category=cat["name"])))
            for g in out["made"]:
                kind = ("Trivia quiz" if g["kind"] == "trivia"
                        else "Personality test")
                rows.append((f"{g['title']}. {kind} made by "
                             f"{g['author']['name']}. {g['about']}"
                             f"{' ' + g['best'] + '.' if g['best'] else ''}",
                             dict(g, _key=g["key"])))
            sc.fill(self.list, rows, keep)
        self.win.client.run("GET", "games", None, done)

    def on_play(self):
        g = sc.selected(self.list)
        if not g:
            self.win.status("Choose a game first.")
            return
        GameDialog(self.win, g["key"]).start()
        self.refresh()

    def on_make(self):
        d = MakeGameDialog(self.win)
        key = d.run_dialog()
        if key:
            self.refresh()
            if sc.ask(self.win, "Your game is published. Play it now?",
                      "A post about it is on your news feed."):
                GameDialog(self.win, key).start()

    def on_delete(self):
        g = sc.selected(self.list)
        if not g or not g.get("can_delete"):
            self.win.status("Choose a game you made.")
            return
        if sc.ask(self.win, f"Delete {g['title']}?"):
            self.win.client.run("DELETE", f"games/{g['key']}", None,
                                lambda o, e: (self.win.status(
                                    str(e) if e else "Deleted."),
                                    self.refresh()))


class GameDialog(Gtk.Dialog):
    """One game, played to the end."""

    def __init__(self, win, key):
        super().__init__(title="Game", transient_for=win, modal=True)
        self.win = win
        self.key = key
        self.view = None
        self.set_default_size(620, 520)
        self.add_button("_Close", Gtk.ResponseType.CLOSE)
        area = self.get_content_area()
        area.set_border_width(10)
        area.set_spacing(8)
        self.progress = Gtk.Label(xalign=0)
        area.pack_start(self.progress, False, False, 0)
        self.text = Gtk.TextView(editable=False, wrap_mode=Gtk.WrapMode.WORD)
        self.text.set_cursor_visible(True)
        self.text.set_size_request(-1, 120)
        self.text.get_accessible().set_name("Game")
        frame = Gtk.Frame()
        frame.add(self.text)
        area.pack_start(frame, False, False, 0)
        self.buttons = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,
                               spacing=4)
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.add(self.buttons)
        area.pack_start(scroll, True, True, 0)
        tools = Gtk.Box(spacing=6)
        tools.pack_start(sc.mnemonic_button("_Hear it again", self.repeat,
                                            "Say the game text again"),
                         False, False, 0)
        area.pack_start(tools, False, False, 0)

    def start(self):
        self.show_all()

        def done(out, err):
            if err:
                sc.say(str(err), "important")
                self.response(Gtk.ResponseType.CLOSE)
                return
            self.set_title(out["title"])
            self.show_view(out)
        self.win.client.run("POST", "games/play", {"key": self.key}, done)
        self.run()
        self.destroy()

    def repeat(self):
        if self.view:
            sc.say(self.view["text"], "important")

    def show_view(self, v):
        self.view = v
        self.text.get_buffer().set_text(v["text"])
        bits = [v.get("progress") or ""]
        if v.get("total") and not v["done"] and v.get("score") is not None:
            bits.append(f"Score: {v['score']}")
        self.progress.set_text(". ".join(b for b in bits if b))
        for child in self.buttons.get_children():
            child.destroy()
        first = None
        if v["input"]:
            row = Gtk.Box(spacing=6)
            entry = Gtk.Entry()
            entry.get_accessible().set_name(v["input"]["label"])
            lab = Gtk.Label(label=v["input"]["label"] + ":")
            entry.connect("activate", lambda e: self.send(e.get_text()))
            row.pack_start(lab, False, False, 0)
            row.pack_start(entry, True, True, 0)
            ok = Gtk.Button(label="Answer")
            ok.connect("clicked", lambda *_: self.send(entry.get_text()))
            row.pack_start(ok, False, False, 0)
            self.buttons.pack_start(row, False, False, 0)
            first = entry
        for c in v["choices"]:
            b = Gtk.Button(label=c["label"])
            b.get_child().set_line_wrap(True)
            b.get_child().set_xalign(0)
            b.connect("clicked", lambda _b, val=c["value"]: self.send(val))
            self.buttons.pack_start(b, False, False, 0)
            first = first or b
        if v["done"]:
            if v.get("best"):
                best = Gtk.Label(label=v["best"] + ".", xalign=0)
                self.buttons.pack_start(best, False, False, 0)
            again = Gtk.Button.new_with_mnemonic("Play _again")
            again.connect("clicked", lambda *_: self.again())
            self.buttons.pack_start(again, False, False, 0)
            first = again
            if v.get("share"):
                share = Gtk.Button.new_with_mnemonic("_Share my result")
                share.connect("clicked", lambda *_: self.share())
                self.buttons.pack_start(share, False, False, 0)
            sc.play("notification" if v.get("total") and
                    v.get("score") == v.get("total") else "sent")
        self.buttons.show_all()
        sc.say(v["text"], "important")
        if first is not None:
            first.grab_focus()

    def send(self, value):
        if self.view is None or self.view["done"]:
            return

        def done(out, err):
            if err:
                sc.say(str(err), "important")
                return
            self.show_view(out)
        self.win.client.run("POST", f"games/session/{self.view['session']}",
                            {"answer": value}, done)

    def again(self):
        def done(out, err):
            if err:
                sc.say(str(err), "important")
                return
            self.show_view(out)
        self.win.client.run("POST", "games/play", {"key": self.key}, done)

    def share(self):
        self.win.client.run(
            "POST", f"games/session/{self.view['session']}/share",
            {"visibility": "friends"},
            lambda o, e: sc.say(str(e) if e else "Your result is shared with "
                                "your friends.", "important"))


class MakeGameDialog(Gtk.Dialog):
    """Make a trivia quiz or a "Which one are you?" test."""

    def __init__(self, win):
        super().__init__(title="Make a game", transient_for=win, modal=True)
        self.win = win
        self.results = []      # {"name", "about"}
        self.questions = []    # trivia: {"q", "choices", "answer"};
        #                        test: {"q", "choices": [{"text","result"}]}
        self.set_default_size(620, 620)
        self.add_button("_Cancel", Gtk.ResponseType.CANCEL)
        self.publish = self.add_button("_Publish", Gtk.ResponseType.OK)
        area = self.get_content_area()
        area.set_border_width(10)
        area.set_spacing(6)
        self.trivia = Gtk.RadioButton.new_with_mnemonic(
            None, "A _trivia quiz: questions with one right answer")
        self.test = Gtk.RadioButton.new_with_mnemonic_from_widget(
            self.trivia, "A \"_Which one are you?\" test: each answer leads "
                         "to a result")
        self.trivia.connect("toggled", lambda *_: self.update())
        area.pack_start(self.trivia, False, False, 0)
        area.pack_start(self.test, False, False, 0)
        self.title_entry = sc.labelled(area, "_Name of the game",
                                       Gtk.Entry(max_length=100))
        self.about = sc.labelled(area, "What is it _about? (optional)",
                                 Gtk.Entry(max_length=500))
        self.vis = Gtk.ComboBoxText()
        self.vis.append("friends", "Friends can play it")
        self.vis.append("public", "Everyone can play it")
        self.vis.set_active_id("friends")
        sc.labelled(area, "_Who can play it", self.vis)
        self.results_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL,
                                   spacing=4)
        lab = Gtk.Label(label="_Results (2 to 6)", use_underline=True,
                        xalign=0)
        self.results_list, scroll = sc.make_list(
            "Results", "No results yet. Add at least two.")
        scroll.set_min_content_height(80)
        lab.set_mnemonic_widget(self.results_list)
        self.results_box.pack_start(lab, False, False, 0)
        self.results_box.pack_start(scroll, True, True, 0)
        row = Gtk.Box(spacing=6)
        row.pack_start(sc.mnemonic_button("Add a res_ult", self.add_result),
                       False, False, 0)
        row.pack_start(sc.mnemonic_button("Remove the chosen resu_lt",
                                          self.remove_result), False, False,
                       0)
        self.results_box.pack_start(row, False, False, 0)
        area.pack_start(self.results_box, False, False, 0)
        lab = Gtk.Label(label="_Questions", use_underline=True, xalign=0)
        self.q_list, scroll = sc.make_list(
            "Questions", "No questions yet. Choose Add a question.")
        scroll.set_min_content_height(120)
        lab.set_mnemonic_widget(self.q_list)
        area.pack_start(lab, False, False, 0)
        area.pack_start(scroll, True, True, 0)
        row = Gtk.Box(spacing=6)
        row.pack_start(sc.mnemonic_button("A_dd a question",
                                          self.add_question), False, False, 0)
        row.pack_start(sc.mnemonic_button("Remove the chosen questi_on",
                                          self.remove_question), False,
                       False, 0)
        area.pack_start(row, False, False, 0)

    def is_test(self):
        return self.test.get_active()

    def update(self):
        self.results_box.set_visible(self.is_test())
        self.questions = []
        self.redraw()

    def redraw(self):
        sc.fill(self.results_list, [(f"Result {i + 1}: {r['name']}. "
                                     f"{r['about']}", r)
                                    for i, r in enumerate(self.results)])
        rows = []
        for i, q in enumerate(self.questions):
            if self.is_test():
                ans = "; ".join(f"{c['text']} leads to "
                                f"{self.results[c['result']]['name']}"
                                for c in q["choices"])
            else:
                ans = "; ".join(c + (" (right)" if j == q["answer"] else "")
                                for j, c in enumerate(q["choices"]))
            rows.append((f"Question {i + 1}: {q['q']} Answers: {ans}.", q))
        sc.fill(self.q_list, rows)

    def add_result(self):
        if len(self.results) >= 6:
            sc.say("A test has at most 6 results.", "important")
            return
        name = sc.ask_text(self, "Add a result", "_Name of the result, like "
                           "Summer")
        if not name:
            return
        about = sc.ask_text(self, "Add a result", f"_What does {name} mean?",
                            multiline=True)
        if not about:
            return
        self.results.append({"name": name, "about": about})
        self.redraw()

    def remove_result(self):
        r = sc.selected(self.results_list)
        if r is None:
            return
        i = self.results.index(r)
        self.results.pop(i)
        # answers that led to it are gone with it
        self.questions = [q for q in self.questions if all(
            c["result"] != i for c in q["choices"])]
        for q in self.questions:
            for c in q["choices"]:
                if c["result"] > i:
                    c["result"] -= 1
        self.redraw()

    def add_question(self):
        if self.is_test() and len(self.results) < 2:
            sc.say("Add at least two results first.", "important")
            return
        d = Gtk.Dialog(title="Add a question", transient_for=self, modal=True)
        d.add_button("_Cancel", Gtk.ResponseType.CANCEL)
        d.add_button("_Add", Gtk.ResponseType.OK)
        area = d.get_content_area()
        area.set_border_width(10)
        area.set_spacing(4)
        q = sc.labelled(area, "The _question", Gtk.Entry(max_length=300))
        answers, picks = [], []
        for i in range(4):
            answers.append(sc.labelled(area, f"Answer _{i + 1}"
                                       + (" (optional)" if i > 1 else ""),
                                       Gtk.Entry(max_length=150)))
            if self.is_test():
                combo = Gtk.ComboBoxText()
                for j, r in enumerate(self.results):
                    combo.append(str(j), r["name"])
                combo.set_active(min(i, len(self.results) - 1))
                combo.get_accessible().set_name(
                    f"Answer {i + 1} leads to")
                lab = Gtk.Label(label=f"Answer {i + 1} leads to:", xalign=0)
                area.pack_start(lab, False, False, 0)
                area.pack_start(combo, False, False, 0)
                picks.append(combo)
        if not self.is_test():
            right = Gtk.ComboBoxText()
            for i in range(4):
                right.append(str(i), f"Answer {i + 1}")
            right.set_active(0)
            sc.labelled(area, "Which answer is _right?", right)
        d.show_all()
        q.grab_focus()
        resp = d.run()
        texts = [a.get_text().strip() for a in answers]
        question = q.get_text().strip()
        result = None
        if resp == Gtk.ResponseType.OK:
            filled = [i for i, t in enumerate(texts) if t]
            if not question or len(filled) < 2:
                sc.say("A question needs words and at least two answers.",
                       "important")
            elif self.is_test():
                result = {"q": question, "choices": [
                    {"text": texts[i], "result": int(picks[i].get_active_id())}
                    for i in filled]}
            else:
                r = int(right.get_active_id())
                if r not in filled:
                    sc.say("The right answer is empty. Try again.",
                           "important")
                else:
                    result = {"q": question,
                              "choices": [texts[i] for i in filled],
                              "answer": filled.index(r)}
        d.destroy()
        if result:
            self.questions.append(result)
            self.redraw()

    def remove_question(self):
        q = sc.selected(self.q_list)
        if q is not None:
            self.questions.remove(q)
            self.redraw()

    def run_dialog(self):
        self.show_all()
        self.update()
        self.title_entry.grab_focus()
        while True:
            resp = self.run()
            if resp != Gtk.ResponseType.OK:
                self.destroy()
                return None
            body = {"kind": "personality" if self.is_test() else "trivia",
                    "title": self.title_entry.get_text(),
                    "about": self.about.get_text(),
                    "visibility": self.vis.get_active_id(),
                    "data": {"questions": self.questions}}
            if self.is_test():
                body["data"]["results"] = self.results
            try:
                out = self.win.client.call("POST", "games", body)
            except sc.ApiError as e:
                sc.say(str(e), "important")
                sc.message(self, "The game is not ready yet", str(e))
                continue
            self.destroy()
            return out["key"]
