// Primary owners: Carol Weeks and Joshua Hildebrand. GNU AGPL v3 or later.
// For the server address page only: send the address to the app.
const { contextBridge, ipcRenderer } = require("electron");
contextBridge.exposeInMainWorld("SonaSocialApp", {
  connect: s => ipcRenderer.send("connect", s),
  savedServer: () => ipcRenderer.sendSync("saved-server"),
});
