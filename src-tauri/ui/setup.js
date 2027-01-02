'use strict'

const $ = id => document.getElementById(id)
const samples = [...document.querySelectorAll('.recipe button')]
for (const button of samples) {
  button.addEventListener('click', () => {
    const image = button.querySelector('img')
    $('art').src = image.src
    $('art').alt = image.alt
    $('caption').textContent = button.getAttribute('aria-label')
    for (const sample of samples) sample.setAttribute('aria-pressed', String(button === sample))
  })
}

const descriptions = {
  manual: ['Set up your studio', 'Choose a drawing device. Your existing artwork and settings will stay in place.'],
  missing: ['Some files are missing', 'Extract the entire MoonGen archive into one folder, then open the MoonGen application inside it.'],
  storage: ['Can’t use this folder', 'MoonGen needs permission to save in its data folder. Check the path and its permissions, then reopen the app.'],
  busy: ['MoonGen is already open', 'Close the other window or browser server using this library, then reopen MoonGen.'],
  port_busy: ['The local port is busy', 'Close the other app using the MoonGen desktop port, then reopen MoonGen.'],
  startup: ['Studio couldn’t start', 'Check that you extracted all of MoonGen’s files and that the data folder is writable, then reopen the app.'],
  space: ['More space needed', 'Free some space for Python, the model and your artwork. Run setup again to continue.'],
  python: ['Python didn’t install', 'Check your internet connection and disk space. MoonGen will try again with its own copy of Python 3.12.'],
  packages: ['Setup stopped', 'The drawing engine didn’t finish installing. Check your connection and disk space, then try again.'],
  model_missing: ['Finish the model download', 'Some FLUX.2 Klein files are missing. Connect to the internet and resume setup to complete the download.'],
  verify: ['Repair your installation', 'MoonGen couldn’t load the drawing engine. Run setup again to repair it. Your artwork stays in place.'],
  cuda_missing: ['CUDA isn’t available', 'Use the CPU to draw, or update your NVIDIA driver and try the GPU again.'],
  cancelled: ['Resume setup', 'Setup stopped. You can use the same device or switch before continuing.'],
}

function heading(title, message) {
  $('title').textContent = title
  $('message').textContent = message
}

function showFolder(view) {
  const folder = $('folder')
  folder.textContent = view.short_folder
  folder.onfocus = () => { folder.textContent = view.folder }
  folder.onblur = () => { folder.textContent = view.short_folder }
  $('free').textContent = view.free_gb == null ? '' : view.free_gb + ' GB free'
}

let current = ''
function render(view) {
  const {screen, step, reason, cpu, nvidia, installing, transferred} = view
  const loading = screen === 'checking' || screen === 'ready' || step === 'studio'
  const state = [screen, step, reason, cpu].join('-')
  $('bytes').textContent = transferred && step === 'model' ?
    (transferred < 1e9 ? (transferred / 1e6).toFixed(0) + ' MB' : (transferred / 1e9).toFixed(2) + ' GB') : ''
  if (current === state) return
  current = state
  $('fault').hidden = true
  $('options').hidden = !(screen === 'options' || screen === 'error')
  $('progress').hidden = !installing
  $('opening').hidden = !loading || screen === 'blocked'
  if (screen === 'blocked') {
    const [title, text] = descriptions[reason]
    heading(title, reason === 'storage' ? text + ' ' + view.folder : text)
  } else if (!$('options').hidden) {
    heading(...(descriptions[reason] || ['Set up your studio', 'Choose how MoonGen will draw on this computer.']))
    $('options').elements.device.value = cpu ? 'cpu' : 'gpu'
    $('gpuDetail').textContent = nvidia ? 'NVIDIA driver detected · Faster with CUDA' : 'Requires an NVIDIA card and CUDA driver'
    $('action').textContent = reason === 'cancelled' || reason === 'model_missing' ? 'Resume setup' :
      screen === 'error' ? 'Run setup again' : 'Set up MoonGen'
    showFolder(view)
    $('start').disabled = false
    document.title = 'MoonGen Setup'
  } else if (loading) {
    heading('Opening MoonGen', step === 'studio' ? 'Starting your local studio…' : 'Checking your installation offline…')
  } else {
    document.title = 'MoonGen Setup'
    const stopping = screen === 'stopping'
    heading(stopping ? 'Stopping setup' : 'Setting up MoonGen', stopping ?
      'You can finish setup later.' : 'Keep this window open. Studio will open automatically when it’s ready.')
    $('torch').textContent = cpu ? 'Set up PyTorch for CPU' : 'Set up PyTorch for NVIDIA'
    $('stop').disabled = stopping
    const list = [...$('progress').querySelectorAll('li')]
    const active = list.findIndex(item => item.id === step)
    list.forEach((item, i) => {
      item.className = i < active ? 'done' : i === active ? 'active' : ''
      if (i === active) item.setAttribute('aria-current', 'step')
      else item.removeAttribute('aria-current')
    })
  }
}

const invoke = (action, args) => window.__TAURI__.core.invoke(action, args)
let timer
let request = 0
function unavailable() {
  $('fault').textContent = 'Couldn’t reach the launcher. Close this window and reopen MoonGen.'
  $('fault').hidden = false
}
async function refresh() {
  clearTimeout(timer)
  const id = ++request
  try {
    const view = await invoke('setup_status')
    if (id !== request) return
    render(view)
    if (view.screen === 'ready') location.replace(view.studio)
    else if (['checking', 'working', 'stopping'].includes(view.screen)) timer = setTimeout(refresh, 350)
  } catch {
    if (id === request) unavailable()
  }
}

async function send(button, command, args) {
  button.disabled = true
  try {
    await invoke(command, args)
  } catch {
    button.disabled = false
    unavailable()
  }
  await refresh()
}
$('options').addEventListener('submit', event => {
  event.preventDefault()
  send($('start'), 'install', {cpu: $('options').elements.device.value === 'cpu'})
})
$('stop').addEventListener('click', () => send($('stop'), 'cancel'))
refresh()
