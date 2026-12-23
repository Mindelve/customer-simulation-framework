# Come preparare, lanciare e leggere un test

Scegli una domanda prima di scrivere il materiale. Tienila nei tuoi appunti, fuori dal testo che vedrà il cliente.

| Domanda | Test | Sessioni AI nelle demo |
| --- | --- | ---: |
| Ada capisce cosa offre il post? | [Singolo](#1-test-singolo) | 1 |
| Quali profili si fermano davanti allo stesso post? | [Esperimento sul panel](#2-esperimento-sul-panel) | 5 |
| Cambia la reazione se apro con il beneficio invece che con il problema? | [A/B](#3-test-ab) | 20 con i 10 profili iniziali |

## Preparazione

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
2. Scegli **uno** dei tre YAML nella copia. Cambia `name`, per esempio in `turni_dicembre_ab`, e modifica i campi indicati nella sezione corrispondente. I frammenti YAML qui sotto mostrano solo le righe rilevanti. Mantieni le altre impostazioni del file.
3. Usa in entrambi i comandi il percorso della copia, per esempio `experiments/turni_dicembre/ab.yaml` al posto di `experiments/demo/ab.yaml`.

Per aggiungere un cliente, crea un file Markdown libero in [profiles/](profiles/) sul modello di [ada.md](profiles/ada.md). Descrivi situazione, priorità e abitudini, lasciando aperta la reazione. Il nome del file senza estensione è l'ID. Per gli ID usa lettere ASCII, cifre, trattini o underscore.

Le demo simulano [un passaggio nel feed](scenarios/social_feed.md) con il [protocollo pubblicitario](protocols/advertising.md). Se cambi canale, adatta anche `scenario` e `protocol` nello YAML. Il primo identifica un file in `scenarios/`, il secondo una coppia `.md` e `.json` con lo stesso nome in `protocols/`.

## 1. Test singolo

Usalo per controllare che il cliente incontri il materiale giusto e risponda in modo coerente con la sua situazione. In [single.yaml](experiments/demo/single.yaml) scegli un ID e una variante.

```yaml
profiles: [ada]
variants:
  A: variant_a.md
concurrency: 1
```

**Controllo offline.** Nella demo deve comparire solo `ada_A_1`.

```powershell
& $sim run experiments/demo/single.yaml --dry-run
```

**Lancio reale della demo · 1 sessione**

```powershell
& $sim run experiments/demo/single.yaml
```

Apri `responses/ada_A_1.json` nella cartella indicata dal programma. Verifica `instructions` e `prompt`, poi leggi `structured.first_reaction` e `structured.next_action`. Se Ada scorre oltre, il test può essere riuscito. Controlla che lo stato sia `completed`.

## 2. Esperimento sul panel

Usalo per esporre più clienti allo stesso materiale. In [experiment.yaml](experiments/demo/experiment.yaml) elenca i profili da confrontare. Una lista esplicita mantiene lo stesso panel anche quando si aggiungono nuovi file.

```yaml
profiles: [ada, bruno, carla, dario, elena]
variants:
  A: variant_a.md
concurrency: 2
```

**Controllo offline.** Aspettati cinque ID diversi, tutti con suffisso `_A_1`.

```powershell
& $sim run experiments/demo/experiment.yaml --dry-run
```

**Lancio reale della demo · 5 sessioni, al massimo 2 insieme**

```powershell
& $sim run experiments/demo/experiment.yaml
```

Verifica che ci siano cinque risposte completate. Dopo l'[analisi](#leggere-i-risultati), confronta chi si è fermato con chi avrebbe compiuto un'azione. Un cliente può capire il messaggio e decidere comunque di ignorarlo.

## 3. Test A/B

Usalo per confrontare due versioni sullo stesso panel. Nella demo [A](experiments/demo/variant_a.md) apre con il problema di ricopiare i turni, [B](experiments/demo/variant_b.md) con il beneficio di un link senza installazione. Per isolare l'effetto di un titolo, cambia solo il titolo e mantieni identico il resto.

In [ab.yaml](experiments/demo/ab.yaml) assegna un file a ciascuna variante. `all` include ogni profilo presente al momento del lancio. Per una prova ridotta usa `profiles: [ada, carla]`, per un totale di quattro sessioni.

```yaml
profiles: all
variants:
  A: variant_a.md
  B: variant_b.md
concurrency: 2
repetitions: 1
```

**Controllo offline.** Con dieci profili attenditi venti lavori. Per ogni ID cerca entrambe le versioni, ad esempio `ada_A_1` e `ada_B_1`. Ogni versione apre una sessione indipendente. Con due ripetizioni il totale sale a quaranta.

```powershell
& $sim run experiments/demo/ab.yaml --dry-run
```

**Lancio reale della demo · 20 sessioni con il panel iniziale**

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
