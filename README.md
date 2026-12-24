# Customer Simulation Framework

Il framework aiuta il team a esplorare come clienti sintetici diversi potrebbero reagire allo stesso messaggio e quali ipotesi verificare con clienti reali.

- [Scopo e principi del framework](AGENTS.md) per chi lo progetta, lo modifica o affida il lavoro a un agente.
- [Guida ai test](GUIDA_TEST.md) per preparare, lanciare e interpretare un [test singolo](GUIDA_TEST.md#1-test-singolo), un [esperimento sul panel](GUIDA_TEST.md#2-esperimento-sul-panel) o un [confronto A/B](GUIDA_TEST.md#3-test-ab).

## Avvio in PowerShell

Dalla radice del repository, con Python 3.11+ e una CLI ufficiale autenticata. Installazione in modalità modificabile per tenere profili, protocolli e prompt accanto al codice.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
$sim = ".\.venv\Scripts\customer-sim.exe"
& $sim run experiments/demo/experiment.yaml --dry-run
```

### Interfaccia web locale

Dopo l'installazione, fai doppio clic su [Avvia Simula.bat](Avvia%20Simula.bat) da Esplora file. Da PowerShell puoi avviare la stessa interfaccia dalla radice del progetto.

```powershell
.\.venv\Scripts\python.exe launch_ui.py
```

Con l'ambiente virtuale attivo puoi usare anche `python launch_ui.py`. Il browser si apre su [Simula](http://127.0.0.1:8765/). Il server ascolta solo su `127.0.0.1`. Usa `--port 8766` se la porta è occupata o `--no-browser` per aprire manualmente l'indirizzo stampato. Non servono dipendenze aggiuntive, build o chiavi API.

Il terminale che avvia Simula mostra con orario l'avvio delle sessioni, il loro esito, l'analisi e i dettagli tecnici degli errori. I dettagli includono il codice di uscita o il timeout quando disponibili. Materiali, risposte e output integrale delle CLI restano fuori dai log.

1. **Panel** apre i sei profili industriali di `experiments/demo/experiment.yaml`. Seleziona un edificio o passa a **Elenco** per leggere il profilo e il prompt composto dal framework.
2. **Simulazioni** elenca le configurazioni YAML valide in `experiments/` e nelle sottocartelle. Cerca per nome, scenario o profilo. **Apri** mostra il piano sul panel. **Modifica**, **Duplica** e **Nuova simulazione** aprono il modulo disponibile anche da **Configura**.
3. **Avvia simulazione** mostra gli identificativi e il consumo previsto. Verifica la quota prima di scegliere **Conferma avvio**. Il server accetta una sola esecuzione alla volta. Il browser aggiorna gli stati via HTTP. Attendi la conclusione prima di interrompere il server con Ctrl+C. Chiudere la scheda lascia il lavoro attivo.
4. **Analisi** riporta in alto lo scenario e il materiale di ogni variante, letti dal prompt salvato con le risposte. Mostra poi medie, basi di calcolo, azioni, risposte e report Markdown se disponibile, con **Copia report** per copiarne il testo negli appunti. Le metriche vengono calcolate offline. Il report facoltativo consuma una sessione aggiuntiva solo se tutte le simulazioni riescono. Un errore del report lascia consultabili i risultati dei clienti.
5. **Storico** apre le esecuzioni salvate, comprese le precedenti prive di `status.json`. Se mancano le metriche, le calcola in memoria. Per vedere sulla mappa i risultati selezionati torna a **Panel**.

### Salvare una simulazione

Scegli lo YAML iniziale, i clienti, lo scenario, il protocollo, il materiale di ogni variante, le ripetizioni, il provider, il modello e la concorrenza. Effort e impostazioni specifiche dell'analista derivano dallo YAML. Il modulo conta le sessioni cliente e segnala quella facoltativa dell'analista. Per contenere la memoria delle anteprime, la UI permette fino a 10.000 sessioni cliente o la dimensione del piano iniziale se maggiore.

- **Applica al panel** verifica il piano offline. Puoi provare un nuovo testo anche senza salvarlo.
- **Salva simulazione** crea `experiments/<nome>.yaml` con i profili selezionati e i riferimenti ai file. Salva prima i testi nuovi. Un nome diverso crea una copia. Puoi usare lo stesso YAML dalla CLI.
- **Aggiorna simulazione** chiede conferma e riscrive lo YAML di partenza, compresa la formattazione e senza i commenti. Se il file è cambiato dopo l'apertura, ricarica la pagina. Con `profiles: all` l'aggiornamento mantiene la selezione dinamica se il panel è invariato. Il materiale deve trovarsi nella cartella dello YAML o nelle sue sottocartelle.

I nuovi scenari vanno in `scenarios/`, i nuovi materiali nella cartella dello YAML di partenza. **Salva modifiche** su un testo aggiorna tutte le configurazioni che lo usano, incluse le copie. Al lancio la UI copia i testi in `material_N.txt` e il runner copia le immagini in `inputs/` nella cartella del risultato e il runner salva le istruzioni e il prompt effettivi in ciascuna risposta. Le esecuzioni passate restano invariate. Mantieni i contenuti privi di dati sensibili. Lo storico e i file del progetto sono locali, le sessioni reali inviano i contenuti al provider selezionato. Non esporre il server in rete.

### Libreria dei profili

In **Profili** cerca per nome, ruolo o ID. Seleziona un nome per leggere il profilo oppure scegli **Modifica** o **Duplica**. **Nuovo profilo** apre un editor Markdown libero con una traccia facoltativa. Il nome e il ruolo facoltativo formano il titolo del file `profiles/<id>.md`. Puoi cambiare l’ID suggerito fino al primo salvataggio. Se Simula era già aperto durante l’aggiornamento, riavvia il server e ricarica la pagina.

Puoi aprire **Gestisci profili** da **Configura** e tornare alla bozza con **Torna alla configurazione**. I nuovi clienti restano da selezionare nel modulo aperto. Quando carichi una configurazione con `profiles: all`, il panel include tutti i profili disponibili. Modificare un profilo aggiorna le simulazioni future che lo utilizzano.

Nel dettaglio delle risposte, Simula ricava il profilo usato dalle istruzioni salvate e mostra anche la versione in libreria se diversa. Se le istruzioni comuni sono cambiate e non è possibile separare il profilo con certezza, consulta **Istruzioni originali**.

### Provider e abbonamenti

- Codex cerca `codex` nel PATH e, su Windows, anche nell'estensione Codex nella cartella standard di VS Code. Se `CODEX_HOME` e `HOME` non sono configurati su Windows, usa la cartella `%USERPROFILE%\.codex` già esistente. Le demo usano login ChatGPT, `gpt-6-luna` ed effort `low`. Per cambiare modello usa `--model gpt-6.2-sol` oppure modifica lo YAML. Verifica prima il catalogo con `codex debug models`.
- Claude cerca il percorso esplicito in `CLAUDE_EXE` e poi la CLI nel PATH. Su Windows cerca anche l'eseguibile dell'estensione Claude Code nella cartella standard di VS Code. Per le installazioni in altre cartelle imposta `CLAUDE_EXE`. Per una prova reale scegli esplicitamente `--provider claude --model claude-haiku-5-5` o `--provider claude --model claude-sonnet-5-6`.

```powershell
& $sim run experiments/demo/single.yaml --provider claude --model claude-haiku-5-5 --dry-run
```

Simula avvia la CLI selezionata e controlla che il login con abbonamento sia attivo. Esclude le variabili delle chiavi API e mantiene provider e modello dichiarati. Usa solo CLI e account di fiducia. Il consumo e le eventuali opzioni di spesa aggiuntiva sono gestiti dal provider. Non inserire credenziali o dati sensibili nei materiali, che sono inviati al provider e salvati in chiaro nei risultati locali.

Il 24 dicembre 2026, i dry-run di `demo/single.yaml` hanno pianificato `marco_rinaldi_A_1` per entrambi i provider. Sullo stesso PC Windows, una sessione cliente per provider è stata completata dal server locale con i login esistenti, senza impostare `CLAUDE_EXE` o `CODEX_HOME`. Il controllo del login è riuscito per entrambe le CLI con il PATH di sistema e utente, che su quel PC non conteneva gli eseguibili. Con quel PATH è riuscita anche una sessione Codex tramite la CLI del framework. Il rilevamento delle estensioni copre la cartella standard di VS Code su Windows.

## Risultati

Ogni run crea `results/<nome>_<data_ora_microsecondi>/`, esclusa da Git. Contiene configurazione effettiva, schema, `status.json` e una risposta JSON per lavoro in `responses/`. Ogni risposta conserva le istruzioni e il messaggio effettivi, i riferimenti al cliente e alla variante, ripetizione, modello, tempi, stato, eventuale errore, testo originale e oggetto validato. Un formato non valido mantiene il testo ricevuto. Un errore di processo può non produrre alcun testo.

Gli stati sono `pending`, `running`, `completed`, `failed`. Il timeout di ciascuna simulazione è 120 secondi. Ctrl+C ferma i nuovi avvii e attende la chiusura dei processi già partiti. Nessun recupero automatico dopo un arresto forzato.

`analysis/metrics.json` contiene aggregati complessivi e per variante. Ogni ripetizione conta come osservazione. L'attenzione è una frazione tra 0 e 1. Le medie 1–5 riportano la propria base `n` ed escludono valori nulli e lavori falliti. Quando manca ogni valutazione, la media è `null`. L'azione successiva è distinta dall'attenzione. Accanto a ciascun report Markdown viene salvato il contesto dell'analista in JSON.

## Verifiche del 23 dicembre 2026

Windows, Python 3.15.0. Test deterministici senza consumo AI con `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`. Il test manuale `.\.venv\Scripts\python.exe -m tests.check_roles` consuma due sessioni Codex reali.

| Step | Riscontro |
| --- | --- |
| 0 | codex-cli 0.180.0-alpha.5.1, login ChatGPT verificato. Il catalogo elenca gpt-6-luna e gpt-6.2-sol. Non elenca Luna 6.1 o 6.2. Sol non eseguito. |
| 1 | Terminale e poi subprocess Python hanno restituito OK in due thread distinti. Uscita 0, eventi JSONL da thread.started a turn.completed, risposta finale separata con -o. Avvisi su stderr anche in caso di successo. |
| 2 | Stessa domanda e due file di istruzioni diversi hanno dato Ada DALIA-73 e Ugo CARTA-21. `model_instructions_file` sostituisce le istruzioni di base di Codex. L'opzione -c è deprecata in questa versione, ma funziona. |
| 3 | Ada ha riconosciuto il problema dei turni ed è passata oltre. Un thread separato non ha riferito il codice del libraio né il valore casuale in un file esterno indicato per percorso. |
| 4 | `--output-schema` ha prodotto JSON conforme, con ignore e punteggi nulli. Salvataggio e rilettura verificati. |
| 5 | Cinque thread Luna distinti con istruzioni individuali e identico messaggio, massimo due attivi misurati dagli orari. Cinque risposte valide. |
| 6 | Stati, timeout, annullamento prima dell'avvio e risposte malformate verificati offline. Progresso e status.json verificati anche nella prova reale Claude. Il panel iniziale precede status.json. |
| 7 | Sui cinque file reali, 2/5 attenti, 5/5 ignore, comprensione 4,5/5 su due valutazioni. |
| 8 | Un analista Luna separato ha citato i profili e distinto osservazioni e ipotesi. Hash delle cinque risposte invariati. |
| 9 | Dieci profili, 20 lavori A/B o 40 con due ripetizioni verificati offline. Nessuna esecuzione AI del panel esteso. |
| 10 | Claude Code 2.1.357 con login claude.ai Pro. Haiku 5.5 ha letto il ruolo e completato la simulazione di Ada. Sonnet 5.6 ha restituito un ruolo diverso e null per codice precedente e file esterno. Verificati ID sessione e modelUsage. |

Prima richiesta eseguita in una directory temporanea vuota

```powershell
'Rispondi solo OK' | codex exec --model gpt-6-luna --effort low --ephemeral --ignore-user-config --no-read-memories --no-subagents --web-search disabled --sandbox read-only --skip-git-repo-check --disable shell_tool --disable apps --disable plugins --disable hooks -c forced_login_method=chatgpt -c project_doc_max_bytes=0 --json -o final.txt -
```

Per le simulazioni [codex.py](customer_simulation/codex.py) aggiunge `-c model_instructions_file=<percorso assoluto in TOML>` e `--output-schema schema.json`. [claude.py](customer_simulation/claude.py) usa `-p --system-prompt-file`, `--json-schema`, `--output-format json`, strumenti vuoti e persistenza disattivata. Il campo `result` contiene il testo originale del JSON.

**Verifiche web.** In Chrome sono stati controllati l'avvio automatico, il dettaglio di Ada, la configurazione, il progresso, lo storico e un report esistente. Le prove reali con Codex `gpt-6-luna`, effort `low`, hanno completato una sessione singola via API locale e cinque dal browser, con concorrenza 2 e analista disattivato. Nel panel due profili su cinque hanno prestato attenzione e tutti hanno scelto `ignore`. Sono dati sintetici. Il confronto A/B con 20 lavori è stato verificato solo in anteprima. I test offline coprono anche errori, avvio duplicato, limiti HTTP, salvataggio dei materiali, report con provider simulato e lettura dello storico.

**Immagini, 24 dicembre 2026.** Il runner legge l'immagine durante la pianificazione, la salva in `inputs/` con l'hash SHA-256 come nome e registra il riferimento in `attachment` nella risposta. Codex la riceve con `--image` e un nome neutro, Claude in base64 con `--input-format stream-json`. Il nome originale del file resta fuori dalla sessione. L'analista riceve le stesse immagini. Con un banner JPEG, `gpt-6-luna` e `claude-haiku-5-5` ne hanno trascritto correttamente i testi, una sessione ciascuno. Altre due sessioni, una per provider con Marco Rinaldi e lo schema pubblicitario, hanno prodotto risposte valide. Quella Codex è partita dal browser. Il report dell'analista con immagini è verificato solo offline.

**Limiti.** Directory temporanee separate, strumenti ridotti, nessun resume e prove con identificativi distinti riducono la contaminazione. Non dimostrano un isolamento assoluto del filesystem. Il solo read-only non blocca le letture. Restano le istruzioni di piattaforma e le eventuali regole amministrate. Materiali testuali e immagini PNG o JPEG, al massimo un testo e un'immagine per variante. Nessun panel Claude completo o analista Claude. Nessun report dell'analista con immagini eseguito sul provider.

Documentazione consultata per [modalità non interattiva](https://learn.chatgpt.com/docs/non-interactive-mode), [modelli Codex](https://learn.chatgpt.com/docs/models), [istruzioni e autenticazione Codex](https://learn.chatgpt.com/docs/config-file/config-reference), [CLI Claude](https://code.claude.com/docs/en/cli-reference), [modelli Claude](https://platform.claude.com/docs/en/models/overview) e [uso di claude -p con l'abbonamento](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan).
