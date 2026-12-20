# Clay table setup: "IntentSignal — Hiring Signals"

Paso a paso para montar la tabla en el plan gratis de Clay (100 créditos de datos y 500 acciones al mes, máximo 200 filas por tabla, sin webhooks). Los prompts están en inglés porque la demo y los clientes son en inglés.

Regla de créditos: todo lo que es IA usa **tu propia API key de Anthropic** (cuenta como acción, no como crédito). Los créditos de datos se gastan solo en las filas con `final_score >= 60`.

## 0. Antes de empezar
1. Crea la cuenta en clay.com (plan Free).
2. Settings → Connections → agrega tu API key de Anthropic (la sacas en console.anthropic.com). Pon unos USD 5 de saldo; alcanza de sobra.
3. Corre `python signals/capture_signals.py` para generar `data/signals.csv`.

## 1. Importar
New table → Import CSV → `data/signals.csv`. Nombre: **IntentSignal — Hiring Signals**.

## 2. Columnas (en este orden)

| # | Columna | Tipo en Clay | Gasta créditos |
|---|---|---|---|
| 1 | `company_domain` | AI (Claude) | No |
| 2 | `company_profile` | AI (Claude) con web / Claygent | No (acción) |
| 3 | `icp_fit` | AI (Claude) | No |
| 4 | `final_score` | Formula | No |
| 5 | `decision_maker` | Find People (solo si final_score ≥ 60) | Sí |
| 6 | `why_now` | AI (Claude) | No |
| 7 | `first_line` y `email_draft` | AI (Claude) | No |
| 8 | `status` | Select: New / Approved / Sent / Skip | No |

### 1. company_domain
Prompt:
```
Company job-board slug: /company_slug
Job board: /job_board
Return only the company's primary website domain (e.g. "gong.io"). No protocol, no path, no extra words. If unsure, return "unknown".
```

### 2. company_profile (Claygent / web research)
Prompt:
```
Research the company at /company_domain. Return JSON with:
- one_liner: what they sell, max 15 words
- business_model: "B2B SaaS", "B2B services", "B2C", or "other"
- employee_range: "1-50", "51-200", "201-1000", "1000+"
- hq_country
- sells_to: who their buyers are, max 10 words
- recent_news: one notable event in the last 6 months (funding, launch, new exec) or "none found"
Use only facts you can find. Do not guess numbers.
```
Activa "Output as JSON" y separa los campos en columnas.

### 3. icp_fit
El ICP de IntentSignal (según su [perfil en G2](https://www.g2.com/products/intentsignal-ai-intentsignal-ai/reviews) y [su web](https://intentsignal.ai/content/best-clay-agencies)): agencia de cold email para **B2B SaaS que factura entre USD 3M y 200M** (aprox. 25 a 1000 empleados) y que tiene equipo de ventas para tomar las reuniones. Cobran desde USD 2.999 al mes. Clientes actuales que hay que excluir: Route, Gainsight, Upside, Clozd, Otter.ai y Bluecore.
```
You score accounts for IntentSignal, a cold email agency that books meetings for B2B companies by contacting buyers when they show a buying signal. Retainers start at $2,999/month.

Ideal customer: B2B SaaS company with $3M-$200M in revenue (roughly 25-1000 employees), sells to businesses, has a sales team to take meetings, and is investing in outbound right now. Hiring SDRs/BDRs is a strong signal: IntentSignal can deliver pipeline faster than a new SDR ramps.
Score low: companies over ~1000 employees, B2C, companies with no sales team, and existing clients (Route, Gainsight, Upside, Clozd, Otter.ai, Bluecore).

Account:
- Profile: /company_profile
- Open GTM roles (/gtm_jobs_open): /all_gtm_titles
- Signal types: /signal_types
- Total open jobs: /total_jobs_open

Return JSON:
- fit_score: integer 0-100
- reason: one sentence, max 25 words, citing the specific evidence
- risk: the main reason this might NOT be a good lead, max 15 words
```

### 4. final_score (Formula)
```
Math.round(0.6 * {{icp_fit.fit_score}} + 0.4 * {{pre_score}})
```
`pre_score` viene del script (tipo y volumen de vacantes). `fit_score` viene de la IA. 60/40 porque el encaje importa más que el volumen.

### 5. decision_maker (gasta créditos)
Enrichment: **Find people at company** con el dominio. Filtros de cargo: `VP Sales`, `Head of Sales`, `Head of Growth`, `VP Revenue`, `CRO`, `Head of RevOps`, `Founder` (si employee_range es 1-50 o 51-200). Límite: 1 persona.
**Run condition:** `{{final_score}} >= 60`. Así solo gastas créditos en las mejores cuentas.
Devuelve nombre, cargo y LinkedIn. El email no hace falta para la demo.

### 6. why_now
```
In one sentence (max 25 words), explain why /company_domain should talk to an outbound / cold email agency THIS month.
Evidence: open roles /all_gtm_titles, newest posting /newest_posting, news: /company_profile.recent_news
Be specific. No hype words.
```

### 7. first_line y email_draft
```
Write a cold email from IntentSignal to /decision_maker.name (/decision_maker.title) at /company_domain.

Facts you may use (do not invent others):
- They are hiring: /top_job_title (and /gtm_jobs_open GTM roles total)
- Why now: /why_now
- IntentSignal runs signal-based cold email for B2B SaaS: it watches the market for buying signals and books meetings for the client's reps. It can produce pipeline while new SDRs are still ramping.

Rules:
- Max 80 words. Plain text. No subject line.
- First line references the hiring signal specifically, not a compliment.
- One clear, low-friction ask (e.g. "worth a 15-min look?").
- No "I hope this finds you well", no exclamation marks, no buzzwords.
Return JSON: first_line, email_draft
```

## 3. Vistas
- **Top accounts**: filtro `final_score >= 60`, orden `final_score` descendente.
- **Needs review**: `status = New` y `final_score >= 60`.

## 4. Exportar para el dashboard y el reporte
Actions → Export → CSV. Guárdalo como `data/clay_export.csv`. El dashboard y el reporte leen ese archivo. Las columnas que esperan son: `company_slug, company_domain, signal_types, gtm_jobs_open, top_job_title, top_job_url, newest_posting, pre_score, final_score, reason, risk, decision_maker_name, decision_maker_title, decision_maker_linkedin, why_now, first_line, email_draft, status`. Si Clay les pone otro nombre, renómbralas en Clay antes de exportar o edita `COLUMN_ALIASES` en `report/weekly_report.py`.

## 5. Cómo explicarlo en la demo
- "I score in two layers: a cheap rule-based pre-score in code, then an AI fit score in Clay. Paid enrichment only runs on rows above 60, so credits go to accounts that matter."
- "Every AI column only uses facts from earlier columns, so the copy can't invent claims."
- "Swap the signal source and the ICP prompt and this works for any client."

## 6. People table (contacts live in Clay too, 0 credits)

1. Run `python clay/build_people_import.py`. It writes `data/clay_people_import.csv` (gitignored: real names).
2. In the same Clay workbook: **+ Add → Import from CSV**, name the table `people`.
3. Add a column **Lookup single row in other table** → table `signals`, match `Company Domain` to `Company Domain`, return `Final Score` and `Why Now`.
4. Add a view filtered to `Final Score >= 60`, sorted by score: this is the call list for the demo.
5. Optional, only with credits approved: an email validation column on 2 or 3 demo accounts, to turn "pattern guess" emails into verified ones.
