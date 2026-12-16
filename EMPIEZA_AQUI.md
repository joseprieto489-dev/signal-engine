# Empieza aquí (para Jose)

Todo el código ya está hecho y probado. El 16 de diciembre el capturador encontró **42 empresas B2B SaaS medianas** con vacantes de ventas o GTM (`data/signals.csv`). Son el cliente ideal de IntentSignal: facturan entre USD 3M y 200M. Lo que falta necesita tus manos.

## Lo que te toca a ti
1. **Clay (30-60 min):** crea la cuenta gratis, conecta tu API key de Anthropic y sigue `clay/CLAY_TABLE_SETUP.md` paso a paso. Importa `data/signals.csv`. Al final exporta la tabla (Tools > Export > Download CSV) y pásala por `clay/normalize_export.py`. **Ya está hecho (16 dic): 42 empresas puntuadas, 42 emails, 23 con score 60+.**
2. **GitHub:** crea un repo llamado `signal-engine` y sube esta carpeta (o conecta GitHub en Claude y lo subo yo).
3. **Loom:** graba 3 minutos siguiendo `docs/DEMO_SCRIPT.md`.
4. **Ensayo:** practica la demo y las preguntas difíciles del mismo archivo.

## Claude Code en 5 minutos
1. Abre una terminal en esta carpeta y escribe `claude`.
2. Pídele cosas en español o inglés: "explícame qué hace signals/capture_signals.py", "agrega 50 empresas SaaS de 50 a 500 empleados a data/seed_companies.txt".
3. Revisa los cambios que propone y acéptalos. Funciona igual que Codex: tú decides, él escribe.
4. Para la demo, lo importante es que puedas explicar **por qué** cada pieza está así. Pídele a Claude Code: "hazme preguntas como si fuera el entrevistador sobre este repo".

## Comandos
```
python signals/capture_signals.py                      # captura señales -> data/signals.csv
python -m http.server 8000                             # dashboard en http://localhost:8000/dashboard/
python clay/normalize_export.py data/clay_raw_export.csv   # convierte el CSV de Clay a data/clay_export.csv
python report/weekly_report.py --current data/clay_export.csv   # reporte semanal
```
Sin Clay todavía, prueba el dashboard con "Load sample data" (datos ficticios) o cargando `data/signals.csv`.
