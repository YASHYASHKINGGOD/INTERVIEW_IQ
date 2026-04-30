import { app, BrowserWindow, ipcMain } from 'electron'
import { join, resolve } from 'path'
import { spawn, ChildProcess } from 'child_process'
import { existsSync } from 'fs'

const SERVER_PORT = 37421
let mainWindow: BrowserWindow | null = null
let pythonServer: ChildProcess | null = null

// ---------------------------------------------------------------------------
// Python server management
// ---------------------------------------------------------------------------

function findPython(): string {
  // Prefer the venv we created alongside the app source
  const projectRoot = resolve(__dirname, '../../../')   // frontend/out/main → frontend → project root
  const venvPython = join(projectRoot, '.venv', 'bin', 'python3.11')
  if (existsSync(venvPython)) return venvPython
  // Fallback to system python3.11
  return 'python3.11'
}

function startPythonServer(): void {
  const projectRoot = resolve(__dirname, '../../../../')
  const python = findPython()

  console.log(`[main] Starting Python server (python: ${python}, root: ${projectRoot})`)

  pythonServer = spawn(
    python,
    ['-m', 'app.server', String(SERVER_PORT)],
    {
      cwd: projectRoot,
      env: { ...process.env },
      stdio: ['ignore', 'pipe', 'pipe'],
    }
  )

  pythonServer.stdout?.on('data', (d: Buffer) => {
    process.stdout.write(`[python] ${d.toString()}`)
  })
  pythonServer.stderr?.on('data', (d: Buffer) => {
    process.stderr.write(`[python] ${d.toString()}`)
  })
  pythonServer.on('exit', (code) => {
    console.log(`[main] Python server exited with code ${code}`)
    pythonServer = null
  })
}

function stopPythonServer(): void {
  if (pythonServer) {
    pythonServer.kill('SIGTERM')
    pythonServer = null
  }
}

// Wait for the server to be ready before showing the window
async function waitForServer(timeoutMs = 15000): Promise<boolean> {
  const start = Date.now()
  while (Date.now() - start < timeoutMs) {
    try {
      const res = await fetch(`http://127.0.0.1:${SERVER_PORT}/api/health`)
      if (res.ok) return true
    } catch {
      // not ready yet
    }
    await new Promise(r => setTimeout(r, 300))
  }
  return false
}

// ---------------------------------------------------------------------------
// Window
// ---------------------------------------------------------------------------

function createWindow(): void {
  mainWindow = new BrowserWindow({
    width: 1100,
    height: 740,
    minWidth: 900,
    minHeight: 620,
    titleBarStyle: 'hiddenInset',
    backgroundColor: '#F9FAFB',
    webPreferences: {
      preload: join(__dirname, '../preload/index.js'),
      sandbox: false,
      contextIsolation: true,
    },
    show: false,
  })

  mainWindow.once('ready-to-show', () => mainWindow?.show())

  if (process.env['ELECTRON_RENDERER_URL']) {
    mainWindow.loadURL(process.env['ELECTRON_RENDERER_URL'])
  } else {
    mainWindow.loadFile(join(__dirname, '../renderer/index.html'))
  }
}

// ---------------------------------------------------------------------------
// IPC handlers
// ---------------------------------------------------------------------------

ipcMain.handle('server:port', () => SERVER_PORT)

ipcMain.handle('server:health', async () => {
  try {
    const res = await fetch(`http://127.0.0.1:${SERVER_PORT}/api/health`)
    return res.ok
  } catch {
    return false
  }
})

// ---------------------------------------------------------------------------
// App lifecycle
// ---------------------------------------------------------------------------

app.whenReady().then(async () => {
  startPythonServer()
  createWindow()

  // Wait in the background — renderer shows a loading state until healthy
  waitForServer().then(ok => {
    if (!ok) console.error('[main] Python server did not start in time')
    else console.log('[main] Python server ready')
  })

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow()
  })
})

app.on('window-all-closed', () => {
  stopPythonServer()
  if (process.platform !== 'darwin') app.quit()
})

app.on('before-quit', () => {
  stopPythonServer()
})
