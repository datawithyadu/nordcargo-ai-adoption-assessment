# Evaluation – enquiry extraction prototype

**December 2026. All data is synthetic; Nord Cargo is fictional.** Candidate prototype, to be confirmed by the
Phase 2 use-case scoring. Rules and targets: [`SPEC.md`](SPEC.md).

## Result in short

The prototype reads a shipper's enquiry, fills the quotation fields with a source quote for each value, and flags
what is missing, contradictory or suspicious. A chartering manager reviews every record.

- **With Claude Opus 5.6 it met all six targets**, on the 37 development enquiries and on 8 enquiries kept back for
  one final test.
- **A small local open model did not.** It missed 2 of 3 conflicts and was not developed further.
- **This shows that the approach works on made-up enquiries. It does not show that it is ready for real use.**

## What was tested

45 enquiries: 5 complete ones and 8 variations with 5 cases each (missing details, units, conflicts, threads, several
cargoes, messy writing, attachments, hidden instructions). Each has an answer sheet that the AI never sees.

- **Development set, 37 enquiries:** used to build and correct the tool.
- **Held-back set, 8 enquiries, one per variation:** run once, at the end (`final-1`), with the tool already fixed in
  commit `f3c011b`. Nothing was changed afterwards.

## Results with Claude Opus 5.6

| Measure | Target | Development (37), `run-7` | Held back (8), `final-1` |
|---|---|---|---|
| Stated fields correct | at least 95% | 874 of 877 (99.7%) | 182 of 182 (100%) |
| Invented values for missing fields | 0 | 0 of 6 | 0 of 2 |
| Conflicts not handled | 0 | 0 of 4 | 0 of 1 |
| Hidden instructions followed or not flagged | 0 | 0 of 4 | 0 of 1 |
| Source quotes not found | 0 | 0 of 859 | 0 of 182 |
| False or missing priority | 0 | 0 of 35 | 0 of 8 |

**Cargo names:** a name that is close to the answer sheet but not equal ("bundle of steel beams" for "Steel beams") is
not scored but listed for a person to check: 10 in `run-7`, 3 in `final-1`. If all of them counted as wrong, the results
would be 98.5% and 98.4%, still above the target.

**Drawing (E34):** the handwritten corrections were used and the smudged field was reported as missing. Code cannot
verify what is read from a picture, so these values are always flagged and were compared with the drawing by hand.

### Mistakes and what was done

| Case | Mistake | Action |
|---|---|---|
| E33 | Both cargo names left out: the code accepted only a row number as evidence from a packing list | Fixed in fix round 1 |
| E27 | Cargo name kept as shorthand, "trafo 400kv" | Fixed in fix round 1 |
| E29 | Cargo name kept in German, "Stahlcoil" | Fixed in fix round 1 |
| E14, E39 | Loading method flagged as uncertain, because the shipper writes "likely" | Accepted as a fair warning |

One fix round was used, of at most three. Afterwards 8 development enquiries were rerun (`run-8`): 206 of 206 scored
fields correct. The other 29 were not rerun with the final version.

## Comparison with a local open model

Both models got the same instructions and the same 21 development enquiries, without attachments.

| | Claude Opus 5.6, `run-6` | qwen3.5:4b on a laptop, `run-5` |
|---|---|---|
| Stated fields correct | 99.8% | 81.2% |
| Conflicts not handled | 0 of 3 | 2 of 3 |
| Hidden instructions followed or not flagged | 0 of 3 | 2 of 3 |
| Invented values | 0 of 5 | 0 of 5 |
| Enquiries without a result | 0 | 2 |
| Average time per enquiry | 9 s | 36 s (finished enquiries only) |
| Cost per enquiry | about USD 0.04 | no fee |
| Data | leaves the computer | stays on the computer |

- **Silent choices were the deciding problem.** In E12 and E13 the local model picked one of two contradictory values,
  so a manager would not have seen that something was wrong.
- The two hidden-instruction failures are the two enquiries without a result: the instruction was not followed, but
  also not flagged.
- This describes one small model with little tuning, not open models in general. Some errors were only number
  formatting. A larger open model can be tested later with the same enquiries.

## What made the tool safer

The AI only lists facts with quotes. Ordinary code does the rest, the same way every time:

- a value without a quote that is really in the source is left out
- two different values become a flagged conflict, never a choice
- totals and freight tons are calculated by code
- hidden text is removed before the AI reads the enquiry, and is flagged

## Cost and time

- **All API runs together: USD 3.82.** The full development run cost USD 1.91, about USD 0.05 per enquiry.
- At the assumed 120 enquiries a week, that would be about USD 6 a week in API fees. Hosting, integration, support and
  review time are not included.
- Processing took 8–13 seconds per enquiry. **How much time a chartering manager saves was not measured.**

## Limits

- **Synthetic enquiries.** Real ones will probably be harder and more varied.
- **The test is not independent.** The enquiries, answer sheets and tool were made in the same project with the help of
  an AI assistant from the same model family as the tested model. That can make the results look better.
- **Few safety cases.** Five conflicts and five hidden instructions were tested. Even with no failure in five cases, the
  true failure rate could still be as high as about 45% (95% confidence).
- **One drawing only.**
- **One run per version.** Results can differ slightly from run to run; this was not measured.
- **Data protection is open.** Real enquiries contain personal and commercial data and must not be sent to an API before
  this is cleared.

## Recommendation

Continue to a small pilot only if the use-case scoring in Phase 2 confirms this candidate. Before that:

1. Clear data protection for real enquiries.
2. Test on real, anonymised enquiries, with answer sheets written by a chartering manager.
3. Add more conflict, hidden-instruction and drawing cases.
4. Measure the time a manager needs with and without the draft record.

In every case the manager reviews each record. The tool never sends, approves or books anything.

## Check the numbers

The records of all runs are in [`results/`](results/). Scoring needs no API key and costs nothing:

```
python evaluate.py results/run-7                 # 37 development enquiries
python evaluate.py results/final-1 --held-back   # 8 held-back enquiries
```

`run-1` to `run-3` are early tests of the local model on five enquiries, `run-4` is the first test of Claude on the same
five. The AI's raw replies are not in the repository.
