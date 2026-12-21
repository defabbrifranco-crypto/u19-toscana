# U19 Toscana Tracker

Sito pubblico non ufficiale delle classifiche FIP Toscana U19 maschile 2026/27. Le proiezioni T1–T6 non sono qualificazioni ufficiali. Il sito non raccoglie dati dei visitatori e non richiede un account.

Il workflow tenta la lettura delle nove classifiche ogni 30 minuti circa; i ritardi della coda GitHub possono variare. Se una fonte fallisce, conserva l'ultimo dato riuscito. Le variazioni sono rispetto alla precedente classifica diversa pubblicata, non alla giornata ufficiale. Le precedenti fotografie sono consultabili dalla cronologia Git di docs/data.json.

La pagina statica è servita da GitHub Pages, senza server Python permanente. La versione Flask resta in un repository privato separato. Per ricreare lo snapshot: installare requirements.txt ed eseguire python update.py.
