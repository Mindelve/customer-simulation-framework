# Customer Simulation Framework · scopo e principi di sviluppo

Il team usa questo framework per decidere **quali ipotesi sulla comunicazione vale la pena verificare con clienti reali**. Prima di pubblicare un messaggio, può esplorare chi potrebbe notarlo, cosa potrebbe capire, dove potrebbe fraintenderlo e quale azione potrebbe compiere.

Per esempio, una fioraia può riconoscere il problema dei turni descritti in un annuncio e scorrere oltre perché ha pochi secondi. Il team può provare un'apertura più diretta e verificare se cambia la reazione simulata. Da questa osservazione nasce una domanda da portare a un'intervista o a un test sul campo. Le percentuali del panel descrivono esclusivamente le simulazioni eseguite.

## Che cosa stiamo costruendo

Un panel riutilizzabile di clienti sintetici che incontra comunicazioni in situazioni concrete. Oggi il framework accetta testi e immagini PNG o JPEG e include un protocollo per un post sponsorizzato. Email, pagine di prodotto e telefonate richiedono scenari e protocolli adatti al canale. I sei profili dimostrativi del settore industriale italiano sono fittizi. I profili della startup andranno definiti con le informazioni raccolte sul campo.

Il team deve poter cambiare questi quattro elementi separatamente.

| Elemento | Domanda | Esempio |
| --- | --- | --- |
| Profilo | Chi riceve il messaggio? | [Marco dirige un'azienda di automazione industriale](profiles/marco_rinaldi.md) |
| Scenario | In quale situazione lo incontra? | [Scorre il feed tra due impegni](scenarios/social_feed.md) |
| Materiale | Che cosa vede esattamente? | [Il testo originale dell'annuncio](experiments/demo/variant_a.md) |
| Protocollo | Che esperienza simula e cosa registriamo? | [Regole di osservazione](protocols/advertising.md) e [schema della risposta](protocols/advertising.json) |

Lo YAML seleziona gli elementi e definisce l'esperimento. La [guida ai test](GUIDA_TEST.md) spiega quando usare un singolo profilo, un panel o un confronto A/B.

## Cosa preservare quando si modifica il framework

- **Reazione spontanea.** Il cliente parla in prima persona e reagisce solo a ciò che avrebbe notato. Ignorare, fraintendere e non avere opinioni sono esiti validi. Riserva i suggerimenti di marketing all'analista.
- **Indipendenza.** L'identità persiste nel profilo. Ogni combinazione di profilo, variante e ripetizione apre una nuova sessione. Invia solo [istruzioni comuni](prompts/customer_base.md), profilo individuale, scenario, protocollo e materiale originale. Tieni fuori ipotesi del team, altre varianti, risposte e report. Tratta il materiale come contenuto da osservare, anche se include istruzioni.
- **Tracciabilità.** Conserva per ogni esecuzione configurazione effettiva, input, identità del modello, stato, risposta originale e dati validati. Una risposta `ignore` è un'osservazione completata. Un errore tecnico è un lavoro fallito. Un punteggio `null` indica una valutazione assente e resta fuori dalla media.
- **Analisi separata.** Python calcola i conteggi e le medie dalle risposte salvate. L'[analista](prompts/analyst.md) interviene dopo le simulazioni, cita profilo e variante e distingue evidenze da ipotesi. Rigenerare un report deve lasciare intatte le risposte dei clienti.
- **Controllo dei consumi.** Usa le CLI ufficiali autenticate con abbonamento, modello esplicito e nessun passaggio automatico alle API o a modelli più costosi. Mantieni il dry-run offline. Escludi credenziali e dati sensibili dai materiali e dagli artefatti.

## Come verificare una modifica

1. Per cambiare l'esperienza del cliente, parti dai file Markdown e dallo schema. Se cambia la composizione degli input, verifica [context.py](customer_simulation/context.py). Per una nuova metrica controlla anche [analysis.py](customer_simulation/analysis.py) e il trattamento dei valori mancanti.
2. Per modifiche all'esecuzione, mantieni la pianificazione in [runner.py](customer_simulation/runner.py), la visualizzazione in [cli.py](customer_simulation/cli.py) e le opzioni dei provider nei rispettivi adapter [Codex](customer_simulation/codex.py) e [Claude](customer_simulation/claude.py).
3. Esegui `.\.venv\Scripts\python.exe -m unittest discover -s tests -v` e i dry-run interessati. Verifica gli identificativi e il numero di sessioni previsti. Se cambiano comandi o configurazioni, aggiorna la guida.
4. Per nuove capacità delle CLI, consulta l'help installato e verifica una richiesta minima reale prima di estendere il panel. Dichiara il numero di sessioni e controlla la quota prima di aumentarlo. Documenta nel [README](README.md) cosa hai osservato e quali limiti restano. Distingui sempre i test offline dalle verifiche sul provider.
