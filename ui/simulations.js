function showSimulations(note = '') {
  navigate('simulations')
  $('#page').innerHTML = `
    <div id="simulationLibrary">
      <div class="heading">
        <div>
          <div class="row"><h1>Simulazioni</h1><span class="badge" id="simulationCount" aria-live="polite"></span></div>
          <p>Apri una configurazione sul panel per verificarla offline. Trovi le esecuzioni in Storico.</p>
        </div>
        <button class="btn primary" id="newSimulation">${icon('plus')}Nuova simulazione</button>
      </div>
      <div class="sheet directory">
        <div class="toolbar">
          <label class="profile-search">${icon('search')}<input type="search" id="simulationSearch"
            aria-label="Cerca per nome, scenario o profilo" placeholder="Cerca per nome, scenario o profilo"></label>
          <span id="simulationNote" role="status"></span>
        </div>
        <div id="simulationRows"></div>
      </div>
    </div>`
  $('#newSimulation').onclick = () => configure({ ...fromPreset(catalog.default), name: '', create: true }, true)
  $('#simulationSearch').oninput = renderSimulations
  renderSimulations()
  if (note) $('#simulationNote').textContent = note
}
$('#simulations').onclick = () => showSimulations()

function renderSimulations() {
  const search = normalizeName($('#simulationSearch').value.trim())
  const rows = Object.entries(catalog.presets)
    .filter(([key, c]) => normalizeName([
      key, c.name, pretty(c.name), c.scenario, pretty(c.scenario), c.model, c.protocol,
      ...Object.values(c.variants), ...c.profiles, ...c.profiles.map((id) => profile(id).name),
    ].join(' ')).includes(search))
    .sort(([, a], [, b]) => a.name.localeCompare(b.name, 'it'))
  $('#simulationCount').textContent = rows.length
  $('#simulationNote').textContent = busy() ? 'Attendi la fine del panel per aprire un’altra simulazione.' : ''
  $('#newSimulation').disabled = busy()
  const list = $('#simulationRows')
  list.innerHTML = rows.map(([key, c]) => {
    const n = c.profiles.length, v = Object.keys(c.variants).length, total = n * v * c.repetitions
    const name = esc(pretty(c.name))
    return `<div class="profile-row simulation-row">
      <div><strong>${name}</strong><small class="identifier">${esc(key)}</small></div>
      <div>${esc(pretty(c.scenario))}<small class="identifier">${esc(c.model)}</small></div>
      <div><strong>${total} ${total === 1 ? 'sessione' : 'sessioni'}${c.analysis?.enabled ? ' + analista' : ''}</strong>
        <small>${n} ${n === 1 ? 'profilo' : 'profili'} × ${v} ${v === 1 ? 'variante' : 'varianti'} × ${c.repetitions} rip.</small></div>
      <div class="row">
        <button class="btn open-simulation" aria-label="Apri ${name} sul panel">Apri</button>
        <button class="edit-profile" aria-label="Modifica ${name}" title="Modifica">${icon('edit')}<span>Modifica</span></button>
        <button class="duplicate-profile" aria-label="Duplica ${name}" title="Duplica">${icon('duplicate')}<span>Duplica</span></button>
      </div>
    </div>`
  }).join('') || '<p class="muted">Nessuna simulazione trovata. Prova un altro nome o scenario.</p>'
  list.querySelectorAll('.simulation-row').forEach((row, i) => {
    const d = fromPreset(rows[i][0])
    row.querySelectorAll('button').forEach((button) => { button.disabled = busy() })
    row.querySelector('.open-simulation').onclick = async () => {
      try {
        const plan = await api('preview', d)
        if (!row.isConnected || !$('#simulations').hasAttribute('aria-current')) return
        draft = d
        setRun(plan)
      } catch (err) {
        message(err)
      }
    }
    row.querySelector('.edit-profile').onclick = () => configure(d, true)
    row.querySelector('.duplicate-profile').onclick = () =>
      configure({ ...d, name: d.name.slice(0, 74) + '_copia', create: true }, true)
  })
}
