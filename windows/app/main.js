// Primary owners: Carol Weeks and Joshua Hildebrand. GNU AGPL v3 or later.
// Always Talking With Sona for Windows: the Sona Social web page in a window that NVDA, JAWS and Narrator
// read. The first time it asks for the server address (setup.html); after that it opens the page from that
// server. Links to other sites open in the web browser.
"use strict";
const { app, BrowserWindow, Menu, ipcMain, shell } = require("electron");
const path = require("path");
const fs = require("fs");
if (!app.requestSingleInstanceLock()) app.quit();
let win = null;
const prefsFile = () => path.join(app.getPath("userData"), "server.json");
function server() { try { return JSON.parse(fs.readFileSync(prefsFile(), "utf8")).server || ""; } catch (e) { return ""; } }
function openServer(s) {
  const home = new URL(s.replace(/\/+$/, "") + "/");
  win.webContents.removeAllListeners("did-fail-load");
  win.webContents.on("did-fail-load", (_e, code, desc, url, main) => {
    if (main) win.loadFile(path.join(__dirname, "setup.html"), { query: { problem: `The server at ${s} did not answer (${desc}). Check the address and the internet connection.` } });
  });
  win.loadURL(home.toString());
}
ipcMain.on("connect", (_e, s) => {
  s = String(s || "").trim();
  if (!/^https?:\/\//i.test(s)) s = "https://" + s;
  try { new URL(s); } catch (e) { return win.loadFile(path.join(__dirname, "setup.html"), { query: { problem: "That is not a web address." } }); }
  fs.mkdirSync(app.getPath("userData"), { recursive: true });
  fs.writeFileSync(prefsFile(), JSON.stringify({ server: s }));
  openServer(s);
});
ipcMain.on("saved-server", e => { e.returnValue = server(); });
app.whenReady().then(() => {
  Menu.setApplicationMenu(Menu.buildFromTemplate([
    { label: "&File", submenu: [
      { label: "&Change the server address", click: () => win.loadFile(path.join(__dirname, "setup.html")) },
      { type: "separator" }, { role: "quit", label: "E&xit" }] },
    { role: "editMenu" },
    { label: "&View", submenu: [{ role: "reload" }, { role: "zoomIn" }, { role: "zoomOut" }, { role: "resetZoom" }, { role: "togglefullscreen" }] },
    { label: "&Go", submenu: [{ label: "&Back", accelerator: "Alt+Left", click: () => win.webContents.navigationHistory.canGoBack() && win.webContents.navigationHistory.goBack() }] }
  ]));
  win = new BrowserWindow({ width: 1100, height: 850, title: "Always Talking With Sona", icon: path.join(__dirname, "icon.ico"),
    webPreferences: { preload: path.join(__dirname, "preload.js"), sandbox: true, contextIsolation: true, nodeIntegration: false } });
  win.webContents.setWindowOpenHandler(d => { if (/^https?:/i.test(d.url)) shell.openExternal(d.url); return { action: "deny" }; });
  win.webContents.on("will-navigate", (e, url) => {
    const s = server();
    if (url.startsWith("file:") || (s && new URL(url).host === new URL(s).host)) return;
    e.preventDefault();
    if (/^https?:/i.test(url)) shell.openExternal(url);
  });
  const s = server();
  if (s) openServer(s); else win.loadFile(path.join(__dirname, "setup.html"));
});
app.on("window-all-closed", () => app.quit());
