# Nord Cargo — AI Adoption Assessment

**Where can AI shorten the time to a first quotation in breakbulk chartering, is it worth it, and how do we adopt it safely?**

> **Fictional case study.** Nord Cargo is a made-up company built to be realistic. Every number is tagged in [`assumptions-log.md`](assumptions-log.md) and stays an assumption until it is validated with an industry practitioner. See [Limitations](#limitations).

**Author:** Yadukrishnan M, Business Analyst · **Status:** Phase 1, Discovery · **Started:** December 2026

---

## Objective

Find the AI use cases that best shorten **time to first quotation** at Nord Cargo, prove whether they are worth the investment, and plan how to adopt them safely.

**Target for the recommended solution:** a first quotation within **48 hours** for **80%** of workable enquiries (today: several days; assumption), with no loss of safety checks.

The assessment is **solution-neutral**: use cases are ranked first, and only the top-ranked one becomes the pilot.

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
| 6 · Packaging | Findings story, 10-slide summary deck, retro | Results section, `deck/` |

## Repository structure

```
nordcargo-ai-adoption-assessment/
├── README.md
├── decisions-log.md        # what I decided, why, and what I dropped
├── assumptions-log.md      # every number: value, source or assumption, how to validate
├── 01-discovery/
├── 02-use-cases/
├── 03-business-case/
├── 04-risk/
└── 05-adoption/
```

## Guiding principles

- **Solution-neutral.** Rank the use cases before choosing anything to build.
- **The human stays the judge.** AI prepares and flags; people decide, especially on safety and the final rate.
- **Measured, not assumed.** Every number is a source or a labelled assumption, and assumptions get validated.
- **Adoption over technology.** A tool people don't use saves nothing; the change plan matters as much as the build.

## Limitations

- Nord Cargo is fictional; its profile is built from my BA experience in breakbulk and public information.
- All volumes, hours and values are assumptions until checked. A chartering manager has been contacted for validation (pending).
- The business case uses freight revenue, not margin; margin data would make it more precise.

## Prototype: from enquiry to draft record

A candidate for the pilot, built early to see whether the idea works. It still has to be confirmed by the use-case scoring in Phase 2. An AI step reads a shipper's enquiry (email, thread, packing list or drawing) and fills the quotation fields with a source quote for each value. Ordinary code checks the quotes, calculates the freight tons, flags gaps and contradictions, and drafts the question to the shipper. A chartering manager reviews every record.

**Result:** on 45 made-up enquiries, 8 of them kept back for one final test, it met all its targets. That does not show it is ready for real use. Method, mistakes, costs and limits: [`EVALUATION.md`](EVALUATION.md). Rules: [`SPEC.md`](SPEC.md).

**See the demo** (Windows; saved results, no API key needed):

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\streamlit run app.py
```

"Try your own email" in the demo reads a new, made-up email live. It needs an Anthropic API key in `.env`, costs about USD 0.05 per email and works only on your own computer. Never paste a real enquiry.

## What comes next

The top-ranked use case from Phase 2 becomes a pilot prototype, measured against the KPIs from this assessment. Expected candidate: automating the rule-based checks and flagging missing enquiry information, to be confirmed by the scoring.

## Results

*To be added after Phase 6: findings, recommendation and the summary deck.*
