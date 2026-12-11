#!/usr/bin/env python3
"""Validate a TDLS-AI Vendor Declaration against its schema (JSON Schema 2020-12), or convert an outside record.

Install: pip install jsonschema rfc3339-validator
Usage:   python3 validate-0.3.2.py tdls-ai-vendor-declaration.schema.json declaration.json
         python3 validate-0.3.2.py convert record.json
         python3 validate-0.3.2.py bridge-croissant croissant.json
         python3 validate-0.3.2.py read-license license-reading.json [--declaration declaration.json] [--tsr token.tsr]
Exit 0 when valid; 1 with every error listed when not; 2 when the validator cannot
run. The validator refuses to run without the date and date-time format checks, or
with a library whose date check accepts a date that is not written YYYY-MM-DD.

convert reads a record in the form of OASIS Data Provenance Metadata Version 1.0
(Committee Specification Draft 01) and prints a partial declaration. It moves text
only: it prints each field it carried, writes the Use elements consent and copyright
into rights_basis.basis_detail, and leaves the rest, among them the Use element
classification and the Provenance element sub-provenance, for the vendor. A
converted declaration is incomplete and unsigned. It meets no tier until a named person
at the vendor completes and signs it. Exit 0 when a partial declaration was printed.

Version 0.3.1 of this file adds two commands; the declaration schema stays at 0.3.0.
bridge-croissant reads a dataset description in the form of the MLCommons Croissant
Format Specification, Version 1.1, and prints a partial declaration by the croissant-1.1
rows of the crosswalk, then lists each unwritten Annex A block, marked missing or
partial. read-license reads a license reading file, the buyer's own input: the license
form, the clauses and parameters invoked, the buyer's requirement and tier pairs and
no-gap list for the Specifications Pin, the declaration hash and address written in the
Pin where the buyer records them (pin.declaration_sha256, pin.declaration_address), and
each party to the transaction that holds one of five roles (vendor,
de_identification_provider, redaction_provider, broker, marketplace). It checks the
declaration's form against the schema beside this script and reports, warranty by
warranty, which blocks of the declaration are populated. It marks with [pin] these
answers of the declaration, which contradict the Pin as the buyer's file would fill it:
an unsigned or nonconforming declaration, a recorded hash that is another file's, a pair
whose block is empty, a pair at tier A, or the pair R4:met, with no attestation offered
or with a failing condition of R4, a pair on R3 above the vendor's stated tier, a pair
on R5 with an element of the package marked false, and each entry that is, or begins
with, unknown, not measured, not checked, not-measured, not-done, not-stated or
none-stated under a requirement on the buyer's no-gap list. Where a line is marked, the
filled Pin is withheld. Where an attestation is offered and the attester's name equals
the name of a party in the buyer's file, or the fee was fixed after the result, or the
fee depends on the finding, the sale or the price, it prints that a condition of R4
fails and names the input; it leaves the attester's stated relationships and prior
engagements for the buyer to read. With --tsr it prints the SHA-256 of the token file
and says whether the content type of a time-stamp token and the declaration's SHA-256
digest are present in it; the token's structure and signature are left for openssl ts
-verify. Scoring is the buyer's, under Part 5. Exit 0 when every check it runs passes; 1
when any fails; 2 when an input is of the wrong kind or the form check cannot run.
MIT License.
"""
# Version 0.3.2 of this file. With jsonschema 4.26.0 on Python 3.13, it prints what version 0.3.1
# prints and exits with the same code, apart from the text of a Python traceback, with three
# exceptions: the usage text names this file; where the buyer's file lists no-gap requirements,
# read-license stops with exit 2 at a gap answer under a path longer than 1,024 characters; and where
# an input is nested so deeply that 0.3.1 runs out of Python's recursion depth, this file runs out at
# the same or a greater depth, or gives the answer; where Python cannot read a file for its depth,
# this file stops with exit 2 and the line "FILE is nested too deeply to read".
# Against the declaration schema in this folder, it checks a long run of spaces in an answer the
# schema checks against a pattern, a long run of full stops after a gap answer, and a list of values
# of mixed kinds where the schema asks for distinct values, in time that grows in step with their
# size.
import json, sys

# On some paths this file calls a few functions more deeply than 0.3.1 does. It allows fifty more
# levels of recursion than Python's limit at start, for those frames.
sys.setrecursionlimit(sys.getrecursionlimit() + 50)

def cannot_run(message):
    print(message, file=sys.stderr)
    sys.exit(2)

def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except OSError as e:
        cannot_run(f"cannot read {path}: {e.strerror}")
    except ValueError as e:
        cannot_run(f"cannot read {path} as JSON: {e}")
    except RecursionError:
        cannot_run(f"{path} is nested too deeply to read")

def first_text(value):
    """The first plain string inside an OASIS value (a string, a list, or an object with a description)."""
    if isinstance(value, str):
        return value.strip() or None
    if isinstance(value, list):
        for item in value:
            found = first_text(item)
            if found:
                return found
    if isinstance(value, dict):
        for key in ("legal-name", "name", "long-description", "content", "value", "code"):
            found = first_text(value.get(key))
            if found:
                return found
    return None

def all_text(value):
    out = []
    for item in (value if isinstance(value, list) else [value]):
        found = first_text(item)
        if found and found not in out:
            out.append(found)
    return out

def from_oasis(path):
    rec = load(path)
    if not isinstance(rec, dict) or not isinstance(rec.get("source"), dict):
        cannot_run(f"{path} is not a Data Provenance Metadata record: no \"source\" object")
    src, prov, use = rec["source"], rec.get("provenance") or {}, rec.get("use") or {}
    comp, notes = {}, []
    def put(target, key, value, origin, cls):
        if value:
            target[key] = value
            notes.append(f"{origin} -> components[].{key if target is comp else 'rights_basis.' + key} ({cls})")
    ident = src.get("id")
    put(comp, "component_id", first_text((ident or {}).get("uuids") if isinstance(ident, dict) else ident) or first_text(src.get("name") or src.get("title")), "source.id", "carried")
    about = src.get("about") if "about" in src else src.get("description")
    put(comp, "description", first_text(src.get("name") or src.get("title")) if not about else first_text(about), "source.description", "carried")
    put(comp, "source", "; ".join(all_text(prov.get("source")) + all_text(src.get("issuer"))), "provenance.source, source.issuer", "stricter")
    put(comp, "collection_method", "; ".join(all_text(prov.get("generation-method"))), "provenance.generation-method", "carried")
    put(comp, "custodians", all_text(prov.get("origin")), "provenance.origin", "stricter")
    rights = {}
    put(rights, "terms_traveling", "; ".join(all_text(use.get("license"))), "use.license", "carried")
    consent = all_text(use.get("consents") if "consents" in use else use.get("consent"))
    put(rights, "basis_detail", "; ".join(consent + all_text(use.get("copyright"))), "use.consent, use.copyright", "stricter")
    if rights:
        comp["rights_basis"] = rights
    partial = {"schema_version": "0.3.0", "components": [comp]}
    risk = all_text([t.get("tool-used") if isinstance(t, dict) else t for t in (use.get("data-risk-reducing") or [])])
    if risk:
        partial["de_identification"] = {"method": "; ".join(risk)}
        notes.append("use.data-risk-reducing -> de_identification.method (stricter)")
    print(json.dumps(partial, indent=2, ensure_ascii=False))
    for note in notes:
        print("converted: " + note, file=sys.stderr)
    print("partial and unsigned: this meets no tier until a named person at the vendor completes and signs it", file=sys.stderr)
    return 0

def main(schema_path, doc_path):
    try:
        from jsonschema import Draft202012Validator, FormatChecker
        from jsonschema.exceptions import SchemaError
        import rfc3339_validator  # noqa: F401  (enables the date-time format check)
    except ImportError:
        cannot_run("install the validator and its format checks: pip install jsonschema rfc3339-validator")
    schema = load(schema_path)
    doc = load(doc_path)
    if not isinstance(schema, dict) or "$id" not in schema:
        cannot_run(f"{schema_path} is not a schema with an $id; the schema is the first argument")
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as e:
        cannot_run(f"{schema_path} is not a valid schema: {e.message}")
    checker = FormatChecker()
    strict = ({"date", "date-time"} <= set(checker.checkers)
              and checker.conforms("2000-01-01", "date") and checker.conforms("2000-01-01T00:00:00Z", "date-time")
              and not checker.conforms("20000101", "date") and not checker.conforms("yesterday", "date-time"))
    if not strict:
        cannot_run("format checks unavailable or lenient: pip install --upgrade jsonschema rfc3339-validator")
    v = _validator_class()(schema, format_checker=checker)
    errors = sorted(v.iter_errors(doc), key=lambda e: list(e.path))
    if not errors:
        print(f"valid: {doc_path} conforms to {schema.get('title')} ({schema.get('$id')})")
        return 0
    for e in errors:
        where = "/".join(str(p) for p in e.path) or "(root)"
        print(f"invalid at {where}: {e.message}")
    return 1

# ---------------------------------------------------------------------------
# Version 0.3.1 additions: bridge-croissant and read-license.
# The declaration schema stays at version 0.3.0; nothing below changes it.
# ---------------------------------------------------------------------------
import hashlib, os, re

TOOL_VERSION = "0.3.2"

# ---------------------------------------------------------------------------
# Version 0.3.2: two keywords of the schema, the gap answers and their paths, in time that grows in
# step with their size.
# ---------------------------------------------------------------------------

# A pattern of the declaration schema. Where a long run of spaces follows one of its words and the
# match then fails, a regular expression engine that backtracks takes time that grows with the
# square of the run.
NONE_PATTERN = r"^\s*([Nn][Oo][Nn][Ee]|[Nn][Ii][Ll]|[Zz][Ee][Rr][Oo]|0|[Nn]/[Aa])\s*\.?\s*$"
NONE_WORDS = ("none", "nil", "zero", "0", "n/a")
MAX_GAP_PATH = 1024  # characters in the path of a gap answer, where the buyer's file lists no-gap requirements
_TRUE, _FALSE = object(), object()

def _none_word(text):
    """Whether re.search(NONE_PATTERN, text) finds a match, in one pass: after any spaces, one of the
    words in ASCII letters of either case, then nothing but spaces and at most one full stop."""
    core = text.lstrip()
    for word in NONE_WORDS:
        head = core[:len(word)]
        if head.isascii() and head.lower() == word:
            return core[len(word):].strip() in ("", ".")
    return False

def _unbool(value):
    return _TRUE if value is True else _FALSE if value is False else value

def _all_different(items, nan_same):
    """Whether no two items are equal as jsonschema compares two items for uniqueItems when it cannot
    sort the list: true and false are not numbers, 1 equals 1.0, and two objects are equal where their
    keys and values are. Each distinct value is given a short name, without recursion, so the time
    grows in step with the size of the list."""
    names, seen = {}, set()
    for item in items:
        stack, built = [(item, False)], []
        while stack:
            node, ready = stack.pop()
            if isinstance(node, (list, dict)) and node and not ready:
                stack.append((node, True))
                stack.extend((child, False) for child in reversed(list(node.values() if isinstance(node, dict) else node)))
                continue
            if isinstance(node, (list, dict)):
                cut = len(built) - len(node)
                name = ("l", tuple(built[cut:])) if isinstance(node, list) else ("o", frozenset(zip(node, built[cut:])))
                del built[cut:]
            elif node is True or node is False:
                name = ("b", str(node))
            elif isinstance(node, (int, float)):
                if node != node:  # NaN: equal to itself where the installed jsonschema compares by identity first
                    name = ("nan",) if nan_same else ("nan", str(len(names)))
                elif isinstance(node, int) or node.is_integer():
                    name = ("n", hex(int(node)))
                else:
                    name = ("f", repr(node))
            elif isinstance(node, str):
                name = ("s", node)
            else:
                name = ("z",)
            built.append(names.setdefault(name, str(len(names))))
        if built[0] in seen:
            return False
        seen.add(built[0])
    return True

def _validator_class():
    """Draft 2020-12 as the installed jsonschema has it, with two keywords in forms that give the same
    answers and messages as jsonschema 4.26.0 without the slow paths of version 0.3.1: NONE_PATTERN,
    and uniqueItems on a list that jsonschema cannot sort, where it compares every pair of items. A
    subschema whose $schema names a dialect the installed jsonschema knows is checked by that
    dialect's own class, without these two forms."""
    from jsonschema import Draft202012Validator, validators
    from jsonschema.exceptions import ValidationError
    base_pattern = Draft202012Validator.VALIDATORS["pattern"]
    base_unique = Draft202012Validator.VALIDATORS["uniqueItems"]
    nan = float("nan")
    nan_same = not Draft202012Validator({"uniqueItems": True}).is_valid([nan, "", nan])
    def pattern(validator, patrn, instance, schema):
        if patrn == NONE_PATTERN and validator.is_type(instance, "string"):
            re.compile(patrn)  # the cache of re changes as under re.search in 0.3.1; the match is _none_word's
            if not _none_word(instance):
                yield ValidationError(f"{instance!r} does not match {patrn!r}")
        else:
            yield from base_pattern(validator, patrn, instance, schema)
    def unique_items(validator, unique, instance, schema):
        if unique and validator.is_type(instance, "array"):
            try:
                sorted(_unbool(i) for i in instance)
            except (NotImplementedError, TypeError):
                if not _all_different(instance, nan_same):
                    yield ValidationError(f"{instance!r} has non-unique elements")
                return
            except RecursionError:
                pass
        yield from base_unique(validator, unique, instance, schema)
    return validators.extend(Draft202012Validator, {"pattern": pattern, "uniqueItems": unique_items})

# Each Annex A block, the requirement it answers and the question that asks for it.
# A converter writes none of these unless its outside form has a field the crosswalk maps.
ANNEX_A_BLOCKS = [
    ("declaration_id", "R5", "14"),
    ("delivery.manifest_hash", "R1", "2"),
    ("delivery.timestamp_token_hash", "R1", "2"),
    ("accountable_person", "all", "14"),
    ("declared_at", "all", "14"),
    ("components[].source", "R1", "1"),
    ("components[].collection_method", "R1", "1"),
    ("components[].custodians", "R1", "1"),
    ("components[].collection_authority", "R1", "1"),
    ("components[].rights_basis.basis", "R2", "3"),
    ("components[].rights_basis.terms_traveling", "R2", "3"),
    ("components[].rights_basis.exclusion_mechanism", "R2", "4"),
    ("de_identification.claimed", "R3", "5"),
    ("de_identification.tier", "R3", "5"),
    ("de_identification.attacker_assumed", "R3", "5"),
    ("de_identification.measured_on", "R3", "5"),
    ("de_identification.residual", "R3", "5"),
    ("de_identification.measurement_record_hash", "R3", "5"),
    ("attestation", "R4", "6"),
    ("evidence_package", "R5", "7"),
    ("health_data", "R6", "8"),
    ("term", "R7", "9"),
    ("evaluation_use", "R8", "10"),
    ("deletion_propagation", "R9", "11"),
    ("relationship_disclosure", "R10", "12"),
    ("financial_data", "R11", "13"),
    ("synthetic_data", "R1, R2, R3, R8", "s 15 to 17"),
    ("human_data", "R2, R10", "18"),
    ("sensor_records", "R1 to R3", "s 19 and 20"),
    ("rl_environment", "R1, R2, R3, R5, R8, R12", "s 21 to 24"),
    ("signature", "R5", "14"),
]

def _get(rec, *names):
    """The first of the given property names present in a JSON-LD node, with or without a prefix."""
    for name in names:
        for key in (name, "sc:" + name, "schema:" + name, "cr:" + name, "http://schema.org/" + name):
            if isinstance(rec, dict) and rec.get(key) not in (None, "", [], {}):
                return rec[key]
    return None

def _texts(value):
    """Plain strings inside a JSON-LD value: a string, a node with a name, an @id or a url, or a list of those."""
    out = []
    for item in (value if isinstance(value, list) else [value]):
        if isinstance(item, str) and item.strip():
            found = item.strip()
        elif isinstance(item, dict):
            found = None
            for key in ("name", "sc:name", "legalName", "@id", "url", "sc:url", "description"):
                if isinstance(item.get(key), str) and item[key].strip():
                    found = item[key].strip()
                    break
        else:
            found = None
        if found and found not in out:
            out.append(found)
    return out

def from_croissant(path):
    """Read a dataset description in the form of the MLCommons Croissant Format Specification,
    Version 1.1, and print a partial declaration, following the croissant-1.1 rows of the crosswalk.
    It moves text only. Each unwritten Annex A block is listed, marked missing or partial."""
    rec = load(path)
    if isinstance(rec, dict) and isinstance(rec.get("@graph"), list):
        nodes = [n for n in rec["@graph"] if isinstance(n, dict) and "Dataset" in str(n.get("@type"))]
        rec = nodes[0] if nodes else rec
    if not isinstance(rec, dict) or "Dataset" not in str(rec.get("@type")):
        cannot_run(f"{path} is not a Croissant dataset description: no node of @type Dataset")
    comp, person, term, notes, written = {}, {}, {}, [], set()
    def put(target, key, value, origin, cls, field):
        if value:
            target[key] = value
            written.add(field)
            notes.append(f"{origin} -> {field} ({cls})")
    put(comp, "component_id", (_texts(_get(rec, "name")) or [None])[0], "name", "carried", "components[].component_id")
    put(comp, "description", (_texts(_get(rec, "description")) or [None])[0], "description", "carried", "components[].description")
    source = _texts(_get(rec, "creator")) + [t for t in _texts(_get(rec, "prov:wasDerivedFrom", "wasDerivedFrom")) if t]
    put(comp, "source", "; ".join(dict.fromkeys(source)), "creator, prov:wasDerivedFrom", "stricter", "components[].source")
    put(comp, "collection_method", "; ".join(_texts(_get(rec, "prov:wasGeneratedBy", "wasGeneratedBy"))), "prov:wasGeneratedBy", "carried", "components[].collection_method")
    put(comp, "custodians", _texts(_get(rec, "prov:wasAttributedTo", "wasAttributedTo")), "prov:wasAttributedTo", "stricter", "components[].custodians")
    rights = {}
    terms = _texts(_get(rec, "license")) + _texts(_get(rec, "usageInfo"))
    put(rights, "terms_traveling", "; ".join(dict.fromkeys(terms)), "license, usageInfo", "stricter", "components[].rights_basis.terms_traveling")
    if rights:
        comp["rights_basis"] = rights
    put(person, "organization", (_texts(_get(rec, "publisher")) or [None])[0], "publisher", "stricter", "accountable_person.organization")
    live = _get(rec, "isLiveDataset")
    if isinstance(live, bool):
        put(term, "kind", "feed" if live else "one-time", "isLiveDataset", "stricter", "term.kind")
    partial = {"schema_version": "0.3.0", "components": [comp]}
    if person:
        partial["accountable_person"] = person
    if term:
        partial["term"] = term
    dist = _get(rec, "distribution")
    hashes = [_get(res, "sha256") for res in (dist if isinstance(dist, list) else [dist])
              if isinstance(res, dict) and isinstance(_get(res, "sha256"), str)]
    print(json.dumps(partial, indent=2, ensure_ascii=False))
    for note in notes:
        print("converted: " + note, file=sys.stderr)
    if hashes:
        print(f"not converted: distribution, sha256 (stricter): {len(hashes)} file hash(es) found; "
              "delivery.manifest_hash asks for the hash of one manifest that lists every delivered file", file=sys.stderr)
    for field, req, question in ANNEX_A_BLOCKS:
        if field in written:
            continue
        state = "partial" if any(w.startswith(field + ".") for w in written) else "missing"
        print(f"{field}: {state} ({req}; question{question if question.startswith('s') else ' ' + question})", file=sys.stderr)
    print("partial and unsigned: this meets no tier until a named person at the vendor completes and signs it", file=sys.stderr)
    return 0

# --- read-license ---------------------------------------------------------

# Output lines and the Specifications Pin of the profile's section 4.
MSG_NO_DECLARATION = "No declaration supplied: 0 blocks populated; meets no tier."
MSG_MERGER_NO_PIN = "Merger clause listed in buyer input ({merger}): no declaration SHA-256 recorded for the pin in buyer input."
MSG_R4_CONDITION = "R4: a condition of R4 fails on the inputs listed below; the buyer scores R4."
MSG_PIN_WITHHELD = "Specifications Pin: withheld; the lines marked [pin] above contradict it."
MSG_INSTALL = "install the validator and its format checks: pip install jsonschema rfc3339-validator"
GAP_ANSWERS = ("unknown", "not measured", "not checked", "not-measured", "not-done", "not-stated", "none-stated")
PIN = ("Dataset Specifications include Licensor's signed TDLS-AI v0.1 Declaration "
       "(tdls-ai-vendor-declaration.schema.json version 0.3.0, SHA-256: {sha}, RFC 3161 Token SHA-256: {tsr}, "
       "Declaration Address: {address}) and the evidence records listed in the delivery hash manifest it "
       "identifies, together supplying the answers and evidence records TDLS-AI v0.1 "
       "Part 3 names for {pairs}, with complete answers and no entry of unknown, not measured, not checked, "
       "not-measured, not-done, not-stated or none-stated, and no entry to the same effect, on {nogap}; where "
       "any requirement in {pairs} specifies tier A, the attestation meets the conditions of TDLS-AI v0.1 R4 "
       "(from a party independent of Licensor, of any de-identification or redaction provider in the "
       "transaction, and of any broker or marketplace that sells or lists the data, under a fee fixed before "
       "the result was known that does not depend on the finding, the sale or the price). Each grant, license "
       "parameter and warranty in the Agreement applies in full alongside the Declaration; an entry of unknown, "
       "not measured, not checked, not-measured, not-done, not-stated or none-stated, or any entry to the same "
       "effect, or any residual or relationship stated in the Declaration, leaves every grant, license "
       "parameter and warranty in the Agreement unreduced.")
EXCLUDED_ROLES = ("vendor", "de_identification_provider", "redaction_provider", "broker", "marketplace")
ALL_REQUIREMENTS = ["R" + str(n) for n in range(1, 13)]
DEID_TIERS = ["none", "declared", "measured", "attested"]
PAIR_TIER = {"D": "declared", "M": "measured", "A": "attested"}
# DER encoding of the object identifier 1.2.840.113549.1.9.16.1.4, the content type of a time-stamp token (RFC 3161).
TST_INFO_OID = bytes.fromhex("060b2a864886f70d0109100104")

# Where a declaration answers each requirement (Annex A block names).
REQUIREMENT_BLOCKS = {
    "R1": ["delivery", "components"], "R2": ["components"], "R3": ["de_identification"],
    "R4": ["attestation"], "R5": ["evidence_package", "signature"], "R6": ["health_data"],
    "R7": ["term"], "R8": ["evaluation_use"], "R9": ["deletion_propagation"],
    "R10": ["relationship_disclosure"], "R11": ["financial_data"], "R12": ["rl_environment"],
}

def _norm(text):
    """A name with case, punctuation and spacing set aside, in any script."""
    return re.sub(r"[\W_]+", " ", str(text).casefold()).strip()

def _requirements_named(text):
    """The requirements a tag names: 'R1', 'R1, R2', 'R1 to R3' or 'all'."""
    if text == "all":
        return set(ALL_REQUIREMENTS)
    span = re.fullmatch(r"R(\d+) to R(\d+)", text)
    if span:
        return {"R" + str(n) for n in range(int(span.group(1)), int(span.group(2)) + 1)}
    return set(re.findall(r"R\d+", text))

def _schema_tags(schema):
    """Each declaration path with the requirements its schema description tags, as in '(R1)' or '(R1, R5)'.
    A field with no tag of its own takes the tag of the nearest field above it."""
    defs = schema.get("$defs") if isinstance(schema.get("$defs"), dict) else {}
    tags, own_tag = {}, {}
    def tagged(description):
        found = set()
        for group in re.findall(r"\((R\d+(?:(?:, | to )R\d+)*)[:)]", description if isinstance(description, str) else ""):
            found |= _requirements_named(group)
        return found
    def walk(node, path, inherited, depth=0):
        if not isinstance(node, dict) or depth > 14:
            return
        ref = node.get("$ref")
        if isinstance(ref, str) and ref.startswith("#/$defs/"):
            target = dict(defs.get(ref[8:]) or {})
            if tagged(node.get("description")):
                target["description"] = node["description"]
            node = target
        own = tagged(node.get("description"))
        here = own or inherited
        if path and here and (own or path not in tags):
            tags[path], own_tag[path] = set(here), bool(own)
        for key, child in (node.get("properties") or {}).items():
            walk(child, f"{path}.{key}" if path else key, here, depth + 1)
        if isinstance(node.get("items"), dict):
            walk(node["items"], path + "[]", here, depth + 1)
        for group in ("oneOf", "anyOf", "allOf"):
            for sub in node.get(group) or []:
                walk(sub, path, here, depth + 1)
        for branch in ("then", "else"):
            walk(node.get(branch), path, here, depth + 1)
    walk(schema, "", set())
    return tags

def _requirements_for(path, tags, walked, longest):
    """The requirements a declaration field answers: its tag in the schema, or the tag of the nearest
    field above it, or, where the schema tags none, the Annex A row that covers it. The walk up the
    path looks up only fields no longer than the longest tagged one (longest), and keeps what it found
    for each field above, in walked, for the entries that follow."""
    plain = re.sub(r"\[\d+\]", "[]", path)
    end, above, found = len(plain), [], None
    while end:
        probe = plain[:end]
        if end < len(plain) and probe in walked:
            found = walked[probe]
            break
        if end <= longest and probe in tags:
            found = tags[probe]
            break
        if end < len(plain):
            above.append(probe)
        end = end - 2 if plain.endswith("[]", 0, end) else max(plain.rfind(".", 0, end), 0)
    if len(walked) + len(above) > 4096:  # each kept entry depends only on its field, so the memory may start over
        walked.clear()
    for probe in above:
        walked[probe] = found
    if found is not None:
        return found
    best = None
    for field, req, _ in ANNEX_A_BLOCKS:
        if (plain == field or plain.startswith(field + ".") or plain.startswith(field + "[")) \
                and (best is None or len(field) > len(best[0])):
            best = (field, req)
    if best:
        return _requirements_named(best[1])
    top = re.split(r"[.\[]", plain)[0]
    return {r for r, blocks in REQUIREMENT_BLOCKS.items() if top in blocks}

def _gap_kind(value):
    """'is' where a text entry is one of the gap answers, 'begins with' where it starts with one."""
    text = value.strip().lower()
    end = len(text)
    while end and (text[end - 1].isspace() or text[end - 1] in ".;:,"):  # a trim from the end, in one pass
        end -= 1
    text = text[:end]
    if text in GAP_ANSWERS:
        return "is"
    return "begins with" if any(text.startswith(g + " ") for g in GAP_ANSWERS) else None

def _gap_entries(node, found, parts, length=0):
    """Hands found(path, entry, kind) every text entry in a declaration that is, or begins with, one of
    the gap answers, in the order of the file. The path is put together only for such an entry, and one
    longer than MAX_GAP_PATH characters stops the run."""
    if isinstance(node, dict):
        for key, value in node.items():
            part = f".{key}" if length else str(key)
            if part:  # an empty key at the top adds nothing to the path
                parts.append(part)
            _gap_entries(value, found, parts, length + len(part))
            if part:
                parts.pop()
    elif isinstance(node, list):
        for i, value in enumerate(node):
            part = f"[{i}]"
            parts.append(part)
            _gap_entries(value, found, parts, length + len(part))
            parts.pop()
    elif isinstance(node, str):
        kind = _gap_kind(node)
        if kind:
            if length > MAX_GAP_PATH:
                cannot_run(f"a gap answer sits under a path longer than {MAX_GAP_PATH} characters")
            found("".join(parts), node.strip(), kind)

def _load_strict(path, kind):
    """A JSON file read once as bytes. A key that appears twice in one object stops the run, so that
    two readers of the same bytes cannot see two different answers."""
    try:
        with open(path, "rb") as f:
            raw = f.read()
    except OSError as e:
        cannot_run(f"cannot read {path}: {e.strerror}")
    def once(items):
        seen = {}
        for key, value in items:
            if key in seen:
                raise ValueError(f"the key \"{key}\" appears twice in one object")
            seen[key] = value
        return seen
    try:
        return raw, json.loads(raw.decode("utf-8"), object_pairs_hook=once)
    except RecursionError:
        cannot_run(f"{path} is nested too deeply to read")
    except (ValueError, UnicodeDecodeError) as e:
        cannot_run(f"{path} is not a {kind}: {e}")

def _reading_file(config_path):
    """The buyer's reading file, checked for shape. Anything of the wrong kind stops the run with exit 2."""
    _, cfg = _load_strict(config_path, "license reading file")
    def stop(what):
        cannot_run(f"{config_path} is not a license reading file: {what}")
    if not isinstance(cfg, dict) or not isinstance(cfg.get("warranties"), list) or not cfg["warranties"]:
        stop("no \"warranties\" list")
    for w in cfg["warranties"]:
        if not isinstance(w, dict) or not isinstance(w.get("clause"), str) or not isinstance(w.get("label", ""), str):
            stop("each warranty is an object with a \"clause\" and a \"label\" in text")
        reqs = w.get("requirements", [])
        if not isinstance(reqs, list) or any(r not in ALL_REQUIREMENTS for r in reqs):
            stop(f"the requirements of {w['clause']} are a list drawn from R1 to R12")
    clauses = cfg.get("clauses", {})
    if not isinstance(clauses, dict) or any(not isinstance(v, str) for v in clauses.values()):
        stop("\"clauses\" is an object of clause numbers in text")
    lic = cfg.get("license", {})
    if not isinstance(lic, dict) or any(not isinstance(v, str) for v in lic.values()):
        stop("\"license\" is an object of text values")
    parties = cfg.get("parties", [])
    if not isinstance(parties, list):
        stop("\"parties\" is a list")
    for party in parties:
        if not isinstance(party, dict) or not isinstance(party.get("name"), str) or not party["name"].strip():
            stop("each party is an object with a \"name\" in text")
        roles = party.get("roles", [])
        if not isinstance(roles, list) or not roles or any(not isinstance(r, str) for r in roles):
            stop(f"the roles of {party['name']} are a list of text values")
        for r in roles:
            if re.sub(r"[\s-]+", "_", r.strip().lower()) not in EXCLUDED_ROLES:
                stop(f"the role \"{r}\" of {party['name']} is not one of: " + ", ".join(EXCLUDED_ROLES))
    pin = cfg.get("pin", {})
    if not isinstance(pin, dict):
        stop("\"pin\" is an object")
    pairs, nogap, recorded = pin.get("requirement_tiers"), pin.get("no_gap_requirements"), pin.get("declaration_sha256")
    address = pin.get("declaration_address")
    if pairs is not None:
        if not isinstance(pairs, list) or not pairs:
            stop("pin.requirement_tiers is a list of pairs such as \"R1:M\"")
        for pair in pairs:
            m = re.fullmatch(r"(R(?:1[0-2]|[1-9])):(D|M|A|met)", pair) if isinstance(pair, str) else None
            if not m or ((m.group(1) in ("R4", "R10")) != (m.group(2) == "met")):
                stop(f"pin.requirement_tiers entry {pair!r} is not a requirement and tier pair "
                     "(R1 to R12 with D, M or A; R4 and R10 with met)")
    if nogap is not None and (not isinstance(nogap, list) or any(r not in ALL_REQUIREMENTS for r in nogap)):
        stop("pin.no_gap_requirements is a list drawn from R1 to R12")
    if recorded is not None and not (isinstance(recorded, str) and re.fullmatch(r"[0-9a-f]{64}", recorded)):
        stop("pin.declaration_sha256 is 64 lower-case hex characters")
    if address is not None and not (isinstance(address, str) and address.strip() and len(address) <= 300 and "\n" not in address):
        stop("pin.declaration_address is one line of text of at most 300 characters")
    return cfg, clauses, lic, parties, pairs, nogap, recorded, address

def _listed(items):
    items = [str(i) for i in items]
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]

def read_license(config_path, declaration_path=None, token_path=None):
    """Read a license reading file (the clause numbers, warranties and tags of a license, with the parties,
    the pairs, the no-gap list, the recorded hash and the declaration's address as the buyer states them)
    and report what a declaration holds for each warranty. It reads a declaration's own answers. Where an
    answer contradicts a pair, the no-gap list or a condition of R4, it says which answer, and it withholds
    the filled Pin. It does not read the attester's stated relationships or prior engagements. Scoring is
    the buyer's, under Part 5."""
    cfg, clauses, lic, parties, pairs, nogap, recorded, address = _reading_file(config_path)
    raw = decl = schema = checker = None
    if declaration_path is not None:
        raw, decl = _load_strict(declaration_path, "declaration")
        if not isinstance(decl, dict):
            cannot_run(f"{declaration_path} is not a declaration: not a JSON object")
        schema_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tdls-ai-vendor-declaration.schema.json")
        if not os.path.exists(schema_path):
            cannot_run(f"{schema_path} not found: read-license reads the schema that sits beside this script")
        try:
            from jsonschema import Draft202012Validator, FormatChecker
            import rfc3339_validator  # noqa: F401  (enables the date-time format check)
        except ImportError:
            cannot_run(MSG_INSTALL)
        checker = FormatChecker()
        if not ({"date", "date-time"} <= set(checker.checkers) and checker.conforms("2000-01-01", "date")
                and checker.conforms("2000-01-01T00:00:00Z", "date-time")
                and not checker.conforms("20000101", "date") and not checker.conforms("yesterday", "date-time")):
            cannot_run("format checks unavailable or lenient: pip install --upgrade jsonschema rfc3339-validator")
        schema = load(schema_path)
    pin_pairs = ", ".join(pairs) if pairs else "[REQUIREMENT-TIERS]"
    pin_nogap = "[NO-GAP-REQUIREMENTS]" if nogap is None else (_listed(nogap) if nogap else "none")
    pin_address = address.strip() if address else "[ADDRESS-OR-PACKAGE]"
    print(f"license: {lic.get('name', 'not named')}, {lic.get('version', 'version not stated')}"
          + (f", SHA-256 {lic['sha256']}" if lic.get("sha256") else ""))
    slot = " or ".join(c for c in (clauses.get("specifications"), clauses.get("additional_parameters")) if c)
    def row(w):
        return f"  {w['clause']} {w.get('label', '')}".rstrip() + ": "
    if declaration_path is None:
        print(MSG_NO_DECLARATION)
        if clauses.get("merger"):
            print(MSG_MERGER_NO_PIN.format(merger=clauses["merger"]) if recorded is None else
                  f"Merger clause listed in buyer input ({clauses['merger']}): pin recorded in buyer input, "
                  f"declaration SHA-256 {recorded}; no declaration file supplied to compare.")
        for w in cfg["warranties"]:
            reqs = w.get("requirements") or []
            print(row(w) + ("no declaration; mapped beside " + ", ".join(reqs) if reqs
                            else "this standard has no requirement for it"))
        print("Specifications Pin, as a form of words" + (f" (for {slot})" if slot else "") + ":")
        print(PIN.format(sha="[64-HEX-HASH]", tsr="[64-HEX-HASH-OR-NONE]", address=pin_address, pairs=pin_pairs, nogap=pin_nogap))
        return 1
    gaps = against_pin = 0
    def flag(line):
        """A line that contradicts the Pin as the buyer's file would fill it."""
        nonlocal gaps, against_pin
        print("[pin] " + line)
        gaps += 1
        against_pin += 1
    sha = hashlib.sha256(raw).hexdigest()
    signed = isinstance(decl.get("signature"), dict) and bool(decl["signature"].get("artifact_hash"))
    print(f"declaration: {declaration_path}, SHA-256 {sha}")
    if signed:
        print("signature: a signature artifact is named")
    else:
        flag("signature: unsigned; no signature artifact is named")
    if recorded is None:
        print("pin in buyer input: no declaration SHA-256 recorded")
    elif recorded == sha:
        print("pin in buyer input: it names this declaration's SHA-256")
    else:
        flag(f"pin in buyer input: it names another SHA-256 ({recorded})")
    errors = list(_validator_class()(schema, format_checker=checker).iter_errors(decl))
    if errors:
        flag(f"schema 0.3.0: {len(errors)} error(s); run the validator for the list")
    else:
        print("schema 0.3.0: the declaration conforms")
    deid = decl.get("de_identification") if isinstance(decl.get("de_identification"), dict) else {}
    def populated(r):
        return all(decl.get(b) not in (None, {}, []) for b in REQUIREMENT_BLOCKS[r])
    for w in cfg["warranties"]:
        reqs = w.get("requirements") or []
        if not reqs:
            print(row(w) + "this standard has no requirement for it")
            continue
        parts = []
        for r in reqs:
            text = f"{r} {'populated' if populated(r) else 'not populated'}"
            if r == "R3" and populated(r):
                text += (f" (vendor states tier {deid.get('tier', 'none')}, attacker "
                         f"{deid.get('attacker_assumed', 'none-stated')}, "
                         f"{'measurement record named' if deid.get('measurement_record_hash') else 'no measurement record named'})")
            gaps += 0 if populated(r) else 1
            parts.append(text)
        print(row(w) + "; ".join(parts))
    att = decl.get("attestation") if isinstance(decl.get("attestation"), dict) else {}
    offered = att.get("offered")
    for pair in pairs or []:
        req, tier = pair.split(":")
        if not populated(req):
            flag(f"pair {pair}: the declaration has no populated block for {req}")
        if (tier == "A" or pair == "R4:met") and offered is not True:
            flag(f"pair {pair}: attestation.offered is not true")
        if req == "R3" and populated(req):
            stated = deid.get("tier")
            if deid.get("claimed") is False:
                flag(f"pair {pair}: de_identification.claimed is false")
            elif stated in DEID_TIERS and DEID_TIERS.index(stated) < DEID_TIERS.index(PAIR_TIER[tier]):
                flag(f"pair {pair}: the vendor states tier {stated}")
        if req == "R5" and isinstance(decl.get("evidence_package"), dict):
            for key, value in decl["evidence_package"].items():
                if value is False:
                    flag(f"pair {pair}: evidence_package.{key} is false")
    if nogap:
        tags, found, walked = _schema_tags(schema), 0, {}
        longest, nogap_set = max(map(len, tags), default=0), set(nogap)
        def gap_line(path, value, kind):
            nonlocal found
            hit = sorted(_requirements_for(path, tags, walked, longest) & nogap_set, key=ALL_REQUIREMENTS.index)
            if hit:
                shown = value if len(value) <= 60 else value[:57] + "..."
                flag((f"gap answer on the buyer's no-gap list: {path} = {shown}" if kind == "is" else
                      f"entry that begins with a gap answer, on the buyer's no-gap list: {path} = {shown}")
                     + f" ({', '.join(hit)})")
                found += 1
        _gap_entries(decl, gap_line, [])
        if not found:
            print(f"gap answers on the buyer's no-gap list ({_listed(nogap)}): none found")
    if offered is True:
        fixed, depends = att.get("fee_fixed_before_result"), att.get("fee_depends_on_finding_sale_or_price")
        name = att.get("attester") if isinstance(att.get("attester"), str) else ""
        attester, basis, near = _norm(name), [], []
        attester_words = set(attester.split())
        if fixed is False:
            basis.append("attestation.fee_fixed_before_result is false")
        if depends is True:
            basis.append("attestation.fee_depends_on_finding_sale_or_price is true")
        for party in parties:
            roles = sorted({re.sub(r"[\s-]+", "_", r.strip().lower()) for r in party["roles"]})
            other = _norm(party["name"])
            if attester and attester == other:
                basis.append(f"attestation.attester, {name}, is listed in the buyer's file as: " + ", ".join(roles))
            elif attester and other and (attester_words <= set(other.split()) or set(other.split()) <= attester_words):
                near.append(f"attestation.attester, {name}, resembles a party name in the buyer's file, "
                            f"{party['name']} ({', '.join(roles)}); the buyer reads the two names")
        if basis:
            print(MSG_R4_CONDITION)
            for line in basis:
                print("  on these inputs: " + line)
            gaps += 1
            for pair in pairs or []:
                if pair.endswith(":A") or pair == "R4:met":
                    flag(f"pair {pair}: a condition of R4 fails on the inputs above")
        else:
            said = ["R4: an attestation is offered"]
            said.append("attestation.fee_fixed_before_result is true" if fixed is True
                        else "attestation.fee_fixed_before_result holds no true or false value")
            said.append("attestation.fee_depends_on_finding_sale_or_price is false" if depends is False
                        else "attestation.fee_depends_on_finding_sale_or_price holds no true or false value")
            if not attester:
                said.append("attestation.attester names no one")
            elif parties:
                said.append("attestation.attester equals no party name in the buyer's file")
            else:
                said.append("the buyer's file names no party, so attestation.attester was compared with no name")
            said.append("attestation.attester_relationships and attestation.prior_engagements are left for the buyer to read")
            said.append("the buyer scores R4")
            print("; ".join(said))
            gaps += 0 if (fixed is True and depends is False and attester) else 1
        for line in near:
            print("R4: " + line)
            gaps += 1
    elif offered is False:
        print("R4: attestation.offered is false; when no attestation is offered, R4 is not applicable "
              "and is excluded from the total; the buyer scores R4")
    else:
        print("R4: attestation.offered is absent or holds no true or false value")
        gaps += 1
    tsr = "none"
    if token_path is not None:
        try:
            with open(token_path, "rb") as f:
                token = f.read()
        except OSError as e:
            cannot_run(f"cannot read {token_path}: {e.strerror}")
        token_sha = hashlib.sha256(token).hexdigest()
        typed = token[:1] == b"\x30" and TST_INFO_OID in token
        present = bytes.fromhex(sha) in token
        print(f"token: {token_path}, SHA-256 {token_sha}; the content type of a time-stamp token is "
              + ("present in the file" if typed else "absent from the file")
              + "; this declaration's SHA-256 digest is " + ("present in the file" if present else "absent from the file")
              + "; the file is read as bytes, and its structure and signature are left for openssl ts -verify")
        tsr = token_sha if (typed and present) else "[64-HEX-HASH-OR-NONE]"
        gaps += 0 if (typed and present) else 1
    else:
        print("token: none given")
    if against_pin:
        print(MSG_PIN_WITHHELD)
    else:
        print("Specifications Pin" + (f" (for {slot})" if slot else "") + ":")
        print(PIN.format(sha=sha, tsr=tsr, address=pin_address, pairs=pin_pairs, nogap=pin_nogap))
    return 1 if gaps else 0

if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "convert":
        sys.exit(from_oasis(sys.argv[2]))
    if len(sys.argv) == 3 and sys.argv[1] == "bridge-croissant":
        sys.exit(from_croissant(sys.argv[2]))
    if len(sys.argv) in (3, 5, 7) and sys.argv[1] == "read-license":
        opts = dict(zip(sys.argv[3::2], sys.argv[4::2]))
        if set(opts) - {"--declaration", "--tsr"} or ("--tsr" in opts and "--declaration" not in opts):
            cannot_run(__doc__)
        try:
            sys.exit(read_license(sys.argv[2], opts.get("--declaration"), opts.get("--tsr")))
        except RecursionError:
            cannot_run("an input is nested too deeply to read")
    if len(sys.argv) != 3:
        cannot_run(__doc__)
    sys.exit(main(sys.argv[1], sys.argv[2]))
