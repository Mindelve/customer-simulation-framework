const profileOutline = `### Dati anagrafici e professionali


### Personalità e valori


### Abitudini e comportamento


### Motivazioni e timori

`

const normalizeName = (s) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
const suggestId = (s) => normalizeName(s).replace(/[^a-z0-9]+/g, '_').slice(0, 80).replace(/^_|_$/g, '')

function showProfiles() {
  navigate('profiles')
  $('#library').innerHTML = `
    <div class="heading">
      <div class="row"><h1>Profili</h1><span class="badge" id="profileCount" aria-live="polite"></span></div>
      <div class="row">
        ${$('#form') ? '<button class="btn" id="backToConfig">Torna alla configurazione</button>' : ''}
        <button class="btn primary" id="newProfile">${icon('plus')}Nuovo profilo</button>
      </div>
    </div>
    <div class="sheet directory">
      <div class="toolbar">
        <label class="profile-search">${icon('search')}<input type="search" id="profileSearch"
          aria-label="Cerca per nome, ruolo o ID" placeholder="Cerca per nome, ruolo o ID"></label>
        <span role="status" id="profileNote"></span>
      </div>
      <div id="profileRows"></div>
    </div>`
  if ($('#backToConfig')) $('#backToConfig').onclick = () => navigate('configure')
  $('#newProfile').onclick = () => editProfile()
  $('#profileSearch').oninput = () => renderProfiles()
  renderProfiles()
}
$('#profiles').onclick = showProfiles

function renderProfiles(note = '') {
  const search = normalizeName($('#profileSearch').value.trim())
  const rows = Object.keys(catalog.profiles)
    .map((id) => profile(id))
    .filter((p) => normalizeName([p.name, p.role, p.id].join(' ')).includes(search))
    .sort((a, b) => a.name.localeCompare(b.name, 'it'))
  $('#profileCount').textContent = rows.length + (rows.length === 1 ? ' cliente sintetico' : ' clienti sintetici')
  $('#profileNote').textContent = note
  const list = $('#profileRows')
  list.innerHTML = rows.map((p) => `
    <div class="profile-row">
      <button class="open-profile" aria-label="Visualizza ${esc(p.name)}">
        <span class="model ${p.image > 2 ? 'lower' : ''}" style="background-position:${(p.image % 3) * 50}% ${p.image > 2 ? 100 : 0}%"></span>
        <span>${esc(p.name)}<small class="identifier">${esc(p.id)}</small></span>
        <span class="profile-role">${esc(p.role)}</span>
      </button>
      <button class="edit-profile" aria-label="Modifica ${esc(p.name)}" title="Modifica">${icon('edit')}<span>Modifica</span></button>
      <button class="duplicate-profile" aria-label="Duplica ${esc(p.name)}" title="Duplica">${icon('duplicate')}<span>Duplica</span></button>
    </div>`).join('') || '<p class="muted">Nessun profilo trovato. Prova un altro nome o ruolo.</p>'
  list.querySelectorAll('.profile-row').forEach((row, i) => {
    const p = rows[i]
    row.querySelector('.open-profile').onclick = () => {
      modal(p.name, `<p class="muted">${esc(p.role)} · ID <code>${esc(p.id)}</code></p>
        <div class="row"><button id="editProfile" class="btn">${icon('edit')}Modifica</button>
        <button id="duplicateProfile" class="btn">${icon('duplicate')}Duplica</button></div>
        <pre>${esc(p.body)}</pre>`, true)
      $('#editProfile').onclick = () => editProfile(p)
      $('#duplicateProfile').onclick = () => editProfile(p, true)
    }
    row.querySelector('.edit-profile').onclick = () => editProfile(p)
    row.querySelector('.duplicate-profile').onclick = () => editProfile(p, true)
  })
}

function editProfile(p, duplicate = false) {
  const editing = p && !duplicate
  const name = duplicate ? `Copia di ${p.name}` : p?.name || ''
  modal(duplicate ? 'Duplica profilo' : editing ? 'Modifica profilo' : 'Nuovo profilo', `
    <form id="profileForm">
      <div class="pair">
        <label>Nome e cognome<input name="fullName" required pattern="[^,]+" title="Scrivi il nome senza virgole" value="${esc(name)}"></label>
        <label>Ruolo<input name="role" value="${esc(p?.role)}"></label>
      </div>
      <label>Identificativo<input name="identifier" class="identifier" required pattern="[a-zA-Z0-9_\\-]+"
        title="Lettere senza accenti, numeri, trattini e underscore" maxlength="80"
        value="${esc(editing ? p.id : suggestId(name))}" ${editing ? 'readonly' : ''}>
        <small>${editing ? 'L’identificativo resta fisso per mantenere i riferimenti negli esperimenti.' : 'Diventa il nome del file in profiles/ e resta fisso dopo il salvataggio.'}</small>
      </label>
      <div>
        <div class="outline-row"><label for="profileBody">Descrizione in Markdown</label>
          <button type="button" id="outline">Inserisci traccia</button></div>
        <textarea id="profileBody" required placeholder="Descrivi il contesto, la personalità e le abitudini. Lascia aperta la reazione al messaggio.">
${esc(p?.body)}</textarea>
      </div>
      <small>${editing ? 'Le modifiche valgono per le prossime simulazioni. ' : ''}Il profilo viene inviato al provider durante la simulazione. Evita dati sensibili e credenziali.</small>
      <div role="alert" hidden class="error"></div>
      <div class="submit"><button type="button" class="btn" id="cancelProfile">Annulla</button>
        <button class="btn primary" type="submit">${editing ? 'Salva modifiche' : 'Salva profilo'}</button></div>
    </form>`, true)
  const form = $('#profileForm')
  const { fullName, identifier, role } = form.elements
  const body = $('#profileBody')
  const save = form.querySelector('[type=submit]')
  const error = form.querySelector('[role=alert]')
  const dirty = () => [fullName, identifier, role, body].some(changed)
  let autoId = !editing
  identifier.oninput = () => { autoId = !identifier.value }
  fullName.oninput = () => {
    if (autoId) identifier.value = suggestId(fullName.value)
  }
  function refresh() {
    $('#outline').hidden = !!body.value
    fullName.setCustomValidity(fullName.value.trim() ? '' : 'Inserisci un nome.')
    body.setCustomValidity(body.value.trim() && body.value !== profileOutline ? '' : 'Descrivi il cliente prima di salvare.')
    save.disabled = editing && !dirty()
    error.hidden = true
  }
  form.oninput = refresh
  $('#outline').onclick = () => {
    body.value = profileOutline
    refresh()
    body.focus()
    body.setSelectionRange(body.value.indexOf('\n') + 1, body.value.indexOf('\n') + 1)
  }
  $('#cancelProfile').onclick = () => dialog.requestClose()
  dialog.oncancel = (e) => {
    if (form.inert || (dirty() && !confirm('Vuoi uscire senza salvare il profilo?'))) e.preventDefault()
  }
  refresh()
  fullName.focus()
  form.onsubmit = async (e) => {
    e.preventDefault()
    const id = editing ? p.id : identifier.value
    const title = fullName.value.trim() + (role.value.trim() ? ', ' + role.value.trim() : '')
    const text = `# ${title}\n\n${body.value}`
    form.inert = true
    try {
      await api('save', { kind: 'profiles', name: id, text, previous: editing ? p.text : null })
    } catch (err) {
      form.inert = false
      error.textContent = err instanceof TypeError ? 'Server non raggiungibile. Verifica il file prima di riprovare.' : err.message
      error.hidden = false
      error.scrollIntoView({ block: 'nearest' })
      return
    }
    catalog.profiles = { ...catalog.profiles, [id]: text }
    try {
      // Reload presets that expand "profiles: all", keeping the open selection unchanged.
      if (!editing) {
        const updated = await api('catalog')
        catalog.profiles = updated.profiles
        catalog.presets = updated.presets
        catalog.revisions = updated.revisions
      }
      if (current?.phase === 'pending' && draft.profiles.includes(id)) current = await api('preview', draft)
    } catch {
      message(new Error('Profilo salvato. Ricarica la pagina per aggiornare il catalogo e l’anteprima.'))
    }
    if ($('#form')) profileChecks(new FormData($('#form')).getAll('profiles'))
    dialog.close()
    $('#profileSearch').value = ''
    renderProfiles(`${fullName.value.trim()} · Profilo salvato`)
  }
}
