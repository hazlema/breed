// Checks are explicit or opt-in. Only the local server contacts GitHub.
export function initUpdates(version, api, flash) {
  const $ = id => document.getElementById(id)
  const key = 'moongen.updates.'
  const auto = $('autoUpdates'), check = $('checkUpdates'), status = $('updateStatus')
  const read = field => { try { return localStorage.getItem(key + field) } catch { return null } }
  const current = version.split('.').map(Number)
  const newer = tag => {
    const next = tag.slice(1).split('.').map(Number)
    const index = next.findIndex((part, i) => part !== current[i])
    return index >= 0 && next[index] > current[index]
  }
  const valid = tag => /^v(0|[1-9][0-9]{0,8})([.](0|[1-9][0-9]{0,8})){2}$/.test(tag)
  function announce(tag) {
    const available = 'MoonGen ' + tag + ' is available.'
    $('updatesLink').textContent = newer(tag) ? 'MoonGen ' + tag + ' available' : 'Check for updates…'
    status.textContent = newer(tag) ? available : 'You’re up to date.'
  }
  async function request(daily) {
    if (check.disabled) return
    auto.disabled = check.disabled = true
    status.textContent = 'Checking GitHub…'
    try {
      const response = await api(daily ? '/updates/daily' : '/updates', {}, () => {})
      const tag = response?.tag_name
      if (!valid(tag)) {
        status.textContent = 'Couldn’t check for updates. Try again when you’re online.'
        return
      }
      try { localStorage.setItem(key + 'latest', tag) } catch {}
      announce(tag)
      if (daily && newer(tag) && !$('updates').open) flash(status.textContent + ' See Settings for details.')
    } finally {
      auto.disabled = check.disabled = false
    }
  }
  function daily() {
    if (!auto.checked) return
    const today = new Date().toISOString().slice(0, 10)
    if (read('day') === today) return
    // Reserve the day first so opening the app offline never starts a retry loop.
    try { localStorage.setItem(key + 'day', today) } catch { return }
    request(true)
  }
  $('updateTitle').textContent = 'MoonGen v' + version
  $('updatesLink').onclick = () => $('updates').showModal()
  check.onclick = () => request(false)
  auto.checked = read('auto') === 'true'
  auto.onchange = () => {
    try { localStorage.setItem(key + 'auto', String(auto.checked)) } catch {
      auto.checked = !auto.checked
      status.textContent = 'Allow local storage to save this preference.'
      return
    }
    daily()
  }
  const last = read('latest')
  if (valid(last) && newer(last)) announce(last)
  daily()
}
