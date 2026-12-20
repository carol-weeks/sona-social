// Always Talking With Sona web page: news feed, friends, groups, notifications and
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
  catch (e) { throw new Error("Always Talking With Sona cannot be reached. Check the internet connection."); }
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
  document.title = `${title} - Always Talking With Sona`;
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
      await signedIn(r, "#/profile-edit/welcome");
      announce("Your account is ready. Welcome to Always Talking With Sona.");
    }, join.querySelector("button"));
  });
  const others = el("section", { "aria-labelledby": "h-others", hidden: true },
    el("h2", { id: "h-others", text: "Or sign in with another account" }),
    el("p", { class: "meta", text: "If you have no account here yet, one is made for you. Your email address is not kept." }),
    el("div", { class: "actions", id: "other-sign-ins" }));
  page("Welcome to Always Talking With Sona",
    el("p", { text: "Share news with friends, join groups, and send messages. Made for screen readers." }),
    signin, others, join);
  api("GET", "info").then((info) => {
    const box = others.querySelector("#other-sign-ins");
    for (const p of info.sign_in_with || []) {
      box.append(el("a", { class: "button-link", href: `/auth/${p.id}/start?app=web`, text: `Sign in with ${p.name}` }));
    }
    others.hidden = !(info.sign_in_with || []).length;
  }).catch(() => {});
}

// The company sent the person back here with a one-time code.
async function viewOAuth(code) {
  page("Signing you in", el("p", { text: "One moment, please." }));
  try {
    const r = await api("POST", "auth/redeem", { code });
    history.replaceState(null, "", "#/feed");
    await signedIn(r, r.new ? "#/profile-edit/welcome" : "#/feed");
    announce(r.new ? "Your account is ready. Welcome to Always Talking With Sona." : `Welcome back, ${r.name}.`);
  } catch (err) {
    page("Sign-in did not work", errorBox(err), el("p", {}, el("a", { href: "#/signin", text: "Back to sign in" })));
  }
}

async function signedIn(r, next) {
  state.token = r.token;
  localStorage.setItem("sonaSocialToken", r.token);
  await loadMe();
  location.hash = next || "#/feed";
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
  const shareBox = el("div");
  const actions = el("div", { class: "actions" }, like, pick,
    opts.top ? null : el("a", { href: `#/post/${post.id}`, text: "Comments" }),
    (post.can_share || (post.shared && !post.shared.missing && post.shared.can_share))
      ? el("button", { type: "button", class: "plain", text: "Share", "aria-expanded": "false",
          onclick: (ev) => toggleShare(post, shareBox, ev.target) }) : null,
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
  const what = post.kind === "music" ? " shared a song" : post.kind === "reel" ? " shared a reel"
    : post.shared ? " shared a post" : "";
  const who = post.page ? el("a", { href: `#/page/${post.page.id}`, text: `${post.page.name} (page)` }) : personLink(post.author);
  const avatar = !post.page && post.author.photo ? el("img", { class: "avatar", src: post.author.photo, alt: "" }) : null;
  return el("article", { "aria-labelledby": `post-${post.id}-h` },
    el(heading, { id: `post-${post.id}-h` }, avatar, who, what, where),
    el("p", { class: "meta", text: `${ago(post.created)}${vis}` }),
    post.text ? el("p", { class: "text", text: post.text }) : null,
    mediaPart(post),
    post.shared ? sharedPart(post.shared) : null,
    post.game ? el("p", {}, el("a", { class: "button-link", href: `#/play/${post.game}`, text: "Play this game" })) : null,
    summary, actions, shareBox);
}

// The song or reel of a post: its player, title and description.
function mediaPart(post) {
  if (post.kind === "music") {
    const name = post.artist ? `${post.title} by ${post.artist}` : post.title;
    return el("div", { class: "media" },
      el("p", { class: "song", text: `Song: ${name}` }),
      post.media ? el("audio", { controls: true, preload: "none", src: post.media, "aria-label": `Play ${name}` }) : null,
      post.link ? el("p", {}, el("a", { href: post.link, rel: "noopener noreferrer", target: "_blank",
        text: `Listen to ${post.title} on another website (opens a new tab)` })) : null);
  }
  if (post.kind === "reel") {
    const id = `reel-desc-${post.id}`;
    return el("div", { class: "media" },
      el("video", { controls: true, preload: "metadata", src: post.media, playsinline: true,
        "aria-label": "Reel video", "aria-describedby": id }),
      el("p", { id, class: "description", text: `What the video shows: ${post.description}` }));
  }
  return null;
}

function sharedPart(orig) {
  if (orig.missing) return el("p", { class: "meta", text: "The shared post is no longer available." });
  const what = orig.kind === "music" ? "a song" : orig.kind === "reel" ? "a reel" : "a post";
  return el("section", { class: "shared", "aria-label": `Shared ${what} by ${orig.author.name}` },
    el("p", { class: "meta" }, `Shared ${what} by `, personLink(orig.author), `, ${ago(orig.created)}`),
    orig.text ? el("p", { class: "text", text: orig.text }) : null,
    mediaPart(orig),
    el("p", {}, el("a", { href: `#/post/${orig.id}`, text: "Open the original post" })));
}

function toggleShare(post, box, button) {
  if (box.firstChild) {
    box.replaceChildren(); button.setAttribute("aria-expanded", "false"); return;
  }
  button.setAttribute("aria-expanded", "true");
  const id = `share-${post.id}`;
  const form = el("form", { class: "share-form" },
    el("label", { for: id, text: "Say something about it (optional)" }),
    el("textarea", { id, maxlength: "5000", rows: "2" }),
    el("label", { for: id + "-vis", text: "Who can see your share" }),
    el("select", { id: id + "-vis" },
      el("option", { value: "friends", text: "Friends" }),
      el("option", { value: "public", text: "Everyone" })),
    el("button", { type: "submit", text: "Share now" }),
    el("button", { type: "button", class: "plain", text: "Cancel", onclick: () => { box.replaceChildren(); button.setAttribute("aria-expanded", "false"); button.focus(); } }));
  form.addEventListener("submit", (ev) => {
    ev.preventDefault();
    guard(async () => {
      await api("POST", `posts/${post.id}/share`, { text: form.querySelector("textarea").value,
        visibility: form.querySelector("select").value });
      box.replaceChildren(); button.setAttribute("aria-expanded", "false"); button.focus();
      announce("Shared to your news feed.");
    }, form.querySelector("button[type=submit]"));
  });
  box.replaceChildren(form);
  form.querySelector("textarea").focus();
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

// ---------- create: a post, a song or a reel ----------
async function uploadFile(file, type) {
  const ext = (file.name.split(".").pop() || "").toLowerCase();
  let res;
  try {
    res = await fetch(`/api/media?type=${type}&ext=${encodeURIComponent(ext)}`, {
      method: "POST", body: file, headers: { Authorization: "Bearer " + state.token } });
  } catch (e) { throw new Error("The upload did not reach Always Talking With Sona."); }
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.error || "The upload did not work.");
  return data.media;
}

function viewCreate(startKind) {
  const kinds = [["post", "A post"], ["music", "A song"], ["reel", "A reel (a short video)"]];
  const fieldset = el("fieldset", {}, el("legend", { text: "What do you want to create?" }),
    kinds.map(([k, w]) => el("label", { class: "choice" },
      el("input", { type: "radio", name: "create-kind", value: k, checked: k === (startKind || "post") }), ` ${w}`)));
  const part = (id, label, input, kindsShown) => {
    const box = el("div", { "data-kinds": kindsShown }, el("label", { for: id, text: label }), input);
    return box;
  };
  const form = el("form", { class: "card", "aria-labelledby": "h-create" },
    el("h2", { id: "h-create", text: "Create" }), fieldset,
    part("c-title", "Song title", el("input", { id: "c-title", maxlength: "120" }), "music"),
    part("c-artist", "Who made or sings it (optional)", el("input", { id: "c-artist", maxlength: "120" }), "music"),
    part("c-audio", "Sound file: MP3, OGG, Opus, WAV, FLAC or M4A, up to 30 MB. Only share music you made or may share.",
      el("input", { id: "c-audio", type: "file", accept: ".mp3,.ogg,.opus,.wav,.flac,.m4a,audio/*" }), "music"),
    part("c-link", "Or a link to the song, starting with https:// (optional)", el("input", { id: "c-link", type: "url", maxlength: "500" }), "music"),
    part("c-video", "Video file: MP4 or WebM, up to 100 MB",
      el("input", { id: "c-video", type: "file", accept: ".mp4,.webm,video/mp4,video/webm" }), "reel"),
    part("c-desc", "Describe what the video shows, for people who cannot see it", el("textarea", { id: "c-desc", maxlength: "1000" }), "reel"),
    part("c-text", "What would you like to say?", el("textarea", { id: "c-text", maxlength: "5000" }), "post music reel"),
    part("c-vis", "Who can see it", el("select", { id: "c-vis" },
      el("option", { value: "friends", text: "Friends" }), el("option", { value: "public", text: "Everyone" })), "post music reel"),
    el("button", { type: "submit", text: "Share it" }),
    el("p", { id: "c-progress", role: "status" }));
  const kind = () => form.querySelector("input[name=create-kind]:checked").value;
  const show = () => form.querySelectorAll("[data-kinds]").forEach((d) => {
    d.hidden = !d.dataset.kinds.split(" ").includes(kind());
  });
  fieldset.addEventListener("change", show);
  show();
  form.addEventListener("submit", (ev) => {
    ev.preventDefault();
    const v = (id) => form.querySelector("#" + id).value.trim();
    const progress = form.querySelector("#c-progress");
    guard(async () => {
      const k = kind();
      const body = { kind: k, text: v("c-text"), visibility: v("c-vis") };
      if (k === "post" && !body.text) throw new Error("Write something first.");
      if (k === "music") {
        Object.assign(body, { title: v("c-title"), artist: v("c-artist"), link: v("c-link") });
        if (!body.title) throw new Error("Give the song a title.");
        const file = form.querySelector("#c-audio").files[0];
        if (!file && !body.link) throw new Error("Choose a sound file or type a link.");
        if (file) { progress.textContent = "Uploading the song. Please wait."; body.media = await uploadFile(file, "audio"); }
      }
      if (k === "reel") {
        body.description = v("c-desc");
        const file = form.querySelector("#c-video").files[0];
        if (!file) throw new Error("Choose the video file.");
        if (!body.description) throw new Error("Describe what the video shows.");
        progress.textContent = "Uploading the video. Please wait.";
        body.media = await uploadFile(file, "video");
      }
      const p = await api("POST", "posts", body);
      progress.textContent = "";
      announce(k === "music" ? "Your song is shared." : k === "reel" ? "Your reel is shared." : "Posted.");
      location.hash = k === "music" ? "#/music" : k === "reel" ? "#/reels" : `#/post/${p.id}`;
    }, form.querySelector("button[type=submit]")).finally(() => { if (progress.textContent.startsWith("Uploading")) progress.textContent = ""; });
  });
  const more = el("section", { "aria-labelledby": "h-more" }, el("h2", { id: "h-more", text: "More to create" }),
    el("ul", { class: "list" },
      el("li", {}, el("a", { href: "#/groups/new", text: "Start a group" }), ": people who share an interest talk together."),
      el("li", {}, el("a", { href: "#/pages/new", text: "Make a page" }), ": for a club, a business, a band or a cause."),
      el("li", {}, el("a", { href: "#/make-game", text: "Make a game" }), ": a trivia quiz or a \"Which one are you?\" test."),
      el("li", {}, el("a", { href: "#/profile-edit", text: "Create or edit your profile" }), ": your picture, birthday, likes and more.")));
  page("Create", more, form);
}

async function viewMedia(kind) {
  const music = kind === "music";
  const data = await api("GET", music ? "music" : "reels");
  const list = postList(data.posts, music ? "No songs yet. Share the first one." : "No reels yet. Share the first one.");
  let oldest = data.posts.length ? data.posts[data.posts.length - 1].id : 0;
  const more = el("button", { type: "button", text: music ? "Show older songs" : "Show older reels", hidden: data.posts.length < 20 });
  more.addEventListener("click", () => guard(async () => {
    const d = await api("GET", `${music ? "music" : "reels"}?before=${oldest}`);
    d.posts.forEach((p) => list.append(postCard(p)));
    if (d.posts.length) oldest = d.posts[d.posts.length - 1].id;
    more.hidden = d.posts.length < 20;
    announce(`${d.posts.length} more.`);
  }, more));
  page(music ? "Music" : "Reels",
    el("p", {}, el("a", { href: music ? "#/create/music" : "#/create/reel", text: music ? "Share a song" : "Make a reel" })),
    el("p", { class: "meta", text: music ? "Songs from you, your friends, and songs shared with everyone. Each post heading starts a new song."
      : "Short videos from you, your friends, and reels shared with everyone. Each reel says what the video shows." }),
    list, more);
}

// ---------- pokes, kisses and hugs ----------
const NUDGE_BUTTONS = { poke: "Poke", kiss: "Blow a kiss", hug: "Send a hug" };

async function sendNudge(username, name, kind) {
  await guard(async () => {
    await api("POST", "nudges", { username, kind });
    refreshCounts();
    play(kind);
    announce({ poke: `You poked ${name}.`, kiss: `You blew ${name} a kiss.`, hug: `You sent ${name} a hug.` }[kind]);
  });
}

async function viewPokes() {
  const [data, friends] = await Promise.all([api("GET", "nudges"), api("GET", "friends")]);
  const received = el("ul", { class: "list" }, data.received.length ? data.received.map((n) => el("li", {},
    el("p", {}, personLink(n.person), ` ${n.words}. `, el("span", { class: "meta", text: ago(n.created) })),
    el("div", { class: "actions" },
      el("button", { type: "button", text: n.answer, onclick: async () => { await sendNudge(n.person.username, n.person.name, n.kind); route(); } }),
      el("button", { type: "button", class: "plain", text: "Dismiss", onclick: () => guard(async () => { await api("POST", `nudges/${n.id}/dismiss`); announce("Dismissed."); refreshCounts(); route(); }) }))))
    : el("li", { text: "Nothing new. When a friend pokes you, blows you a kiss or sends you a hug, it shows here." }));
  const pick = el("select", { id: "nudge-friend" }, friends.friends.map((f) => el("option", { value: f.username, text: f.name })));
  const send = el("section", { "aria-labelledby": "h-send-nudge" },
    el("h2", { id: "h-send-nudge", text: "Send one to a friend" }),
    friends.friends.length ? [el("label", { for: "nudge-friend", text: "Friend" }), pick,
      el("div", { class: "actions" }, Object.entries(NUDGE_BUTTONS).map(([k, w]) => el("button", { type: "button", text: w,
        onclick: async () => { const o = pick.selectedOptions[0]; await sendNudge(o.value, o.textContent, k); route(); } })))]
      : el("p", {}, "You can do this with friends. ", el("a", { href: "#/friends", text: "Find friends" })));
  const sent = el("ul", { class: "list" }, data.sent.length ? data.sent.map((n) => el("li", {
    text: `${{ poke: "You poked", kiss: "You blew a kiss to", hug: "You sent a hug to" }[n.kind]} ${n.person.name}, ${ago(n.created)}. Waiting for an answer.` }))
    : el("li", { text: "Nothing waiting." }));
  page("Pokes, kisses and hugs",
    el("section", { "aria-labelledby": "h-got" }, el("h2", { id: "h-got", text: `For you (${data.received.length})` }), received),
    send,
    el("section", { "aria-labelledby": "h-sent" }, el("h2", { id: "h-sent", text: "You sent" }), sent));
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
  if (rel === "friends") {
    for (const [k, w] of Object.entries(NUDGE_BUTTONS)) {
      box.append(el("button", { type: "button", class: "plain", text: w, onclick: () => sendNudge(user.username, user.name, k) }));
    }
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
    u.work ? el("li", { text: `Works at ${u.work}` }) : null,
    u.school ? el("li", { text: `Went to ${u.school}` }) : null,
    u.birthday_words ? el("li", { text: `Birthday: ${u.birthday_words}` }) : null,
    u.interests ? el("li", { text: `Likes: ${u.interests}` }) : null,
    u.website ? el("li", {}, "Website: ", el("a", { href: u.website, rel: "noopener noreferrer", target: "_blank", text: u.website })) : null,
    el("li", { text: `${u.friends} friend${u.friends === 1 ? "" : "s"}` }),
    u.relation !== "you" ? el("li", { text: `You: ${u.relation === "none" ? "not friends yet" : u.relation}` }) : null);
  const photo = u.photo ? el("img", { class: "profile-photo", src: u.photo, alt: u.photo_alt || `${u.name}'s picture` }) : null;
  const extra = u.relation === "you" ? el("p", {}, el("a", { href: "#/profile-edit", text: "Edit my profile" })) :
    el("div", { class: "actions" },
      el("button", { type: "button", class: "plain", text: u.relation === "blocked" ? "Unblock" : "Block",
        onclick: () => guard(async () => {
          if (u.relation === "blocked") await api("DELETE", `block/${u.username}`);
          else { if (!confirm(`Block ${u.name}? You will not see each other.`)) return; await api("POST", `block/${u.username}`); }
          announce(u.relation === "blocked" ? "Unblocked." : "Blocked."); route();
        }) }),
      el("button", { type: "button", class: "plain", text: "Report", onclick: () => report("user", null, u.username) }));
  page(u.name, el("section", { "aria-label": "About" }, photo, u.bio ? el("p", { class: "text", text: u.bio }) : null, facts, holder, extra),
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
async function viewGroups(focusNew) {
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
  setTimeout(() => { if (focusNew) form.querySelector("#g-name").focus(); }, 0);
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

// ---------- pages ----------
async function viewPages(focusNew) {
  const data = await api("GET", "pages");
  const list = el("ul", { class: "list" }, data.pages.length ? data.pages.map((pg) => el("li", {},
    el("a", { href: `#/page/${pg.id}`, text: pg.name }),
    `, ${pg.category}, ${pg.followers} follower${pg.followers === 1 ? "" : "s"}${pg.is_owner ? ", your page" : pg.following ? ", you follow it" : ""}`,
    pg.about ? el("p", { class: "meta", text: pg.about }) : null))
    : el("li", { text: "No pages yet. Make the first one below." }));
  const form = el("form", { class: "card", "aria-labelledby": "h-newpage" },
    el("h2", { id: "h-newpage", text: "Make a page" }),
    el("p", { class: "meta", text: "A page is for a club, a business, a band, a cause or anything people can follow. You post on it as the page." }),
    el("label", { for: "pg-name", text: "Page name" }), el("input", { id: "pg-name", required: true, maxlength: "60" }),
    el("label", { for: "pg-cat", text: "What kind of page is it?" }),
    el("select", { id: "pg-cat" }, data.categories.map((c) => el("option", { value: c, text: c }))),
    el("label", { for: "pg-about", text: "What is it about? (optional)" }), el("textarea", { id: "pg-about", maxlength: "500" }),
    el("button", { type: "submit", text: "Make the page" }));
  form.addEventListener("submit", (ev) => {
    ev.preventDefault();
    guard(async () => {
      const pg = await api("POST", "pages", { name: form.querySelector("#pg-name").value,
        category: form.querySelector("#pg-cat").value, about: form.querySelector("#pg-about").value });
      announce(`Your page ${pg.name} is ready.`);
      location.hash = `#/page/${pg.id}`;
    }, form.querySelector("button"));
  });
  page("Pages", el("h2", { text: "Pages to follow" }), list, form);
  if (focusNew) form.querySelector("#pg-name").focus();
}

async function viewPage(id) {
  const data = await api("GET", `pages/${id}`);
  const pg = data.page;
  const list = postList(data.posts, "No posts on this page yet.");
  const follow = pg.is_owner ? null : el("button", { type: "button", text: pg.following ? "Unfollow" : "Follow",
    "aria-pressed": pg.following ? "true" : "false",
    onclick: () => guard(async () => { await api("POST", `pages/${id}/${pg.following ? "unfollow" : "follow"}`);
      announce(pg.following ? `You stopped following ${pg.name}.` : `You follow ${pg.name}. Its posts show in your news feed.`); route(); }) });
  let composerForm = null;
  if (pg.is_owner) {
    composerForm = el("form", { class: "card" },
      el("label", { for: "pg-post", text: `Post as ${pg.name}` }),
      el("textarea", { id: "pg-post", required: true, maxlength: "5000" }),
      el("button", { type: "submit", text: "Post on the page" }));
    composerForm.addEventListener("submit", (ev) => {
      ev.preventDefault();
      guard(async () => {
        const p = await api("POST", "posts", { text: composerForm.querySelector("textarea").value, page: pg.id });
        composerForm.querySelector("textarea").value = "";
        list.querySelector("p:not([class])")?.remove(); list.prepend(postCard(p));
        announce("Posted on the page.");
      });
    });
  }
  page(pg.name, el("section", { "aria-label": "About this page" },
    el("p", { class: "meta", text: `${pg.category}. ${pg.followers} follower${pg.followers === 1 ? "" : "s"}. Made by ${pg.owner.name}.` }),
    pg.about ? el("p", { class: "text", text: pg.about }) : null,
    el("div", { class: "actions" }, follow,
      pg.is_owner ? el("button", { type: "button", class: "plain", text: "Delete this page", onclick: () => guard(async () => {
        if (!confirm(`Delete the page ${pg.name} and all its posts?`)) return;
        await api("DELETE", `pages/${id}`); announce("The page was deleted."); location.hash = "#/pages"; }) }) : null)),
    composerForm, el("h2", { text: "Posts" }), list);
}

// ---------- games ----------
async function viewGames() {
  const data = await api("GET", "games");
  const gameItem = (g, by) => el("li", { class: "game" },
    el("h3", { text: g.title }),
    by ? el("p", { class: "meta" }, "Made by ", personLink(by)) : null,
    g.about ? el("p", { text: g.about }) : null,
    g.best ? el("p", { class: "meta", text: g.best }) : null,
    el("div", { class: "actions" },
      el("a", { class: "button-link", href: `#/play/${g.key}`, text: `Play ${g.title}` }),
      g.can_delete ? el("button", { type: "button", class: "plain", text: "Delete this game",
        onclick: () => guard(async () => { if (!confirm(`Delete ${g.title}?`)) return; await api("DELETE", `games/${g.key}`); announce("Deleted."); route(); }) }) : null));
  page("Games",
    el("p", { text: "Every game works with a screen reader, a braille display, a keyboard, a mouse or touch. There are no timers: take all the time you need." }),
    el("p", {}, el("a", { href: "#/make-game", text: "Make your own game" })),
    el("div", {}, data.categories.map((c) => el("section", { "aria-labelledby": `h-cat-${c.name.replace(/\W/g, "")}` },
      el("h2", { id: `h-cat-${c.name.replace(/\W/g, "")}`, text: c.name }),
      el("ul", { class: "list" }, c.games.map((g) => gameItem(g)))))),
    el("section", { "aria-labelledby": "h-made" }, el("h2", { id: "h-made", text: "Games made by people" }),
      el("ul", { class: "list" }, data.made.length ? data.made.map((g) => gameItem(g, g.author))
        : el("li", { text: "None yet. Make the first one." }))));
}

async function viewPlay(key) {
  let view = await api("POST", "games/play", { key });
  const text = el("p", { id: "game-text", class: "game-text", tabindex: "-1" });
  const progress = el("p", { class: "meta", id: "game-progress" });
  const area = el("div", { class: "game-area" });
  function show(v, first) {
    view = v;
    text.textContent = v.text;
    progress.textContent = [v.progress, v.score !== null && v.score !== undefined && !v.done && v.total ? `Score: ${v.score}` : ""].filter(Boolean).join(". ");
    area.replaceChildren();
    if (v.input) {
      const form = el("form", { class: "game-input" },
        el("label", { for: "game-answer", text: v.input.label }),
        el("input", { id: "game-answer", autocomplete: "off", autocapitalize: "off", spellcheck: "false" }),
        el("button", { type: "submit", text: "Answer" }));
      form.addEventListener("submit", (ev) => { ev.preventDefault(); send(form.querySelector("input").value); });
      area.append(form);
    }
    if (v.choices.length) {
      area.append(el("ul", { class: "choices", "aria-label": "Choices" },
        v.choices.map((c) => el("li", {}, el("button", { type: "button", class: "choice", text: c.label, onclick: () => send(c.value) })))));
    }
    if (v.done) {
      area.append(el("div", { class: "actions" },
        v.best ? el("p", { class: "meta", text: v.best }) : null,
        el("button", { type: "button", text: "Play again", onclick: () => guard(async () => show(await api("POST", "games/play", { key }))) }),
        v.share ? el("button", { type: "button", class: "plain", text: "Share my result", onclick: () => guard(async () => {
          await api("POST", `games/session/${v.session}/share`, { visibility: "friends" }); announce("Your result is shared with your friends."); }) }) : null,
        el("a", { href: "#/games", text: "All games" })));
      play(v.score === v.total && v.total ? "notification" : "sent");
    }
    if (!first) {
      // After an answer, the screen reader starts at the new text.
      text.focus();
    }
  }
  async function send(answer) {
    await guard(async () => show(await api("POST", `games/session/${view.session}`, { answer })));
  }
  page(view.title, el("section", { class: "game-box", "aria-label": "Game" }, progress, text, area),
    el("p", { class: "meta", text: "After each answer, the game text is read first. Then use Tab or the arrow keys to reach the choices." }));
  show(view, true);
  text.focus();
}

function viewMakeGame() {
  const holder = el("div");
  const kindBox = el("fieldset", {}, el("legend", { text: "What kind of game?" }),
    el("label", { class: "choice" }, el("input", { type: "radio", name: "mk-kind", value: "trivia", checked: true }), " A trivia quiz: questions with one right answer"),
    el("label", { class: "choice" }, el("input", { type: "radio", name: "mk-kind", value: "personality" }), " A \"Which one are you?\" test: each answer leads to a result"));
  const results = el("div");
  const questions = el("div");
  const resultsBox = el("section", { "aria-labelledby": "h-mk-results" }, el("h2", { id: "h-mk-results", text: "Results" }),
    el("p", { class: "meta", text: "Two to six results, like Spring, Summer, Autumn and Winter." }), results,
    el("button", { type: "button", class: "plain", text: "Add a result", onclick: () => { addResult(); renumber(); results.lastChild.querySelector("input").focus(); } }));
  const kind = () => kindBox.querySelector("input:checked").value;
  function resultNames() {
    return [...results.children].map((r, i) => r.querySelector("input").value.trim() || `Result ${i + 1}`);
  }
  function addResult() {
    const n = results.children.length + 1;
    results.append(el("fieldset", { class: "mk-result" }, el("legend", { text: `Result ${n}` }),
      el("label", { text: "Name of the result" }, el("input", { maxlength: "80", class: "r-name" })),
      el("label", { text: "What this result means" }, el("textarea", { maxlength: "400", class: "r-about", rows: "2" })),
      el("button", { type: "button", class: "plain", text: `Remove result ${n}`, onclick: (ev) => { ev.target.closest("fieldset").remove(); renumber(); } })));
  }
  function addQuestion() {
    const n = questions.children.length + 1;
    const answers = [0, 1, 2, 3].map((i) => el("div", { class: "mk-answer" },
      el("label", { text: `Answer ${i + 1}${i > 1 ? " (optional)" : ""}` }, el("input", { maxlength: "150", class: "a-text" })),
      el("label", { class: "mk-trivia" }, el("input", { type: "radio", name: `right-${Date.now()}-${n}`, class: "a-right", checked: i === 0 }), " This is the right answer"),
      el("label", { class: "mk-pers" }, "This answer leads to ", el("select", { class: "a-result" }))));
    questions.append(el("fieldset", { class: "mk-question" }, el("legend", { text: `Question ${n}` }),
      el("label", { text: "The question" }, el("input", { maxlength: "300", class: "q-text" })), answers,
      el("button", { type: "button", class: "plain", text: `Remove question ${n}`, onclick: (ev) => { ev.target.closest("fieldset").remove(); renumber(); } })));
  }
  function renumber() {
    [...questions.children].forEach((q, i) => {
      q.querySelector("legend").textContent = `Question ${i + 1}`;
      q.querySelector(":scope > button").textContent = `Remove question ${i + 1}`;
    });
    [...results.children].forEach((r, i) => {
      r.querySelector("legend").textContent = `Result ${i + 1}`;
      r.querySelector(":scope > button").textContent = `Remove result ${i + 1}`;
    });
    const names = resultNames();
    questions.querySelectorAll("select.a-result").forEach((sel) => {
      const keep = sel.value;
      sel.replaceChildren(...names.map((nm, i) => el("option", { value: String(i), text: nm })));
      if (keep && Number(keep) < names.length) sel.value = keep;
    });
    const pers = kind() === "personality";
    resultsBox.hidden = !pers;
    holder.querySelectorAll(".mk-trivia").forEach((x) => { x.hidden = pers; });
    holder.querySelectorAll(".mk-pers").forEach((x) => { x.hidden = !pers; });
  }
  const form = el("form", { class: "card", "aria-labelledby": "h-mk" },
    el("h2", { id: "h-mk", text: "Your game" }), kindBox,
    el("label", { for: "mk-title", text: "Name of the game" }), el("input", { id: "mk-title", required: true, maxlength: "100" }),
    el("label", { for: "mk-about", text: "What is it about? (optional)" }), el("textarea", { id: "mk-about", maxlength: "500", rows: "2" }),
    el("label", { for: "mk-vis", text: "Who can play it" }), el("select", { id: "mk-vis" },
      el("option", { value: "friends", text: "Friends" }), el("option", { value: "public", text: "Everyone" })),
    resultsBox,
    el("section", { "aria-labelledby": "h-mk-q" }, el("h2", { id: "h-mk-q", text: "Questions" }), questions,
      el("button", { type: "button", class: "plain", text: "Add a question", onclick: () => { addQuestion(); renumber(); questions.lastChild.querySelector("input").focus(); } })),
    el("button", { type: "submit", text: "Publish the game" }));
  holder.append(form);
  kindBox.addEventListener("change", renumber);
  results.addEventListener("input", (ev) => { if (ev.target.classList.contains("r-name")) renumber(); });
  addResult(); addResult(); addQuestion(); renumber();
  form.addEventListener("submit", (ev) => {
    ev.preventDefault();
    guard(async () => {
      const k = kind();
      const qs = [...questions.children].map((q) => {
        const rows = [...q.querySelectorAll(".mk-answer")].filter((a) => a.querySelector(".a-text").value.trim());
        const base = { q: q.querySelector(".q-text").value.trim() };
        if (k === "trivia") {
          return { ...base, choices: rows.map((a) => a.querySelector(".a-text").value.trim()),
            answer: Math.max(0, rows.findIndex((a) => a.querySelector(".a-right").checked)) };
        }
        return { ...base, choices: rows.map((a) => ({ text: a.querySelector(".a-text").value.trim(), result: Number(a.querySelector(".a-result").value || 0) })) };
      });
      if (k === "trivia" && qs.some((q, i) => !questions.children[i].querySelector(".a-right:checked")?.closest(".mk-answer").querySelector(".a-text").value.trim())) {
        throw new Error("For each question, the right answer must have words in it.");
      }
      const data = { questions: qs };
      if (k === "personality") {
        data.results = [...results.children].map((r) => ({ name: r.querySelector(".r-name").value.trim(), about: r.querySelector(".r-about").value.trim() }));
      }
      const made = await api("POST", "games", { kind: k, title: form.querySelector("#mk-title").value,
        about: form.querySelector("#mk-about").value, visibility: form.querySelector("#mk-vis").value, data });
      announce("Your game is published, and a post about it is on your news feed.");
      location.hash = `#/play/${made.key}`;
    }, form.querySelector("button[type=submit]"));
  });
  page("Make a game", el("p", { text: "Make a trivia quiz or a \"Which one are you?\" test for your friends. Fill in the questions, then publish." }), holder);
}

// ---------- create or edit your profile ----------
async function viewProfileEdit(welcome) {
  const me = await api("GET", "me");
  let photo = me.photo ? me.photo.replace("/media/", "") : "";
  const preview = el("img", { class: "profile-photo", alt: "", src: me.photo || null, hidden: !me.photo });
  const field = (id, label, value, attrs = {}) => [el("label", { for: id, text: label }),
    el("input", { id, value: value || "", ...attrs })];
  const [month, day] = (me.birthday || "-").split("-");
  const monthSel = el("select", { id: "p-month" }, el("option", { value: "", text: "Not shown" }),
    ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
      .map((m, i) => el("option", { value: String(i + 1).padStart(2, "0"), text: m, selected: month === String(i + 1).padStart(2, "0") })));
  const daySel = el("select", { id: "p-day" }, el("option", { value: "", text: "Not shown" }),
    Array.from({ length: 31 }, (_, i) => el("option", { value: String(i + 1).padStart(2, "0"), text: String(i + 1), selected: day === String(i + 1).padStart(2, "0") })));
  const removePhoto = el("button", { type: "button", class: "plain", text: "Remove my picture", hidden: !me.photo });
  const form = el("form", { class: "card", "aria-labelledby": "h-prof" },
    el("h2", { id: "h-prof", text: "Your picture" }),
    preview,
    el("label", { for: "p-photo", text: "Choose a picture: PNG, JPEG, WebP or GIF, up to 5 MB (optional)" }),
    el("input", { id: "p-photo", type: "file", accept: ".png,.jpg,.jpeg,.webp,.gif,image/*" }),
    removePhoto,
    ...field("p-alt", "Describe your picture, for people who cannot see it", me.photo_alt, { maxlength: "300" }),
    el("h2", { text: "About you" }),
    ...field("p-name", "Your name", me.name, { required: true, maxlength: "60", autocomplete: "name" }),
    ...field("p-town", "Where you live (optional)", me.hometown, { maxlength: "60" }),
    ...field("p-work", "Where you work (optional)", me.work, { maxlength: "120" }),
    ...field("p-school", "Where you went to school (optional)", me.school, { maxlength: "120" }),
    el("fieldset", {}, el("legend", { text: "Birthday, without the year (optional)" }),
      el("label", { for: "p-month", text: "Month" }), monthSel, el("label", { for: "p-day", text: "Day" }), daySel),
    ...field("p-likes", "Things you like (optional)", me.interests, { maxlength: "500" }),
    ...field("p-site", "Your website (optional)", me.website, { maxlength: "300", type: "text", inputmode: "url" }),
    el("label", { for: "p-bio", text: "A few words about you (optional)" }), el("textarea", { id: "p-bio", maxlength: "500" }),
    el("button", { type: "submit", text: welcome ? "Save my profile" : "Save" }),
    welcome ? el("a", { href: "#/feed", class: "skip-link", text: "Skip for now, go to the news feed" }) : null,
    el("p", { id: "p-progress", role: "status" }));
  form.querySelector("#p-bio").value = me.bio;
  form.querySelector("#p-photo").addEventListener("change", (ev) => {
    const f = ev.target.files[0];
    if (!f) return;
    preview.src = URL.createObjectURL(f); preview.hidden = false;
    form.querySelector("#p-alt").focus();
    announce("Picture chosen. Now describe it.");
  });
  removePhoto.addEventListener("click", () => {
    photo = ""; preview.hidden = true; preview.removeAttribute("src");
    form.querySelector("#p-photo").value = ""; form.querySelector("#p-alt").value = "";
    removePhoto.hidden = true; announce("Your picture will be removed when you save.");
  });
  form.addEventListener("submit", (ev) => {
    ev.preventDefault();
    const v = (id) => form.querySelector("#" + id).value.trim();
    guard(async () => {
      const file = form.querySelector("#p-photo").files[0];
      if ((file || photo) && !v("p-alt")) { form.querySelector("#p-alt").focus(); throw new Error("Describe your picture, for people who cannot see it."); }
      if ((v("p-month") === "") !== (v("p-day") === "")) throw new Error("Choose both the month and the day of your birthday, or neither.");
      if (file) { form.querySelector("#p-progress").textContent = "Uploading your picture."; photo = await uploadFile(file, "image"); }
      state.me = await api("PUT", "me", { name: v("p-name"), hometown: v("p-town"), work: v("p-work"),
        school: v("p-school"), birthday: v("p-month") ? `${v("p-month")}-${v("p-day")}` : "",
        interests: v("p-likes"), website: v("p-site"), bio: v("p-bio"), photo, photo_alt: v("p-alt") });
      form.querySelector("#p-progress").textContent = "";
      announce(welcome ? "Your profile is ready." : "Your profile is saved.");
      location.hash = welcome ? "#/feed" : "#/me";
    }, form.querySelector("button[type=submit]"));
  });
  page(welcome ? "Create your profile" : "Edit my profile",
    welcome ? el("p", { text: "Tell your friends a little about yourself. Everything here is optional except your name, and you can change it later in My profile." }) : null,
    form);
}

// ---------- settings and admin ----------
async function viewSettings(linkedNow) {
  const me = await api("GET", "me");
  const form = el("section", {}, el("h2", { text: "My profile" }),
    el("p", {}, el("a", { href: "#/profile-edit", text: "Edit my profile: picture, name, birthday and more" })));
  const sounds = el("input", { type: "checkbox", id: "s-sounds", checked: state.sounds });
  sounds.addEventListener("change", () => {
    state.sounds = sounds.checked;
    localStorage.setItem("sonaSocialSounds", sounds.checked ? "on" : "off");
    announce(sounds.checked ? "Sounds on." : "Sounds off.");
  });
  const logins = await api("GET", "me/logins");
  const linkedIds = logins.linked.map((p) => p.id);
  const connected = el("section", { "aria-labelledby": "h-logins" }, el("h2", { id: "h-logins", text: "Connected sign-ins" }),
    el("ul", { class: "list" }, logins.linked.length ? logins.linked.map((p) => el("li", {}, `${p.name} is connected. `,
      el("button", { type: "button", class: "plain", text: `Disconnect ${p.name}`, onclick: () => guard(async () => {
        await api("DELETE", `me/logins/${p.id}`); announce(`${p.name} is disconnected.`); route(); }) })))
      : el("li", { text: logins.available.length ? "None yet." : "Signing in with Google, Facebook or Apple is not set up on this server yet." })),
    el("div", { class: "actions" }, logins.available.filter((p) => !linkedIds.includes(p.id)).map((p) =>
      el("button", { type: "button", text: `Connect ${p.name}`, onclick: () => guard(async () => {
        const t = await api("POST", "auth/link-ticket", { provider: p.id }); location.href = t.url; }) }))));
  const del = el("form", { class: "card", "aria-labelledby": "h-delete" },
    el("h2", { id: "h-delete", text: "Delete my account" }),
    el("p", { text: "This deletes your account, your posts, comments, messages, songs, reels, pages and games for good. It cannot be undone." }),
    logins.has_password
      ? [el("label", { for: "del-pass", text: "Your password, to confirm" }), el("input", { id: "del-pass", type: "password", autocomplete: "current-password", required: true })]
      : [el("label", { for: "del-pass", text: "Type the word DELETE to confirm" }), el("input", { id: "del-pass", required: true, autocomplete: "off" })],
    el("button", { type: "submit", text: "Delete my account for good" }));
  del.addEventListener("submit", (ev) => {
    ev.preventDefault();
    if (!confirm("Delete your account and everything in it for good?")) return;
    const v = del.querySelector("#del-pass").value;
    guard(async () => {
      await api("DELETE", "me", logins.has_password ? { password: v } : { confirm: v.trim().toUpperCase() });
      announce("Your account is deleted.");
      state.token = null; localStorage.removeItem("sonaSocialToken"); signedOut();
    }, del.querySelector("button"));
  });
  page("Settings", form,
    el("section", {}, el("h2", { text: "Sounds" }), el("label", { for: "s-sounds" }, sounds, " Play a sound for new messages and notifications")),
    connected,
    el("section", {}, el("h2", { text: "Account" }), el("p", { text: `Signed in as ${me.username}.` }),
      el("button", { type: "button", text: "Sign out", onclick: () => guard(async () => { await api("POST", "logout").catch(() => {}); signedOut(); }) })),
    del);
  if (linkedNow) announce(`${{ google: "Google", facebook: "Facebook", apple: "Apple" }[linkedNow] || "Your account"} is connected. You can sign in with it now.`);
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
    const [convs, friends, notes, nudges] = await Promise.all([
      api("GET", "conversations"), api("GET", "friends"), api("GET", "notifications"), api("GET", "nudges")]);
    setCount("pokes", nudges.received.length, "new");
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
        play(n.kind && n.kind.startsWith("nudge-") ? n.kind.slice(6) : "notification");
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
  if (!state.token && name !== "signin" && name !== "oauth") { location.hash = "#/signin"; return; }
  if (state.token && name === "signin") { location.hash = "#/feed"; return; }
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
    friends: viewFriends, groups: () => viewGroups(parts[1] === "new"), group: () => viewGroup(parts[1]),
    pages: () => viewPages(parts[1] === "new"), page: () => viewPage(parts[1]),
    games: viewGames, play: () => viewPlay(parts[1]), "make-game": viewMakeGame,
    "profile-edit": () => viewProfileEdit(parts[1] === "welcome"),
    notifications: viewNotifications, admin: viewAdmin,
    settings: () => viewSettings((parts[1] || "").startsWith("linked-") ? parts[1].slice(7) : null),
    oauth: () => viewOAuth(parts[1]),
    create: () => viewCreate(parts[1]), music: () => viewMedia("music"), reels: () => viewMedia("reels"),
    pokes: viewPokes,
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
