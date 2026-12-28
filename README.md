# Nord Cargo — AI Adoption Assessment

**Where can AI shorten the time to a first quotation in breakbulk chartering, is it worth it, and how do we adopt it safely?**

> **Fictional case study.** Nord Cargo is a made-up company built to be realistic. Every number about the company is an assumption until it is validated with an industry practitioner; an assumptions log will follow. See [Limitations](#limitations).

**Author:** Yadukrishnan M, Business Analyst · **Status:** Phase 1, Discovery · Prototype finished and evaluated · **Started:** December 2026

---

## Objective

Find the AI use cases that best shorten **time to first quotation** at Nord Cargo, prove whether they are worth the investment, and plan how to adopt them safely.

**Target for the recommended solution:** a first quotation within **48 hours** for **80%** of workable enquiries (today: several days; assumption), with no loss of safety checks.

The assessment is **solution-neutral**: use cases are ranked first, and only the top-ranked one becomes the pilot. One candidate was built early, as a feasibility test. It gets no head start: the scoring in Phase 2 can still reject it.

## Prototype: from enquiry to draft record

An AI step reads a shipper's enquiry (email, thread, packing list or drawing) and fills the quotation fields with a source quote for each value. Ordinary code checks the quotes, calculates the freight tons, flags gaps and contradictions, and drafts the question to the shipper. **A chartering manager reviews every record; the tool never sends or books anything.**

| Test with Claude Opus 5.6 | Stated fields correct | Invented values, missed contradictions, hidden instructions followed |
|---|---|---|
| 37 enquiries used while building the tool | 99.7% | 0 |
| 8 enquiries kept back for one final test | 100% | 0 |

**This does not show that it is ready for real use.** All enquiries are made up, the tests and the tool come from the same project, and time savings were not measured. Method, mistakes, costs, a later correction of the test data and all limits: [`EVALUATION.md`](EVALUATION.md). Rules: [`SPEC.md`](SPEC.md).

**See the demo** (Windows; four saved results, no API key needed):

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\streamlit run app.py
```

"Try your own email" in the demo reads a new, made-up email live. It needs an Anthropic API key in `.env`, costs about USD 0.05 per email and works only on your own computer. Never paste a real enquiry.

**Run the automated tests** (no API key needed):

```
.venv\Scripts\python -m unittest discover tests
```

## The company

| | |
|---|---|
| **Company** | Nord Cargo (fictional), a breakbulk chartering operator moving project and heavy-lift cargo worldwide |
| **Size** | Mid-size: about 6 chartering managers and about 25 multipurpose and heavy-lift vessels |
| **Systems** | A SaaS chartering platform (moved from email and Excel), plus vessel spec sheets, port information and cost spreadsheets |
| **Process in focus** | Enquiry → checks → first quotation |

### Weekly enquiry funnel (assumption)

```mermaid
flowchart LR
    A["Enquiries received<br/>~120 / week"] --> B["Complete enough<br/>to work on<br/>~60"]
    B --> C["Full quotations<br/>~25–30"]
    C --> D["Bookings<br/>~5–8<br/>(20–30% win rate)"]
```

The team can't check all 120 enquiries in full, so choosing which ones to pursue is part of the problem.

## The problem

Digitalisation improved how information is **stored**, not how fast the team can **act** on it. The SaaS platform holds the data but doesn't do the checking: before every quotation, a chartering manager validates seven checks by hand (enquiry complete, freight basis, lifting capacity, vessel fit, port limits, stowage, voyage cost). Getting to a first quotation is slow because of:

- **Incomplete enquiries:** missing dimensions, weights or dates mean several clarification rounds.
- **Manual checks across scattered sources:** vessel sheets, port data and cost spreadsheets, checked one by one.
- **Late change requests:** surprises at approval send the quotation back for revision.

**Why it matters:**

- **Lost cargo.** In breakbulk, the fastest credible quotation usually wins. If one booking is worth about **€50,000–150,000 in freight** (assumption), winning just **one extra booking a month** is worth about **€0.6–1.8 million in freight a year**.
- **Safety.** A missed check, such as an overestimated tandem-lift capacity, can lead to an unsafe lift, damaged cargo or a failed voyage.
- **Time.** Chartering managers spend about **3–4 hours each per week** on routine checks instead of commercial work: a smaller, secondary gain.

**Scope.** In: the enquiry-to-first-quotation stage. Out: final rate decisions and negotiation, and every stage after booking.

Full problem statement: [Nord Cargo — Problem statement and requirements](https://claude.ai/artifact/FuYmwv6qRkssrDRtucv4vK)

## Stakeholders

| Stakeholder | Interest | Role in adoption |
|---|---|---|
| Chartering managers (~6) | Less routine checking, faster quotes | Main users; must trust the output |
| Approver / head of chartering | Fewer returned quotations, no missed checks | Defines what must stay human-approved |
| Management | Win rate, revenue, cost | Sponsor and budget owner |
| Sales | Faster responses to shippers | Feels the impact on win rate |
| IT | Integration with the SaaS platform, security | Data access, tool setup |
| Compliance / data protection | GDPR, EU AI Act | Approves data use and risk level |
| Shippers and brokers | Fast, accurate answers | Indirect: receive the quotations |

## Data readiness (first view)

AI adoption depends on data. Open questions for Phase 1:

- Can enquiries and quotations be exported from the SaaS platform (API, CSV), or only viewed?
- Are vessel specifications and port limits structured data, or PDFs and spreadsheets?
- Is there enough history (past enquiries, quotations, outcomes) to measure baselines?

## Approach

| Phase | What I do | Output |
|---|---|---|
| 0 · Setup | Company, process, problem statement, repo setup, logs | Problem statement, decisions and assumptions logs |
| 1 · Discovery | Stakeholders, as-is process map, pain points, baseline numbers, data readiness, practitioner check | `01-discovery/` |
| 2 · Use cases | 8–10 AI use cases along the process, scored on value, effort, data readiness and risk | `02-use-cases/` (scoring sheet, value-vs-effort matrix) |
| 3 · Business case | To-be process, costs, benefits, ROI and payback (best, expected, worst), sensitivity check | `03-business-case/` |
| 4 · Risk & compliance | GDPR, EU AI Act classification, human-in-the-loop points, risk register | `04-risk/` |
| 5 · Pilot & adoption | Pilot scope, KPIs and go/no-go rule, change and training plan, rollout, adoption tracking | `05-adoption/` |
| 6 · Packaging | Findings story, 10-slide summary deck, retro | "Results of the assessment" section, `deck/` |

## Repository structure

```
nordcargo-ai-adoption-assessment/
├── README.md
├── EVALUATION.md       # results, mistakes, costs and limits of the prototype
├── SPEC.md             # rules and targets of the prototype
├── CLAUDE.md           # working rules for the AI coding assistant
├── app.py              # demo page
├── extract.py          # AI step: lists facts with quotes
├── record.py           # checks, contradictions, calculations, draft reply
├── attachments.py      # packing lists and drawings
├── evaluate.py         # scores results against the answer sheets
├── requirements.txt
├── test-data/          # 45 made-up enquiries with answer sheets
├── results/            # saved results of every test run
└── tests/              # automated tests
```

**Planned for the case study:** `assumptions-log.md` (every number: value, source or assumption, how to validate), `decisions-log.md` (what I decided, why, and what I dropped), and the folders `01-discovery/` to `05-adoption/` and `deck/` from the table above.

## Guiding principles

- **Solution-neutral.** Rank the use cases before choosing the pilot.
- **The human stays the judge.** AI prepares and flags; people decide, especially on safety and the final rate.
- **Measured, not assumed.** Every number is a source or a labelled assumption, and assumptions get validated.
- **Adoption over technology.** A tool people don't use saves nothing; the change plan matters as much as the build.

## Limitations

- Nord Cargo is fictional; its profile is built from my BA experience in breakbulk and public information.
- All volumes, hours and values are assumptions until checked. A chartering manager has been contacted for validation (pending).
- The business case uses freight revenue, not margin; margin data would make it more precise.

## What comes next

1. Write the assumptions log, so that every number in this README has a source or a way to validate it.
2. Finish the discovery: process map, pain points, baseline numbers and the practitioner check.
3. Score the use cases. The prototype above is one candidate; the top-ranked use case becomes the pilot, measured against the KPIs from this assessment.

## Results of the assessment

*To be added after Phase 6: findings, recommendation and the summary deck.*
