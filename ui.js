import {mountAbout} from './brand/moontools.js'
import {initUpdates} from './updates.js'

const $ = id => document.getElementById(id)
function el(tag, cls, text) {
  const node = document.createElement(tag)
  if (cls) node.className = cls
  if (text != null) node.textContent = text
  return node
}

// All icons share one 24px grid. Keep the UI usable offline.
const paths = {
  studio: 'M4 4h6v6H4z M14 4h6v6h-6z M4 14h6v6H4z M14 14h6v6h-6z',
  gallery: 'M5 3.5h14q2 0 2 2v13q0 2-2 2H5q-2 0-2-2v-13q0-2 2-2Z M3 16l5-5 4.5 4.5 3-3 5.5 5.6 M15 8a1.5 1.5 0 1 0 3 0 1.5 1.5 0 1 0-3 0',
  keyboard: 'M3.5 5h17A1.5 1.5 0 0 1 22 6.5v11a1.5 1.5 0 0 1-1.5 1.5h-17A1.5 1.5 0 0 1 2 17.5v-11A1.5 1.5 0 0 1 3.5 5Z M6 9h.1M10 9h.1M14 9h.1M18 9h.1M6 12.5h.1M10 12.5h.1M14 12.5h.1M18 12.5h.1M8 16h8',
  settings: 'M9.5 4.5 10 2h4l.5 2.5 2.6 1.5 2.4-.8 2 3.5-1.9 1.7v3.2l1.9 1.7-2 3.5-2.4-.8-2.6 1.5L14 22h-4l-.5-2.5L6.9 18l-2.4.8-2-3.5 1.9-1.7v-3.2L2.5 8.7l2-3.5 2.4.8z M8.5 12a3.5 3.5 0 1 0 7 0 3.5 3.5 0 1 0-7 0',
  sliders: 'M4 6h9m4 0h3M4 12h3m4 0h9M4 18h9m4 0h3M13 6a2 2 0 1 0 4 0 2 2 0 1 0-4 0M7 12a2 2 0 1 0 4 0 2 2 0 1 0-4 0M13 18a2 2 0 1 0 4 0 2 2 0 1 0-4 0',
  help: 'M2.5 12a9.5 9.5 0 1 0 19 0 9.5 9.5 0 1 0-19 0 M9.4 9a2.65 2.65 0 1 1 4 2.3Q12 12 12 13.6 M12 17h.01',
  breed: 'M3 14c7-7 11 3 18-4M10 21c7-7-3-11 4-18M6 12l6 6M3.5 16.5l4 4M12 6l6 6M16.5 3.5l4 4',
  restyle: 'M9.6 13.2c3-5.6 8.2-9.4 10.2-10.4q2.1-.8 1.4 1.4c-1 2-4.8 7.2-10.4 10.2 M9.4 13.3a3.8 3.8 0 0 0-5.3 2.8c-.3 2.3-1.2 3.6-2.1 4.3 4.3 1 7.7.1 9-2.4a3.5 3.5 0 0 0-1.6-4.7Z',
  sweep: 'M3 18V3h6v15a3 3 0 0 1-6 0Z M6 17.6v.1 M9 10.5l5.5-5.4 4.2 4.2L8.3 20 M13 15h8v6H6',
  turnaround: 'M6.5 8.5C4 9.4 2 11 2 13c0 3 4.5 5.5 10 5.5S22 16 22 13c0-2-2-3.6-4.5-4.5M8 15.5l4 3-4 3 M12 13.5V3 M8.5 6.5 12 3l3.5 3.5',
  poses: 'M10 4.5a2 2 0 1 0 4 0 2 2 0 1 0-4 0 M3 8l9 2 9-2 M12 10v4M7 21l5-7 5 7',
  expressions: 'M2.5 12a9.5 9.5 0 1 0 19 0 9.5 9.5 0 1 0-19 0 M8.5 10v.3M15.5 10v.3M8 14a4.6 4.6 0 0 0 8 0',
  square: 'M5 4h14q1 0 1 1v14q0 1-1 1H5q-1 0-1-1V5q0-1 1-1Z',
  portrait: 'M7 3h10q1 0 1 1v16q0 1-1 1H7q-1 0-1-1V4q0-1 1-1Z',
  landscape: 'M4 6h16q1 0 1 1v10q0 1-1 1H4q-1 0-1-1V7q0-1 1-1Z',
  palette: 'M12 2.5a9.5 9.5 0 1 0 0 19c2.6 0 3.2-1.8 2.2-3.2-1.5-2.3-.5-3.8 1.8-3.8h2c5.7 0 4.3-12-6-12Z M7.2 14h.2M7.7 9.2h.2M12.1 6.8h.2M16.8 9h.2',
  sparkles: 'M10 4q1 8 8 9-7 1-8 9-1-8-8-9 7-1 8-9ZM18.5 2v6m-3-3h6M19 17v4m-2-2h4',
  search: 'M3 10.5a7.5 7.5 0 1 0 15 0 7.5 7.5 0 1 0-15 0M16 16l5 5',
  sort: 'M3 5h10M3 10h7M3 15h4M17 5v15m-4-4 4 4 4-4',
  again: 'M3 5v6h6M3.3 11a8.7 8.7 0 1 1 1.3 5.7',
  trash: 'M3 6h18M9 6V3h6v3M5.5 6l1 13q.1 2 2 2h7q1.9 0 2-2l1-13M10 10v7M14 10v7',
  star: 'M12 2.4l3 6.2 6.9 1-5 4.9 1.2 6.8-6.1-3.2-6.1 3.2 1.2-6.8-5-4.9 6.9-1Z',
  lock: 'M5 10h14q1 0 1 1v9q0 1-1 1H5q-1 0-1-1v-9q0-1 1-1Z M7.5 10V7a4.5 4.5 0 0 1 9 0v3M12 14.5v2',
  expand: 'M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5',
  download: 'M12 3v12M7 10l5 5 5-5M4 15v4q0 2 2 2h12q2 0 2-2v-4',
  upload: 'M12 16V3M7 8l5-5 5 5M4 15v4q0 2 2 2h12q2 0 2-2v-4',
  scissors: 'M3 6a3 3 0 1 0 6 0 3 3 0 1 0-6 0M3 18a3 3 0 1 0 6 0 3 3 0 1 0-6 0M8 8l13 13M8 16 21 3',
  spinner: 'M21 12a9 9 0 1 1-9-9',
  clock: 'M2.5 12a9.5 9.5 0 1 0 19 0 9.5 9.5 0 1 0-19 0M12 6v6l4 2',
  error: 'M2.5 12a9.5 9.5 0 1 0 19 0 9.5 9.5 0 1 0-19 0M12 7v6M12 16.5h.01',
  down: 'M6 9l6 6 6-6',
  left: 'M15 6l-6 6 6 6',
  right: 'M9 6l6 6-6 6',
  x: 'M6 6l12 12M18 6 6 18',
  check: 'M4 12l5 5L20 6',
}
function icon(name) {
  const ns = 'http://www.w3.org/2000/svg'
  const svg = document.createElementNS(ns, 'svg')
  svg.setAttribute('viewBox', '0 0 24 24')
  svg.setAttribute('class', 'icon')
  svg.setAttribute('aria-hidden', 'true')
  svg.setAttribute('fill', 'none')
  svg.setAttribute('stroke', 'currentColor')
  svg.setAttribute('stroke-width', '1.8')
  svg.setAttribute('stroke-linecap', 'round')
  svg.setAttribute('stroke-linejoin', 'round')
  svg.dataset.icon = name
  const path = document.createElementNS(ns, 'path')
  path.setAttribute('d', paths[name])
  svg.append(path)
  return svg
}
document.querySelectorAll('i[data-icon]').forEach(i => i.replaceWith(icon(i.dataset.icon)))

function button(cls, name, action, glyph) {
  const b = el('button', cls)
  b.type = 'button'
  b.onclick = action
  if (glyph) b.append(icon(glyph))
  if (name) b.append(el('span', '', name))
  return b
}
function iconButton(glyph, label, action, cls = '') {
  const b = button('icon-btn ' + cls, '', action, glyph)
  b.setAttribute('aria-label', label)
  b.title = label
  return b
}
function setLabel(id, text) {
  $(id).querySelector('span').textContent = text
}
const src = id => './img/' + id + '.png'
function img(id, alt = '') {
  const image = el('img')
  image.alt = alt
  image.loading = 'lazy'
  image.decoding = 'async'
  image.src = src(id)
  return image
}
function photo(p) {
  const m = el('img')
  m.alt = p.title || 'Reference'
  m.title = [p.title, p.by, p.license].filter(Boolean).join(' • ')
  m.loading = 'lazy'
  m.src = './photo/' + p.id + '.jpg'
  return m
}
const smooth = matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'
const mobile = matchMedia('(max-width: 880px)')
const MAKES = {breed:'Mix', restyle:'Restyle', sweep:'Style sweep', turnaround:'Turnaround', poses:'Poses', expressions:'Expressions', big:'2×'}
const GO = {restyle:'Restyle', sweep:'Sweep styles', turnaround:'Make turnaround', poses:'Make poses', expressions:'Make faces'}
const HELP = {
  breed: 'Start with a concept, vary one image or combine up to four picks from history and the gallery.',
  restyle: 'Redraw your first pick. Choose a style, describe a look in Steer or pick a second image to borrow its style.',
  sweep: 'Redraw one image in four styles. Choose a style to include it in the set.',
  turnaround: 'Show one character from the front, three-quarter, side and back on white.',
  poses: 'Make a rig pose and three more full-body poses on white.',
  expressions: 'Make four close-up expressions on white.',
}
const SHEETS = ['turnaround','poses','expressions']
const onlyLook = () => ['restyle', 'sweep'].includes(make())
let items = [], byId = {}, gallery = {}, version = '', ready = false, limited = true, booted = false
let view = 'breed', historyIds = [], galleryIds = [], scrollTarget = null, limit = 100
let picks = new Set(), locks = []
const make = () => document.querySelector('[name=k]:checked').value
const shape = () => document.querySelector('[name=s]:checked').value
const mode = () => onlyLook() ? 'look' : document.querySelector('[name=m]:checked').value
const shown = () => items.filter(i => !i.hidden)
const ratio = i => (i.w || 512) + '/' + (i.h || 512)
const titleCase = s => s ? s[0].toUpperCase() + s.slice(1) : ''
const countText = (n, word) => n + ' ' + word + (n === 1 ? '' : 's')
const savedName = id => gallery[id]?.name || byId[id]?.concept || 'Image'

let toastTimer
function flash(message) {
  const box = $('view').open ? $('vnote') : $('toast')
  box.textContent = message
  if (box === $('toast')) {
    box.hidden = false
    clearTimeout(toastTimer)
    toastTimer = setTimeout(() => box.hidden = true, 5000)
  }
}

const desktop = document.documentElement.hasAttribute('data-desktop')
const connectionError = desktop ? 'Can’t reach MoonGen. Close this window and reopen the app.' :
  'Can’t reach MoonGen. Restart with .\\run.ps1 in PowerShell or ./run.sh in Bash.'
async function api(path, body, onError = flash) {
  try {
    const r = await fetch('.' + path, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body)})
    const data = await r.json()
    if (!r.ok) { onError(data.error || 'The request failed. Try again.'); return null }
    return data
  } catch {
    onError(connectionError)
    return null
  }
}

function confirmAction(title, message, label, action) {
  const dlg = $('confirm')
  $('confirmTitle').textContent = title
  $('confirmText').textContent = message
  $('confirmOk').textContent = label
  dlg.returnValue = ''
  dlg.onclose = () => { if (dlg.returnValue === 'ok') action() }
  dlg.showModal()
}

// Round history. Search whole rounds so the four related images stay together.
function emptyState(glyph, title, message, label, action) {
  const box = el('div', 'empty')
  box.append(icon(glyph), el('h2', '', title), el('p', '', message))
  if (action) box.append(button('secondary', label, action))
  return box
}
function parentThumb(id) {
  if (!byId[id]) {
    const missing = el('span', 'gone')
    missing.title = 'Parent no longer in history'
    missing.append(icon('gallery'))
    return missing
  }
  const b = button('parent', '', () => openView(id, historyIds))
  b.title = 'View parent image'
  b.append(img(id, 'Parent image of ' + savedName(id)))
  return b
}
function crop(lock, size) {
  const tile = el('span', 'crop')
  const [left, top, right, bottom] = lock.box
  const i = byId[lock.id]
  if (!i) return tile
  const aspect = (i.w || 512) / (i.h || 512)
  const width = (right - left) * aspect, height = bottom - top
  const scale = size / Math.max(width, height)
  Object.assign(tile.style, {
    width: width * scale + 'px', height: height * scale + 'px',
    backgroundImage: 'url(' + src(lock.id) + ')', backgroundSize: scale * aspect + 'px ' + scale + 'px',
    backgroundPosition: -left * scale * aspect + 'px ' + -top * scale + 'px',
  })
  return tile
}
function sources(photos) {
  const group = el('span', 'sources')
  photos.forEach(p => group.append(photo(p)))
  return group
}
function metadata(i, photos = [], locks = []) {
  const meta = el('div', 'meta')
  function part(glyph, text, title, cls = '') {
    const item = el('span', 'meta-item ' + cls)
    if (title) item.title = title
    if (glyph) item.append(icon(glyph))
    if (text) item.append(el('span', '', text))
    meta.append(item)
    return item
  }
  const m = i.make || 'breed'
  const recipe = part(m === 'big' ? 'expand' : m, MAKES[m], 'Generation mode', 'mode-name')
  if (i.parents.length) {
    const parents = el('span', 'parents')
    i.parents.forEach(p => parents.append(parentThumb(p)))
    recipe.append(parents)
  }
  if (i.style) part('palette', i.style, 'Style')
  if (i.steer || photos.length) {
    const look = i.mode === 'look'
    const ref = part(look ? 'restyle' : 'gallery', i.steer, look ? 'Borrowed look' : 'Borrowed subject')
    if (photos.length) ref.append(sources(photos))
  }
  if (i.plain && !SHEETS.includes(m)) part('square', 'Plain white')
  for (const lock of locks) {
    const item = part('lock', lock.name || 'Locked part', 'Locked detail')
    if (byId[lock.id]) item.append(crop(lock, 24))
  }
  return meta
}
function deleteRound(kids) {
  const saved = kids.filter(i => i.id in gallery).length
  const rest = kids.length - saved
  const msg = [
    rest && countText(rest, 'unsaved image') + ' will be permanently removed.',
    saved && countText(saved, 'saved image') + ' will stay in the gallery.',
  ].filter(Boolean).join(' ')
  confirmAction('Remove this round?', msg, 'Remove round', () => forget({gen:kids[0].gen}))
}
function round(kids, positions) {
  const first = kids[0], section = el('section', 'round')
  section.id = 'g' + first.gen
  const head = el('div', 'round-head'), info = el('div', 'round-info'), tools = el('div', 'htools')
  // A pinned reference belongs to the entire round. Other references belong to individual images.
  const refs = i => (i.photos || []).map(p => p.id).join(',')
  const shared = refs(first) && kids.every(i => refs(i) === refs(first))
  const held = kids.find(i => i.locks?.length)?.locks
  info.append(el('h2', '', first.concept), metadata(first, shared ? first.photos : [], held))
  if (kids.every(i => !['waiting','growing'].includes(i.status))) {
    const again = button('again', 'Again', () => generate('/again', {gen:first.gen}), 'again')
    again.title = 'Repeat this round with new seeds'
    again.setAttribute('aria-label', 'Again')
    tools.append(again)
  }
  tools.append(iconButton('trash', 'Remove round', () => deleteRound(kids), 'remove'))
  head.append(info, tools)
  const row = el('div', 'row')
  for (const i of kids) row.append(card(i, false, positions.get(i.id), shared))
  section.append(head, row)
  return section
}
function card(i, saved = false, place, shared = false) {
  const w = el('div', 'cell')
  const c = button('card', '', () => toggle(i.id))
  w.append(c)
  if (i.status === 'done') {
    const p = el('span', 'pic'), image = img(i.id, savedName(i.id))
    image.style.aspectRatio = ratio(i)
    p.append(image)
    if (!shared && !saved && i.photos?.length) p.append(sources(i.photos))
    c.dataset.id = i.id
    c.title = 'Click to pick or unpick'
    c.setAttribute('aria-label', 'Pick ' + savedName(i.id) + ', ' + i.label)
    c.append(p)
    paintPick(c)
    const actions = el('div', 'over')
    actions.append(
      iconButton('lock', 'Lock a part', () => openLock(i.id), 'lock'),
      iconButton('expand', 'View', () => openView(i.id, saved ? galleryIds : historyIds), 'view')
    )
    if (!saved) {
      const b = iconButton('star', 'Save to gallery', () => updateGallery('toggle', i.id), 'save')
      b.dataset.save = i.id
      paintSaved(b, i.id)
      actions.append(b)
    }
    w.append(actions)
  } else {
    c.disabled = true
    const pending = el('span', 'wait ' + i.status)
    pending.style.aspectRatio = ratio(i)
    if (i.status === 'failed') {
      pending.append(icon('error'), i.error || 'Generation failed')
      const actions = el('div', 'over')
      actions.append(iconButton('trash', 'Remove failed image', () => forget({ids:[i.id]}), 'remove'))
      w.append(actions)
    } else if (i.status === 'growing') pending.append(icon('spinner'), 'Generating…')
    else pending.append(icon('clock'), 'Waiting • ' + place + ' in queue')
    c.append(pending)
  }
  if (!saved) c.append(el('span', 'lbl', i.label))
  return w
}
function matches(i, q) {
  return [i.concept, i.steer, i.label, MAKES[i.make], i.style, gallery[i.id]?.name, ...(i.locks || []).map(l => l.name)]
    .join(' ').toLowerCase().includes(q)
}
function drawHistory() {
  const all = shown(), groups = new Map(), queuePositions = new Map()
  for (const i of all) {
    if (!groups.has(i.gen)) groups.set(i.gen, [])
    groups.get(i.gen).push(i)
    if (i.status === 'waiting') queuePositions.set(i.id, queuePositions.size + 1)
  }
  const q = $('hfind').value.trim().toLowerCase()
  const rounds = [...groups.values()].filter(kids => !q || kids.some(i => matches(i,q)))
  if ($('order').value === 'new') rounds.reverse()
  const visible = rounds.flat()
  historyIds = visible.filter(i => i.status === 'done').map(i => i.id)
  $('hcount').textContent = visible.length
  $('hcount').title = countText(visible.length, 'image')
  const tree = $('tree')
  if (!all.length) {
    const message = ready ? 'Describe a concept or use a reference photo. Start fresh to create four variations.' :
      'Your images will appear here when the model is ready.'
    tree.replaceChildren(emptyState('sparkles', 'Create your first round', message, 'Edit concept', focusConcept))
  } else if (!rounds.length) {
    tree.replaceChildren(emptyState('search', 'No rounds found', 'Try another concept, style or detail.', 'Clear search', () => {
      $('hfind').value = ''
      drawHistory()
    }))
  } else {
    // Keep unaffected grids in place as queued images finish and the server polls.
    const nodes = rounds.map(kids => {
      const previous = $('g' + kids[0].gen)
      const key = JSON.stringify(kids.map(i => [i.id, i.status, queuePositions.get(i.id),
        ...i.parents.map(p => !!byId[p]), ...(i.locks || []).map(l => !!byId[l.id])]))
      if (previous && previous.dataset.key === key) return previous
      const node = round(kids, queuePositions)
      node.dataset.key = key
      return node
    })
    if (tree.childElementCount !== nodes.length || nodes.some((node, n) => tree.children[n] !== node)) {
      const active = document.activeElement
      tree.replaceChildren(...nodes)
      if (tree.contains(active)) active.focus({preventScroll:true})
    }
  }
  if (scrollTarget && $('g' + scrollTarget)) {
    const section = $('g' + scrollTarget)
    if (section === tree.firstElementChild) $('workspace').scrollTo({behavior:smooth, top:0})
    else section.scrollIntoView({behavior:smooth, block:'start'})
    scrollTarget = null
  }
}
$('hfind').oninput = () => { drawHistory(); $('workspace').scrollTop = 0 }
$('order').onchange = () => {
  localStorage.setItem('order', $('order').value)
  drawHistory()
  $('workspace').scrollTop = 0
}
if (localStorage.getItem('order') === 'old') $('order').value = 'old'

function paintPick(c) {
  const id = c.dataset.id, on = picks.has(id)
  c.setAttribute('aria-pressed', on)
  c.classList.toggle('on', on)
  const badge = c.querySelector('.number')
  if (!on) { badge?.remove(); return }
  const number = badge || el('span', 'number')
  number.textContent = [...picks].indexOf(id) + 1
  if (!badge) c.querySelector('.pic').append(number)
}
function updatePicks() {
  document.querySelectorAll('.card[data-id]').forEach(paintPick)
  $('picks').hidden = !picks.size
  $('picked').replaceChildren(...[...picks].map((id, index) => {
    const b = button('', '', () => toggle(id))
    b.title = 'Unpick ' + savedName(id)
    b.setAttribute('aria-label', 'Unpick image ' + (index + 1))
    b.append(img(id), el('span', 'number', index + 1))
    return b
  }))
  updateControls()
  if ($('view').open) updateViewActions()
}
function toggle(id) {
  if (picks.has(id)) picks.delete(id)
  else if (picks.size < 4) picks.add(id)
  else { flash('You can pick up to four images. Unpick one first.'); return }
  fillConcept()
  updatePicks()
}
$('clear').onclick = () => { picks.clear(); updatePicks() }
async function forget(body) {
  if (!await api('/forget', body)) return false
  await poll()
  return true
}

// Gallery names and tags are saved in place. Serialize edits so a quick rename
// followed by a tag cannot send the old name back to the server.
let only = new Set()
let writing = Promise.resolve()
function updateGallery(action, id, changes = {}) {
  writing = writing.then(async () => {
    // Resolve each toggle after the previous click has finished, even on a slow save.
    const remove = action === 'remove' || (action === 'toggle' && id in gallery)
    if (remove && byId[id]?.hidden && !changes.deleteLast) {
      confirmAction('Delete this image?', 'It has already left your history. Removing it from the gallery deletes the last copy in MoonGen.',
        'Delete image', () => updateGallery('remove', id, {deleteLast:true}))
      return false
    }
    const body = remove ? {id, ...changes} : {id, name:gallery[id]?.name, tags:gallery[id]?.tags || [], ...changes}
    const data = await api(remove ? '/unsave' : '/save', body)
    if (!data) return false
    gallery = data.gallery
    updateSaved()
    if (changes.deleteLast) {
      await poll()
      removeFromViewer(id)
    }
    if (action !== 'edit') drawGallery()
    return true
  })
  return writing
}
function paintSaved(b, id) {
  const saved = id in gallery
  b.classList.toggle('on', saved)
  b.title = saved ? 'Remove from gallery' : 'Save to gallery'
  if (b.dataset.save) b.setAttribute('aria-label', b.title)
  b.setAttribute('aria-pressed', saved)
}
function updateSaved() {
  const count = Object.keys(gallery).length
  $('gcount').hidden = !count
  $('gcount').textContent = count
  document.querySelectorAll('[data-save]').forEach(b => paintSaved(b, b.dataset.save))
  if ($('view').open) updateViewActions()
}

const scrollPositions = {breed:0, gallery:0}
function show(next) {
  const workspace = $('workspace')
  if (next !== view) scrollPositions[view] = workspace.scrollTop
  else scrollPositions[view] = 0
  view = next
  const inGallery = view === 'gallery'
  $('studio').hidden = inGallery
  $('gal').hidden = !inGallery
  $(inGallery ? 'tbreed' : 'tgal').removeAttribute('aria-current')
  $(inGallery ? 'tgal' : 'tbreed').setAttribute('aria-current', 'page')
  if (inGallery) drawGallery(true)
  else drawHistory()
  workspace.scrollTop = scrollPositions[next]
}
function savedCard(id) {
  const g = gallery[id], i = byId[id], wrapper = el('div', 'saved')
  wrapper.id = 's' + id
  const box = el('div', 'in'), name = el('input', 'name')
  name.type = 'text'
  name.value = g.name
  name.placeholder = titleCase(i.concept)
  name.title = 'Edit name • ' + savedName(id)
  name.setAttribute('aria-label','Name')
  name.maxLength = 60
  name.onchange = () => updateGallery('edit', id, {name:name.value})
  name.onkeydown = e => { if (e.key === 'Enter') name.blur() }
  const tags = el('div', 'tags')
  for (const tag of g.tags) {
    const remove = button('tag', tag, async () => {
      if (await updateGallery('edit',id,{tags:gallery[id].tags.filter(t => t !== tag)})) drawGallery(true)
    })
    remove.setAttribute('aria-label', 'Remove tag ' + tag)
    remove.append(icon('x'))
    tags.append(remove)
  }
  const add = el('input', 'addtag')
  add.type = 'text'
  add.placeholder = '+ Add tag'
  add.setAttribute('aria-label','Add a tag')
  add.title = 'Press Enter or comma to add a tag'
  add.setAttribute('list','known')
  const put = async stay => {
    const values = add.value.split(',').map(x => x.trim()).filter(Boolean)
    if (!values.length) return
    add.value = ''
    if (await updateGallery('edit', id, {tags:[...gallery[id].tags,...values]})) {
      if (stay && document.activeElement === add) {
        drawGallery(true)
        $('s' + id)?.querySelector('.addtag').focus({preventScroll:true})
      } else drawGallery()
    }
  }
  add.onkeydown = e => {
    if (!e.isComposing && (e.key === 'Enter' || e.key === ',')) { e.preventDefault(); put(true) }
  }
  add.onblur = () => put(false)
  tags.append(add)
  const links = el('div', 'links'), download = el('a', 'link')
  download.href = src(id) + '?dl=1'
  download.download = ''
  download.append(icon('download'), 'Download')
  links.append(download, iconButton('trash', 'Remove from gallery', () => updateGallery('remove', id), 'remove'))
  box.append(name)
  const from = [g.name && i.concept, i.steer].filter(Boolean).join(', ')
  if (from) box.append(el('p', 'from', titleCase(from)))
  box.append(tags, links)
  wrapper.append(card(i, true), box)
  return wrapper
}
// Pack mixed aspect ratios without cropping portraits or changing keyboard order.
function sizeSavedCards(cards) {
  const style = getComputedStyle($('ggrid'))
  const unit = parseFloat(style.gridAutoRows)
  const gap = parseFloat(style.columnGap)
  const sizes = cards.map(card => card.getBoundingClientRect().height)
  for (const [index, card] of cards.entries()) {
    if (sizes[index]) card.style.gridRowEnd = 'span ' + Math.ceil((sizes[index] + gap) / unit)
  }
}
const galleryLayout = new ResizeObserver(entries => sizeSavedCards(entries.map(entry => entry.target)))
let galleryKey = ''
function clearFilters() {
  only.clear()
  $('gfind').value = ''
  drawGallery(true)
}
function drawGallery(force = false) {
  if (view !== 'gallery') return
  const grid = $('ggrid')
  if (!force && grid.contains(document.activeElement) && document.activeElement.tagName === 'INPUT') return
  const ids = Object.keys(gallery).filter(id => byId[id]).sort((a,b) => gallery[b].at - gallery[a].at)
  const key = JSON.stringify(ids.map(id => [id, gallery[id], byId[id].hidden]))
  if (!force && key === galleryKey) return
  galleryKey = key
  const scrollTop = $('workspace').scrollTop
  const counts = new Map()
  for (const id of ids) for (const tag of gallery[id].tags) counts.set(tag, (counts.get(tag) || 0) + 1)
  for (const t of only) if (!counts.has(t)) only.delete(t)
  const names = [...counts.keys()].sort((a,b) => counts.get(b) - counts.get(a) || a.localeCompare(b))
  $('known').replaceChildren(...names.map(t => new Option(t,t)))
  $('gtags').replaceChildren(...names.map(t => {
    const b = button('tag', t, () => {
      only.has(t) ? only.delete(t) : only.add(t)
      drawGallery(true)
    })
    b.append(el('small', '', counts.get(t)))
    b.setAttribute('aria-pressed',only.has(t))
    return b
  }))
  const q = $('gfind').value.trim().toLowerCase()
  galleryIds = ids.filter(id => {
    const g = gallery[id]
    return [...only].every(t => g.tags.includes(t)) &&
      (!q || [g.name, byId[id].concept, ...g.tags].join(' ').toLowerCase().includes(q))
  })
  const n = galleryIds.length
  $('gshown').textContent = n
  $('gzipLabel').textContent = (n === ids.length ? 'Download all (' : 'Download (') + n + ')'
  $('gzip').href = './gallery.zip?ids=' + galleryIds.join(',')
  $('gzip').hidden = !n
  $('gbar').hidden = !ids.length
  $('gempty').hidden = !!n
  if (!n) {
    $('gempty').replaceChildren(ids.length ?
      emptyState('search', 'No matches', 'Try a different name or tag.', 'Clear filters', clearFilters) :
      emptyState('star', 'Save your favourites', 'Use the star on an image to keep it in the gallery.', 'Go to studio', () => show('breed')))
  }
  galleryLayout.disconnect()
  grid.replaceChildren(...galleryIds.map(savedCard))
  // Measure before restoring scroll.
  sizeSavedCards([...grid.children])
  for (const saved of grid.children) galleryLayout.observe(saved)
  $('workspace').scrollTop = scrollTop
}
$('tbreed').onclick = () => show('breed')
$('tgal').onclick = () => show('gallery')
$('gfind').oninput = () => { drawGallery(true); $('workspace').scrollTop = 0 }

// Full-size viewer. The list follows the visible history order or gallery filter.
let vlist = [], vi = 0, cutUrl = null, requestId = 0
const currentId = () => vlist[vi]
function releaseCut() {
  if (cutUrl) URL.revokeObjectURL(cutUrl)
  cutUrl = null
}
function openView(id, list) {
  vlist = list.includes(id) ? [...list] : [id]
  vi = vlist.indexOf(id)
  fillView()
  if (!$('view').open) $('view').showModal()
}
function updateViewActions() {
  const id = currentId(), i = byId[id]
  if (!i) return
  const picked = picks.has(id), saved = id in gallery
  $('vtitle').textContent = savedName(id)
  $('vimg').alt = savedName(id)
  setLabel('vpick', picked ? 'Unpick ' + ([...picks].indexOf(id) + 1) : 'Pick')
  $('vpick').classList.toggle('on', picked)
  $('vpick').setAttribute('aria-pressed', picked)
  $('vpick').disabled = !picked && picks.size >= 4
  setLabel('vsave', saved ? 'Unstar' : 'Star')
  paintSaved($('vsave'), id)
  const big = Math.max(i.w || 512, i.h || 512) > 800
  $('vbig').disabled = big
  setLabel('vbig', big ? 'Already enlarged' : 'Make it 2× bigger')
  $('vrm').hidden = !!i.hidden
  setLabel('vrm', saved ? 'Remove from history' : 'Delete image')
}
function displayImage() {
  const id = currentId()
  $('vimg').src = cutUrl || src(id)
  $('vstage').classList.toggle('checker', !!cutUrl)
  setLabel('vcut', cutUrl ? 'Show original' : 'Cut out background')
  $('vdl').href = (cutUrl ? './cutout/' + id + '.png' : src(id)) + '?dl=1'
  setLabel('vdl', cutUrl ? 'Download cut-out' : 'Download')
}
function fillView() {
  const id = currentId(), i = byId[id]
  if (!i) { $('view').close(); return }
  const ticket = ++requestId
  releaseCut()
  displayImage()
  updateViewActions()
  const dimensions = (i.w || 512) + ' × ' + (i.h || 512) + ' px'
  $('vlabel').replaceChildren(titleCase(i.label), el('p', '', dimensions + (i.seconds ? '  •  ' + i.seconds + 's' : '')))
  $('vfrom').replaceChildren(...metadata(i, i.photos, i.locks).childNodes)
  $('vprev').hidden = vi <= 0
  $('vnext').hidden = vi >= vlist.length - 1
  $('vindex').hidden = vlist.length <= 1
  $('vindex').textContent = (vi + 1) + ' / ' + vlist.length
  $('vcut').disabled = false
  $('vnote').textContent = ''
  $('vprompt').textContent = 'Loading…'
  $('view').scrollTop = 0
  $('view').querySelector('.vside').scrollTop = 0
  fetch('./item/' + id).then(r => r.json()).then(data => {
    if (ticket !== requestId) return
    $('vprompt').textContent = (data.prompt || 'No prompt recorded.') + (data.seed != null ? '\n\nSeed ' + data.seed : '')
  }).catch(() => { if (ticket === requestId) $('vprompt').textContent = 'Couldn’t load the prompt.' })
}
function step(direction) {
  const pos = vi + direction
  if (pos >= 0 && pos < vlist.length) { vi = pos; fillView() }
}
$('vprev').onclick = () => step(-1)
$('vnext').onclick = () => step(1)
$('vclose').onclick = () => $('view').close()
$('view').onclose = () => { ++requestId; releaseCut() }
function viewShortcut(e) {
  const key = e.key.toLowerCase()
  if (e.key === 'ArrowLeft') step(-1)
  else if (e.key === 'ArrowRight') step(1)
  else if (key === 'p') $('vpick').click()
  else if (key === 's') { if (!e.repeat) $('vsave').click() }
  else if (key === 'd') $('vdl').click()
  else return
  e.preventDefault()
}
$('vpick').onclick = () => toggle(currentId())
$('vsave').onclick = () => updateGallery('toggle', currentId())
$('vlock').onclick = () => {
  if (locks.length >= 2) { flash('Unlock a part before adding another.'); return }
  $('view').close()
  openLock(currentId())
}
$('vbig').onclick = async () => {
  const id = currentId()
  $('vbig').disabled = true
  const result = await api('/big', {id})
  if (currentId() === id) {
    if (result) $('vnote').textContent = 'Generating a 2× version in history.'
    $('vbig').disabled = false
  }
  if (result) {
    if (view === 'breed') { $('hfind').value = ''; scrollTarget = result.gen }
    poll()
  }
}
$('vcut').onclick = async () => {
  if (cutUrl) { releaseCut(); displayImage(); $('vnote').textContent = ''; return }
  const ticket = requestId
  $('vcut').disabled = true
  $('vnote').textContent = 'Removing background…'
  try {
    const response = await fetch('./cutout/' + currentId() + '.png')
    if (!response.ok) throw new Error()
    const removed = Number(response.headers.get('X-Removed')), blob = await response.blob()
    if (ticket !== requestId) return
    cutUrl = URL.createObjectURL(blob)
    displayImage()
    $('vnote').textContent = removed < .03 ? 'Little background was removed. Try an image with a plain background.' :
      'Removed ' + Math.round(removed * 100) + '% of the image as background.'
  } catch {
    if (ticket === requestId) $('vnote').textContent = 'Couldn’t cut out this image.'
  } finally {
    if (ticket === requestId) $('vcut').disabled = false
  }
}
function removeFromViewer(id) {
  if (!$('view').open || !vlist.includes(id)) return
  const current = currentId()
  vlist = vlist.filter(other => other !== id && byId[other])
  if (!vlist.length) { $('view').close(); return }
  vi = vlist.includes(current) ? vlist.indexOf(current) : Math.min(vi, vlist.length - 1)
  fillView()
}
$('vrm').onclick = () => {
  const id = currentId(), saved = id in gallery
  confirmAction(saved ? 'Remove from history?' : 'Delete image?',
    saved ? 'This image will stay in your gallery.' : 'This permanently deletes the image from MoonGen.',
    saved ? 'Remove' : 'Delete', async () => {
      if (!await forget({ids:[id]})) return
      removeFromViewer(id)
    })
}

// Locks are normalized to the image bounds, including on portrait and landscape images.
let lockId = null, box = null, from = null
function drawLocks() {
  $('locks').replaceChildren(...locks.map(l => {
    const chip = el('div','chip')
    const unlock = iconButton('x', 'Unlock ' + (l.name || 'this part'), () => {
      locks = locks.filter(x => x !== l)
      drawLocks()
    })
    chip.append(crop(l, 35), icon('lock'), el('span', '', l.name || 'Locked part'), unlock)
    return chip
  }))
}
function openLock(id) {
  if (locks.length >= 2) { flash('You can lock two parts. Unlock one first.'); return }
  lockId = id
  from = box = null
  $('big').src = src(id)
  $('big').alt = savedName(id)
  $('sel').hidden = true
  $('lok').disabled = true
  $('lname').value = ''
  $('dlg').showModal()
}
function at(e) {
  const r = $('stage').getBoundingClientRect()
  return [(e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height].map(v => Math.min(1, Math.max(0, v)))
}
$('stage').onpointerdown = e => {
  if (!e.isPrimary || e.button !== 0) return
  from = at(e)
  $('stage').setPointerCapture(e.pointerId)
}
$('stage').onpointermove = e => {
  if (!from || !e.isPrimary) return
  const p = at(e)
  box = [Math.min(from[0], p[0]), Math.min(from[1], p[1]), Math.max(from[0], p[0]), Math.max(from[1], p[1])]
  paintBox()
}
function paintBox() {
  const [left, top, right, bottom] = box, w = right - left, h = bottom - top
  Object.assign($('sel').style, {left:left*100+'%', top:top*100+'%', width:w*100+'%', height:h*100+'%'})
  $('sel').hidden = false
  $('lok').disabled = w < .05 || h < .05
}
$('stage').onpointerup = e => {
  from = null
  if (box && e.pointerType === 'mouse') $('lname').focus()
}
$('stage').onpointercancel = () => { from = null }
$('stage').onkeydown = e => {
  if (e.key === 'Enter' && box) { e.preventDefault(); $('lname').focus(); return }
  const step = {ArrowLeft:-.02, ArrowRight:.02, ArrowUp:-.02, ArrowDown:.02}[e.key]
  if (!step) return
  e.preventDefault()
  if (!box || $('lok').disabled) box = [.3, .3, .7, .7]
  const axis = e.key === 'ArrowLeft' || e.key === 'ArrowRight' ? 0 : 1
  if (e.shiftKey) {
    box[axis+2] = Math.min(1, Math.max(box[axis] + .06, box[axis+2] + step))
  } else {
    const delta = Math.max(-box[axis], Math.min(step, 1 - box[axis+2]))
    box[axis] += delta
    box[axis+2] += delta
  }
  paintBox()
}
$('lno').onclick = () => $('dlg').close()
$('lf').onsubmit = () => {
  if (!box || $('lok').disabled || !byId[lockId]) return
  locks.push({id:lockId, box, name:$('lname').value.trim()})
  drawLocks()
  if (mobile.matches) flash('Part locked. Open Controls to manage it.')
  else $('locks').scrollIntoView({block:'nearest'})
}

// Photo references. A pinned photo is shared by all children. Otherwise each
// child borrows one subject, or just the written description of a look.
let found = [], mine = [], pins = new Set(), asked = '', pending = Promise.resolve()
let timer, searchId = 0, clearCount = 0
let online = false, hasPexafyKey = false
try { mine = JSON.parse(localStorage.getItem('mine') || '[]').slice(0,8) } catch {}
const saveMine = () => localStorage.setItem('mine', JSON.stringify(mine.slice(0,8)))
const words = () => $('steer').value.trim().length > 2
function resetSearch() {
  clearTimeout(timer)
  ++searchId
  found = []
  asked = ''
  pending = Promise.resolve()
  for (const id of pins) if (!mine.some(p => p.id === id)) pins.delete(id)
}
function strip(message = '') {
  const all = [...mine, ...found]
  $('photoTools').hidden = !$('use').checked
  $('found').hidden = !all.length && !message
  $('fclear').hidden = !all.length
  const hint = $('hint')
  hint.textContent = message || (pins.size ? 'All four images will use the selected references.' :
    !found.length ? 'Pick up to two photos to use them.' :
    mode() === 'look' ? 'Your words set the look. Pick a photo to borrow its style too.' :
    'Each image borrows one outlined photo. Pick up to two to use them for all four.')
  if (!message && found.some(p => p.source === 'Klein')) hint.append(' Klein made these references because photo search was unavailable.')
  const origins = new Set(found.map(p => p.source).filter(name => name && name !== 'Klein'))
  if (origins.size && !message) {
    hint.append(' Photos from ')
    const links = {Pexafy:'https://pexafy.com', Pexels:'https://www.pexels.com', Pixabay:'https://pixabay.com', Openverse:'https://openverse.org'}
    for (const name of origins) {
      const link = el('a', '', name)
      link.href = links[name] || 'https://commons.wikimedia.org'
      link.target = '_blank'
      link.rel = 'noreferrer'
      hint.append(link, '. ')
    }
  }
  $('strip').replaceChildren(...all.map(p => {
    const w = el('span', 'ph'), selected = pins.has(p.id)
    const auto = !pins.size && mode() !== 'look' && found.indexOf(p) >= 0 && found.indexOf(p) < 4
    const b = button('pick', '', () => {
      if (pins.has(p.id)) pins.delete(p.id)
      else if (pins.size < 2) pins.add(p.id)
      else { flash('Pick up to two reference photos.'); return }
      strip()
      const next = $('strip').children[all.indexOf(p)]
      next?.querySelector('button').focus({preventScroll:true})
    })
    b.title = p.title
    b.classList.toggle('on', selected)
    b.classList.toggle('auto', auto)
    b.setAttribute('aria-pressed',selected)
    const image = photo(p)
    image.onerror = () => { if (image.isConnected) drop(p) }
    b.append(image)
    w.append(b, iconButton('x', 'Remove ' + (p.title || 'reference'), () => drop(p), 'x'))
    return w
  }))
}
function drop(p) {
  found = found.filter(x => x.id !== p.id)
  mine = mine.filter(x => x.id !== p.id)
  pins.delete(p.id)
  saveMine()
  strip()
}
$('fclear').onclick = () => {
  clearTimeout(timer)
  ++searchId
  ++clearCount
  pending = Promise.resolve()
  mine = []
  found = []
  pins.clear()
  saveMine()
  strip()
  $('steer').focus()
}
function look() {
  clearTimeout(timer)
  const q = $('steer').value.trim()
  if (!online || !$('use').checked || q.length < 3) { strip(); return Promise.resolve() }
  if (q === asked) return pending
  resetSearch()
  asked = q
  const ticket = searchId
  strip('Looking for photos…')
  pending = (async () => {
    let message = '', photos = []
    try {
      const r = await fetch('./search?q=' + encodeURIComponent(q)), j = await r.json()
      if (r.ok) {
        photos = j.photos
        if (!photos.length) message = 'No photos found. Your words will still steer the image.'
      } else message = j.error
    } catch { message = 'Couldn’t reach photo search.' }
    if (ticket !== searchId) return
    if (!photos.length) setTimeout(() => { if (ticket === searchId) asked = '' }, 3000)
    found = photos
    strip(message)
    if (!$('photoTools').hidden && !$('found').hidden && $('steer') === document.activeElement) {
      // Reveal the references without moving the field out of view mid-sentence.
      const panel = $('fields').getBoundingClientRect()
      const space = $('steer').parentElement.getBoundingClientRect().top - panel.top - 12
      const needed = $('found').getBoundingClientRect().bottom - panel.bottom + 12
      $('fields').scrollBy({top:Math.max(0, Math.min(space, needed)), behavior:smooth})
    }
  })()
  return pending
}
$('steer').oninput = () => {
  clearTimeout(timer)
  if ($('steer').value.trim() !== asked) { resetSearch(); strip() }
  if (online && words()) timer = setTimeout(look, limited ? 1800 : 700)
}
$('use').onchange = () => { strip(); if ($('use').checked) look() }

async function own(files) {
  const list = [...files].filter(f => f.type.startsWith('image/')).slice(0, 2)
  if (!list.length) { flash('Choose an image file, such as a PNG or JPEG.'); return }
  const ticket = clearCount
  uploading++
  updateControls()
  for (const file of list) {
    try {
      const response = await fetch('./photo', {method:'POST', headers:{'Content-Type':file.type}, body:file})
      const data = await response.json()
      if (ticket !== clearCount) break
      if (!response.ok) { flash(data.error); continue }
      mine.unshift(data)
      saveMine()
      if (pins.size > 1) pins.delete([...pins][0])
      pins.add(data.id)
      $('use').checked = true
      strip()
      if (mobile.matches) expand(true)
      $('found').scrollIntoView({behavior:smooth, block:'nearest'})
    } catch { flash('Couldn’t upload the image. Try again.') }
  }
  uploading--
  updateControls()
}
$('upload').onclick = () => $('files').click()
$('files').onchange = () => { own($('files').files); $('files').value = '' }
document.ondragover = e => {
  if (![...e.dataTransfer.types].includes('Files')) return
  e.preventDefault()
  $('dropZone').hidden = !!document.querySelector('dialog[open]')
}
document.ondragleave = e => { if (!e.relatedTarget) $('dropZone').hidden = true }
document.ondrop = e => {
  $('dropZone').hidden = true
  if (e.dataTransfer.files.length) { e.preventDefault(); own(e.dataTransfer.files) }
}
document.onpaste = e => {
  if (e.clipboardData.files.length) { e.preventDefault(); own(e.clipboardData.files) }
}

// Use the same saved mode, style, shape and borrowing preferences as earlier versions.
let autoShape = false, conceptTyped = false, submitting = false, uploading = 0
const setRadio = (name,v) => document.querySelectorAll('[name=' + name + ']').forEach(x => x.checked = x.value === v)
for (const [name,key] of [['m','mode'],['k','make'],['s','shape']]) {
  const value = localStorage.getItem(key)
  const radios = document.querySelectorAll('[name=' + name + ']')
  if ([...radios].some(r => r.value === value)) setRadio(name,value)
  for (const radio of radios) radio.onchange = () => {
    localStorage.setItem(key,radio.value)
    if (name === 's') autoShape = false
    if (name === 'k') {
      const portrait = ['turnaround','poses'].includes(make())
      if (portrait && shape() === 'square') { setRadio('s','portrait'); autoShape = true }
      else if (!portrait && autoShape) { setRadio('s','square'); autoShape = false }
      localStorage.setItem('shape',shape())
      fillConcept()
      updateControls()
    }
    if (name !== 's') strip()
  }
}
$('plain').onchange = () => localStorage.setItem('plain', $('plain').checked ? '1' : '')
$('style').onchange = () => localStorage.setItem('style', $('style').value)
$('concept').oninput = () => { conceptTyped = true }
function fillConcept() {
  const first = byId[[...picks][0]]
  if (make() !== 'breed' && first && !conceptTyped) $('concept').value = first.concept
}
function updateControls() {
  const m = make(), n = picks.size
  $('mode').hidden = onlyLook()
  $('plain').disabled = SHEETS.includes(m)
  $('plain').checked = SHEETS.includes(m) || localStorage.getItem('plain') === '1'
  $('goText').textContent = uploading ? 'Adding photos…' : submitting ? 'Starting…' : m !== 'breed' ? GO[m] :
    n > 1 ? 'Mix ' + n : n ? 'Vary this one' : 'Start fresh'
  $('go').disabled = submitting || uploading > 0 || !ready || (m !== 'breed' && !n)
  let hint = ''
  if (!ready) hint = modelError || 'Loading the Klein model…'
  else if (m === 'breed') hint = n ? countText(n,'image') + ' picked out of 4' : 'Pick up to 4 images to mix together.'
  else if (!n) hint = 'Pick an image in history or the gallery.'
  else if (m === 'restyle' && n > 1) hint = 'Image 1 keeps its drawing. The other picks lend their style.'
  else if (n > 1) hint = 'Only the first pick is used for this mode.'
  else hint = HELP[m]
  $('note').textContent = hint
}
function expand(open) {
  open = open && mobile.matches
  $('f').classList.toggle('expanded', open)
  $('shade').hidden = !open
  $('top').inert = $('workspace').inert = open
  $('controls').setAttribute('aria-expanded', open)
  setLabel('controls', open ? 'Done' : 'Controls')
  if (open) $('closeFields').focus({preventScroll:true})
  else if (mobile.matches) $('controls').focus({preventScroll:true})
}
function focusConcept() {
  if (mobile.matches) expand(true)
  $('concept').focus()
  $('concept').select()
}
$('controls').onclick = () => expand(!$('f').classList.contains('expanded'))
$('closeFields').onclick = $('shade').onclick = () => expand(false)
mobile.addEventListener('change', () => expand(false))

// Settings and help
let removingKey = false
function syncSearch(s, keyChanged = false) {
  if (online !== s.online || hasPexafyKey !== s.hasPexafyKey || keyChanged) {
    resetSearch()
    strip()
  }
  online = !!s.online
  limited = s.limited
  hasPexafyKey = !!s.hasPexafyKey
  setLabel('searchSettings', online ? 'Search on' : 'Search off')
  $('searchSettings').classList.toggle('active', online)
}
function keyHint() {
  const input = $('pexafyKey')
  $('prefsError').textContent = ''
  input.disabled = removingKey
  input.placeholder = removingKey ? 'Key will be removed' : hasPexafyKey ? 'Paste a new key' : 'Paste your key'
  $('keyStatus').textContent = removingKey ? '' : hasPexafyKey ? 'Saved' : 'Optional'
  $('removeKey').hidden = !hasPexafyKey
  $('removeKey').textContent = removingKey ? 'Undo' : 'Remove'
  $('keyInfo').textContent = removingKey ? 'Save settings to remove this key from your computer.' :
    hasPexafyKey || input.value.trim() ? ($('online').checked ?
      'MoonGen stores your key locally and tries Pexafy first.' : 'Turn on online image search to use your key.') :
    'MoonGen saves your key locally. Openverse and Wikimedia Commons also work without a key.'
}
function openSettings() {
  $('online').checked = online
  $('pexafyKey').value = ''
  removingKey = false
  keyHint()
  $('keep').value = String(limit)
  updateWarning()
  $('prefs').showModal()
}
$('online').onchange = $('pexafyKey').oninput = keyHint
$('removeKey').onclick = () => {
  removingKey = !removingKey
  keyHint()
}
$('prefs').onclose = () => { $('pexafyKey').value = '' }
$('settings').onclick = $('searchSettings').onclick = openSettings
function updateWarning() {
  const all = shown(), excess = Math.max(0, all.length - Number($('keep').value))
  const unsaved = all.slice(0, excess).filter(i => !(i.id in gallery)).length
  $('keepWarning').textContent = unsaved ? 'This removes ' + countText(excess,'image') + ' from history, including ' +
    countText(unsaved,'unsaved image') + ' that will be deleted.' : ''
  $('applyKeep').textContent = unsaved ? 'Lower limit and delete' : 'Save settings'
  $('applyKeep').className = unsaved ? 'destructive' : 'primary'
}
$('keep').onchange = updateWarning
$('settingsForm').onsubmit = async e => {
  e.preventDefault()
  const keep = Number($('keep').value)
  const changes = {}
  if (keep !== limit) changes.keep = keep
  if ($('online').checked !== online) changes.online = $('online').checked
  const key = $('pexafyKey').value.trim()
  if (removingKey) changes.pexafyKey = null
  else if (key) changes.pexafyKey = key
  if (!Object.keys(changes).length) { $('prefs').close(); return }
  $('applyKeep').disabled = true
  $('prefsError').textContent = ''
  const result = await api('/settings', changes, message => { $('prefsError').textContent = message })
  if (result) {
    syncSearch(result, 'pexafyKey' in changes)
    $('prefs').close()
    flash('Settings saved. Online image search is ' + (online ? 'on.' : 'off.'))
    poll()
  }
  $('applyKeep').disabled = false
}
const appVersion = document.documentElement.dataset.version
$('openAbout').onclick = $('aboutLink').onclick = () => {
  const dialog = $('about')
  $('aboutTitle').replaceChildren(...Array.from($('openAbout').children, img => img.cloneNode(true)))
  dialog.showModal()
  mountAbout(dialog, $('cow').content.firstElementChild.cloneNode(true), appVersion, {desktop})
}
if (desktop) {
  // Keep external pages out of the private desktop window.
  document.addEventListener('click', async event => {
    const link = event.target.closest('a[target="_blank"]')
    if (!link || event.defaultPrevented) return
    event.preventDefault()
    try {
      await navigator.clipboard.writeText(link.href)
      flash('Link copied. Paste it into your browser.')
    } catch { flash(link.href) }
  })
  window.addEventListener('moongen-download', event => flash(event.detail ? 'Saved to Downloads.' : 'Couldn’t save to Downloads.'))
}
initUpdates(appVersion, api, flash)

$('shortcuts').onclick = () => $('help').showModal()
$('modesHelp').onclick = () => $('guide').showModal()
for (const [m, description] of Object.entries(HELP)) {
  const entry = el('div')
  entry.append(el('h3', '', MAKES[m]), el('p', '', description))
  $('guideList').append(icon(m), entry)
}
document.querySelectorAll('[data-close]').forEach(button => button.onclick = () => button.closest('dialog').close())
document.querySelectorAll('dialog').forEach(dialog => {
  dialog.onclick = e => {
    if (e.target !== dialog) return
    const r = dialog.getBoundingClientRect()
    if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) dialog.close()
  }
})

// A versioned state request is cheap between changes. Discard older requests
// when the user submits a change before the previous poll comes back.
let modelError = '', lastPoll = 0
function updateStatus() {
  const waiting = items.filter(i => i.status === 'waiting').length
  const growing = items.some(i => i.status === 'growing')
  $('queue').hidden = !waiting && !growing
  if (waiting) {
    $('qtext').replaceChildren(el('span', 'queue-state', growing ? 'Generating • ' : 'Queued • '), waiting + ' waiting')
  } else $('qtext').textContent = 'Generating'
  $('qcancel').hidden = !waiting
  $('engine').hidden = !$('queue').hidden
  $('engine').classList.toggle('ready',ready)
  $('engine').classList.toggle('error',!!modelError)
  $('engine').title = ready ? 'Local model ready' : modelError || 'Loading the local model'
  $('engineText').textContent = ready ? 'FLUX.2 Klein' : modelError ? 'Klein unavailable' : 'Loading Klein'
}
async function poll() {
  const ticket = ++lastPoll
  let s
  try {
    const response = await fetch('./state?v=' + encodeURIComponent(version))
    if (!response.ok) throw new Error()
    s = await response.json()
  } catch {
    if (ticket !== lastPoll) return
    ready = false
    version = ''
    modelError = connectionError
    updateControls()
    updateStatus()
    return
  }
  if (ticket !== lastPoll || s.same) return
  version = s.v
  ready = s.ready
  modelError = s.error || ''
  syncSearch(s)
  items = s.items
  gallery = s.gallery || {}
  byId = Object.fromEntries(items.map(i => [i.id,i]))
  limit = s.keep
  if (!booted) {
    booted = true
    const latest = shown().at(-1)
    if (latest && !conceptTyped) $('concept').value = latest.concept
    $('style').append(...s.styles.map(n => new Option(n,n)))
    const style = localStorage.getItem('style')
    if (s.styles.includes(style)) $('style').value = style
  }
  if (![...$('keep').options].some(o => +o.value === limit)) $('keep').append(new Option(limit,limit))
  if (!$('prefs').open) $('keep').value = String(limit)
  else updateWarning()
  for (const id of picks) if (byId[id]?.status !== 'done') picks.delete(id)
  const before = locks.length
  locks = locks.filter(l => byId[l.id])
  if (locks.length !== before) { drawLocks(); flash('An image left history, so its lock was removed.') }
  drawHistory()
  drawGallery()
  updateSaved()
  updatePicks()
  updateStatus()
}
async function loop() {
  try { await poll() } finally { setTimeout(loop,600) }
}
async function generate(path, body) {
  const result = await api(path,body)
  if (!result) return
  if (path === '/breed') {
    picks.clear()
    conceptTyped = false
    updatePicks()
    expand(false)
  }
  $('hfind').value = ''
  if (view !== 'breed') show('breed')
  scrollTarget = result.gen
  await poll()
}
$('qcancel').onclick = async () => { if (await api('/cancel', {})) poll() }
$('f').onsubmit = async e => {
  e.preventDefault()
  if ($('go').disabled) return
  if (!$('concept').value.trim()) { focusConcept(); flash('Enter a concept first.'); return }
  submitting = true
  updateControls()
  try {
    await look()
    const chosen = !$('use').checked ? [] : pins.size ? [...pins] :
      words() ? found.slice(0,4).map(p => p.id) : []
    await generate('/breed', {
      concept:$('concept').value, steer:$('steer').value, parents:[...picks], photos:chosen,
      pinned:pins.size > 0, mode:mode(), locks, make:make(), style:$('style').value,
      shape:shape(), plain:$('plain').checked,
    })
  } finally {
    submitting = false
    updateControls()
  }
}
document.onkeydown = e => {
  if (e.ctrlKey || e.metaKey || e.altKey || e.isComposing) return
  // Disabling an action during a request can move focus to the document body.
  if ($('view').open && !$('confirm').open) return viewShortcut(e)
  if (document.querySelector('dialog[open]')) return
  if (e.key === 'Escape' && $('f').classList.contains('expanded')) { expand(false); return }
  if (['INPUT','SELECT','TEXTAREA'].includes(e.target.tagName)) return
  if (e.key === '?') { e.preventDefault(); $('help').showModal() }
  else if (e.key === '/' && !$('f').classList.contains('expanded')) {
    e.preventDefault()
    $(view === 'breed' ? 'hfind' : 'gfind').focus()
  } else if (/^[1-4]$/.test(e.key) && view === 'breed') {
    const all = shown()
    const latest = all.at(-1)?.gen
    const i = all.filter(x => x.gen === latest)[Number(e.key)-1]
    if (i?.status === 'done') toggle(i.id)
  } else if (e.key === 'Enter' && picks.size && (e.target === document.body || e.target.classList.contains('card'))) {
    e.preventDefault()
    $('f').requestSubmit()
  }
}
updateControls()
strip()
loop()
