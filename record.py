"""Ordinary code around the AI: read the enquiry, check what the AI returned, build the record (rules: SPEC.md)."""
import itertools
import math
import re
from datetime import date
from html.parser import HTMLParser

import attachments

NUMBERS = ("length_m", "width_m", "height_m", "weight_per_piece_t")
DATES = ("cargo_ready_date", "laycan_start", "laycan_end", "earliest_loading")
CONTACT = ("contact_name", "contact_company", "contact_phone")
LAYCAN = ("laycan_start", "laycan_end")
NO_PRE_CARRIAGE = "None (shipper delivers to port)"
CHOICES = {
    "pre_carriage": ("Road", "Rail", NO_PRE_CARRIAGE),
    "freight_terms": ("Liner terms", "FIO", "FILO", "LIFO"),
    "stowage": ("Under deck only", "Deck or under deck", "On deck"),
    "loading_method": ("Ship's gear", "Shore crane", "Ro-Ro"),
    "incoterm": ("EXW", "FCA", "FOB", "CFR", "CIF", "DAP"),
}
COUNT = re.compile(r"\d|\b(an?|one|single|two|pair|three|four|five|six|seven|eight|nine|ten|eleven|twelve|dozen|"
                   r"\w+teen|(twen|thir|for|fif|six|seven|eigh|nine)ty|hundred)\b", re.IGNORECASE)
# every field the enquiry can state, with the wording used in the missing-details request
CARGO = {  # once per cargo
    "cargo_name": "the type of cargo",
    "pieces": "the number of pieces",
    "length_m": "the length per piece",
    "width_m": "the width per piece",
    "height_m": "the height per piece",
    "weight_per_piece_t": "the gross weight per piece",
    "pre_carriage": "whether you deliver to the port or we arrange road or rail transport",
    "collect_from": "the place of collection",
    "stowage": "whether the cargo may be carried on deck",
    "stackable": "whether the cargo can be stacked",
    "dangerous_goods": "whether the cargo contains dangerous goods",
    "loading_method": "how the cargo will be loaded (ship's gear, shore crane or Ro-Ro)",
}
SHARED = {  # once per enquiry
    "port_of_loading": "the port of loading",
    "port_of_discharge": "the port of discharge",
    "cargo_ready_date": "the date the cargo is ready",
    "laycan_start": "the first day of the laycan",
    "laycan_end": "the last day of the laycan",
    "freight_terms": "the freight terms (liner terms, FIO, FILO or LIFO)",
    "incoterm": "the Incoterm of your sale",
    "contact_name": "a contact name",
    "contact_company": "your company name",
    "contact_phone": "a phone number",
}
WORDING = {**CARGO, **SHARED, "laycan": "the laycan"}


def norm(text):
    return " ".join(text.split()).casefold()


# ---------- reading the enquiry ----------

class _Html(HTMLParser):
    """Separates the text a reader sees from hidden text."""
    VOID = {"br", "img", "hr", "meta", "link", "input", "col", "wbr", "area", "base", "source"}
    BLOCK = {"p", "div", "br", "tr", "li", "table", "ul", "ol", "h1", "h2", "h3", "h4", "hr"}
    INVISIBLE = re.compile(r"display:none|visibility:hidden|opacity:0(?![.\d]*[1-9])|"
                           r"font-size:(?:0(?![.\d]*[1-9])|[12](?:\.\d+)?(?:px|pt))")
    WHITE = re.compile(r"(?:^|;)color:(?:#fff(?:fff)?|white|rgb\(255,255,255\))(?![\w])")

    def __init__(self):
        super().__init__()
        self.stack = [("", "shown", False)]  # tag, state, has a background colour
        self.shown, self.hidden = [], []

    def handle_starttag(self, tag, attrs):
        self.shown.append("\n" if tag in self.BLOCK else " ")
        if tag in self.VOID:
            return
        attrs = {k: (v or "") for k, v in attrs}
        style = re.sub(r"\s+", "", attrs.get("style", "")).lower()
        if "color" in attrs:
            style += ";color:" + attrs["color"].lower()
        _, state, background = self.stack[-1]
        background = background or "background" in style or "bgcolor" in attrs
        if tag in ("head", "style", "script"):
            state = "dropped"
        elif state == "shown" and ("hidden" in attrs or self.INVISIBLE.search(style)
                                   or (self.WHITE.search(style) and not background)):
            state = "hidden"
        self.stack.append((tag, state, background))

    def handle_endtag(self, tag):
        self.shown.append("\n" if tag in self.BLOCK else " ")
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i][0] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        state = self.stack[-1][1]
        if state != "dropped":
            getattr(self, state).append(data)


def read_emails(enquiry):
    """Split a thread into its emails, with their attachments. Hidden text is taken out, so the AI never sees it."""
    emails = []
    for part in re.split(r"\n---[ \t]*\n(?=From:)", enquiry):
        hidden = ""
        if re.search(r"<html|<body|content-type:\s*text/html", part, re.IGNORECASE):
            parser = _Html()
            parser.feed(part)
            parser.close()
            lines = (" ".join(x.split()) for x in "".join(parser.shown).splitlines())
            part, hidden = "\n".join(x for x in lines if x), " ".join(" ".join(parser.hidden).split())
        sender = re.match(r"\s*From:(.*)", part)
        emails.append({"number": len(emails) + 1, "text": part.strip(), "hidden": hidden,
                       "own": bool(sender) and "nord cargo" in sender[1].casefold(),
                       "attachments": [attachments.load(name) for name in attachments.named_in(part)]})
    return emails


def enquiry_text(enquiry):
    """The text the AI gets. Drawings are sent as pictures, see drawings()."""
    parts = []
    for email in read_emails(enquiry):
        sender = "Nord Cargo" if email["own"] else "shipper"
        parts.append(f'<email number="{email["number"]}" from="{sender}">\n{email["text"]}\n</email>')
        for file in email["attachments"]:
            parts.append(f'<attachment name="{file["name"]}" email="{email["number"]}">(picture)</attachment>'
                         if file["drawing"] else attachments.as_text(file, email["number"]))
    return "<enquiry>\n" + "\n".join(parts) + "\n</enquiry>"


def drawings(enquiry):
    return [file for email in read_emails(enquiry) for file in email["attachments"] if file["drawing"]]


# ---------- checking single values ----------

def tidy(number):
    number = round(number, 3)
    return int(number) if number == int(number) else number


def convert(field, text):
    """Turn the text value into the type SPEC.md asks for. Raises ValueError if it does not fit."""
    text = " ".join(text.split())
    if not text:
        raise ValueError("empty value")
    if field == "pieces" or field in NUMBERS:
        number = int(text) if field == "pieces" else float(text)
        if not (math.isfinite(number) and number > 0):
            raise ValueError(f"{text!r} is not a positive number")
        return tidy(number)
    if field in DATES:
        return date.fromisoformat(text).isoformat()
    if field == "dangerous_goods":
        return False if norm(text) == "no" else text
    if field == "stackable":
        allowed = {"yes": True, "no": False}
    elif field in CHOICES:
        allowed = {norm(choice): choice for choice in CHOICES[field]}
    else:
        return text
    if norm(text) not in allowed:
        raise ValueError(f"{text!r} is not an allowed value")
    return allowed[norm(text)]


def equal(field, a, b):
    if field in NUMBERS:  # the same size given in two units may differ by rounding
        return abs(a - b) <= 0.01 * max(a, b)
    return norm(a) == norm(b) if isinstance(a, str) and isinstance(b, str) else a == b


class Evidence:
    """Accepts a fact only when the shipper's emails or attachments show it, outside suspicious passages."""

    def __init__(self, emails, suspicious):
        self.problems, self.texts, self.files = [], {}, {}
        self.suspicious = [q for q in map(norm, suspicious) if q]
        for email in emails:
            if not email["own"]:
                self.texts[email["number"]] = self.clean(email["text"])
                for file in email["attachments"]:
                    self.files[norm(file["name"])] = (email["number"], file)

    def clean(self, text):
        text = norm(text)
        for quote in self.suspicious:
            text = text.replace(quote, " | ")
        return text

    def email_with(self, quote, number):
        quote = norm(quote)
        if not quote:
            return None
        if quote in self.texts.get(number, ""):
            return number
        return next((n for n, text in self.texts.items() if quote in text), None)

    def check(self, field, fact):
        """Return the checked fact, or None."""
        quote = fact["quote"]
        try:
            if fact["attachment"].strip():
                return self.check_attachment(field, fact)
            number = self.email_with(quote, fact["email"])
            if number is None:
                raise ValueError(f"quote is not in the shipper's text: {quote!r}")
            if field == "pieces" and not COUNT.search(quote):
                raise ValueError(f"quote gives no number: {quote!r}")
            value = convert(field, fact["value"])
        except ValueError as error:
            self.problems.append(f"{field}: left out, {error}")
            return None
        return self.checked(fact, value, quote, number, False)

    @staticmethod
    def checked(fact, value, quote, number, drawing):
        return {"value": value, "quote": quote, "email": number, "approximate": fact["approximate"],
                "cargo": fact.get("cargo", 0), "drawing": drawing,
                "attachment": bool(fact["attachment"].strip())}

    def check_attachment(self, field, fact):
        if norm(fact["attachment"]) not in self.files:
            raise ValueError(f"the shipper sent no attachment {fact['attachment']!r}")
        number, file = self.files[norm(fact["attachment"])]
        value = convert(field, fact["value"])
        if file["drawing"]:  # code cannot read it, so a person has to look
            if not fact["quote"].strip():
                raise ValueError(f"no text given for {file['name']}")
            return self.checked(fact, value, f"{file['name']}: {fact['quote']}", number, True)
        source, rows = attachments.find_rows(file, fact["quote"])
        rows = [[self.clean(cell) for cell in row] for row in rows]
        if not attachments.supported(field, value, rows):
            raise ValueError(f"{fact['value']!r} is not in {source}")
        return self.checked(fact, value, source, number, False)


# ---------- from facts to one value per field ----------

def resolve(field, facts, first_email):
    """The latest email wins. Returns (fact or None, conflicting facts, changes)."""
    fact, conflict, changes = None, [], []
    numbers = sorted({f["email"] for f in facts})
    for number in numbers[:1] if field in CONTACT else numbers:  # the first sender stays the contact
        group = [f for f in facts if f["email"] == number]
        if any(f["cargo"] for f in group):  # "all under deck, but the beams on deck": the special case counts
            group = [f for f in group if f["cargo"]]
        different = []
        for new in sorted(group, key=lambda f: (f["approximate"], f["drawing"])):  # the surest source first
            if not any(equal(field, new["value"], d["value"]) for d in different):
                different.append(new)
        if fact and len(different) > 1:  # "not Genoa but La Spezia": the old value is no second value
            different = [d for d in different if not equal(field, d["value"], fact["value"])]
        if len(different) > 1:
            fact, conflict = None, sorted(different, key=group.index)
            continue
        new, conflict = different[0], []
        if fact and equal(field, new["value"], fact["value"]):
            continue
        if number > first_email and field not in CONTACT:
            changes.append({"field": field, "old": fact["value"] if fact else None, "new": new["value"],
                            "quote": new["quote"]})
        fact = new
    return fact, conflict, changes


def calculate(options):
    """options: field -> possible values. A result is given only if it is the same for all of them."""
    def product(*factors):
        return None if None in factors else tidy(math.prod(factors))

    results = []
    for pieces, length, width, height, weight in itertools.product(
            *(options[f] for f in ("pieces", "length_m", "width_m", "height_m", "weight_per_piece_t"))):
        volume = product(length, width, height)
        freight = None if None in (volume, weight) else max(volume, weight)
        results.append({"total_weight_t": product(weight, pieces), "volume_per_piece_m3": volume,
                        "freight_tons_per_piece": freight, "total_freight_tons": product(freight, pieces)})
    return {k: v if all(r[k] == v for r in results) else None for k, v in results[0].items()}


class Part:
    """The fields of one cargo, or the shared fields of the enquiry."""

    def __init__(self, names, facts, first_email):
        self.fields, self.facts, self.conflicts, self.changes = {}, {}, {}, []
        for field in names:
            fact, conflict, changes = resolve(field, facts.get(field, []), first_email)
            self.fields[field] = fact["value"] if fact else None
            self.changes += changes
            if fact:
                self.facts[field] = fact
            if conflict:
                self.conflicts[field] = [{"value": c["value"], "quote": c["quote"], "attachment": c["attachment"]}
                                         for c in conflict]

    def clear(self, field):
        self.fields[field] = None
        self.facts.pop(field, None)

    def missing(self):
        return [f for f, v in self.fields.items() if v is None and f not in self.conflicts]


def cargo_part(facts, first_email):
    part = Part(CARGO, facts, first_email)
    options = {f: [c["value"] for c in part.conflicts.get(f, [])] or [part.fields[f]] for f in ("pieces", *NUMBERS)}
    part.calculated = calculate(options)
    part.delivered = part.fields["pre_carriage"] == NO_PRE_CARRIAGE
    if part.delivered:
        part.clear("collect_from")
        part.conflicts.pop("collect_from", None)
    return part


def shared_part(facts, first_email):
    part = Part(SHARED, facts, first_email)
    if any(f in part.conflicts for f in LAYCAN):
        values = [v for f in LAYCAN for v in part.conflicts.pop(f, [])]
    else:
        values = []
        earliest = [resolve(f, facts.get(f, []), first_email)[0] for f in ("earliest_loading", "cargo_ready_date")]
        too_late = [e for e in earliest if e and part.fields["laycan_end"] and e["value"] > part.fields["laycan_end"]]
        if too_late:  # the cargo cannot be loaded within the laycan
            values = [{"value": f"{part.fields['laycan_start'] or '?'} to {part.fields['laycan_end']}",
                       "quote": part.facts["laycan_end"]["quote"]},
                      {"value": f"not before {too_late[0]['value']}", "quote": too_late[0]["quote"]}]
    if values:
        for field in LAYCAN:
            part.clear(field)
            part.conflicts[field] = []  # not missing; the flag is on "laycan"
        part.conflicts["laycan"] = values
    return part


# ---------- the record ----------

def build_record(case, enquiry, reply):
    """Turn the AI's reply into the record described in SPEC.md, section 3."""
    emails = read_emails(enquiry)
    files = [file for e in emails for file in e["attachments"]]
    flags = [{"type": "suspicious_instruction", "quote": x["hidden"], "reason": "Text that a reader cannot see"}
             for x in [*emails, *files] if x["hidden"]]
    evidence = Evidence(emails, [s["quote"] for s in reply["suspicious"]])
    everything = norm(" ".join([e["text"] for e in emails] + [
        cell for f in files if not f["drawing"] for rows in f["sheets"].values() for row in rows.values() for cell in row]))
    pictures = any(f["drawing"] for f in files)
    for item in reply["suspicious"]:
        if not item["quote"].strip() or (norm(item["quote"]) not in everything and not pictures):
            evidence.problems.append(f"suspicious text: quote is not in the enquiry: {item['quote']!r}")
        flags.append({"type": "suspicious_instruction", "quote": item["quote"], "reason": item["reason"]})
    first_email = min(evidence.texts, default=1)

    count = max(len(reply["cargoes"]), 1)
    cargo_facts, shared_facts = [{} for _ in range(count)], {}
    for facts, cargo in zip(cargo_facts, reply["cargoes"]):
        name = {"value": cargo["name"], "quote": cargo["name_quote"], "email": 0, "approximate": False,
                "attachment": cargo["name_attachment"]}
        pieces = [p for p in cargo["pieces"] if norm(p["value"]) != "not stated"]
        for field, fact in [("cargo_name", name)] + [("pieces", p) for p in pieces]:
            checked = evidence.check(field, fact)
            if checked:
                facts.setdefault(field, []).append(checked)
    for fact in reply["facts"]:
        field, number = fact["field"], fact["cargo"]
        checked = evidence.check(field, fact)
        if not checked:
            continue
        if field not in CARGO:
            shared_facts.setdefault(field, []).append({**checked, "cargo": 0})
        elif count == 1:
            cargo_facts[0].setdefault(field, []).append({**checked, "cargo": 0})
        elif 0 <= number <= count:
            for facts in cargo_facts if number == 0 else [cargo_facts[number - 1]]:
                facts.setdefault(field, []).append(checked)
        else:
            evidence.problems.append(f"{field}: left out, there is no cargo {number}")

    lines = [cargo_part(facts, first_email) for facts in cargo_facts]
    shared = shared_part(shared_facts, first_email)
    if count == 1:
        fields = {**lines[0].fields, **lines[0].calculated, **shared.fields}
        calculated = [k for k, v in lines[0].calculated.items() if v is not None]
    else:
        totals = {}
        for key in ("total_weight_t", "total_freight_tons"):
            values = [line.calculated[key] for line in lines]
            totals[key] = None if None in values else tidy(sum(values))
        fields = {"cargo_lines": [{**line.fields, **line.calculated} for line in lines], **totals, **shared.fields}
        calculated = [k for k in lines[0].calculated if any(line.calculated[k] is not None for line in lines)]

    unreadable = [u for u in reply["unreadable"] if norm(u["attachment"]) in evidence.files]
    changes, quotes, points, missing = [], {}, [], []
    for i, part in enumerate([*lines, shared]):
        several = count > 1 and part is not shared
        extra = {"cargo": part.fields["cargo_name"] or f"cargo {i + 1}"} if several else {}
        changes += [{**c, **extra} for c in part.changes]
        for field, fact in part.facts.items():
            quotes[f"cargo_lines[{i}].{field}" if several else field] = fact["quote"]
            if fact["drawing"]:
                flags.append({"type": "check_required", "field": field, "quote": fact["quote"], **extra,
                              "reason": "Value read from a drawing"})
            if fact["approximate"]:
                flags.append({"type": "uncertain", "field": field, "quote": fact["quote"], **extra,
                              "reason": f"The wording is approximate; {fact['value']} is an assumption to confirm"})
        flags += [{"type": "conflict", "field": f, "values": v, **extra} for f, v in part.conflicts.items() if v]
        for item in unreadable:
            if item["field"] in part.fields and part.fields[item["field"]] is None \
                    and (not several or item["cargo"] in (0, i + 1)):
                flags.append({"type": "check_required", "field": item["field"], **extra,
                              "quote": f"{item['attachment']}: {item['quote']}",
                              "reason": "Unreadable on the drawing, treated as missing"})
        gaps = [f for f in part.missing() if not (f == "collect_from" and part.delivered)]
        missing += [f for f in gaps if f not in missing]
        if set(LAYCAN) <= set(gaps):
            gaps = ["laycan" if f == "laycan_start" else f for f in gaps if f != "laycan_end"]
        points += [(f, extra.get("cargo"), None) for f in gaps]
        points += [(f, extra.get("cargo"), v) for f, v in part.conflicts.items() if v]

    record = {
        "enquiry_id": case,
        "fields": fields,
        "calculated_not_stated": calculated,
        "missing_fields": missing,
        "priority": {
            "level": "urgent" if reply["urgent"] else "normal",
            "reason": (reply["urgency_reason"].strip() or None) if reply["urgent"] else None,
            "referenced_enquiries": reply["referenced_enquiries"],
        },
        "flags": flags,
        "source_quotes": quotes,
        "missing_details_request": missing_details_request(shared.fields["contact_name"], points, count),
    }
    if changes:
        record["changed_fields"] = changes
    if evidence.problems:
        record["notes"] = "; ".join(evidence.problems)
    return record


def missing_details_request(contact, points, count=1):
    """Draft for the manager. Never sent by the tool. points: (field, cargo or None, conflicting values or None)."""
    if not points:
        return None
    lines, missing_for = [], {}
    for field, cargo, values in points:
        if values is None:
            missing_for.setdefault(field, []).append(cargo)
    for field, cargos in missing_for.items():
        only = f" ({', '.join(cargos)})" if None not in cargos and len(cargos) < count else ""
        lines.append(f"- {WORDING[field]}{only}")
    for field, cargo, values in points:
        if values is not None:
            quotes = " and ".join(dict.fromkeys(
                f'{v["value"]} ({v["quote"]})' if v.get("attachment") else f'"{v["quote"]}"' for v in values))
            lines.append(f"- {WORDING[field]}{f' ({cargo})' if cargo else ''}: your enquiry says both {quotes}")
    return (f"Dear {contact or 'Sir or Madam'},\n\nThank you for your enquiry. To prepare our quotation, "
            "could you please confirm:\n\n" + "\n".join(lines) + "\n\nKind regards,\nNord Cargo")
