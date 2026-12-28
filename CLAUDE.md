# CLAUDE.md – rules for this repository

## What this project is
Nord Cargo is a fictional breakbulk chartering operator (6 chartering managers, 25 MPP / heavy-lift
vessels). This repo holds an AI adoption case study and a small prototype: an AI step that reads a
shipper's enquiry email (and attachments) and fills the quotation fields, with a source quote for
every value, for a chartering manager to review.

## Data rules (strict)
- Use **synthetic data only**. Never add real shipments, real customer emails or real company data.
- Every company, person and phone number in test data is invented and marked "(fictional)".
  Phone numbers use the pattern +49 XXX 000 0000.
- The software platform Nord Cargo uses is called only **"the SaaS platform vendor"**. Never name
  any real software company, and never add screenshots of real applications.
- Cargo values come from `test-data/cargo-reference.xlsx`. Do not change that file unless asked.

## Test data conventions
- The plan is `test-data/TEST-MATRIX.md`. All 45 enquiries exist. Add or change one only when Yadu asks.
- Enquiry emails: `test-data/enquiries/Exx-<short-name>-<variation>.txt`
  (threads: emails in order, separated by a line `---` with From/Date headers).
- Answer sheets: `test-data/answers/Exx-<short-name>-<variation>.json`, same structure as
  `answers/E01-press-frame-clean.json`, plus a `priority` object
  (`level`: normal|urgent, `reason`, `referenced_enquiries`) and a `flags` list
  (conflict, uncertain, check_required, suspicious_instruction). Flags that are fine with or without
  them go in the optional list `accepted_flags`.
- Units in answers: metres, metric tonnes, ISO dates (YYYY-MM-DD).
- Mark values the AI must calculate (total weight, volume, freight tons) in `calculated_not_stated`.
- Write emails the way real shippers and brokers write: short, natural, not as copied tables
  (unless the variation says so).
- **Incoterms:** a shipper who asks for the sea freight sells on CFR, CIF or DAP. FOB or FCA only when the
  writer acts for the buyer (E31). DAP only with liner terms or FILO. The Incoterms in
  `cargo-reference.xlsx` differ in some rows; leave them.
- `dangerous_goods` is `false`, or the class and UN number as text; never plain `true`.

## How we work
- Start each task in **plan mode**; wait for approval before writing files.
- Small steps; one commit per step with a clear message.
- Draft at most 5 enquiries per step, then stop so Yadu can check every answer sheet.
- Ask before adding any dependency.
- Claude through the API (`claude-opus-5-6`) is the main model. The local open model (`qwen3.5:4b` with Ollama)
  was tested on 21 development emails (run-5) and is not developed further: 81% of stated fields correct and 2 of
  3 conflicts missed, against 99.8% and none for Claude (run-6). A larger open model may be tested later, for
  privacy or scale, with the same emails.
- With the API, enquiries leave the computer, so it is for synthetic data only. The API key lives in `.env`
  (never committed). Show the cost estimate and ask before a paid run.

## Results
- Official results: `run-7` (37 development enquiries) and `final-1` (8 held back). They belong to the
  enquiries at commit `4c15d91`. `run-9` and `final-2` cover the 21 enquiries whose Incoterm was corrected later.
- Never edit saved results in `results/`. A new run gets a new name.
- No more tuning on the held-back enquiries (E06, E10, E16, E18, E24, E30, E35, E40), and no reruns to improve a score.
- Keep the numbers and limits in `README.md` and `EVALUATION.md` in line with the saved results.

## Demo (`app.py`)
- The four examples show saved results and never call the AI.
- "Try your own email" is for made-up emails only. Never put the page online with an API key.

## Commands (no paid calls)
```
.venv\Scripts\python -m unittest discover tests
.venv\Scripts\python evaluate.py results/<run>        # add --held-back for the 8 held-back enquiries
.venv\Scripts\python extract.py <run>                 # shows the cost estimate; only --run makes paid calls
.venv\Scripts\streamlit run app.py
```

## Prototype stages (agreed order)
1. Test set (this folder) → 2. SPEC.md → 3. evaluate.py (scores against the answer sheets)
→ 4. the extraction tool, built in small steps → 5. honest evaluation, at most 2–3 fix rounds
→ 6. report and demo.

All six are done, except the demo recording. Next is the case study itself, starting with `assumptions-log.md`.
