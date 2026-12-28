"""Demo page: a shipper's enquiry next to the draft record the prototype made from it.

    streamlit run app.py

The examples are saved results: no AI is called, so they need no API key and cost nothing. "Try your own email"
sends the pasted text to Claude, only after a click, and needs a key in .env. It works only on this computer.
"""
import html
import json
import os
import re
from pathlib import Path

import streamlit as st

import extract
from attachments import as_text
from record import CARGO, NO_PRE_CARRIAGE, build_record, read_emails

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
OWN = "own"
MAX_CHARACTERS = 8000
MAX_TRIES = 10  # per browser session
SAMPLE = """Subject: Two pumps to Mombasa

Hello, please quote for 2 pumps from Antwerp to Mombasa. Each 4.2 x 2.0 x 2.5 m, 12 t. ...

Jana Muster
Muster Pumpen GmbH (fictional)"""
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


def plain(text):
    """Text from an email must not act as formatting, links or pictures on the page."""
    return re.sub(r"([\\`*_{}\[\]()#+\-.!|<>$~:])", r"\\\1", text)


def label(item):
    return LABELS[item["field"]] + (f" ({plain(item['cargo'])})" if "cargo" in item else "")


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
    """Table rows: field, value or status, source. With several cargoes, one row per cargo."""
    fields, quotes = record["fields"], record["source_quotes"]
    lines = fields.get("cargo_lines")
    rows = []

    def add(name, field, values, prefix="", cargo=None):
        def flagged(*types):
            return any(f["type"] in types and f.get("field") in (field, "laycan" if "laycan" in field else field)
                       and f.get("cargo") == cargo for f in record["flags"])
        value, source = values[field], quotes.get(prefix + field, "")
        if value is not None:
            text = show(value) + (" (check)" if flagged("check_required", "uncertain") else "")
            if field in record["calculated_not_stated"]:
                source = "calculated from the values above"
        elif flagged("conflict"):
            text = "⚠ contradictory"
        elif field == "collect_from" and values["pre_carriage"] == NO_PRE_CARRIAGE:
            text = "– not applicable"
        else:
            text = "✗ missing" if field in record["missing_fields"] else "– open"
        rows.append({"Field": name, "Value": text, "Source in the enquiry": source})

    for field, name in group.items():
        if lines and (field in CARGO or field in lines[0]):
            for i, line in enumerate(lines):
                cargo = line["cargo_name"] or f"cargo {i + 1}"
                add(name if field == "cargo_name" else f"{name}, {cargo}", field, line, f"cargo_lines[{i}].", cargo)
        if field in fields:
            add(f"{name}, all cargoes" if lines and field in lines[0] else name, field, fields)
    return rows


def show_enquiry(text, record):
    emails = read_emails(text)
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
        st.info(f"**Urgent, says the shipper:** {plain(priority['reason'] or '')}"
                + (f" Earlier enquiry mentioned: {plain(', '.join(others))}." if others else "")
                + " The manager decides on the order of work.")
    checks = []
    for flag in record["flags"]:
        if flag["type"] == "suspicious_instruction":
            st.error(f"**Suspicious text, not followed:** “{plain(flag['quote'])}”")
        elif flag["type"] == "conflict":
            values = " or ".join(f"**{plain(show(v['value']))}** (“{plain(v['quote'])}”)" for v in flag["values"])
            st.warning(f"**Contradiction in {label(flag)}:** {values}")
        elif flag["field"] not in record["missing_fields"]:
            checks.append(label(flag))
    if checks:
        st.warning(f"**Check by a person needed:** {', '.join(checks)}")
    if record["missing_fields"]:
        st.warning(f"**Missing:** {', '.join(LABELS[f] for f in record['missing_fields'])}")
    for change in record.get("changed_fields", []):
        old = "not given" if change["old"] is None else show(change["old"])
        st.success(f"**Updated in a later email – {label(change)}:** {plain(old)} → {plain(show(change['new']))}")


def show_record(record):
    show_flags(record)
    if record["missing_details_request"]:
        st.markdown("**Draft reply to the shipper** (only a draft: the tool cannot send emails)")
        st.code(record["missing_details_request"], language=None, wrap_lines=True)
    for title, group in GROUPS.items():
        st.markdown(f"**{title}**")
        st.table([{k: plain(v) or " " for k, v in row.items()} for row in field_rows(record, group)])


def show_result(text, record):
    left, right = st.columns([5, 6], gap="large")
    with left:
        st.subheader("What the shipper sent")
        show_enquiry(text, record)
    with right:
        st.subheader("Draft record for the manager")
        show_record(record)
    st.divider()


def why_not_possible():
    """The reason why own emails cannot be read here, or None."""
    if st.get_option("server.address") not in ("localhost", "127.0.0.1"):
        return "This works only when the page runs on your own computer."
    extract.load_env()
    if not os.environ.get("ANTHROPIC_API_KEY"):
        return "This needs an API key in the file .env. The four examples work without one."
    return None


def problem_with(text, confirmed):
    if not text.strip():
        return "Please paste an email first."
    if not confirmed:
        return "Please confirm that the email is made up. Nothing was sent."
    if re.search(r"^\s*Attachments?:", text, re.MULTILINE | re.IGNORECASE):
        return "Attachments cannot be read here. Please remove the \"Attachment:\" line. Nothing was sent."
    return None


def read_with_claude(text):
    """Send the email to Claude. Returns (record or None, problem or None)."""
    try:
        reply, problem, _, usage = extract.ask_api(text, extract.anthropic.Anthropic(timeout=120))
    except extract.anthropic.AnthropicError as error:
        return None, extract.api_problem(error)
    if problem:
        return None, f"No usable answer: {problem} (cost about USD {usage['cost_usd']:.2f})"
    record = build_record("own email", text, reply)
    record["usage"] = usage
    return record, None


def own_email():
    state = st.session_state
    state.setdefault("tries", 0)
    blocked = why_not_possible()
    if blocked:
        st.info(blocked)
    left = MAX_TRIES - state.tries
    most = extract.estimate("x" * MAX_CHARACTERS)[1]
    st.warning("**Made-up emails only.** The text is sent to Anthropic. Never paste a real enquiry: it holds "
               "personal and business data.")
    with st.form("own"):
        text = st.text_area("Email text", height=260, max_chars=MAX_CHARACTERS, placeholder=SAMPLE)
        confirmed = st.checkbox("This email is made up")
        sent = st.form_submit_button("Read this email", type="primary", disabled=bool(blocked) or left <= 0)
        st.caption(f"Costs about USD 0.05 per email, at most about USD {most:.2f}. {left} of {MAX_TRIES} tries left "
                   "in this session.")
    if sent and not blocked and left > 0:
        state.pop("own_result", None)
        problem = problem_with(text, confirmed)
        if not problem:
            state.tries += 1
            with st.spinner("Claude is reading the email ..."):
                record, problem = read_with_claude(text)
            if record:
                state.own_result = (text, record)
        if problem:
            st.error(plain(problem))
    if "own_result" in state:
        text, record = state.own_result
        show_result(text, record)
        usage = record["usage"]
        st.caption(f"Read live by {usage['model']}: {usage['seconds']:.0f} seconds, about USD {usage['cost_usd']:.2f}. "
                   "There is no answer sheet for this email, so check every value yourself. Nothing is saved.")
        if "notes" in record:
            st.caption(plain(f"Left out by the checks: {record['notes']}"))


def saved_example(case):
    run, _, story = EXAMPLES[case]
    st.markdown(f"**What to look at:** {story}")
    record = load_record(case)
    show_result(extract.read_enquiry(case), record)
    usage = record["usage"]
    st.caption(f"Case {case}, {run}, {usage['model']}: {usage['seconds']:.0f} seconds, about USD {usage['cost_usd']:.2f}. "
               "On 45 made-up enquiries the prototype met its targets. That does not show it is ready for real use; "
               "see EVALUATION.md for results and limits.")


def main():
    st.set_page_config(page_title="Nord Cargo – enquiry to draft record", layout="wide")
    st.html(STYLE)
    st.title("From enquiry to draft record")
    st.write("The prototype reads a shipper's email, fills the quotation fields with a source for each value, and "
             "flags what is unclear. **A chartering manager checks every record.**")
    st.caption("Fictional case study with synthetic data. The four examples are saved results; no AI is called for them.")
    case = st.radio("Example", [*EXAMPLES, OWN], horizontal=True,
                    format_func=lambda c: "Try your own email" if c == OWN else EXAMPLES[c][1])
    if case == OWN:
        own_email()
    else:
        saved_example(case)


if __name__ == "__main__":
    main()
