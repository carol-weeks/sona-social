// Sona Social web page: news feed, friends, groups, notifications and
// Sona Messages, in one page made for screen readers.
// Copyright (C) 2026 Carol and Josh (jhdrummer3). AGPL-3.0.
"use strict";

const REACTION_WORDS = { like: "Like", love: "Love", laugh: "Laugh",
                         wow: "Wow", sad: "Sad", care: "Care" };
const state = {
  token: localStorage.getItem("sonaSocialToken"),
  me: null, lastMessage: 0, lastNote: 0, polling: false, view: "",
  openConversation: null, sounds: localStorage.getItem("sonaSocialSounds") !== "off",
};
const main = () => document.getElementById("main");

// ---------- small helpers ----------
function el(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "text") e.textContent = v;
    else e.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) {
    if (kid === null || kid === undefined || kid === false) continue;
    e.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  }
  return e;
}

function announce(text, urgent) {
  const box = document.getElementById(urgent ? "alert" : "announce");
  box.textContent = "";
  setTimeout(() => { box.textContent = text; }, 50);
}

function ago(seconds) {
  const s = Math.max(0, Date.now() / 1000 - seconds);
  if (s < 60) return "just now";
  if (s < 3600) { const m = Math.floor(s / 60); return `${m} minute${m > 1 ? "s" : ""} ago`; }
  if (s < 86400) { const h = Math.floor(s / 3600); return `${h} hour${h > 1 ? "s" : ""} ago`; }
  const d = new Date(seconds * 1000);
  return d.toLocaleDateString(undefined, { month: "long", day: "numeric", year: "numeric" });
}

function play(name) {
  if (!state.sounds) return;
  try { new Audio(`sounds/${name}.wav`).play().catch(() => {}); } catch (e) { /* no sound */ }
}

async function api(method, path, body) {
  const opts = { method, headers: {} };
  if (state.token) opts.headers.Authorization = "Bearer " + state.token;
  if (body !== undefined) {
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(body);
  }
  let res;
  try { res = await fetch("/api/" + path, opts); }
  catch (e) { throw new Error("Sona Social cannot be reached. Check the internet connection."); }
  const data = await res.json().catch(() => ({}));
  if (res.status === 401 && state.token && !path.startsWith("login")) {
    signedOut();
    throw new Error(data.error || "Please sign in again.");
  }
  if (!res.ok) throw new Error(data.error || "Something went wrong.");
  return data;
}

// Show a page: a heading that gets focus, so the screen reader starts there.
function page(title, ...content) {
  document.title = `${title} - Sona Social`;
  const m = main();
  m.replaceChildren(el("h1", { tabindex: "-1", id: "page-title", text: title }), ...content);
  document.getElementById("page-title").focus();
}

function errorBox(err) {
  return el("p", { class: "error", role: "alert", text: err.message || String(err) });
}

async function guard(fn, button) {
  if (button) button.disabled = true;
  try { return await fn(); }
  catch (err) { announce(err.message, true); }
  finally { if (button) button.disabled = false; }
}

function personLink(p) {
  return el("a", { href: `#/profile/${p.username}`, text: p.name });
}

// ---------- signing in ----------
function signedOut() {
  state.token = null; state.me = null;
  localStorage.removeItem("sonaSocialToken");
  document.getElementById("nav").hidden = true;
  location.hash = "#/signin";
}

function viewSignin() {
  const signin = el("form", { class: "card", "aria-labelledby": "h-signin" },
    el("h2", { id: "h-signin", text: "Sign in" }),
    el("label", { for: "si-user", text: "User name" }),
    el("input", { id: "si-user", autocomplete: "username", required: true }),
    el("label", { for: "si-pass", text: "Password" }),
    el("input", { id: "si-pass", type: "password", autocomplete: "current-password", required: true }),
    el("button", { type: "submit", text: "Sign in" }));
  signin.addEventListener("submit", (ev) => {
    ev.preventDefault();
    guard(async () => {
      const r = await api("POST", "login", {
        username: signin.querySelector("#si-user").value,
        password: signin.querySelector("#si-pass").value });
      await signedIn(r);
    }, signin.querySelector("button"));
  });
  const join = el("form", { class: "card", "aria-labelledby": "h-join" },
    el("h2", { id: "h-join", text: "Create a new account" }),
    el("label", { for: "su-name", text: "Your name, as friends will see it" }),
    el("input", { id: "su-name", autocomplete: "name", required: true, maxlength: "60" }),
    el("label", { for: "su-user", text: "User name: 3 to 30 small letters, numbers, dots or underscores" }),
    el("input", { id: "su-user", autocomplete: "username", required: true, maxlength: "30" }),
    el("label", { for: "su-pass", text: "Password: at least 8 letters" }),
    el("input", { id: "su-pass", type: "password", autocomplete: "new-password", required: true, minlength: "8" }),
    el("button", { type: "submit", text: "Create account" }));
  join.addEventListener("submit", (ev) => {
    ev.preventDefault();
    guard(async () => {
      const r = await api("POST", "signup", {
        name: join.querySelector("#su-name").value,
        username: join.querySelector("#su-user").value,
        password: join.querySelector("#su-pass").value });
      await signedIn(r);
      announce("Your account is ready. Welcome to Sona Social.");
    }, join.querySelector("button"));
  });
  page("Welcome to Sona Social",
    el("p", { text: "Share news with friends, join groups, and send messages. Made for screen readers." }),
    signin, join);
}

async function signedIn(r) {
  state.token = r.token;
  localStorage.setItem("sonaSocialToken", r.token);
  await loadMe();
  location.hash = "#/feed";
}

async function loadMe() {
  state.me = await api("GET", "me");
  document.getElementById("nav").hidden = false;
  document.getElementById("nav-admin").hidden = !state.me.is_admin;
  startPolling();
  refreshCounts();
}

// ---------- posts ----------
function reactionSummary(post) {
  const parts = Object.entries(post.reactions).filter(([, n]) => n > 0)
    .map(([k, n]) => `${n} ${REACTION_WORDS[k].toLowerCase()}`);
  const total = Object.values(post.reactions).reduce((a, b) => a + b, 0);
  const r = total ? `${total} reaction${total > 1 ? "s" : ""}: ${parts.join(", ")}.` : "No reactions yet.";
  const c = `${post.comment_count} comment${post.comment_count === 1 ? "" : "s"}.`;
  return `${r} ${c}`;
}

function postCard(post, opts = {}) {
  const heading = opts.top ? "h2" : "h3";
  const where = post.group ? el("span", {}, " in ", el("a", { href: `#/group/${post.group.id}`, text: post.group.name })) : "";
  const vis = post.group ? "" : (post.visibility === "public" ? ", everyone" : ", friends");
  const summary = el("p", { class: "summary", text: reactionSummary(post) });
  const like = el("button", { type: "button", class: "plain", "aria-pressed": post.my_reaction ? "true" : "false",
    text: post.my_reaction ? `You reacted: ${REACTION_WORDS[post.my_reaction]}` : "Like" });
  const pick = el("select", { "aria-label": "Choose a reaction" },
    el("option", { value: "", text: "More reactions" }),
    Object.entries(REACTION_WORDS).map(([k, w]) => el("option", { value: k, text: w })),
    el("option", { value: "none", text: "Remove my reaction" }));
  async function react(kind) {
    const p = await api("POST", `posts/${post.id}/react`, { kind });
    Object.assign(post, p);
    summary.textContent = reactionSummary(post);
    like.setAttribute("aria-pressed", post.my_reaction ? "true" : "false");
    like.textContent = post.my_reaction ? `You reacted: ${REACTION_WORDS[post.my_reaction]}` : "Like";
    announce(kind ? `You reacted with ${REACTION_WORDS[kind]}.` : "Reaction removed.");
  }
  like.addEventListener("click", () => guard(() => react(post.my_reaction ? null : "like"), like));
  pick.addEventListener("change", () => {
    const v = pick.value; pick.value = "";
    if (v) guard(() => react(v === "none" ? null : v));
  });
  const actions = el("div", { class: "actions" }, like, pick,
    opts.top ? null : el("a", { href: `#/post/${post.id}`, text: "Comments" }),
    el("button", { type: "button", class: "plain", text: "Report", onclick: () => report("post", post.id) }),
    post.can_delete ? el("button", { type: "button", class: "plain", text: "Delete",
      onclick: async (ev) => {
        if (!confirm("Delete this post?")) return;
        await guard(async () => {
          await api("DELETE", `posts/${post.id}`);
          announce("Post deleted.");
          if (opts.top) location.hash = "#/feed"; else ev.target.closest("article").remove();
        });
      } }) : null);
  return el("article", { "aria-labelledby": `post-${post.id}-h` },
    el(heading, { id: `post-${post.id}-h` }, personLink(post.author), where),
    el("p", { class: "meta", text: `${ago(post.created)}${vis}` }),
    el("p", { class: "text", text: post.text }),
    summary, actions);
}

function composer(groupId, onPosted) {
  const id = "compose-" + (groupId || "feed");
  const form = el("form", { class: "card", "aria-labelledby": id + "-h" },
    el("h2", { id: id + "-h", text: groupId ? "Post in this group" : "Share something" }),
    el("label", { for: id, text: "What would you like to share?" }),
    el("textarea", { id, required: true, maxlength: "5000" }),
    groupId ? null : el("label", { for: id + "-vis", text: "Who can see it" }),
    groupId ? null : el("select", { id: id + "-vis" },
      el("option", { value: "friends", text: "Friends" }),
      el("option", { value: "public", text: "Everyone" })),
    el("button", { type: "submit", text: "Post" }));
  form.addEventListener("submit", (ev) => {
    ev.preventDefault();
    guard(async () => {
      const body = { text: form.querySelector("textarea").value };
      if (groupId) body.group = groupId;
      else body.visibility = form.querySelector("select").value;
      const p = await api("POST", "posts", body);
      form.querySelector("textarea").value = "";
      announce("Posted.");
      onPosted(p);
    }, form.querySelector("button[type=submit]"));
  });
  return form;
}

function postList(posts, emptyText) {
  const list = el("div", { id: "posts" });
  if (!posts.length) list.append(el("p", { text: emptyText }));
  posts.forEach((p) => list.append(postCard(p)));
  return list;
}

async function viewFeed() {
  const data = await api("GET", "feed");
  const list = postList(data.posts, "Nothing here yet. Add friends or join a group, and their posts show up here.");
  let oldest = data.posts.length ? data.posts[data.posts.length - 1].id : 0;
  const more = el("button", { type: "button", text: "Show older posts", hidden: data.posts.length < 20 });
  more.addEventListener("click", () => guard(async () => {
    const d = await api("GET", `feed?before=${oldest}`);
    d.posts.forEach((p) => list.append(postCard(p)));
    if (d.posts.length) oldest = d.posts[d.posts.length - 1].id;
    more.hidden = d.posts.length < 20;
    announce(`${d.posts.length} more posts.`);
  }, more));
  page("News feed",
    composer(null, (p) => { list.querySelector("p:not([class])")?.remove(); list.prepend(postCard(p)); }),
    el("h2", { text: "Posts" }), list, more);
}

async function viewPost(id) {
  const post = await api("GET", `posts/${id}`);
  const comments = el("ul", { class: "list", id: "comments" });
  function show(list) {
    comments.replaceChildren(...(list.length ? list.map((c) => el("li", {},
      el("p", { class: "meta" }, personLink(c.author), `, ${ago(c.created)}`),
      el("p", { class: "text", text: c.text }),
      el("button", { type: "button", class: "plain", text: "Report", onclick: () => report("comment", c.id) }),
      c.can_delete ? el("button", { type: "button", class: "plain", text: "Delete comment",
        onclick: () => guard(async () => { await api("DELETE", `comments/${c.id}`); announce("Comment deleted."); route(); }) }) : null))
      : [el("li", { text: "No comments yet." })]));
  }
  show(post.comments);
  const form = el("form", { class: "card" },
    el("label", { for: "comment-text", text: "Write a comment" }),
    el("textarea", { id: "comment-text", required: true, maxlength: "2000" }),
    el("button", { type: "submit", text: "Comment" }));
  form.addEventListener("submit", (ev) => {
    ev.preventDefault();
    guard(async () => {
      const p = await api("POST", `posts/${id}/comments`, { text: form.querySelector("textarea").value });
      form.querySelector("textarea").value = "";
      show(p.comments);
      announce("Comment added.");
    }, form.querySelector("button"));
  });
  page(`Post by ${post.author.name}`, postCard(post, { top: true }),
    el("h2", { text: "Comments" }), comments, form);
}

// ---------- people ----------
function friendButtons(user, after) {
  const box = el("div", { class: "actions" });
  const act = (path, words) => guard(async () => {
    const r = await api("POST", path);
    user.relation = r.relation; announce(words); after();
  });
  const rel = user.relation;
  if (rel === "none") box.append(el("button", { type: "button", text: "Add friend", onclick: () => act(`friends/${user.username}/request`, "Friend request sent.") }));
  if (rel === "request received") {
    box.append(el("button", { type: "button", text: "Accept friend request", onclick: () => act(`friends/${user.username}/accept`, `You and ${user.name} are now friends.`) }));
    box.append(el("button", { type: "button", class: "plain", text: "Decline", onclick: () => act(`friends/${user.username}/remove`, "Request declined.") }));
  }
  if (rel === "request sent") box.append(el("button", { type: "button", class: "plain", text: "Cancel friend request", onclick: () => act(`friends/${user.username}/remove`, "Request cancelled.") }));
  if (rel === "friends") box.append(el("button", { type: "button", class: "plain", text: "Unfriend", onclick: () => { if (confirm(`Unfriend ${user.name}?`)) act(`friends/${user.username}/remove`, "Unfriended."); } }));
  if (rel !== "you" && rel !== "blocked") {
    box.append(el("button", { type: "button", text: "Send a message", onclick: () => startChat([user.username]) }));
  }
  return box;
}

async function viewProfile(username) {
  const data = await api("GET", `users/${encodeURIComponent(username)}`);
  const u = data.user;
  const holder = el("div");
  const redraw = () => holder.replaceChildren(friendButtons(u, redraw));
  redraw();
  const facts = el("ul", { class: "list" },
    el("li", { text: `User name: ${u.username}` }),
    u.hometown ? el("li", { text: `Lives in ${u.hometown}` }) : null,
    el("li", { text: `${u.friends} friend${u.friends === 1 ? "" : "s"}` }),
    u.relation !== "you" ? el("li", { text: `You: ${u.relation === "none" ? "not friends yet" : u.relation}` }) : null);
  const extra = u.relation === "you" ? el("p", {}, el("a", { href: "#/settings", text: "Edit my profile" })) :
    el("div", { class: "actions" },
      el("button", { type: "button", class: "plain", text: u.relation === "blocked" ? "Unblock" : "Block",
        onclick: () => guard(async () => {
          if (u.relation === "blocked") await api("DELETE", `block/${u.username}`);
          else { if (!confirm(`Block ${u.name}? You will not see each other.`)) return; await api("POST", `block/${u.username}`); }
          announce(u.relation === "blocked" ? "Unblocked." : "Blocked."); route();
        }) }),
      el("button", { type: "button", class: "plain", text: "Report", onclick: () => report("user", null, u.username) }));
  page(u.name, el("section", { "aria-label": "About" }, u.bio ? el("p", { class: "text", text: u.bio }) : null, facts, holder, extra),
    u.relation === "you" ? composer(null, () => route()) : null,
    el("h2", { text: "Posts" }), postList(data.posts, "No posts to show."));
}

async function viewFriends() {
  const data = await api("GET", "friends");
  const row = (p, kind) => {
    const user = { ...p, relation: kind };
    const li = el("li", {}, personLink(p));
    const redraw = () => { li.replaceChildren(personLink(p), friendButtons(user, () => route())); };
    redraw();
    return li;
  };
  const section = (title, list, kind, empty) => el("section", { "aria-labelledby": `h-${kind.replace(/ /g, "-")}` },
    el("h2", { id: `h-${kind.replace(/ /g, "-")}`, text: `${title} (${list.length})` }),
    list.length ? el("ul", { class: "list" }, list.map((p) => row(p, kind))) : el("p", { text: empty }));
  const results = el("ul", { class: "list", "aria-live": "polite" });
  const search = el("form", { class: "card", role: "search" },
    el("h2", { text: "Find people" }),
    el("label", { for: "people-q", text: "Name or user name" }),
    el("input", { id: "people-q", type: "search", required: true }),
    el("button", { type: "submit", text: "Search" }), results);
  search.addEventListener("submit", (ev) => {
    ev.preventDefault();
    guard(async () => {
      const r = await api("GET", "users?q=" + encodeURIComponent(search.querySelector("input").value));
      results.replaceChildren(...(r.users.length ? r.users.map((u) => row(u, u.relation)) : [el("li", { text: "Nobody found." })]));
      announce(`${r.users.length} found.`);
    });
  });
  page("Friends", section("Friend requests", data.incoming, "request received", "No new friend requests."),
    search, section("Your friends", data.friends, "friends", "No friends yet. Find people above."),
    section("Requests you sent", data.outgoing, "request sent", "None waiting."));
}

// ---------- groups ----------
async function viewGroups() {
  const data = await api("GET", "groups");
  const form = el("form", { class: "card" },
    el("h2", { text: "Start a group" }),
    el("label", { for: "g-name", text: "Group name" }), el("input", { id: "g-name", required: true, maxlength: "60" }),
    el("label", { for: "g-about", text: "What is it about?" }), el("textarea", { id: "g-about", maxlength: "500" }),
    el("button", { type: "submit", text: "Create group" }));
  form.addEventListener("submit", (ev) => {
    ev.preventDefault();
    guard(async () => {
      const g = await api("POST", "groups", { name: form.querySelector("#g-name").value, about: form.querySelector("#g-about").value });
      location.hash = `#/group/${g.id}`;
    });
  });
  page("Groups", el("ul", { class: "list" }, data.groups.length ? data.groups.map((g) => el("li", {},
    el("a", { href: `#/group/${g.id}`, text: g.name }),
    `, ${g.members} member${g.members === 1 ? "" : "s"}${g.joined ? ", you are a member" : ""}`,
    g.about ? el("p", { class: "meta", text: g.about }) : null)) : el("li", { text: "No groups yet. Start the first one." })), form);
}

async function viewGroup(id) {
  const data = await api("GET", `groups/${id}`);
  const g = data.group;
  const join = el("button", { type: "button", text: g.joined ? "Leave group" : "Join group",
    onclick: () => guard(async () => { await api("POST", `groups/${id}/${g.joined ? "leave" : "join"}`); announce(g.joined ? "You left the group." : "You joined the group."); route(); }) });
  const list = postList(data.posts, g.joined ? "No posts yet. Be the first." : "Join the group to see and write posts.");
  page(g.name, el("section", { "aria-label": "About this group" },
    g.about ? el("p", { class: "text", text: g.about }) : null,
    el("p", { class: "meta", text: `${g.members} member${g.members === 1 ? "" : "s"}` }), join),
    g.joined ? composer(g.id, (p) => { list.querySelector("p:not([class])")?.remove(); list.prepend(postCard(p)); }) : null,
    el("h2", { text: "Posts" }), list);
}

// ---------- notifications ----------
async function viewNotifications() {
  const data = await api("GET", "notifications");
  page("Notifications", el("ul", { class: "list" }, data.notifications.length ? data.notifications.map((n) => el("li", { class: n.read ? "" : "unread" },
    n.link ? el("a", { href: n.link, text: n.text }) : n.text, el("span", { class: "meta", text: ` ${ago(n.created)}${n.read ? "" : ", new"}` })))
    : el("li", { text: "No notifications yet." })));
  await api("POST", "notifications/read");
  refreshCounts();
}

// ---------- messages ----------
async function startChat(usernames, title) {
  await guard(async () => {
    const c = await api("POST", "conversations", { usernames, title: title || "" });
    location.hash = `#/messages/${c.id}`;
  });
}

async function viewMessages() {
  const data = await api("GET", "conversations");
  const form = el("form", { class: "card" },
    el("h2", { text: "New message" }),
    el("label", { for: "chat-to", text: "To: user names, separated by commas" }),
    el("input", { id: "chat-to", required: true }),
    el("label", { for: "chat-title", text: "Group chat name (only for a group chat, optional)" }),
    el("input", { id: "chat-title", maxlength: "60" }),
    el("button", { type: "submit", text: "Start" }));
  form.addEventListener("submit", (ev) => {
    ev.preventDefault();
    const names = form.querySelector("#chat-to").value.split(",").map((s) => s.trim().replace(/^@/, "")).filter(Boolean);
    startChat(names, form.querySelector("#chat-title").value);
  });
  page("Messages", el("ul", { class: "list", "aria-label": "Conversations" }, data.conversations.length ? data.conversations.map((c) => el("li", { class: c.unread ? "unread" : "" },
    el("a", { href: `#/messages/${c.id}`, text: c.title }),
    c.unread ? `, ${c.unread} new` : "",
    c.last ? el("p", { class: "meta", text: `${c.last.author.name}: ${c.last.text.slice(0, 80)}, ${ago(c.last.created)}` }) : el("p", { class: "meta", text: "No messages yet." })))
    : el("li", { text: "No conversations yet. Start one below, or use Send a message on a friend's profile." })), form);
}

function messageItem(m) {
  const mine = state.me && m.author.username === state.me.username;
  return el("li", { class: mine ? "mine" : "", "data-id": m.id },
    el("strong", { text: mine ? "You" : m.author.name }), `: ${m.text} `,
    el("span", { class: "meta", text: ago(m.created) }));
}

async function viewConversation(id) {
  const data = await api("GET", `conversations/${id}/messages`);
  const c = data.conversation;
  state.openConversation = c.id;
  const log = el("ol", { class: "chat", role: "log", "aria-live": "polite", "aria-label": "Messages", tabindex: "0" },
    data.messages.map(messageItem));
  const form = el("form", { class: "card", autocomplete: "off" },
    el("label", { for: "msg-text", text: `Message to ${c.title}` }),
    el("textarea", { id: "msg-text", required: true, maxlength: "4000", rows: "2" }),
    el("button", { type: "submit", text: "Send" }));
  const box = form.querySelector("textarea");
  box.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter" && !ev.shiftKey) { ev.preventDefault(); form.requestSubmit(); }
  });
  form.addEventListener("submit", (ev) => {
    ev.preventDefault();
    guard(async () => {
      const m = await api("POST", `conversations/${id}/messages`, { text: box.value });
      box.value = "";
      if (!log.querySelector(`[data-id="${m.id}"]`)) log.append(messageItem(m));
      log.scrollTop = log.scrollHeight;
      play("sent");
    });
  });
  const people = c.members.map((m) => m.name).join(", ");
  page(c.title, el("p", { class: "meta", text: `${c.is_group ? "Group chat with" : "Chat with"} ${people}. Press Enter to send, Shift Enter for a new line.` }),
    log, form,
    el("div", { class: "actions" },
      el("a", { href: "#/messages", text: "All conversations" }),
      c.is_group ? el("button", { type: "button", class: "plain", text: "Leave this group chat",
        onclick: () => guard(async () => { if (!confirm("Leave this group chat?")) return; await api("POST", `conversations/${id}/leave`); location.hash = "#/messages"; }) }) : null));
  log.scrollTop = log.scrollHeight;
  // Straight into the box to write in: the heading was already read.
  box.focus();
  await api("POST", `conversations/${id}/read`);
  refreshCounts();
}

// ---------- settings and admin ----------
async function viewSettings() {
  const me = await api("GET", "me");
  const form = el("form", { class: "card" },
    el("h2", { text: "My profile" }),
    el("label", { for: "s-name", text: "Name" }), el("input", { id: "s-name", value: me.name, required: true, maxlength: "60" }),
    el("label", { for: "s-town", text: "Where you live (optional)" }), el("input", { id: "s-town", value: me.hometown, maxlength: "60" }),
    el("label", { for: "s-bio", text: "About you (optional)" }), el("textarea", { id: "s-bio", maxlength: "500" }),
    el("button", { type: "submit", text: "Save" }));
  form.querySelector("#s-bio").value = me.bio;
  form.addEventListener("submit", (ev) => {
    ev.preventDefault();
    guard(async () => {
      state.me = await api("PUT", "me", { name: form.querySelector("#s-name").value,
        hometown: form.querySelector("#s-town").value, bio: form.querySelector("#s-bio").value });
      announce("Saved.");
    });
  });
  const sounds = el("input", { type: "checkbox", id: "s-sounds", checked: state.sounds });
  sounds.addEventListener("change", () => {
    state.sounds = sounds.checked;
    localStorage.setItem("sonaSocialSounds", sounds.checked ? "on" : "off");
    announce(sounds.checked ? "Sounds on." : "Sounds off.");
  });
  page("Settings", form,
    el("section", {}, el("h2", { text: "Sounds" }), el("label", { for: "s-sounds" }, sounds, " Play a sound for new messages and notifications")),
    el("section", {}, el("h2", { text: "Account" }), el("p", { text: `Signed in as ${me.username}.` }),
      el("button", { type: "button", text: "Sign out", onclick: () => guard(async () => { await api("POST", "logout").catch(() => {}); signedOut(); }) })));
}

async function viewAdmin() {
  const data = await api("GET", "admin/reports");
  page("Reports", el("ul", { class: "list" }, data.reports.length ? data.reports.map((r) => el("li", {},
    el("p", { text: `A ${r.kind}, reported by ${r.reporter.name}: ${r.reason}` }),
    el("p", { class: "text", text: r.text }),
    el("div", { class: "actions" },
      r.kind === "post" ? el("a", { href: `#/post/${r.item}`, text: "Open the post" }) : null,
      r.kind === "message" ? el("button", { type: "button", text: "Remove the message", onclick: () => guard(async () => { await api("DELETE", `admin/messages/${r.item}`); await api("POST", `admin/reports/${r.id}`); announce("Removed."); route(); }) }) : null,
      el("button", { type: "button", class: "plain", text: "Mark as handled", onclick: () => guard(async () => { await api("POST", `admin/reports/${r.id}`); announce("Marked as handled."); route(); }) }))))
    : el("li", { text: "No open reports." })));
}

async function report(kind, id, username) {
  const reason = prompt("Why are you reporting this? The administrator will read it.");
  if (!reason) return;
  await guard(async () => {
    await api("POST", "report", { kind, id, username, reason });
    announce("Thank you. The report was sent.");
  });
}

// ---------- live updates ----------
async function refreshCounts() {
  if (!state.token) return;
  try {
    const [convs, friends, notes] = await Promise.all([
      api("GET", "conversations"), api("GET", "friends"), api("GET", "notifications")]);
    const unreadMsgs = convs.conversations.reduce((a, c) => a + c.unread, 0);
    const unreadNotes = notes.notifications.filter((n) => !n.read).length;
    setCount("messages", unreadMsgs, "new");
    setCount("friends", friends.incoming.length, "requests");
    setCount("notifications", unreadNotes, "new");
    if (!state.lastNote && notes.notifications.length) state.lastNote = notes.notifications[0].id;
    for (const c of convs.conversations) if (c.last && c.last.id > state.lastMessage) state.lastMessage = c.last.id;
  } catch (e) { /* shown elsewhere */ }
}

function setCount(name, n, word) {
  const span = document.getElementById(`count-${name}`);
  span.textContent = n ? String(n) : "";
  span.setAttribute("aria-label", n ? `${n} ${word}` : "");
}

async function startPolling() {
  if (state.polling) return;
  state.polling = true;
  await refreshCounts();
  while (state.token) {
    try {
      const r = await api("GET", `wait?after_message=${state.lastMessage}&after_notification=${state.lastNote}`);
      for (const m of r.messages) {
        state.lastMessage = Math.max(state.lastMessage, m.id);
        if (m.author.username === state.me.username) continue;
        const log = document.querySelector("ol.chat");
        if (state.view === "conversation" && state.openConversation === m.conversation && log) {
          if (!log.querySelector(`[data-id="${m.id}"]`)) log.append(messageItem(m));
          log.scrollTop = log.scrollHeight;
          api("POST", `conversations/${m.conversation}/read`).catch(() => {});
        } else {
          announce(`New message from ${m.author.name}: ${m.text.slice(0, 120)}`);
        }
        play("message");
      }
      for (const n of r.notifications) {
        state.lastNote = Math.max(state.lastNote, n.id);
        announce(n.text);
        play("notification");
      }
      if (r.messages.length || r.notifications.length) refreshCounts();
    } catch (e) {
      await new Promise((ok) => setTimeout(ok, 5000));
    }
  }
  state.polling = false;
}

// ---------- routing ----------
async function route() {
  const parts = location.hash.replace(/^#\/?/, "").split("/");
  const name = parts[0] || "feed";
  if (!state.token && name !== "signin") { location.hash = "#/signin"; return; }
  if (state.token && !state.me) {
    try { await loadMe(); } catch (e) { return; }
  }
  if (name !== "messages" || !parts[1]) state.openConversation = null;
  document.querySelectorAll("#nav a").forEach((a) => {
    if (a.dataset.view === name || (name === "profile" && parts[1] === state.me?.username && a.dataset.view === "me")) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  const views = {
    signin: viewSignin, feed: viewFeed, post: () => viewPost(parts[1]),
    profile: () => viewProfile(parts[1]), me: () => viewProfile(state.me.username),
    friends: viewFriends, groups: viewGroups, group: () => viewGroup(parts[1]),
    notifications: viewNotifications, settings: viewSettings, admin: viewAdmin,
    messages: () => (parts[1] ? viewConversation(parts[1]) : viewMessages()),
  };
  state.view = name === "messages" && parts[1] ? "conversation" : name;
  try {
    await (views[name] || viewFeed)();
  } catch (err) {
    page("Something went wrong", errorBox(err), el("p", {}, el("a", { href: "#/feed", text: "Go to the news feed" })));
  }
}

window.addEventListener("hashchange", route);
window.addEventListener("DOMContentLoaded", route);
