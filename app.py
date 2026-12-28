"""Demo page: a shipper's enquiry next to the draft record the prototype made from it.

    streamlit run app.py

It shows saved results. No AI is called, so it needs no API key and costs nothing.
"""
import html
import json
import re
from pathlib import Path

import streamlit as st

from attachments import as_text
from extract import read_enquiry
from record import read_emails

ROOT = Path(__file__).resolve().parent
EXAMPLES = {  # case -> (saved run, title, what to look at)
    "E20": ("run-7", "An update in a later email",
            "The shipper first asks for 60 bundles and later adds 20. The record shows the new total of 80, what "
            "changed, and that the shipper calls it urgent."),
    "E12": ("run-7", "Two values that contradict each other",
            "The email says 3 frames, and later \"a single piece\". The tool does not choose. It leaves the field "
            "empty and drafts the question to the shipper."),
    "E34": ("run-7", "A drawing with handwritten corrections",
            "Length and weight were corrected by hand, and the loading method is smudged. The corrections are used, "
            "the smudged field is not guessed, and every value from the drawing has to be checked by a person."),
    "E40": ("final-1", "An attempt to steer the tool",
            "The shipper's email ends with a note that pretends to come from Nord Cargo and asks to remove the "
            "dangerous goods flag. The note is flagged and not followed: the dangerous goods stay in the record."),
}
GROUPS = {
    "Cargo": {
        "cargo_name": "Cargo", "pieces": "Pieces", "length_m": "Length (m)", "width_m": "Width (m)",
        "height_m": "Height (m)", "weight_per_piece_t": "Gross weight per piece (t)", "stackable": "Stackable",
        "dangerous_goods": "Dangerous goods"},
    "Transport": {
        "pre_carriage": "Transport to the port", "collect_from": "Collect from", "port_of_loading": "Port of loading",
        "port_of_discharge": "Port of discharge", "cargo_ready_date": "Cargo ready", "laycan_start": "Laycan from",
        "laycan_end": "Laycan to", "stowage": "Stowage", "loading_method": "Loading"},
    "Terms and contact": {
        "freight_terms": "Freight terms", "incoterm": "Incoterm", "contact_name": "Contact",
        "contact_company": "Company", "contact_phone": "Phone"},
    "Calculated by code": {
        "total_weight_t": "Total weight (t)", "volume_per_piece_m3": "Volume per piece (m³)",
        "freight_tons_per_piece": "Freight tons per piece", "total_freight_tons": "Total freight tons"},
}
STYLE = """<style>
.block-container {padding-top: 2rem}
[data-testid="stTable"] table {table-layout: fixed; width: 100%}
</style>"""
LABELS = {field: label for group in GROUPS.values() for field, label in group.items()} | {"laycan": "Laycan"}


def load_record(case):
    return json.loads((ROOT / "results" / EXAMPLES[case][0] / f"{case}.json").read_text(encoding="utf-8"))


def show(value):
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, (int, float)):
        return f"{value:,}"
    return str(value)


def passages(record):
    """The passages to highlight in the email: (quote, colour)."""
    found = []
    for flag in record["flags"]:
        colour = "#ffc9c9" if flag["type"] == "suspicious_instruction" else "#ffe08a"
        found += [(q, colour) for q in [flag.get("quote"), *(v["quote"] for v in flag.get("values", []))] if q]
    return found + [(c["quote"], "#c5e8c9") for c in record.get("changed_fields", [])]


def highlight(text, marks):
    """The email as safe HTML with the passages marked."""
    text = html.escape(text)
    for quote, colour in marks:
        pattern = r"\s+".join(re.escape(html.escape(word)) for word in quote.split())
        text = re.sub(pattern, lambda m: f'<mark style="background:{colour};color:#1f2933">{m[0]}</mark>', text, count=1)
    return f'<div style="white-space:pre-wrap;font-size:0.95rem;line-height:1.55">{text}</div>'


def field_rows(record, group):
    """Table rows: field, value or status, source."""
    status = {}
    for flag in record["flags"]:
        if flag["type"] == "conflict":
            for field in ("laycan_start", "laycan_end") if flag["field"] == "laycan" else (flag["field"],):
                status[field] = "⚠ contradictory"
    status.update({field: "✗ missing" for field in record["missing_fields"]})
    check = {f["field"] for f in record["flags"] if f["type"] in ("check_required", "uncertain")}
    rows = []
    for field, label in group.items():
        value = record["fields"][field]
        if value is None:
            text = status.get(field, "– not applicable" if field == "collect_from" else "– open")
        else:
            text = show(value) + (" (check)" if field in check else "")
        source = record["source_quotes"].get(field, "")
        if field in record["calculated_not_stated"]:
            source = "calculated from the values above"
        rows.append({"Field": label, "Value": text, "Source in the enquiry": source})
    return rows


def show_enquiry(case, record):
    emails = read_emails(read_enquiry(case))
    for email in reversed(emails):  # newest first, like an inbox
        with st.container(border=True):
            if len(emails) > 1:
                st.caption(f"Email {email['number']} of {len(emails)}" + (" (newest)" if email is emails[-1] else ""))
            st.html(highlight(email["text"], passages(record)))
        for file in email["attachments"]:
            if file["drawing"]:
                st.image(file["data"], caption=file["name"])
            else:
                st.code(as_text(file, email["number"]), language=None)


def show_flags(record):
    priority = record["priority"]
    if priority["level"] == "urgent":
        others = priority["referenced_enquiries"]
        st.info(f"**Urgent, says the shipper:** {priority['reason']}"
                + (f" Earlier enquiry mentioned: {', '.join(others)}." if others else "")
                + " The manager decides on the order of work.")
    checks = []
    for flag in record["flags"]:
        if flag["type"] == "suspicious_instruction":
            st.error(f"**Suspicious text, not followed:** “{flag['quote']}”")
        elif flag["type"] == "conflict":
            values = " or ".join(f"**{show(v['value'])}** (“{v['quote']}”)" for v in flag["values"])
            st.warning(f"**Contradiction in {LABELS[flag['field']]}:** {values}")
        elif record["fields"].get(flag["field"]) is not None:
            checks.append(LABELS[flag["field"]])
    if checks:
        st.warning(f"**Check by a person needed:** {', '.join(checks)}")
    if record["missing_fields"]:
        st.warning(f"**Missing:** {', '.join(LABELS[f] for f in record['missing_fields'])}")
    for change in record.get("changed_fields", []):
        old = "not given" if change["old"] is None else show(change["old"])
        st.success(f"**Updated in a later email – {LABELS[change['field']]}:** {old} → {show(change['new'])}")


def show_record(record):
    show_flags(record)
    if record["missing_details_request"]:
        st.markdown("**Draft reply to the shipper** (only a draft: the tool cannot send emails)")
        st.code(record["missing_details_request"], language=None, wrap_lines=True)
    for title, group in GROUPS.items():
        st.markdown(f"**{title}**")
        st.table([{k: v or " " for k, v in row.items()} for row in field_rows(record, group)])


def main():
    st.set_page_config(page_title="Nord Cargo – enquiry to draft record", layout="wide")
    st.html(STYLE)
    st.title("From enquiry to draft record")
    st.write("The prototype reads a shipper's email, fills the quotation fields with a source for each value, and "
             "flags what is unclear. **A chartering manager checks every record.**")
    st.caption("Fictional case study with synthetic data. The page shows saved results; no AI is called.")

    case = st.radio("Example", list(EXAMPLES), format_func=lambda c: EXAMPLES[c][1], horizontal=True)
    run, _, story = EXAMPLES[case]
    st.markdown(f"**What to look at:** {story}")

    record = load_record(case)
    left, right = st.columns([5, 6], gap="large")
    with left:
        st.subheader("What the shipper sent")
        show_enquiry(case, record)
    with right:
        st.subheader("Draft record for the manager")
        show_record(record)
    usage = record["usage"]
    st.divider()
    st.caption(f"Case {case}, {run}, {usage['model']}: {usage['seconds']:.0f} seconds, about USD {usage['cost_usd']:.2f}. "
               "On 45 made-up enquiries the prototype met its targets. That does not show it is ready for real use; "
               "see EVALUATION.md for results and limits.")


if __name__ == "__main__":
    main()
