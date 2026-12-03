# Nord Cargo — AI Adoption Assessment

**Where can AI shorten the breakbulk quotation cycle, is it worth it, and how do we adopt it safely?**

> **Fictional case study.** Nord Cargo is a made-up company built to be realistic. All numbers are assumptions marked in [`assumptions-log.md`](assumptions-log.md) until they are validated with an industry practitioner.

**Author:** Yadukrishnan M, Business Analyst · **Status:** Phase 1, Discovery · **Started:** December 2026

---

## The company

| | |
|---|---|
| **Company** | Nord Cargo (fictional), a breakbulk chartering operator moving project and heavy-lift cargo worldwide |
| **Size** | Mid-size: about 6 chartering managers and about 25 multipurpose and heavy-lift vessels |
| **Systems** | A SaaS chartering platform (moved from email and Excel), plus vessel spec sheets, port information and cost spreadsheets |
| **Process in focus** | Enquiry → checks → quotation → approval → negotiation |

### Weekly enquiry funnel (assumption)

| Stage | Per week |
|---|---|
| Enquiries received (shippers + brokers) | ~120 |
| Complete enough to work on | ~60 |
| Full quotations | ~25–30 |
| Bookings | ~5–8 (about 20–30% of quotations) |

The team can't check all 120 enquiries in full, so choosing which ones to pursue is part of the problem.

## The problem

Digitalisation improved how information is **stored**, not how fast the team can **act** on it. The SaaS platform holds the data but doesn't do the checking: before every quotation, a chartering manager validates seven checks by hand (enquiry complete, freight basis, lifting capacity, vessel fit, port limits, stowage, voyage cost). A quotation cycle takes **1–2 weeks** because of:

- **Incomplete enquiries:** missing dimensions, weights or dates mean several clarification rounds.
- **Late change requests:** surprises at approval send the quotation back for revision.
- **Price negotiation:** every rate revision starts another round.

**Who is affected:** the chartering managers, who spend about 3–4 hours each per week on routine checks instead of commercial work. Knock-on effects reach the approver, sales and shippers.

**Why it matters:** in breakbulk, the fastest credible quotation usually wins the cargo, and a missed check (such as an overestimated tandem-lift capacity) can lead to an unsafe lift, damaged cargo or a failed voyage.

**Scope.** In: the enquiry-to-quotation stage. Out: final rate decisions and negotiation, and every stage after booking.

Full problem statement and requirements: [Breakbulk Booking Assistant — Requirements](https://claude.ai/artifact/FuYmwv6qRkssrDRtucv4vK)

## Approach

| Phase | What I do | Output |
|---|---|---|
| 0 · Setup | Company, process, problem statement, repo, logs | This README, decisions and assumptions logs |
| 1 · Discovery | Company profile, stakeholders, as-is process map, pain points, baseline numbers, practitioner check | `01-discovery/` |
| 2 · Use cases | 8–10 AI use cases along the process, scored on value, effort, data readiness and risk | `02-use-cases/` (scoring sheet, value-vs-effort matrix) |
| 3 · Business case | To-be process, costs, benefits, ROI and payback (best, expected, worst), sensitivity check | `03-business-case/` |
| 4 · Risk & compliance | GDPR, EU AI Act classification, human-in-the-loop points, risk register | `04-risk/` |
| 5 · Pilot & adoption | Pilot scope, KPIs and go/no-go rule, change and training plan, rollout, adoption tracking | `05-adoption/` |
| 6 · Packaging | Findings story, 10-slide summary deck, retro | README results section, `deck/` |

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

- **The human stays the judge.** AI prepares and flags; the chartering manager decides, especially on safety, stowage and the final rate.
- **Safety checks are code, not LLM.** Lifting capacity, vessel fit and port limits must give the same answer every time.
- **Measured, not assumed.** Every number is tagged as a source or an assumption, and the assumptions get validated.
- **Adoption over technology.** A tool that people don't use saves nothing; the change plan matters as much as the build.

## What comes next

The top-ranked use case becomes the pilot: the **Breakbulk Booking Assistant**, a prototype that runs the rule-based checks in code, flags missing information and drafts clarification emails, measured against the KPIs from this assessment.

## Results

*To be added after Phase 6: findings, recommendation and the summary deck.*
