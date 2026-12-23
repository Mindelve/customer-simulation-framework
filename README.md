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

### Provider e abbonamenti

- Codex usa `codex` nel PATH, login ChatGPT e `gpt-6-luna` con effort `low` nelle demo. Per cambiare modello usa `--model gpt-6.2-sol` oppure modifica lo YAML. Verifica prima il catalogo con `codex debug models`.
- Claude usa `claude` nel PATH oppure il percorso completo in `CLAUDE_EXE`. Sul PC di collaudo è disponibile nella cartella dell'estensione VS Code. Per una prova reale scegli esplicitamente `--provider claude --model claude-haiku-5-5` o `--provider claude --model claude-sonnet-5-6`.

```powershell
# Solo se la CLI è quella dell'estensione Windows collaudata
$env:CLAUDE_EXE = "$HOME\.vscode\extensions\anthropic.claude-code-2.1.357-win32-x64\resources\native-binary\claude.exe"
& $env:CLAUDE_EXE auth status
& $sim run experiments/demo/single.yaml --provider claude --model claude-haiku-5-5 --dry-run
```

Il programma controlla il login, esclude le variabili delle chiavi API e non richiede fallback. Usa solo CLI e account di fiducia. Il consumo e le eventuali opzioni di spesa aggiuntiva sono gestiti dal provider. Non inserire credenziali o dati sensibili nei materiali, che sono inviati al provider e salvati in chiaro nei risultati locali.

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

**Limiti.** Directory temporanee separate, strumenti ridotti, nessun resume e prove con identificativi distinti riducono la contaminazione. Non dimostrano un isolamento assoluto del filesystem. Il solo read-only non blocca le letture. Restano le istruzioni di piattaforma e le eventuali regole amministrate. Per ora solo testo, senza UI. Nessun test con immagini, panel Claude completo o analista Claude.

Documentazione consultata per [modalità non interattiva](https://learn.chatgpt.com/docs/non-interactive-mode), [modelli Codex](https://learn.chatgpt.com/docs/models), [istruzioni e autenticazione Codex](https://learn.chatgpt.com/docs/config-file/config-reference), [CLI Claude](https://code.claude.com/docs/en/cli-reference), [modelli Claude](https://platform.claude.com/docs/en/models/overview) e [uso di claude -p con l'abbonamento](https://support.claude.com/en/articles/15036540-use-the-claude-agent-sdk-with-your-claude-plan).
