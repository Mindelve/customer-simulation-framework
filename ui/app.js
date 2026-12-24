const $ = (s) => document.querySelector(s)
const paths = {
  plus: 'M12 5v14M5 12h14',
  search: 'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6',
  edit: 'M4 16 17 3l4 4L8 20l-5 1zM14 6l4 4',
  duplicate: 'M9 9h12v12H9zM15 6V3H3v12h3',
  cube: 'M12 2 3 7v10l9 5 9-5V7z M3 7l9 5 9-5M12 12v10',
  chart: 'M3 3v18h18M8 16v-5m5 5V5m5 11V8',
  history: 'M3 4v6h6M3 10a9 9 0 1 1 2 8M12 7v6l3 2',
  help: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0M9 9a3 3 0 1 1 5 2.2Q12 12 12 14M12 17h.01',
  settings:
    'M3 7h3m5 0h10M3 17h10m5 0h3M11 7a2.5 2.5 0 1 0-5 0 2.5 2.5 0 0 0 5 0M18 17a2.5 2.5 0 1 0-5 0 2.5 2.5 0 0 0 5 0',
  play: 'M6 4Q6 2 8 3l13 8q1 1 0 2L8 21Q6 22 6 20z',
  map: 'M3 5l6-3 6 3 6-3v17l-6 3-6-3-6 3zM9 2v17M15 5v17',
  list: 'M8 5h13M8 12h13M8 19h13M3 5h.3M3 12h.3M3 19h.3',
  expand: 'M9 3H3v6m12-6h6v6M3 15v6h6m12-6v6h-6',
  pointer: 'M3 3l7 18 3-8 8-3zM13 13l7 7',
  close: 'M6 6l12 12M6 18 18 6',
  users:
    'M3 21v-2a5 5 0 0 1 5-5h3a5 5 0 0 1 5 5v2M13 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0M17 3a4 4 0 0 1 0 8m1 4q4 1 4 6',
  feed: 'M3 4h18v16H3zM3 9h18M7 14h5',
  cpu: 'M5 5h14v14H5zM9 9h6v6H9zM9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3',
  ad: 'M3 9h5l12-5v16L8 15H3zM8 9v6l2 6H6l-2-6',
}
const icon = (name) =>
  `<svg width="18" height="18" viewBox="0 0 24 24" fill="${name === 'play' ? 'currentColor' : 'none'}" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`
document.querySelectorAll('[data-icon]').forEach((i) => (i.outerHTML = icon(i.dataset.icon)))
const esc = (s) =>
  String(s ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  )
const states = { pending: 'In attesa', running: 'In elaborazione', completed: 'Completato', failed: 'Errore' }
const dot = (state) => `<span class="dot ${esc(state)}"></span>`
$('.legend').innerHTML = Object.entries(states)
  .map(([k, v]) => `<span>${dot(k)}${v}</span>`)
  .join('')
const dialog = $('#dialog')
function modal(title, html, drawer = false) {
  dialog.oncancel = null
  dialog.className = drawer ? 'drawer' : ''
  dialog.innerHTML = `<div class="heading"><h2 id="modalTitle">${esc(title)}</h2><button aria-label="Chiudi" id="close">${icon('close')}</button></div>${html}`
  $('#close').onclick = () => dialog.requestClose()
  dialog.scrollTop = 0
  if (!dialog.open) dialog.showModal()
}
dialog.onclick = (e) => {
  const r = dialog.getBoundingClientRect()
  if (
    e.target === dialog &&
    (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom)
  )
    dialog.requestClose()
}
let people = [],
  catalog,
  draft,
  current,
  variant,
  repetition = 1
const pretty = (s) => (s.charAt(0).toUpperCase() + s.slice(1).replaceAll('_', ' ')).replace(/ ab$/i, ' A/B')
const block = (title, text, open = false, technical = false) =>
  `<details ${open ? 'open' : ''}><summary>${esc(title)}</summary><pre${technical ? ' class="identifier"' : ''}>${esc(text)}</pre></details>`
function profile(id, text = Object.hasOwn(catalog.profiles, id) ? catalog.profiles[id] : '') {
  const heading = text.match(/^# ([^\n]+)(?:\n\n?|$)/)
  const [name, ...role] = heading ? heading[1].split(',') : [id]
  return {
    id,
    name,
    role: role.join(',').trim(),
    body: text.slice(heading?.[0].length || 0),
    text,
    image: [2, 1, 5, 4, 0, 3][Object.keys(catalog.profiles).indexOf(id) % 6],
  }
}
function participant(job) {
  const prefix = catalog.customerPrefix
  const latest = profile(job.customer).text
  // Only strip a known prefix. For older formats keep the complete instructions available.
  const original = prefix && job.instructions?.startsWith(prefix)
    ? job.instructions.slice(prefix.length)
    : job.instructions?.endsWith('\n' + latest) ? latest : ''
  return { ...profile(job.customer, original), ...job, latest: latest !== original ? latest : '' }
}
function detail(p) {
  selected = p.id
  modal(
    p.name,
    `<p class="muted">${esc(p.role)} · ID <code class="identifier">${esc(p.id)}</code> · Variante ${esc(p.variant)} · Rip. ${esc(p.repetition)}</p>
    <p class="row">${dot(p.status)}${states[p.status]} ${reaction(p)}</p>
    ${p.error ? `<p class="error">${esc(p.error)}</p>` : ''}
    ${p.structured ? results(p.structured) : ''}
    ${p.text ? block(current.phase === 'pending' ? 'Profilo in anteprima' : 'Profilo usato nella simulazione', p.text, !p.structured) : ''}
    ${p.latest ? block('Profilo attuale in libreria', p.latest) : ''}
    ${p.instructions ? block('Istruzioni originali', p.instructions) : ''}
    ${p.prompt ? block('Prompt completo', p.prompt) : ''}
    ${attachment(p)}
    ${p.raw != null ? block('Risposta originale', p.raw) : ''}`,
    true,
  )
}
let selected
dialog.onclose = () => {
  selected = null
}
let asList = false
const city = $('#city')
function draw() {
  const n = people.length,
    w = city.clientWidth,
    h = city.clientHeight
  if (!n || !w) return city.replaceChildren()
  // Alternate wide and narrow rows so neighbouring buildings share a diagonal.
  const capacity = w < 530 ? (n > 6 ? 3 : 2) : Math.ceil(Math.sqrt(n * 1.6))
  const rows = Math.ceil(n / capacity)
  const cols = Math.ceil(n / rows)
  const counts = Array.from(
    { length: rows },
    (_, i) => Math.floor(n / rows) + (i >= rows - (n % rows) ? 1 : 0),
  )
  if (rows === 3 && n % rows) {
    const side = n % rows === 1 ? 2 : 0
    ;[counts[1], counts[side]] = [counts[side], counts[1]]
  }
  const alternate = rows > 1 && counts.every((v, i) => !i || v !== counts[i - 1])
  const wide = w > 680 && rows > 1
  const stagger = n === 5 && cols === 3
  const step = wide ? (alternate ? 0.64 : 0.82) : 1.04
  const height = 1 + (rows - 1) * step + (stagger ? 0.12 : 0)
  const size = Math.max(50, Math.min(340, w / (cols + (alternate ? 0.55 : 1)), (h - 44 - 35 * rows) / height))
  const points = []
  const gap = Math.min(w / (cols + (alternate ? 0 : 0.5)), (n > 6 ? 2 : 1.72) * size)
  for (let r = 0; r < rows; r++) {
    const count = counts[r]
    const offset = wide && !alternate ? (r % 2 ? 0.25 : -0.25) : 0
    for (let i = 0; i < count; i++) {
      const front = stagger && r === 1 && i === 1
      const top = (h - height * size - 35 * rows) / 2
      points.push([
        w / 2 + (i - (count - 1) / 2 + offset) * gap,
        top + (r * step + (front ? 0.89 : 0.77)) * size + 35 * r,
      ])
    }
  }
  city.className = asList ? 'listing' : ''
  let lines = ''
  for (const [x, y] of points) {
    for (const [a, b] of points) {
      if (b - y > size * 0.4 && b - y < size * 1.12 + 35 && Math.abs(a - x) < size * 1.1)
        lines += `<path d="M${x} ${y}L${a} ${b}"/>`
    }
  }
  city.innerHTML =
    (asList ? '' : `<svg class="roads" width="100%" height="100%">${lines}</svg>`) +
    people
      .map((p, i) => {
        const [x, y] = points[i],
          image = p.image ?? i % 6
        const style = asList ? '' : `left:${x}px;top:${y}px;width:${size}px`
        return `<button class="building" style="${style}" title="${esc(p.name)} · ${esc(states[p.status])}">
      <span class="model ${image > 2 ? 'lower' : ''}" style="background-position:${(image % 3) * 50}% ${image > 2 ? 100 : 0}%"></span>
      <span class="tag">${dot(p.status)}${esc(p.name)}${reaction(p, !asList)}</span>
      ${asList ? `<span class="profile-role">${esc(p.role)}</span><span class="profile-status">${states[p.status]}</span>` : ''}</button>`
      })
      .join('')
  city.querySelectorAll('button').forEach((el, i) => (el.onclick = () => detail(people[i])))
}
new ResizeObserver(() => {
  if (people.length && city.clientWidth) draw()
}).observe(city)
function view(list) {
  asList = list
  $('#map').setAttribute('aria-pressed', !list)
  $('#list').setAttribute('aria-pressed', list)
  showHint()
  draw()
}
$('#map').onclick = () => view(false)
$('#list').onclick = () => view(true)
function expand() {
  const full = $('#panel').classList.toggle('full')
  $('#expand').setAttribute('aria-label', full ? 'Riduci vista' : 'Espandi vista')
}
$('#expand').onclick = expand
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape' && !dialog.open && $('#panel').classList.contains('full')) expand()
})

async function api(path, body) {
  const res = await fetch(
    '/api/' + path,
    body
      ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }
      : {},
  )
  if (!res.ok) {
    // The page is read from disk at every load, so it can be newer than the running server.
    const data = await res.json().catch(() => ({ error: 'Il server di Simula non è aggiornato. Riavvialo e riprova.' }))
    throw new Error(data.error || 'Richiesta non valida')
  }
  return res.json()
}
function message(error) {
  $('#error').hidden = !error
  $('#error').textContent = error?.message || ''
  const offline = error instanceof TypeError
  $('.server').innerHTML =
    dot(offline ? 'failed' : 'completed') + (offline ? 'Server non raggiungibile' : 'Server locale')
}
function showHint() {
  const target = asList ? 'un cliente' : 'un edificio'
  $('.hint').innerHTML = current?.metrics
    ? icon('chart') + esc(current.analysis) + ` · Seleziona ${target} per leggere la risposta.`
    : icon('pointer') + `Seleziona ${target} per consultare il profilo e la risposta.`
}
function showPanel() {
  const c = current.config
  const total = current.jobs.length
  const done = current.jobs.filter((j) => j.status === 'completed').length
  $('#title').textContent = pretty(c.name)
  const failed = current.jobs.filter((j) => j.status === 'failed').length
  const phase = {
    pending: 'pending',
    running: 'running',
    analyzing: 'running',
    finished: failed ? 'failed' : 'completed',
    error: 'failed',
    incomplete: 'pending',
  }[current.phase]
  $('#phase').innerHTML =
    dot(phase) +
    (current.phase === 'incomplete'
      ? 'Archivio parziale'
      : current.phase === 'analyzing'
        ? 'Analisi'
        : failed && phase === 'failed'
          ? 'Con errori'
          : states[phase])
  $('#configure').hidden = current.phase !== 'pending'
  $('#configure').disabled = $('#launch').disabled = busy()
  $('#launch').innerHTML =
    icon('play') +
    (busy()
      ? 'Simulazione in corso'
      : current.phase === 'pending'
        ? 'Avvia simulazione'
        : 'Nuova simulazione')
  $('#results').hidden = !current.metrics
  showHint()
  $('#meta').innerHTML = [
    ['users', c.profiles.length + (c.profiles.length === 1 ? ' cliente sintetico' : ' clienti sintetici')],
    ['feed', pretty(c.scenario)],
    ['ad', pretty(c.protocol)],
    ['cpu', c.model],
  ]
    .map(([k, v]) => `<span${k === 'cpu' ? ' class="identifier"' : ''}>${icon(k)}${esc(v)}</span>`)
    .join('')
  $('#progress').innerHTML =
    `<progress aria-label="Sessioni completate" value="${done}" max="${total}"></progress><b>${done} / ${total}</b> completati${failed ? ' · ' + failed + ' errori' : ''}`
  people = current.jobs
    .filter((j) => j.variant === variant && j.repetition === repetition)
    .map(participant)
  draw()
  if (current.error) message(new Error(current.error))
}
async function init() {
  const [settings, live] = await Promise.all([api('catalog'), api('current')])
  catalog = settings
  draft = fromPreset(catalog.default)
  setRun(live || (await api('preview', draft)))
  $('#profiles').disabled = !catalog.customerPrefix
  $('#simulations').disabled = !catalog.revisions
  if (!catalog.revisions || !catalog.images) message(new Error('Il server di Simula non è aggiornato. Riavvialo e ricarica la pagina per gestire simulazioni e immagini.'))
}

const busy = () => ['running', 'analyzing'].includes(current?.phase)
const isImage = (file) => /\.(png|jpe?g)$/i.test(file)
const imageUrl = (kind, name) => `/api/images/${kind}/${name.split('/').map(encodeURIComponent).join('/')}`
// Read the image saved with the run. Before the run exists the server holds it with the plan.
const attachment = (job) => job.attachment
  ? `<img class="material-image" alt="Immagine della variante ${esc(job.variant)}" src="${esc(imageUrl(
      current.directory ? 'results/' + current.directory : 'plan', job.attachment))}">`
  : ''
function fromPreset(preset) {
  const c = catalog.presets[preset]
  const variants = Object.fromEntries(Object.entries(c.variants).map(([k, files]) => {
    files = [files].flat()
    return [k, { source: files.find((f) => !isImage(f)), image: files.find(isImage) }]
  }))
  return { ...c, variants, preset, revision: catalog.revisions?.[preset], report: !!c.analysis?.enabled }
}
const options = (values, current) =>
  values
    .map((v) => `<option value="${esc(v)}" ${v === current ? 'selected' : ''}>${esc(v)}</option>`)
    .join('')
const field = (label, key, values, value) =>
  `<label>${label}<select name="${key}">${options(values, value)}</select></label>`
function navigate(id) {
  message()
  $('#home').hidden = id !== 'simulation'
  $('#library').hidden = id !== 'profiles'
  $('#page').hidden = id === 'simulation' || id === 'profiles'
  if (id === 'simulation') $('#page').replaceChildren()
  document
    .querySelectorAll('nav button')
    .forEach((b) =>
      b.id === id ? b.setAttribute('aria-current', 'page') : b.removeAttribute('aria-current'),
    )
  window.scrollTo(0, 0)
}
const changed = (area) => area.value !== area.defaultValue
const formState = (form) => JSON.stringify([...new FormData(form)])
const hasChanges = () => {
  const form = $('#form')
  return form && (formState(form) !== form.initialState || [...form.querySelectorAll('textarea')].some(changed))
}
const leave = () =>
  !hasChanges() ||
  confirm('Le modifiche non salvate andranno perse. Vuoi continuare?')
$('nav').addEventListener('click', (e) => {
  if (!e.target.closest('#profiles') && !leave()) e.stopPropagation()
}, true)
window.onbeforeunload = (e) => {
  if (hasChanges() || [...document.querySelectorAll('dialog[open] form input, dialog[open] form textarea')].some(changed))
    e.preventDefault()
}
// The newline after <textarea> is dropped by the HTML parser and protects one in the text.
const editor = (kind, name, label, source, text, folder, image) => `<div class="editor" data-kind="${kind}">
  <label>${esc(label)}<select name="${name}">${options(Object.keys(catalog[kind]), source)}<option value="" ${source ? '' : 'selected'}>${kind === 'scenarios' ? 'Nuovo scenario' : 'Nuovo testo o solo immagine'}</option></select></label>
  <textarea aria-label="Testo ${esc(label)}" required>\n${esc(source ? catalog[kind][source] : text)}</textarea>
  <label class="filename">Nome del nuovo file in ${esc(folder)}<input pattern="[a-zA-Z0-9_\\-]+" title="Lettere, numeri, trattini e underscore, senza estensione" maxlength="80"></label>
  <div class="row text-actions"><button type="button" class="btn save"></button><button type="button" class="btn revert">Annulla modifiche</button><small role="status"></small></div>
  ${kind === 'materials' && catalog.images ? `<div class="image-field">
    <label>Immagine<select name="image_${name}"><option value="">Nessuna immagine</option>${options(catalog.images, image)}</select></label>
    <img class="material-image" alt="Anteprima dell’immagine selezionata" hidden>
    <div class="row"><button type="button" class="btn upload">${icon('plus')}Carica immagine</button>
    <small role="status">PNG o JPEG, massimo 3 MB</small></div>
    <input type="file" accept="image/png,image/jpeg" hidden aria-label="File immagine">
  </div>` : ''}
</div>`
function bindEditor(el, folder) {
  const { kind } = el.dataset
  const [select, area, name, save, revert, status] = [
    'select', 'textarea', 'input', '.save', '.revert', '.text-actions [role=status]',
  ].map((s) => el.querySelector(s))
  const image = el.querySelector('.image-field select')
  let opened = select.value
  function refresh(note = '') {
    const isNew = !select.value,
      dirty = changed(area)
    name.parentElement.hidden = !isNew
    save.textContent = isNew ? 'Crea file' : 'Salva modifiche'
    save.disabled = !area.value.trim() || (!isNew && !dirty)
    revert.hidden = isNew || !dirty
    status.textContent = note || (!isNew && dirty ? 'Modifiche non salvate' : '')
    area.required = !image?.value
    // A new material can run unsaved. The server reads every other text from its file.
    area.setCustomValidity(
      isNew
        ? kind === 'scenarios' ? 'Crea il file dello scenario prima di continuare.' : ''
        : dirty ? 'Salva o annulla le modifiche prima di continuare.' : '',
    )
  }
  if (image) bindImage(el, folder, refresh)
  select.onchange = () => {
    if (changed(area) && !confirm('Le modifiche non salvate andranno perse. Vuoi continuare?')) {
      select.value = opened
      return
    }
    opened = select.value
    name.value = ''
    area.defaultValue = area.value = catalog[kind][opened] || ''
    refresh()
  }
  area.oninput = () => refresh()
  revert.onclick = () => {
    area.value = area.defaultValue
    refresh()
    area.focus()
  }
  name.onkeydown = (e) => {
    if (e.key !== 'Enter') return
    e.preventDefault()
    save.click()
  }
  save.onclick = async () => {
    const isNew = !select.value
    name.required = isNew
    const valid = name.reportValidity()
    name.required = false
    if (!valid) return
    const id = isNew ? (kind === 'materials' ? folder : '') + name.value + (kind === 'materials' ? '.md' : '') : select.value
    const text = area.value
    save.disabled = select.disabled = true
    try {
      await api('save', { kind, name: id, text, previous: isNew ? null : area.defaultValue })
      catalog[kind][id] = text
      document.querySelectorAll(`.editor[data-kind="${kind}"]`).forEach((other) => {
        const list = other.querySelector('select'),
          copy = other.querySelector('textarea')
        if (isNew) list.lastElementChild.before(new Option(id, id))
        if (other !== el && list.value === id && !changed(copy)) copy.defaultValue = copy.value = text
      })
      select.value = opened = id
      area.defaultValue = text
      name.value = ''
      refresh('File salvato')
      if (current.phase === 'pending') current = await api('preview', draft)
    } catch (err) {
      refresh(err instanceof TypeError ? 'Server non raggiungibile. Il testo non è stato salvato.' : err.message)
    } finally {
      select.disabled = false
    }
  }
  refresh()
}
function bindImage(el, folder, refresh) {
  const box = el.querySelector('.image-field')
  const [select, preview, upload, status, file] = ['select', 'img', '.upload', '[role=status]', '[type=file]']
    .map((s) => box.querySelector(s))
  select.onchange = () => {
    preview.hidden = !select.value
    if (select.value) preview.src = imageUrl('library', select.value)
    else preview.removeAttribute('src')
    refresh()
  }
  upload.onclick = () => file.click()
  file.onchange = async () => {
    const [chosen] = file.files
    file.value = ''
    if (!chosen) return
    if (chosen.size > 3_000_000) return void (status.textContent = 'Immagine troppo grande. Il limite è 3 MB.')
    const extension = chosen.name.match(/\.(png|jpe?g)$/i)?.[0].toLowerCase()
    if (!extension) return void (status.textContent = 'Scegli un file PNG o JPEG.')
    const stem = chosen.name.slice(0, -extension.length).normalize('NFD').replace(/[\u0300-\u036f]/g, '')
      .replace(/[^a-zA-Z0-9_-]+/g, '_').slice(0, 80)
    const name = folder + stem + extension
    upload.disabled = true
    status.textContent = 'Caricamento in corso'
    try {
      const data = await new Promise((resolve, reject) => {
        const reader = new FileReader()
        reader.onload = () => resolve(reader.result.split(',')[1])
        reader.onerror = () => reject(new Error('Impossibile leggere il file.'))
        reader.readAsDataURL(chosen)
      })
      await api('images', { name, data })
      if (!catalog.images.includes(name)) {
        catalog.images.push(name)
        document.querySelectorAll('.image-field select').forEach((list) => list.add(new Option(name, name)))
      }
      select.value = name
      select.dispatchEvent(new Event('change'))
      status.textContent = 'Salvata in experiments/' + name
    } catch (err) {
      status.textContent = err instanceof TypeError ? 'Server non raggiungibile. Immagine non caricata.' : err.message
    } finally {
      upload.disabled = false
    }
  }
  select.onchange()
}
function profileChecks(selectedIds) {
  $('.checks').innerHTML = Object.keys(catalog.profiles)
    .map((id) => {
      const p = profile(id)
      return `<label><input type="checkbox" name="profiles" value="${esc(id)}" ${selectedIds.includes(id) ? 'checked' : ''}><span>${esc(p.name)}<small>${esc(p.role)}</small></span></label>`
    })
    .join('')
}
function configure(d, fromLibrary = false) {
  navigate('configure')
  const folder = d.preset.slice(0, d.preset.lastIndexOf('/') + 1)
  $('#page').innerHTML =
    `<div class="heading"><h1>${d.create ? 'Nuova simulazione' : 'Configura simulazione'}</h1><button class="btn" id="cancel">Annulla</button></div>
    <form id="form">
      <div class="sheet">
        <h2>Simulazione</h2>
        ${field('Configurazione di partenza', 'preset', Object.keys(catalog.presets), d.preset)}
        <label>Nome simulazione<input name="name" required pattern="[a-zA-Z0-9_\\-]+" title="Lettere, numeri, trattini e underscore" maxlength="80" value="${esc(d.name)}" placeholder="es. turni_dicembre"></label>
        <small id="saveTarget"></small>
        ${field('Protocollo', 'protocol', Object.keys(catalog.protocols), d.protocol)}
        <h2>Esecuzione</h2>
        <div class="pair">${field('Provider', 'provider', Object.keys(catalog.models), d.provider)}
        ${field('Modello', 'model', catalog.models[d.provider], d.model)}</div>
        <div class="pair"><label>In parallelo<input name="concurrency" type="number" min="1" required value="${d.concurrency}"></label>
        <label>Ripetizioni<input name="repetitions" type="number" min="1" required value="${d.repetitions}"></label></div>
        <label class="row"><input type="checkbox" name="report" ${d.report ? 'checked' : ''}>Report dell’analista (+1 sessione)</label>
        <p class="muted">Effort ${esc(d.effort)}</p>
      </div>
      <div class="sheet">
        <h2>Clienti sintetici</h2>
        <div class="checks"></div>
        <button type="button" class="btn" id="manageProfiles">${icon('users')}Gestisci profili</button>
      </div>
      <div class="sheet contents">
        <h2>Scenario e materiale</h2>
        <p class="muted">Salvare un file esistente lo aggiorna in tutti gli esperimenti che lo usano. Usa solo testi e immagini privi di credenziali e dati sensibili, perché vengono inviati al provider.</p>
        <div class="editors">
          ${editor('scenarios', 'scenario', 'Scenario', d.scenario, '', 'scenarios/')}
        </div>
        <button type="button" class="btn" id="addVariant">${icon('plus')}Aggiungi variante</button>
      </div>
      <div class="submit"><strong id="planCount" aria-live="polite"></strong>
      <button class="btn" value="preview">Applica al panel</button>
      <button class="btn" value="run">${icon('play')}Verifica e avvia</button>
      <button class="btn primary" id="saveSimulation" value="save">Salva simulazione</button></div>
    </form>`
  const form = $('#form')
  const { name, preset, repetitions, report } = form.elements
  const updating = () => !d.create && name.value === catalog.presets[d.preset].name
  const materials = () => [...form.querySelectorAll('[data-kind=materials]')]
  function refreshPlan() {
    const editors = materials()
    const n = form.querySelectorAll('[name=profiles]:checked').length * editors.length * Number(repetitions.value)
    $('#planCount').textContent = n + (n === 1 ? ' sessione cliente' : ' sessioni cliente') + (report.checked ? ' + 1 analista' : '')
    $('#saveSimulation').disabled = !d.revision
    $('#saveSimulation').textContent = updating() ? 'Aggiorna simulazione' : 'Salva simulazione'
    $('#saveTarget').textContent = updating()
      ? 'Aggiorni ' + d.preset + '. Cambia nome per salvare una copia.'
      : 'Nuovo file in experiments/' + (name.value || 'nome') + '.yaml'
    editors.forEach((el) => { el.querySelector('.remove').hidden = editors.length === 1 })
  }
  function addVariant(key, item = {}) {
    $('.editors').insertAdjacentHTML('beforeend', editor('materials', 'source_' + key,
      'Materiale, variante ' + key, item.source, item.text, 'experiments/' + folder, item.image))
    const el = $('.editors').lastElementChild
    el.dataset.variant = key
    el.querySelector('.text-actions').insertAdjacentHTML('beforeend',
      `<button type="button" class="remove">Rimuovi variante ${esc(key)}</button>`)
    el.querySelector('.remove').onclick = () => {
      if (changed(el.querySelector('textarea')) && !confirm('Rimuovere la variante e perdere il testo non salvato?')) return
      el.remove()
      refreshPlan()
    }
    bindEditor(el, folder)
    return el
  }
  bindEditor($('.editor'), folder)
  Object.entries(d.variants).forEach(([key, item]) => addVariant(key, item))
  if (!d.revision) {
    $('#addVariant').hidden = repetitions.disabled = true
    form.querySelectorAll('.remove').forEach((button) => { button.disabled = true })
  }
  $('#addVariant').onclick = () => {
    const used = materials().map((el) => el.dataset.variant.toUpperCase())
    let i = 1
    while (used.includes('V' + i)) i++
    const key = [...'ABCDEFGHIJKLMNOPQRSTUVWXYZ'].find((letter) => !used.includes(letter)) || 'V' + i
    addVariant(key).querySelector('select').focus()
    refreshPlan()
  }
  profileChecks(d.profiles)
  form.initialState = formState(form)
  form.oninput = refreshPlan
  refreshPlan()
  if (d.create) name.focus()
  $('#manageProfiles').disabled = $('#profiles').disabled
  $('#manageProfiles').onclick = () => $('#profiles').click()
  $('#cancel').onclick = () => leave() && (fromLibrary ? showSimulations() : home())
  preset.onchange = () => {
    const next = preset.value
    preset.value = d.preset
    if (leave()) configure({ ...fromPreset(next), ...(d.create ? { create: true, name: name.value } : {}) }, fromLibrary)
  }
  form.elements.model.required = true
  form.elements.provider.onchange = (e) => {
    form.elements.model.innerHTML =
      '<option value="">Scegli un modello</option>' + options(catalog.models[e.target.value], null)
  }
  form.onsubmit = async (e) => {
    e.preventDefault()
    const fd = new FormData(form)
    const variants = Object.fromEntries(materials().map((el) => {
      const source = el.querySelector('select').value
      const image = el.querySelector('.image-field select')?.value
      return [el.dataset.variant, {
        ...(source ? { source } : { text: el.querySelector('textarea').value }),
        ...(image ? { image } : {}),
      }]
    }))
    const checked = fd.getAll('profiles')
    const input = {
      ...d,
      name: name.value,
      provider: fd.get('provider'),
      model: fd.get('model'),
      scenario: fd.get('scenario'),
      protocol: fd.get('protocol'),
      profiles: [...d.profiles.filter((id) => checked.includes(id)), ...checked.filter((id) => !d.profiles.includes(id))],
      concurrency: Number(fd.get('concurrency')),
      report: fd.has('report'),
      variants,
      repetitions: Number(repetitions.value),
    }
    const saving = e.submitter?.value === 'save'
    if (saving && updating() && !confirm(`Aggiornare experiments/${d.preset}? La riscrittura dello YAML rimuove eventuali commenti. Le esecuzioni passate resteranno invariate.`)) return
    form.inert = true
    let saved
    try {
      if (saving) {
        saved = await api('simulations', { ...input, update: updating() })
        catalog = await api('catalog')
      }
      const next = saved ? fromPreset(saved.preset) : input
      const plan = await api('preview', next)
      if (!form.isConnected) return
      draft = next
      setRun(plan)
      if (saved) showSimulations('Salvata in experiments/' + saved.preset)
      if (e.submitter?.value === 'run') review(plan)
    } catch (err) {
      message(saved ? new Error('Simulazione salvata. Ricarica la pagina per aggiornare il panel.') : err)
      window.scrollTo(0, 0)
    } finally {
      form.inert = false
    }
  }
}
function home() {
  navigate('simulation')
  if (current) showPanel()
}
function setRun(data) {
  current = data
  variant = Object.keys(data.config.variants)[0]
  repetition = 1
  const keys = Object.keys(data.config.variants)
  $('#filters').innerHTML =
    (keys.length > 1 ? field('Variante', 'variant', keys, variant) : '') +
    (data.config.repetitions > 1
      ? field(
          'Rip.',
          'rep',
          Array.from({ length: data.config.repetitions }, (_, i) => i + 1),
          1,
        )
      : '')
  $('#filters').onchange = (e) => {
    if (e.target.name === 'variant') variant = e.target.value
    else repetition = Number(e.target.value)
    showPanel()
  }
  home()
  if (busy()) setTimeout(poll, 700)
}
async function poll() {
  try {
    const next = await api('current')
    if (!next) return message(new Error('Server riavviato. Ricarica la pagina e consulta lo storico.'))
    const before = people.find((p) => p.id === selected)
    const changed =
      current.phase !== next.phase || next.jobs.some((j, i) => j.status !== current.jobs[i]?.status)
    current = next
    message()
    if (changed) {
      showPanel()
      if ($('#analysis').hasAttribute('aria-current')) dashboard()
      if ($('#history').hasAttribute('aria-current') && !busy()) showHistory()
      if ($('#simulations').hasAttribute('aria-current') && !busy()) renderSimulations()
    }
    const after = people.find((p) => p.id === selected)
    if (dialog.open && after && before?.status !== after.status) detail(after)
  } catch (err) {
    message(err)
  }
  if (busy()) setTimeout(poll, 950)
}
function review(plan) {
  const c = plan.config,
    a = c.analysis
  modal(
    'Avvia simulazione',
    `
    <p><b>${esc(c.name)}</b> · ${esc(c.provider)} / ${esc(c.model)} · effort ${esc(c.effort)}</p>
    <p><b>${plan.jobs.length} sessioni cliente</b> · fino a ${c.concurrency} in parallelo<br>
    ${a.enabled ? `+ 1 sessione analista · ${esc(a.provider || c.provider)} / ${esc(a.model || c.model)}` : 'Analisi numerica offline'}</p>
    ${block('Piano verificato offline', plan.jobs.map((j) => [j.customer, j.variant, j.repetition].join('_')).join('\n'))}
    <p>Controlla la quota dell’abbonamento prima di procedere.</p>
    <button class="btn primary" id="confirm">${icon('play')}Conferma avvio</button>`,
  )
  $('#confirm').onclick = async (e) => {
    e.currentTarget.disabled = true
    try {
      setRun(await api('start', { ticket: plan.ticket }))
    } catch (err) {
      message(err)
    }
    dialog.close()
  }
}
$('#simulation').onclick = home
$('#configure').onclick = () => configure(draft)
$('#launch').onclick = async () => {
  if (current.phase !== 'pending') return configure({ ...draft, name: '', create: true })
  try {
    review(await api('preview', draft))
  } catch (err) {
    message(err)
  }
}

const scoreNames = {
  comprehension: 'Comprensione',
  message_interest: 'Interesse per il messaggio',
  product_interest: 'Interesse per il prodotto',
  relevance: 'Rilevanza',
  trust: 'Fiducia',
  propensity_to_explore: 'Propensione ad approfondire',
}
const actions = {
  ignore: 'Ignora',
  save: 'Salva',
  click: 'Clicca',
  search: 'Cerca',
  contact: 'Contatta',
  other: 'Altro',
}
const signalNames = {
  positive_signals: ['Segnali positivi', 'Nessuno'],
  negative_signals: ['Segnali negativi', 'Nessuno'],
  objections: ['Obiezioni', 'Nessuna'],
  customer_feedback: ['Feedback spontaneo', 'Nessuno'],
}
function results(s) {
  const has = (k) => Object.hasOwn(s, k)
  const empty = (text) => `<span class="muted">${text}</span>`
  const row = (label, value) => `<div><dt>${esc(label)}</dt><dd>${value}</dd></div>`
  const list = (rows) => (rows.length ? `<dl class="facts">${rows.join('')}</dl>` : '')
  const value = (v, none = 'Non disponibile') => {
    if (v == null || v === '' || (Array.isArray(v) && !v.length)) return empty(none)
    if (Array.isArray(v)) return `<ul>${v.map((x) => `<li>${value(x)}</li>`).join('')}</ul>`
    if (typeof v === 'boolean') return v ? 'Sì' : 'No'
    return esc(typeof v === 'object' ? JSON.stringify(v) : v)
  }
  const rating = (v) =>
    v == null
      ? empty('Non valutato')
      : `<span class="rating"><span class="ticks" aria-hidden="true">${[1, 2, 3, 4, 5]
          .map((n) => `<i${n <= v ? ' class="on"' : ''}></i>`)
          .join('')}</span>${esc(v)} / 5</span>`
  const scores = Object.keys(scoreNames).filter(has)
  const skipped = s.attention === false && scores.every((k) => s[k] == null)
  // An empty signal says nothing new when the customer never stopped on the message.
  const signals = Object.keys(signalNames).filter((k) => has(k) && !(skipped && !s[k]?.length))
  const known = ['first_reaction', 'attention', 'next_action', ...scores, ...Object.keys(signalNames)]
  const others = Object.keys(s).filter((k) => !known.includes(k))
  return `<section class="results" aria-label="Risultati della simulazione">
    ${has('first_reaction') ? `<h3>Prima reazione</h3><p class="quote">${value(s.first_reaction)}</p>` : ''}
    ${list([
      ...(has('attention') ? [row('Attenzione: si è fermato/a', value(s.attention))] : []),
      ...(has('next_action')
        ? [row('Azione successiva', value(Object.hasOwn(actions, s.next_action) ? actions[s.next_action] : s.next_action))]
        : []),
    ])}
    ${
      skipped
        ? '<p class="muted">Non si è fermato/a sul messaggio, quindi non ci sono valutazioni.</p>'
        : scores.length
          ? `<h3>Valutazioni</h3>${list(scores.map((k) => row(scoreNames[k], rating(s[k]))))}`
          : ''
    }
    ${signals.length ? `<h3>Segnali e feedback</h3>${list(signals.map((k) => row(signalNames[k][0], value(s[k], signalNames[k][1]))))}` : ''}
    ${others.length ? `<h3>Altri dati</h3>${list(others.map((k) => row(pretty(k), value(s[k]))))}` : ''}
  </section>`
}
function reaction(p, compact = false) {
  const s = p.structured
  if (p.status !== 'completed' || !s) return ''
  let kind, label
  if (s.next_action === 'ignore') {
    kind = 'ignored'
    label = 'Ignorato'
  } else if (s.positive_signals?.length && !s.negative_signals?.length) {
    kind = 'positive'
    label = 'Positiva'
  } else if (s.negative_signals?.length && !s.positive_signals?.length) {
    kind = 'negative'
    label = 'Negativa'
  } else if (s.next_action || s.positive_signals?.length) {
    kind = 'mixed'
    label = 'Interlocutoria'
  } else return ''
  return `<span class="reaction ${kind} ${compact ? 'mini' : ''}" title="Reazione · ${label}">${label}</span>`
}
function summary(m) {
  const a = m.attention
  const scores = Object.entries(m.scores)
  const values = Object.entries(m.next_action)
  return `<div class="pair">
    <article class="sheet"><h2>Valutazioni medie</h2>
      ${scores
        .map(
          ([
            k,
            v,
          ]) => `<div class="score"><span>${esc(scoreNames[k] || pretty(k))}<small>n = ${esc(v.n)}</small></span>
        <progress max="5" value="${Number(v.mean) || 0}"></progress><b>${v.mean == null ? '—' : Number(v.mean).toLocaleString('it-IT', { maximumFractionDigits: 2 }) + ' / 5'}</b></div>`,
        )
        .join('')}
    </article>
    <article class="sheet"><h2>Attenzione iniziale</h2>
      <div class="stat">${a.rate == null ? '—' : (100 * a.rate).toLocaleString('it-IT', { maximumFractionDigits: 1 }) + '%'}</div>
      <p>${a.n ? `Attenzione registrata in ${esc(a.yes)} risposte su ${esc(a.n)}.` : 'Nessuna valutazione disponibile.'}</p>
      <h2>Azioni successive</h2>
      ${values.map(([k, n]) => `<div class="score"><span>${esc(actions[k] || k)}</span><progress max="${Number(m.completed)}" value="${Number(n)}"></progress><b>${esc(n)}</b></div>`).join('') || '<p>Nessuna azione registrata.</p>'}
      <p class="muted">${esc(m.completed)} risposte completate · ${esc(m.failed)} errori</p>
    </article></div>`
}
const disclaimer =
  'Risultati sintetici. Le percentuali descrivono soltanto le simulazioni eseguite e non misurano il mercato.'
// Read the prompt saved with each response. The source files can change after a run.
const inputs = (job) =>
  job.prompt?.match(/^Scenario\n([\s\S]*?)\nProtocollo\n[\s\S]*?\nMateriale\n([\s\S]*)$/)?.slice(1) || []
function context({ config, jobs }) {
  const variants = new Map(jobs.map((j) => [j.variant, j]))
  const item = (title, note, text, image = '') => `<div><h2>${title}</h2><small>${esc(note)}</small>
    <pre tabindex="0" role="region" aria-label="${title}, ${esc(note)}">${esc(text ?? 'Testo non disponibile.')}</pre>${image}</div>`
  return `<div class="sheet context"><div class="editors">
    ${item('Scenario', pretty(config.scenario), inputs(jobs[0])[0])}
    ${[...variants].map(([k, j]) => item('Materiale', 'Variante ' + k, inputs(j)[1], attachment(j))).join('')}
  </div></div>`
}
function dashboard(filter = '') {
  if (!current) return showHistory()
  navigate('analysis')
  const m = current.metrics,
    c = current.config
  const title = `<div class="heading"><div><h1>Analisi · ${esc(pretty(c.name))}</h1>
    <p class="muted">${disclaimer}</p></div><button class="btn" id="browse">${icon('history')}Storico</button></div>${context(current)}`
  if (!m) {
    $('#page').innerHTML =
      title +
      `<div class="sheet"><h2>${esc(current.analysis || 'Nessuna simulazione avviata')}</h2>
      <p>${esc(current.error || 'Le metriche saranno disponibili alla fine del panel. Puoi consultare le simulazioni precedenti nello storico.')}</p></div>`
    $('#browse').onclick = showHistory
    return
  }
  const metrics = filter ? m.by_variant[filter] : m
  const keys = Object.keys(m.by_variant || {})
  const jobs = current.jobs.filter((j) => !filter || j.variant === filter)
  const signals = [
    ['objections', 'Obiezioni'],
    ['positive_signals', 'Segnali positivi'],
    ['negative_signals', 'Segnali negativi'],
    ['customer_feedback', 'Feedback'],
  ]
  const notes = signals
    .map(([k, label]) => {
      const lines = jobs.flatMap((j) =>
        [j.structured?.[k]]
          .flat()
          .filter(Boolean)
          .map((s) => `${j.customer} · ${j.variant} · ${j.repetition} — ${s}`),
      )
      return lines.length ? block(label, lines.join('\n\n')) : ''
    })
    .join('')
  const reports = Object.entries(current.reports || {})
  $('#page').innerHTML =
    title +
    `
    <div class="row summaryline"><b>${c.profiles.length} clienti sintetici</b><span class="identifier">${esc(c.model)}</span><span>${esc(current.analysis)}</span>
      ${keys.length > 1 ? `<select id="group" aria-label="Variante"><option value="">Tutte le varianti</option>${options(keys, filter)}</select>` : ''}</div>
    ${current.phase === 'incomplete' ? '<p class="error">Archivio parziale. Le metriche includono solo le risposte salvate.</p>' : ''}
    ${summary(metrics)}
    <div class="sheet section"><h2>Risposte individuali</h2>
      <div>${jobs
        .map(
          (
            j,
            i,
          ) => `<button class="answer" data-row="${i}"><strong>${dot(j.status)} ${esc(participant(j).name)}<small>Variante ${esc(j.variant)} · Rip. ${esc(j.repetition)}</small></strong>
        <span>${esc(j.error || j.structured?.first_reaction || states[j.status])}</span>${reaction(j)}</button>`,
        )
        .join('')}</div>
    </div>
    ${notes ? `<div class="sheet section"><h2>Segnali dai clienti</h2>${notes}</div>` : ''}
    <div class="sheet section"><h2>Analisi qualitativa del panel completo</h2>
      ${reports
        .map(
          ([file, text], i) => `<details ${i ? '' : 'open'}><summary>${esc('Report originale · ' + file)}</summary>
        <div class="row copy"><button class="btn">Copia report</button><small role="status"></small></div><pre>${esc(text)}</pre></details>`,
        )
        .join('') || '<p>Nessun report disponibile per questa esecuzione.</p>'}
    </div>`
  $('#browse').onclick = showHistory
  if ($('#group')) $('#group').onchange = (e) => dashboard(e.target.value)
  document.querySelectorAll('.copy').forEach((el, i) => {
    const [button, status] = el.children
    button.onclick = async () => {
      status.textContent = ''
      try {
        await navigator.clipboard.writeText(reports[i][1])
        status.textContent = 'Report copiato'
      } catch {
        status.textContent = 'Copia non riuscita. Seleziona il testo e copialo a mano.'
      }
    }
  })
  document.querySelectorAll('.answer').forEach(
    (el, i) =>
      (el.onclick = () => {
        const job = jobs[i]
        detail(participant(job))
      }),
  )
}
async function showHistory() {
  navigate('history')
  $('#page').innerHTML = '<div class="heading"><h1>Storico</h1></div>'
  try {
    const rows = await api('history')
    if (!$('#history').hasAttribute('aria-current')) return
    $('#page').insertAdjacentHTML(
      'beforeend',
      `<div class="sheet">
      <p class="muted">${busy() ? 'Attendi la fine del panel per aprire un’altra simulazione.' : disclaimer}</p>
      ${
        rows.length
          ? rows
              .map(
                (r) => `<button class="run" ${busy() ? 'disabled' : ''}>
        <span>${esc(pretty(r.name))}<small class="identifier">${esc(r.directory)}</small></span>
        <span><span class="identifier">${esc(r.model)}</span><small>${new Date(r.modified * 1000).toLocaleString('it-IT')}</small></span>
        <span>${r.report ? 'Con report' : ''}</span>${icon('chart')}</button>`,
              )
              .join('')
          : '<p>Ancora nessun risultato salvato.</p>'
      }</div>`,
    )
    document.querySelectorAll('.run').forEach(
      (el, i) =>
        (el.onclick = async () => {
          try {
            const run = await api('history/' + encodeURIComponent(rows[i].directory))
            setRun(run)
            dashboard()
          } catch (err) {
            message(err)
          }
        }),
    )
  } catch (err) {
    message(err)
  }
}
$('#results').onclick = $('#analysis').onclick = () => dashboard()
$('#history').onclick = showHistory
$('#help').onclick = () =>
  modal(
    'Guida a Simula',
    `<p>In <b>Configura</b> scegli un file YAML di partenza e i clienti. Puoi modificare i testi di scenario e materiale, creare nuovi file o caricare un’immagine PNG o JPEG per ogni variante. Applica il piano per vedere il panel senza consumare quota. Solo la conferma di avvio apre le sessioni.</p>
  <p>In <b>Profili</b> puoi creare, modificare o duplicare un cliente. In <b>Configura</b> scegli chi partecipa. I profili salvati restano disponibili per le simulazioni successive.</p>
  <p>Il punto vicino al nome indica lo stato tecnico. L’etichetta aggiuntiva riassume la reazione. Un cliente può prestare attenzione e poi ignorare il messaggio.</p>
  <p>Per le azioni diverse da <b>ignore</b>, il colore segue i segnali positivi o negativi. Segnali misti o assenti con un’azione registrata indicano una reazione interlocutoria.</p>
  <p>In <b>Simulazioni</b> puoi aprire, modificare o duplicare una configurazione. Salva prima i materiali, poi la simulazione. Cambia nome per salvare una copia.</p>
  <p>In <b>Storico</b> seleziona un’esecuzione per leggerne l’analisi. Torna a <b>Panel</b> per vederla sulla mappa.</p>
  <p class="muted">${disclaimer}</p>`,
  )
init().catch(message)
