// Offline Electron shell for the same local form Chromium opens.
const {app, BrowserWindow} = require('electron');
app.enableSandbox();
let win;
app.whenReady().then(() => {
  win = new BrowserWindow({width: 1000, height: 750,
    webPreferences: {sandbox: true, nodeIntegration: false, contextIsolation: true}});
  win.removeMenu();
  win.loadFile(process.env.HOME + '/ledger.html');
});
