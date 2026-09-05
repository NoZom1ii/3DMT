const { app, BrowserWindow, dialog } = require('electron')

const path = require('node:path')
const { startBackend, stopBackend } = require('./backend.cjs')
const DEV_URL = 'http://127.0.0.1:18765/'
let mainWindow

async function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1440,
    height: 900,
    minWidth: 1100,
    minHeight: 720,
    title: '三维大地电磁可视化平台',
    icon: path.join(__dirname, '..', 'buildResources', '3dmt.ico'),
    backgroundColor: '#edf1f5',
    autoHideMenuBar: true,
    webPreferences: {
      nodeIntegration: false,
      contextIsolation: true,
      sandbox: true,
    },
  })

  // 暂时禁止网页打开新窗口或跳转到其他网站。
  mainWindow.webContents.setWindowOpenHandler(() => ({
    action: 'deny',
  }))

  mainWindow.webContents.on('will-navigate', (event, url) => {
    if (url !== DEV_URL) event.preventDefault()
  })

  await mainWindow.loadURL(DEV_URL)
}

app.whenReady().then(async () => {
  await startBackend((error) => {
    dialog.showErrorBox('后端意外退出', error.message)
    app.quit()
  })
  await createWindow()
}).catch((error) => {
  dialog.showErrorBox('启动失败', error.message)
  app.quit()
})

app.on('before-quit', () => {
  stopBackend()
})

app.on('window-all-closed', () => {
  app.quit()
})