# Come preparare, lanciare e leggere un test

Scegli una domanda prima di scrivere il materiale. Tienila nei tuoi appunti, fuori dal testo che vedrà il cliente.

| Domanda | Test | Sessioni AI nelle demo |
| --- | --- | ---: |
| Marco Rinaldi capisce cosa offre il post? | [Singolo](#1-test-singolo) | 1 |
| Quali profili si fermano davanti allo stesso post? | [Esperimento sul panel](#2-esperimento-sul-panel) | 6 |
| Cambia la reazione se apro con il beneficio invece che con il problema? | [A/B](#3-test-ab) | 12 |

## Preparazione

### Dal browser

Avvia `.\.venv\Scripts\python.exe launch_ui.py` dalla radice del progetto dopo l'[installazione](README.md#avvio-in-powershell). In **Configura** scegli `demo/single.yaml`, `demo/experiment.yaml` o `demo/ab.yaml`. Con **Applica al panel** puoi esaminare i profili e il materiale offline. **Avvia simulazione** mostra il piano verificato e il conteggio delle sessioni prima della conferma. Per una prova reale controlla login e quota. Le istruzioni nelle sezioni successive valgono anche per la scelta del test e l'interpretazione dei risultati.

Per preparare una prova riutilizzabile senza cambiare la demo, apri **Simulazioni → Nuova simulazione** oppure scegli **Duplica** accanto a una configurazione. Per esempio, parti da `demo/single.yaml`, dai alla prova il nome `turni_dicembre` e scegli **Aggiungi variante**. Seleziona un secondo materiale e imposta due ripetizioni. Con un profilo e due varianti vedrai quattro sessioni cliente.

Salva gli eventuali nuovi testi con **Crea file**, poi scegli **Salva simulazione**. Troverai `experiments/turni_dicembre.yaml` nella lista. Seleziona **Apri** per controllare il panel, oppure **Modifica** e **Aggiorna simulazione** per riscrivere il file dopo la conferma. Le copie condividono i file dei profili, dello scenario e dei materiali. Per variare il testo solo nella copia crea un nuovo file di materiale. **Storico** conserva le esecuzioni precedenti.

Per aggiungere un cliente, apri **Profili → Nuovo profilo** oppure **Gestisci profili** nella configurazione. Compila il nome, l’eventuale ruolo e la descrizione in Markdown. **Inserisci traccia** propone sezioni per dati anagrafici e professionali, personalità, abitudini e motivazioni. Puoi cambiare o eliminare tutti i titoli. Descrivi come la persona decide e cosa fa di solito, lasciando aperta la reazione al materiale. Evita credenziali, dati sensibili e ipotesi del team.

Controlla l’ID prima di salvare. Per creare un cliente simile scegli **Duplica**, aggiorna anche i riferimenti nella descrizione e salva con un ID diverso. Con **Torna alla configurazione** ritrovi la bozza. Spunta i nuovi clienti che vuoi includere e verifica il numero di sessioni con **Applica al panel**. Lo YAML resta invariato.

Simula avvia la CLI del provider alla conferma. Su Windows può trovare Codex e Claude Code anche nella cartella standard delle estensioni di VS Code. Per configurazioni personalizzate vedi [Provider e abbonamenti](README.md#provider-e-abbonamenti).

Nella mappa il punto accanto al nome indica lo stato tecnico. Per il protocollo pubblicitario, `ignore` produce l'etichetta grigia **Ignorato**, anche quando il cliente si è fermato. Per le altre azioni, la UI mostra verde con soli segnali positivi, rosso con soli segnali negativi e giallo per segnali misti o assenti. Queste etichette sono una sintesi visiva. I segnali originali restano leggibili nel dettaglio.

Per A/B scegli la variante sulla mappa. Il contatore mostra le sessioni dell'intero esperimento. In **Analisi** puoi filtrare le metriche per variante e aprire le risposte individuali. Il report qualitativo riguarda sempre l'intero panel. Per confrontare esecuzioni diverse usa **Storico**.

### Da PowerShell

Apri PowerShell nella radice del progetto. Se manca `.venv`, segui prima l'[installazione nel README](README.md#avvio-in-powershell). A ogni nuova apertura di PowerShell imposta il percorso del programma.

```powershell
$sim = ".\.venv\Scripts\customer-sim.exe"
```

Le demo usano Codex con `gpt-6-luna`, effort `low` e analista automatico disattivato. Per le esecuzioni reali verifica con `codex login status` che il login sia ChatGPT. Per Claude o altri modelli vedi [Provider e abbonamenti](README.md#provider-e-abbonamenti).

**Prima del lancio**, usa sempre il blocco con `--dry-run`. Controlla file, schema, modello configurato e lista dei lavori senza avviare sessioni AI. L'accesso effettivo al modello si verifica solo con il lancio reale.

Il consumo previsto in sessioni cliente è **profili × varianti × ripetizioni**. La concorrenza cambia quante sessioni partono insieme. Prima di procedere controlla il totale e la quota disponibile.

### Usare un testo proprio

Per provare gli esempi così come sono, passa direttamente al tipo di test scelto. Per un nuovo esperimento, copia una volta la cartella demo con un nome libero.

```powershell
Copy-Item -LiteralPath experiments/demo -Destination experiments/turni_dicembre -Recurse
```

1. Nella copia, sostituisci il contenuto di `variant_a.md` con il testo esatto che vedrebbe il cliente. Per un A/B prepara anche `variant_b.md`. Usa file UTF-8 `.md` o `.txt` nella cartella dell'esperimento. Evita credenziali e dati sensibili.
2. Scegli lo YAML per il tipo di test nella copia. Cambia `name`, per esempio in `turni_dicembre_ab`, e modifica i campi indicati nella sezione corrispondente. I frammenti YAML qui sotto mostrano solo le righe rilevanti. Mantieni le altre impostazioni del file.
3. Usa in entrambi i comandi il percorso della copia, per esempio `experiments/turni_dicembre/ab.yaml` al posto di `experiments/demo/ab.yaml`.

### Usare un'immagine

Una variante può contenere un testo, un'immagine o entrambi, per esempio il testo del post con la sua grafica. Usa file PNG o JPEG fino a 3 MB.

Dal browser, in **Configura** scegli **Carica immagine** nella variante. Il file viene salvato nella cartella dello YAML di partenza. Per usare solo l'immagine seleziona **Nuovo testo o solo immagine** e lascia vuoto il testo. Un'immagine con lo stesso nome e contenuto diverso viene rifiutata. Rinomina il file e riprova.

Nello YAML indica un file oppure una lista con un testo e un'immagine.

```yaml
variants:
  A: post.png
  B: [variant_a.md, post.png]
```

Per isolare l'effetto della grafica mantieni identico il testo e cambia solo l'immagine. Il modello riceve l'intera immagine e può leggere anche dettagli che una persona non noterebbe scorrendo il feed. L'attenzione simulata non misura quindi se la grafica ferma lo scorrimento.

### Aggiungere un cliente o cambiare canale

Per aggiungere un cliente, crea un file Markdown libero in [profiles/](profiles/) sul modello di [marco_rinaldi.md](profiles/marco_rinaldi.md). Descrivi situazione, priorità e abitudini, lasciando aperta la reazione. Il nome del file senza estensione è l'ID. Per gli ID usa lettere ASCII, cifre, trattini o underscore.

Le demo simulano [un passaggio nel feed](scenarios/social_feed.md) con il [protocollo pubblicitario](protocols/advertising.md). Se cambi canale, adatta anche `scenario` e `protocol` nello YAML. Il primo identifica un file in `scenarios/`, il secondo una coppia `.md` e `.json` con lo stesso nome in `protocols/`.

## 1. Test singolo

Usalo per controllare che il cliente incontri il materiale giusto e risponda in modo coerente con la sua situazione. In [single.yaml](experiments/demo/single.yaml) scegli un ID e una variante.

```yaml
profiles: [marco_rinaldi]
variants:
  A: variant_a.md
concurrency: 1
```

**Controllo offline.** Nella demo deve comparire solo `marco_rinaldi_A_1`.

```powershell
& $sim run experiments/demo/single.yaml --dry-run
```

**Lancio reale della demo · 1 sessione**

```powershell
& $sim run experiments/demo/single.yaml
```

Apri `responses/marco_rinaldi_A_1.json` nella cartella indicata dal programma. Verifica `instructions` e `prompt`, poi leggi `structured.first_reaction` e `structured.next_action`. Se Marco scorre oltre, il test può essere riuscito. Controlla che lo stato sia `completed`.

## 2. Esperimento sul panel

Usalo per esporre più clienti allo stesso materiale. In [experiment.yaml](experiments/demo/experiment.yaml) elenca i profili da confrontare. Una lista esplicita mantiene lo stesso panel anche quando si aggiungono nuovi file.

```yaml
profiles: [marco_rinaldi, francesca_moretti, andrea_bellini, roberto_fumagalli, matteo_galli, elena_conti]
variants:
  A: variant_a.md
concurrency: 2
```

**Controllo offline.** Aspettati sei ID diversi, tutti con suffisso `_A_1`.

```powershell
& $sim run experiments/demo/experiment.yaml --dry-run
```

**Lancio reale della demo · 6 sessioni, al massimo 2 insieme**

```powershell
& $sim run experiments/demo/experiment.yaml
```

Verifica che ci siano sei risposte completate. Dopo l'[analisi](#leggere-i-risultati), confronta chi si è fermato con chi avrebbe compiuto un'azione. Un cliente può capire il messaggio e decidere comunque di ignorarlo.

### Panel industriale

La demo riunisce sei profili fittizi del settore industriale italiano. Lo stesso panel è disponibile in [panel_industriale.yaml](experiments/demo/panel_industriale.yaml).

- [Marco Rinaldi](profiles/marco_rinaldi.md)
- [Francesca Moretti](profiles/francesca_moretti.md)
- [Andrea Bellini](profiles/andrea_bellini.md)
- [Roberto Fumagalli](profiles/roberto_fumagalli.md)
- [Matteo Galli](profiles/matteo_galli.md)
- [Elena Conti](profiles/elena_conti.md)

In **Configura** seleziona `demo/panel_industriale.yaml` e scegli **Applica al panel** per aprire i sei profili. Il preset usa il post della demo come materiale iniziale. Puoi sostituirlo in **Configura** con il testo da simulare. Il piano prevede sei sessioni cliente con una variante e una ripetizione.

```powershell
& $sim run experiments/demo/panel_industriale.yaml --dry-run
```

## 3. Test A/B

Usalo per confrontare due versioni sullo stesso panel. Nella demo [A](experiments/demo/variant_a.md) apre con il problema di ricopiare i turni, [B](experiments/demo/variant_b.md) con il beneficio di un link senza installazione. Per isolare l'effetto di un titolo, cambia solo il titolo e mantieni identico il resto.

In [ab.yaml](experiments/demo/ab.yaml) assegna un file a ciascuna variante. La demo seleziona i sei profili industriali. Per una prova ridotta usa `profiles: [marco_rinaldi, elena_conti]`, per un totale di quattro sessioni. Per includere ogni profilo presente al momento del lancio usa `profiles: all`.

```yaml
profiles: [marco_rinaldi, francesca_moretti, andrea_bellini, roberto_fumagalli, matteo_galli, elena_conti]
variants:
  A: variant_a.md
  B: variant_b.md
concurrency: 2
repetitions: 1
```

**Controllo offline.** Con sei profili attenditi dodici lavori. Per ogni ID cerca entrambe le versioni, ad esempio `marco_rinaldi_A_1` e `marco_rinaldi_B_1`. Ogni versione apre una sessione indipendente. Con due ripetizioni il totale sale a ventiquattro.

```powershell
& $sim run experiments/demo/ab.yaml --dry-run
```

**Lancio reale della demo · 12 sessioni**

```powershell
& $sim run experiments/demo/ab.yaml
```

Prima di leggere le risposte scegli la metrica principale, per esempio l'attenzione. Dopo l'analisi confronta `by_variant.A.attention.rate` e `by_variant.B.attention.rate`, controllando anche `n` e i fallimenti. Rileggi le coppie di risposte dei profili che hanno cambiato azione. Una differenza nel panel suggerisce un'ipotesi da verificare sul campo.

## Leggere i risultati

Ogni lancio reale crea una cartella distinta in `results/`. Copia il percorso stampato a fine esecuzione e incollalo senza virgolette quando PowerShell lo richiede.

```powershell
$run = Read-Host "Percorso della cartella del test"
& $sim show $run
& $sim analyze $run
```

Entrambi i comandi lavorano **offline**. `show` stampa le risposte o gli errori. `analyze` ricalcola `analysis/metrics.json` dai risultati salvati. Per leggere le metriche separate per variante in PowerShell puoi usare il comando seguente.

```powershell
(Get-Content -Raw -Encoding UTF8 "$run/analysis/metrics.json" | ConvertFrom-Json).by_variant | ConvertTo-Json -Depth 6
```

- `attention.yes` conta chi si è fermato, `attention.n` le risposte con attenzione valutata. Un valore di `rate` pari a 0,4 corrisponde al 40%.
- `scores` contiene le medie da 1 a 5 e la base `n` di ogni punteggio. I valori `null` sono esclusi. Con due valutazioni su cinque la media descrive solo quelle due.
- `next_action` conta le azioni simulate. Ogni ripetizione conta come osservazione dello stesso profilo.

**Report qualitativo facoltativo · 1 sessione AI aggiuntiva**

```powershell
& $sim analyze $run --report
```

Trovi il nuovo file `analysis/report_*.md` accanto alle metriche. Puoi modificare [le istruzioni dell'analista](prompts/analyst.md) e ripetere il comando sulle stesse risposte. Per generarlo automaticamente dopo un panel interamente riuscito imposta `enabled: true` nella sezione `analysis` dello YAML. In quel caso il lancio comprende già una sessione aggiuntiva.

### Se qualcosa va storto

Controlla `status.json`. Attendi la conclusione dei lavori `pending` o `running`. Per un lavoro `failed` apri il JSON corrispondente in `responses/` e leggi `error` e, se presente, `raw`. I fallimenti restano fuori dalle medie. Un nuovo `run` ripete l'intero piano e consuma nuovamente quota. Per ripetere solo l'analisi usa `analyze`.
