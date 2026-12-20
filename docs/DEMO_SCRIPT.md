# Demo script (10–11 min) — en inglés, con notas en español

Tono: como si fuera una llamada con un cliente, no un tour de herramientas. Ten abiertos: la tabla de Clay (ordenada por *Final Score*), el dashboard, la terminal en la carpeta del repo y el último reporte.

## Números reales (16 dic 2026), apréndetelos
- 133 empresas SaaS mid-size revisadas → **42** con contratación GTM en los últimos 45 días.
- **23** con Final Score 60+. Top 3: temporal.io 91, chainguard.dev 89, tailscale.com 86.
- Decision maker encontrado en **9 de 10** cuentas top (ej. Bob Spina, VP Sales en Tailscale; Terry Tripp, CRO en Tines) por ~5 créditos de Clay (0.5 por fila).
- 84 llamadas de IA (fit + email) con Claude Haiku en tu propia key: menos de USD 0.10 en total.
- Score final = 60% fit de IA + 40% timing del script. Ej.: Temporal 0.6 × 85 + 0.4 × 100 = **91**. Juro: buen fit (62) pero timing 15 → 43, nurture.
- Tiers: Priority 80+ (**6** cuentas), Hot 60–79, Nurture <60.
- Buying committee: **64** contactos para las 23 cuentas hot (18 con los 3 roles). Correos = patrón adivinado, marcados *unverified*. Sin teléfonos.

## 1. The problem (1 min)
> "I didn't want to show a generic table, so I built IntentSignal's own outbound. The question is: which B2B SaaS companies in your range, $3M to $200M in revenue, need outbound help right now? My signal is hiring. If a company is opening SDR, RevOps or GTM Engineer roles, they're investing in outbound this quarter, and you can book meetings faster than a new SDR ramps."

## 2. Claude Code: signal capture (2 min)
Corre en vivo: `python signals/capture_signals.py`
> "This reads public job boards from Greenhouse, Lever and Ashby, keeps only GTM roles from the last 45 days and gives a cheap pre-score by role type and volume. It's standard-library Python, so anyone can run it. I built it with Claude Code: I described the signal, it wrote the fetchers, and I tuned the role patterns."
Nota: si el internet falla, muestra `data/signals.csv` ya generado.

## 2b. More signals (1 min)
Abre `docs/SIGNALS.md` o una fila de `data/signals.csv` con su columna `why_flagged`.
> "Titles alone are a weak signal, so I read the full job descriptions too: hiring velocity, 'founding SDR' language that means outbound is starting from zero, outbound tools they already pay for, and multi-region hiring. Every flag comes with a sentence explaining it, so a client never has to trust a black-box score. Nine accounts show three or more signals at once."

## 3. Clay table (3 min)
Abre una fila con score alto y recórrela de izquierda a derecha.
> "Each row goes: signal, company profile, AI fit score with a reason and a risk, decision maker, why-now, and the draft. Two cost decisions: the AI columns use our own Anthropic key, so they don't spend data credits, and the people search only runs above a score of 60. And every prompt can only use facts from earlier columns, so the copy can't invent claims."
Si importaste la tabla `people` (ver `clay/CLAY_TABLE_SETUP.md`, sección 6), ábrela: "Contacts live in Clay too, linked to the account score by domain."
Muestra el prompt de la columna *Outbound Lead Fit*, la fórmula *Final Score* y la condición de *Find contacts at company* (`Final Score >= 60`).

## 4. The web app (2 min)
Abre la app (link de Vercel o el artifact). Overview → clic en Temporal.
> "This is what the client's sales lead opens every Monday. The matrix is fit against timing: top right is who to call this week. Each account shows the score math, so nobody has to trust a black box: 0.6 times fit plus 0.4 times timing. Below it, the evidence straight from the job posts, then the buying committee: three people per account, picked by what the company is hiring. If they're hiring an SDR manager, that seat is open, so I go to the VP of Sales instead."
Muestra una secuencia de 8 pasos (email, call, LinkedIn) y el botón Approve.
> "Nothing is sent from here. A human approves every sequence. The emails are pattern guesses and they're labeled that way; for a real client I'd verify them in Clay before anything goes out."
Si construiste tu botón **Export approved (N)**, enséñalo aquí:
> "This button I built myself with Claude Code last week: it exports the approved accounts as a CSV ready to import into HubSpot."

### 4b. Expert layer (1.5 min) — ver docs/EXPERT_UPGRADES.md
Abre Lemlist en el Pipeline (ordena por **Priority now**).
> "Signals decay. Lemlist scores 83 in Clay, but its newest GTM post is 33 days old, so priority now is 62 and it drops to Tier 2. Below, the why-now is a chain: what we saw, what it means, what we say, and it has an expiry date."
Baja a **Data confidence**.
> "Before I spend a client's domain reputation, I score how much I trust the data. All 64 emails are pattern guesses, so the send gate says verify first. Nothing unverified goes out; bounces stay under 2%."
Abre **Results** → *Show simulated outcomes*.
> "This is labeled demo data, nothing was sent. Once real results come in, I check deliverability limits, whether Tier 1 really beats Tier 3, and which signals lift positive replies. Weights change only with 20+ contacts behind a signal, and a person decides."

## 5. Client report (1.5 min)
Corre `python clay/normalize_export.py data/clay_raw_export.csv` (convierte el export de Clay) y luego `python report/weekly_report.py --current data/clay_export.csv`, y abre el resultado.
> "The job is half building and half communicating. This is the weekly update I'd send a VP of Sales: TL;DR, pipeline vs last week, top 10, a recommendation, and what I need from them."

## 6. Next steps for a real client (1 min)
> "For a real client I'd swap CSV for a Clay webhook on a daily schedule, push approved rows to their CRM, add funding and new-exec signals, and feed replies back into the weights."

## Preguntas difíciles para ensayar
- **How do you know the score works?** "Right now it's a hypothesis. The Results view is built for that: positive-reply rate by tier and lift by signal. If Tier 1 doesn't beat Tier 3, the score is wrong, and I re-weight signals only when each has 20+ contacts behind it."
- **The client says the leads are bad. What do you do?** "Ask for 10 examples of bad and 10 of good, find which column disagrees with them, usually the ICP prompt, fix it, re-run, and send a short note on what changed."
- **How would this scale to 10,000 companies?** "Capture is code, so that scales. In Clay, I'd pre-filter by pre-score before enrichment and batch by week to control credits."
- **What would it cost in Clay credits?** "Only people search spends data credits. At ~30-40% of rows above 60, 1,000 companies is roughly 300-400 lookups."
- **Why not use Clay's built-in job signals?** "I could, and for a client on a paid plan I would. I built the capture in code to show I can bring any source into Clay, not only the native ones."
