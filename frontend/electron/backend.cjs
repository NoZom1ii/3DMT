const { app } = require('electron')
const { spawn } = require('node:child_process')
const { existsSync } = require('node:fs')
const net = require('node:net')
const path = require('node:path')

const BASE_URL = 'http://127.0.0.1:18765/'
let backendProcess
let processError
let stopping = false

function checkPort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer()
    server.once('error', () => {
      reject(new Error('18765 端口被占用，请先关闭之前手动启动的后端。'))
    })
    server.listen(18765, '127.0.0.1', () => {
      server.close(resolve)
    })
  })
}

async function startBackend(onUnexpectedExit) {
    const exePath = app.isPackaged
    ? path.join(
        process.resourcesPath,
        'backend',
        'mt3d-backend.exe',
      )
    : path.resolve(
        __dirname,
        '../../backend/dist/mt3d-backend/mt3d-backend.exe',
      )

  if (!existsSync(exePath)) {
    throw new Error(`找不到后端程序：${exePath}`)
  }

  await checkPort()
  stopping = false
  processError = undefined

  backendProcess = spawn(exePath, [], {
    cwd: path.dirname(exePath),
    windowsHide: true,
    stdio: ['ignore', 'pipe', 'pipe'],
  })

  backendProcess.stdout.on('data', data => {
    process.stdout.write(data)
  })
  backendProcess.stderr.on('data', data => {
    process.stderr.write(data)
  })
  backendProcess.once('error', error => {
    processError = error
  })

  let ready = false
  backendProcess.once('exit', (code, signal) => {
    processError = new Error(
      `后端已退出（退出码：${code}，信号：${signal ?? '无'}）。`,
    )
    if (ready && !stopping) onUnexpectedExit(processError)
  })

  const deadline = Date.now() + 60000
  while (Date.now() < deadline) {
    if (processError) throw processError

    try {
      const response = await fetch(`${BASE_URL}api/health`, {
        signal: AbortSignal.timeout(1000),
      })
      const health = await response.json()
      if (
        response.ok &&
        health.status === 'ok' &&
        health.service === 'mt3d-backend' &&
        !processError
      ) {
        ready = true
        return
      }
    } catch {
      // 后端仍在启动，稍后再次检查。
    }

    await new Promise(resolve => setTimeout(resolve, 300))
  }

  throw new Error('后端启动超过 60 秒，请查看终端中的错误信息。')
}

function stopBackend() {
  stopping = true
  if (backendProcess && backendProcess.exitCode === null) {
    backendProcess.kill()
  }
}

module.exports = { startBackend, stopBackend }