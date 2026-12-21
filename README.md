# U19 Toscana Tracker

Sito pubblico non ufficiale delle classifiche FIP Toscana U19 maschile 2026/27. Le proiezioni T1–T6 non sono qualificazioni ufficiali. Il sito non raccoglie dati dei visitatori e non richiede un account.

Il workflow tenta la lettura delle nove classifiche ogni tre giorni; i ritardi della coda GitHub possono variare. Se una fonte fallisce, conserva l'ultimo dato riuscito. Le variazioni sono rispetto alla precedente classifica diversa pubblicata, non alla giornata ufficiale. Le precedenti fotografie sono consultabili dalla cronologia Git di docs/data.json.

La pagina statica è servita da GitHub Pages, senza server Python permanente. La versione Flask resta in un repository privato separato. Per ricreare lo snapshot: installare requirements.txt ed eseguire python update.py.

## Previsioni
Per ogni girone una simulazione Elo di 12.000 esiti stima primo posto, top 4 e possibili gironi T1–T6. Usa il PDF calendario FIP, parte dai punti ufficiali e include i risultati del PDF non ancora in classifica soltanto quando il divario è riconciliabile. Per i pari punti usa uno spareggio semplificato: vittorie negli scontri diretti, poi sorteggio. Non replica il regolamento completo e non è stata calibrata su dati storici. Se i dati non sono riconciliabili, le stime del girone non vengono pubblicate. Per il calcolo locale serve anche pdftotext (poppler-utils).

## Schede squadre
I totali G/V/P/PF/PS provengono dalla tabella ufficiale FIP. Risultati casa/trasferta e scontri diretti provengono dai punteggi del PDF calendario; le ultime gare seguono l'ordine delle giornate, che può differire dalla data effettiva dei recuperi. I risultati a calendario possono precedere l'aggiornamento della classifica. Nessun dato individuale o feed privato FIP Stats.

Il modello Elo modula la variazione per il margine, limitando il moltiplicatore a 0,65–1,65. In un confronto progressivo per ordine di calendario su 217 gare già riportate nei nove gironi, il Brier score (più basso è meglio) è sceso da 0,2217 a 0,2138. È una verifica preliminare, non una conferma su altre stagioni o sui piazzamenti finali.
