#!/usr/bin/env python3
# Copyright (c) 2026 Andrew Delaurier Weeks. MIT License, as in schema/LICENSE of the venue.
# Provided as is, without warranty of any kind.
"""tdls-gate.py: a check a buyer runs on a vendor's TDLS-AI declaration (schema 0.3.0).

Python standard library only. It opens no network connection and starts no other program.
It exits 0 when every check it runs passes, 1 when any fails, and 2 when an input is of the
wrong kind or a check cannot run. It prints counts and fixed sentences. It prints no mark on
a vendor or a dataset, because the standard has none.

"""

import base64
import calendar
import datetime
import functools
import hashlib
import hmac
import io
import json
import os
import re
import stat
import sys
from fractions import Fraction

VERSION = "0.1.0"
SCHEMA_VERSION = "0.3.0"
SCHEMA_FILE = "tdls-ai-vendor-declaration.schema.json"
# SHA-256 of the schema file of version 0.3.0 as published in the venue. A schema file with
# any other content stops the run with exit 2.
SCHEMA_SHA256 = "7abafb0f17069c25e3576fc80aba148976a4f061f21af1f0a91d973cc81653ba"

EXIT_OK, EXIT_FAILED, EXIT_CANNOT_RUN = 0, 1, 2

# The largest file of each kind the gate reads, in bytes.
LIMITS = {
    "declaration": 8 * 1024 * 1024,
    "license reading file": 1024 * 1024,
    "schema": 1024 * 1024,
    "time-stamp token": 1024 * 1024,
    "root file": 256 * 1024,
    "vectors file": 4 * 1024 * 1024,
    "manifest": 256 * 1024 * 1024,
}
MAX_DEPTH = 64  # the deepest nesting of objects and lists the gate reads


class CannotRun(Exception):
    """An input of the wrong kind, or a check the gate cannot run. The run ends with exit 2."""


# --- reading files --------------------------------------------------------------------------

def _open_below(folder, path, kind):
    """Open a file below the folder. Where the system allows it, each folder on the way is
    opened from the one above it and no link is followed, so the opened file lies in the
    folder whatever happens to the path meanwhile. Elsewhere the file's real path is compared
    with the folder's real path before the open."""
    outside = CannotRun(f"the {kind} is outside the folder named with --dir")
    if os.path.isabs(path):
        raise CannotRun(f"the {kind} is named by an absolute path; paths are relative to the folder named with --dir")
    base = os.path.realpath(folder)
    target = os.path.normpath(os.path.join(base, path))
    try:
        inside = os.path.commonpath([base, target]) == base and target != base
    except ValueError:
        inside = False
    if not inside:
        raise outside
    parts = os.path.relpath(target, base).split(os.sep)
    walk = (os.open in os.supports_dir_fd and hasattr(os, "O_NOFOLLOW") and hasattr(os, "O_DIRECTORY"))
    if not walk:
        real = os.path.realpath(target)
        try:
            if os.path.commonpath([base, real]) != base:
                raise outside
        except ValueError:
            raise outside
        return os.open(real, os.O_RDONLY | getattr(os, "O_BINARY", 0))
    quiet = getattr(os, "O_CLOEXEC", 0)
    here = os.open(base, os.O_RDONLY | os.O_DIRECTORY | quiet)
    try:
        for part in parts[:-1]:
            deeper = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | quiet, dir_fd=here)
            os.close(here)
            here = deeper
        return os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_NONBLOCK", 0) | quiet,
                       dir_fd=here)
    finally:
        os.close(here)


def _open_checked(path, kind, folder=None):
    """An open regular file within the size limit for its kind.

    With a folder (the agent server's --dir), the file is opened below that folder and no link
    is followed. Without one, the path a person gave is resolved and opened. Either way the
    open does not wait on a named pipe, and kind and size are checked on the opened file.
    """
    try:
        if folder is not None:
            fd = _open_below(folder, path, kind)
        else:
            flags = os.O_RDONLY
            for name in ("O_NONBLOCK", "O_CLOEXEC", "O_BINARY"):
                flags |= getattr(os, name, 0)
            fd = os.open(os.path.realpath(path), flags)
    except CannotRun:
        raise
    except (OSError, ValueError):
        raise CannotRun(f"cannot open the {kind}")
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise CannotRun(f"the {kind} is not a regular file")
        if folder is not None and info.st_nlink > 1:
            raise CannotRun(f"the {kind} has more than one hard link, so it may lie outside the folder")
        if info.st_size > LIMITS[kind]:
            raise CannotRun(f"the {kind} is larger than {LIMITS[kind]} bytes")
    except BaseException:
        os.close(fd)
        raise
    return fd


def _chunks(fd, kind):
    """The bytes of an opened file, a piece at a time, never past the size limit for its kind."""
    total = 0
    try:
        while True:
            chunk = os.read(fd, 1024 * 1024)
            if not chunk:
                return
            total += len(chunk)
            if total > LIMITS[kind]:
                raise CannotRun(f"the {kind} is larger than {LIMITS[kind]} bytes")
            yield chunk
    except OSError:
        raise CannotRun(f"cannot read the {kind}")
    finally:
        os.close(fd)


def read_file(path, kind, folder=None):
    """The bytes of one regular file within the size limit for its kind."""
    return b"".join(_chunks(_open_checked(path, kind, folder), kind))


def digest_file(path, kind, algorithm, folder=None):
    """The digest of one regular file in lower-case hex, read a piece at a time."""
    digest = hashlib.new(algorithm)
    for chunk in _chunks(_open_checked(path, kind, folder), kind):
        digest.update(chunk)
    return digest.hexdigest()


def _no_constant(name):
    raise ValueError("a number that JSON does not have")


def _finite(text):
    value = float(text)
    if value != value or value in (float("inf"), float("-inf")):
        raise ValueError("a number too large to read")
    return value


def _once(pairs):
    seen = {}
    for key, value in pairs:
        if key in seen:
            raise ValueError("a key appears twice in one object")
        seen[key] = value
    return seen


def _depth_within(value, limit):
    stack = [(value, 1)]
    while stack:
        item, depth = stack.pop()
        if isinstance(item, dict):
            children = item.values()
        elif isinstance(item, list):
            children = item
        else:
            continue
        if depth > limit:
            return False
        stack.extend((child, depth + 1) for child in children)
    return True


def load_json(raw, kind):
    """One JSON value from bytes. A key that appears twice in one object, a number JSON does
    not have, a number too large to read and nesting deeper than MAX_DEPTH each stop the run."""
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=_once,
                           parse_constant=_no_constant, parse_float=_finite)
    except RecursionError:
        raise CannotRun(f"the {kind} is nested too deeply to read")
    except (ValueError, UnicodeDecodeError):
        raise CannotRun(f"the {kind} is not JSON the gate can read")
    if not _depth_within(value, MAX_DEPTH):
        raise CannotRun(f"the {kind} is nested too deeply to read")
    return value


# --- the form check: schema 0.3.0, JSON Schema draft 2020-12 --------------------------------
#
# The gate reads the schema file that sits beside it and applies the keywords listed below,
# with the meaning the draft gives them. A schema that uses any other keyword, format or
# kind of reference stops the run with exit 2, so a keyword is never passed over unread.

_ANNOTATIONS = {"$schema", "$id", "title", "description", "$comment"}
_VALUE_KEYWORDS = {"type", "required", "const", "enum", "minLength", "maxLength", "pattern", "format",
                   "minItems", "maxItems", "uniqueItems", "minimum", "maximum", "exclusiveMinimum",
                   "maxProperties", "$ref"}
_SCHEMA_KEYWORDS = {"items", "contains", "additionalProperties", "not", "if", "then", "else"}
_LIST_KEYWORDS = {"allOf", "anyOf", "oneOf"}
_MAP_KEYWORDS = {"properties", "$defs"}
_TYPES = {"object", "array", "string", "number", "integer", "boolean", "null"}
_FORMATS = {"date", "date-time"}

_RE_DATE = re.compile(r"(\d{4})-(\d{2})-(\d{2})", re.ASCII)
# The schema's one pattern whose backtracking grows with the square of a string's length, as the gate runs it:
# the same pattern with possessive repeats (Python 3.11 and later). Whitespace and the full stop do not overlap,
# so both forms match the same strings.
_SAFE_PATTERNS = {r"^\s*([Nn][Oo][Nn][Ee]|[Nn][Ii][Ll]|[Zz][Ee][Rr][Oo]|0|[Nn]/[Aa])\s*\.?\s*$":
                  r"^\s*+([Nn][Oo][Nn][Ee]|[Nn][Ii][Ll]|[Zz][Ee][Rr][Oo]|0|[Nn]/[Aa])\s*+\.?\s*+$"}
# RFC 3339 section 5.6, without a leap second. Read as the sealed validator 0.3.1 reads it:
# the letters may be in either case, and one line feed after the last character is allowed.
_RE_DATE_TIME = re.compile(
    r"(\d{4})-(0[1-9]|1[0-2])-(\d{2})T(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d(?:\.\d+)?"
    r"(?:Z|[+-](?:[01]\d|2[0-3]):[0-5]\d)\n?", re.ASCII)


def _is_date(text):
    m = _RE_DATE.fullmatch(text)
    if not m:
        return False
    try:
        datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return False
    return True


def _is_date_time(text):
    m = _RE_DATE_TIME.fullmatch(text.upper())
    if not m:
        return False
    year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if year == 0:
        return False
    return 1 <= day <= calendar.monthrange(year, month)[1]


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _is_type(value, name):
    if name == "object":
        return isinstance(value, dict)
    if name == "array":
        return isinstance(value, list)
    if name == "string":
        return isinstance(value, str)
    if name == "boolean":
        return isinstance(value, bool)
    if name == "null":
        return value is None
    if name == "number":
        return _is_number(value)
    return _is_number(value) and (isinstance(value, int) or value.is_integer())  # integer


def _json_key(value):
    """A key that two JSON values share exactly when _same holds for them."""
    if isinstance(value, bool):
        return ("b", value)
    if _is_number(value):  # by text, whose hash Python seeds for each run, so no list of numbers can be built to collide
        return ("n", hex(int(value))) if isinstance(value, int) or value.is_integer() else ("f", repr(value))
    if isinstance(value, list):
        return ("l", tuple(_json_key(v) for v in value))
    if isinstance(value, dict):
        return ("o", frozenset((k, _json_key(v)) for k, v in value.items()))
    return ("s", value) if isinstance(value, str) else ("z",)


def _same(a, b):
    """Equality as JSON has it: true and false are never numbers, and 1 equals 1.0."""
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b
    if _is_number(a) and _is_number(b):
        return a == b
    if type(a) is not type(b):
        return False
    if isinstance(a, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_same(v, b[k]) for k, v in a.items())
    return a == b


def _scalar(value):
    return value is None or isinstance(value, (str, bool, int, float))


def survey_schema(schema):
    """Walk every subschema once. Returns the set of property names the schema lists. Stops the
    run when the schema uses anything this file does not implement."""
    names = set()
    defs = schema.get("$defs", {}) if isinstance(schema, dict) else {}

    def stop(what):
        raise CannotRun(f"the schema uses {what}, which this version of the gate does not read")

    def walk(node):
        if isinstance(node, bool):
            return
        if not isinstance(node, dict):
            stop("a schema that is neither an object nor true or false")
        for key, value in node.items():
            if key in _ANNOTATIONS:
                continue
            if key in _MAP_KEYWORDS:
                if not isinstance(value, dict):
                    stop(f"a \"{key}\" that is not an object")
                if key == "properties":
                    names.update(value)
                for sub in value.values():
                    walk(sub)
            elif key in _LIST_KEYWORDS:
                if not isinstance(value, list) or not value:
                    stop(f"an empty \"{key}\"")
                for sub in value:
                    walk(sub)
            elif key in _SCHEMA_KEYWORDS:
                walk(value)
            elif key == "type":
                kinds = value if isinstance(value, list) else [value]
                if not kinds or any(k not in _TYPES for k in kinds):
                    stop("an unknown type name")
            elif key == "format":
                if value not in _FORMATS:
                    stop("a format other than date and date-time")
            elif key == "pattern":
                try:
                    re.compile(value)
                except (re.error, TypeError):
                    stop("a pattern that cannot be read")
            elif key == "$ref":
                if not (isinstance(value, str) and value.startswith("#/$defs/") and value[8:] in defs):
                    stop("a reference outside its own definitions")
            elif key in ("const", "enum"):
                members = value if key == "enum" else [value]
                if not isinstance(members, list) or not all(_scalar(m) for m in members):
                    stop(f"a \"{key}\" with a member that is a list or an object")
            elif key == "required":
                if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
                    stop("a \"required\" that is not a list of names")
            elif key == "uniqueItems":
                if not isinstance(value, bool):
                    stop("a \"uniqueItems\" that is not true or false")
            elif key in _VALUE_KEYWORDS:
                if not _is_number(value):
                    stop(f"a \"{key}\" that is not a number")
            else:
                stop("a keyword it does not list")

    walk(schema)
    return names


def form_findings(schema, value, names):
    """Every place where the value does not meet the schema, as (pointer, keyword) pairs. A
    pointer names only keys the schema itself lists, and positions in lists."""
    defs = schema.get("$defs", {})
    found = []

    def step(path, key):
        if isinstance(key, int):
            return f"{path}/{key}"
        return f"{path}/{key}" if key in names else f"{path}/(a key the schema does not list)"

    def meets(node, item):
        scratch = []
        check(node, item, "", scratch)
        return not scratch

    def check(node, item, path, out):
        if node is True:
            return
        if node is False:
            out.append((path, "false"))
            return
        for key, rule in node.items():
            if key in _ANNOTATIONS or key == "$defs" or key in ("then", "else"):
                continue
            if key == "$ref":
                check(defs[rule[8:]], item, path, out)
            elif key == "type":
                kinds = rule if isinstance(rule, list) else [rule]
                if not any(_is_type(item, k) for k in kinds):
                    out.append((path, key))
            elif key == "const":
                if not _same(item, rule):
                    out.append((path, key))
            elif key == "enum":
                if not any(_same(item, member) for member in rule):
                    out.append((path, key))
            elif key == "allOf":
                for sub in rule:
                    check(sub, item, path, out)
            elif key == "anyOf":
                if not any(meets(sub, item) for sub in rule):
                    out.append((path, key))
            elif key == "oneOf":
                if sum(1 for sub in rule if meets(sub, item)) != 1:
                    out.append((path, key))
            elif key == "not":
                if meets(rule, item):
                    out.append((path, key))
            elif key == "if":
                branch = node.get("then") if meets(rule, item) else node.get("else")
                if branch is not None:
                    check(branch, item, path, out)
            elif isinstance(item, str):
                if key == "minLength" and len(item) < rule:
                    out.append((path, key))
                elif key == "maxLength" and len(item) > rule:
                    out.append((path, key))
                elif key == "pattern" and not re.search(_SAFE_PATTERNS.get(rule, rule), item):
                    out.append((path, key))
                elif key == "format" and not (_is_date(item) if rule == "date" else _is_date_time(item)):
                    out.append((path, key))
            elif isinstance(item, dict):
                if key == "required":
                    out.extend((path, key) for name in rule if name not in item)
                elif key == "maxProperties" and len(item) > rule:
                    out.append((path, key))
                elif key == "properties":
                    for name, sub in rule.items():
                        if name in item:
                            check(sub, item[name], step(path, name), out)
                elif key == "additionalProperties":
                    listed = node.get("properties", {})
                    for name in item:
                        if name not in listed:
                            check(rule, item[name], step(path, name), out)
            elif isinstance(item, list):
                if key == "minItems" and len(item) < rule:
                    out.append((path, key))
                elif key == "maxItems" and len(item) > rule:
                    out.append((path, key))
                elif key == "items":
                    for index, member in enumerate(item):
                        check(rule, member, step(path, index), out)
                elif key == "contains" and not any(meets(rule, member) for member in item):
                    out.append((path, key))
                elif key == "uniqueItems" and rule and len({_json_key(m) for m in item}) != len(item):
                    out.append((path, key))
            elif _is_number(item):
                if key == "minimum" and item < rule:
                    out.append((path, key))
                elif key == "maximum" and item > rule:
                    out.append((path, key))
                elif key == "exclusiveMinimum" and item <= rule:
                    out.append((path, key))

    check(schema, value, "", found)
    return sorted(set(found))


def load_schema(path=None, folder=None):
    """The schema of version 0.3.0, read from beside this file unless a path is given."""
    if path is None:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), SCHEMA_FILE)
        folder = None
    raw = read_file(path, "schema", folder)
    if hashlib.sha256(raw).hexdigest() != SCHEMA_SHA256:
        raise CannotRun(f"the schema file is not the published schema of version {SCHEMA_VERSION}")
    schema = load_json(raw, "schema")
    if not isinstance(schema, dict):
        raise CannotRun("the schema file is not a schema")
    return schema, survey_schema(schema)


# --- the buyer's rules: the license reading file ---------------------------------------------
#
# The buyer's rules come from the same license reading file that the command read-license of
# validate.py 0.3.1 reads. The rules below give the answers that command gives on the same
# inputs. The gate prints fixed sentences, requirement numbers, listed values and positions.
# It never prints a text that a vendor wrote.

REQUIREMENTS = ["R" + str(n) for n in range(1, 13)]
ROLE_WORDS = ("vendor", "de_identification_provider", "redaction_provider", "broker", "marketplace")
GAP_ANSWERS = ("unknown", "not measured", "not checked", "not-measured", "not-done", "not-stated", "none-stated")
# The blocks of a declaration that answer each requirement (Annex A).
REQUIREMENT_BLOCKS = {
    "R1": ["delivery", "components"], "R2": ["components"], "R3": ["de_identification"],
    "R4": ["attestation"], "R5": ["evidence_package", "signature"], "R6": ["health_data"],
    "R7": ["term"], "R8": ["evaluation_use"], "R9": ["deletion_propagation"],
    "R10": ["relationship_disclosure"], "R11": ["financial_data"], "R12": ["rl_environment"],
}
_ALL = " ".join(REQUIREMENTS)
# Annex A: the requirement each field answers, for a field the table below does not reach.
ANNEX_A = [
    ("declaration_id", "R5"), ("delivery.manifest_hash", "R1"), ("delivery.timestamp_token_hash", "R1"),
    ("accountable_person", _ALL), ("declared_at", _ALL), ("components[].source", "R1"),
    ("components[].collection_method", "R1"), ("components[].custodians", "R1"),
    ("components[].collection_authority", "R1"), ("components[].rights_basis.basis", "R2"),
    ("components[].rights_basis.terms_traveling", "R2"), ("components[].rights_basis.exclusion_mechanism", "R2"),
    ("de_identification.claimed", "R3"), ("de_identification.tier", "R3"),
    ("de_identification.attacker_assumed", "R3"), ("de_identification.measured_on", "R3"),
    ("de_identification.residual", "R3"), ("de_identification.measurement_record_hash", "R3"),
    ("attestation", "R4"), ("evidence_package", "R5"), ("health_data", "R6"), ("term", "R7"),
    ("evaluation_use", "R8"), ("deletion_propagation", "R9"), ("relationship_disclosure", "R10"),
    ("financial_data", "R11"), ("synthetic_data", "R1 R2 R3 R8"), ("human_data", "R2 R10"),
    ("sensor_records", "R1 R2 R3"), ("rl_environment", "R1 R2 R3 R5 R8 R12"), ("signature", "R5"),
]
# The requirement tags that schema 0.3.0 writes on its fields, one row for each field whose
# tags differ from those of the nearest tagged field above it. Produced by validate.py 0.3.1
# from the schema, and compared with it field by field in the author's test.
FIELD_REQUIREMENTS = {
    "expires_at": "R7",
    "human_data": "R2 R10",
    "rl_environment": "R1 R2 R3 R5 R8 R12",
    "sensor_records": "R1 R2 R3",
    "signature": "R5",
    "synthetic_data": "R1 R2 R3 R8",
    "attestation.certificate_id": "R4",
    "attestation.offered": "R4",
    "de_identification.claimed": "R3",
    "de_identification.residual": "R3",
    "deletion_propagation.procedure": "R9",
    "deletion_propagation.receipt_id": "R9",
    "delivery.manifest_hash": "R1",
    "delivery.timestamp_token_hash": "R1",
    "evaluation_use.distribution_history": "R8",
    "evidence_package.certification_and_notice_material": "R5",
    "human_data.agreement_template_reference": "R2",
    "human_data.contributor_personal_data_consent_basis": "R2",
    "human_data.intermediaries": "R10",
    "relationship_disclosure.complete": "R10",
    "rl_environment.benchmark_overlap": "R8",
    "rl_environment.bought_through_marketplace": "R10",
    "rl_environment.build_digest": "R1 R5",
    "rl_environment.code_license": "R2",
    "rl_environment.data_inside_sources": "R1",
    "rl_environment.distribution_statement": "R8",
    "rl_environment.exclusivity_terms": "R8",
    "rl_environment.first_buyer_window_days": "R8",
    "rl_environment.grader_version": "R5",
    "rl_environment.graders_written_by": "R1",
    "rl_environment.held_out_separation": "R8",
    "rl_environment.hosted_traces": "R12",
    "rl_environment.sold_to_other_parties": "R8",
    "rl_environment.task_count": "R1 R5",
    "rl_environment.task_list_hash": "R1 R5",
    "rl_environment.tasks_written_by": "R1",
    "rl_environment.traces_leave_buyer_systems": "R12",
    "synthetic_data.benchmarks_used": "R8",
    "synthetic_data.generated_from_benchmark_items": "R8",
    "synthetic_data.generation_method": "R1",
    "synthetic_data.reproduction_of_seed_records": "R3",
    "synthetic_data.seed_data_reference": "R1 R2",
    "synthetic_data.seed_held_personal_data": "R3",
    "synthetic_data.share_percent": "R1",
    "synthetic_data.share_unit": "R1",
    "term.re_measurement_interval_days": "R7",
    "components[].source": "R1",
    "sensor_records.camera_calibration.file_reference": "R5",
    "sensor_records.consent.basis": "R2",
    "sensor_records.consent.withdrawal_procedure": "R2 R9",
    "sensor_records.de_identification.residual": "R3",
    "sensor_records.physiological_signals.health_information": "R6",
    "components[].rights_basis.exclusion_mechanism": "R2",
    "components[].rights_basis.terms_traveling": "R2",
    "synthetic_data.generators[].terms_reference": "R2",
}
# The tiers a vendor may state that fall below the tier a pair asks for.
_STATED_RANK = {"none": 0, "declared": 1, "measured": 2}
_PAIR_RANK = {"D": 1, "M": 2, "A": 3}
_RE_PAIR = re.compile(r"(R(?:1[0-2]|[1-9])):(D|M|A|met)")
_RE_HEX64 = re.compile(r"[0-9a-f]{64}")


class Report:
    """The checks of one run, in order, and the notices that sit outside the count."""

    def __init__(self):
        self.rows = []     # (passed, sentence, contradicts_the_pin)
        self.notices = []

    def check(self, passed, sentence, pin=False):
        self.rows.append((bool(passed), sentence, pin))

    def notice(self, sentence):
        self.notices.append(sentence)

    @property
    def failed(self):
        return sum(1 for passed, _, _ in self.rows if not passed)


def _listed(items):
    items = [str(i) for i in items]
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _role(text):
    return re.sub(r"[\s-]+", "_", text.strip().lower())


def reading_rules(cfg):
    """The parts of a license reading file the gate uses, checked for shape. A file of the wrong
    shape stops the run with exit 2."""
    def stop(what):
        raise CannotRun("the license reading file is of the wrong kind: " + what)

    if not isinstance(cfg, dict) or not isinstance(cfg.get("warranties"), list) or not cfg["warranties"]:
        stop("it has no list of warranties")
    for w in cfg["warranties"]:
        if not isinstance(w, dict) or not isinstance(w.get("clause"), str) or not isinstance(w.get("label", ""), str):
            stop("each warranty is an object with a clause and a label in text")
        reqs = w.get("requirements", [])
        if not isinstance(reqs, list) or any(r not in REQUIREMENTS for r in reqs):
            stop("the requirements of a warranty are a list drawn from R1 to R12")
    for name in ("clauses", "license"):
        part = cfg.get(name, {})
        if not isinstance(part, dict) or any(not isinstance(v, str) for v in part.values()):
            stop(f"\"{name}\" is an object of text values")
    parties = cfg.get("parties", [])
    if not isinstance(parties, list):
        stop("\"parties\" is a list")
    for party in parties:
        if not isinstance(party, dict) or not isinstance(party.get("name"), str) or not party["name"].strip():
            stop("each party is an object with a name in text")
        roles = party.get("roles", [])
        if not isinstance(roles, list) or not roles or any(not isinstance(r, str) for r in roles):
            stop("the roles of a party are a list of text values")
        if any(_role(r) not in ROLE_WORDS for r in roles):
            stop("a role of a party is not one of: " + ", ".join(ROLE_WORDS))
    pin = cfg.get("pin", {})
    if not isinstance(pin, dict):
        stop("\"pin\" is an object")
    pairs, nogap = pin.get("requirement_tiers"), pin.get("no_gap_requirements")
    if pairs is not None:
        if not isinstance(pairs, list) or not pairs:
            stop("pin.requirement_tiers is a list of pairs such as \"R1:M\"")
        for pair in pairs:
            m = _RE_PAIR.fullmatch(pair) if isinstance(pair, str) else None
            if not m or ((m.group(1) in ("R4", "R10")) != (m.group(2) == "met")):
                stop("pin.requirement_tiers holds an entry that is not a requirement and tier pair")
    if nogap is not None and (not isinstance(nogap, list) or any(r not in REQUIREMENTS for r in nogap)):
        stop("pin.no_gap_requirements is a list drawn from R1 to R12")
    hashes = {}
    for key in ("declaration_sha256", "declaration_tsr_sha256"):
        value = pin.get(key)
        if value is not None and not (isinstance(value, str) and _RE_HEX64.fullmatch(value)):
            stop(f"pin.{key} is 64 lower-case hex characters")
        hashes[key] = value
    address = pin.get("declaration_address")
    if address is not None and not (isinstance(address, str) and address.strip()
                                    and len(address) <= 300 and "\n" not in address):
        stop("pin.declaration_address is one line of text of at most 300 characters")
    needed = []
    for w in cfg["warranties"]:
        needed.extend(w.get("requirements", []))
    return {"pairs": pairs or [], "nogap": nogap, "parties": parties, "needed": needed,
            "declaration_sha256": hashes["declaration_sha256"],
            "declaration_tsr_sha256": hashes["declaration_tsr_sha256"]}


def _populated(declaration, requirement):
    def empty(value):
        return value is None or value == {} or value == []
    return not any(empty(declaration.get(block)) for block in REQUIREMENT_BLOCKS[requirement])


MAX_GAP_PATH = 1024  # characters in the path of a gap answer
_LONGEST_FIELD = max(len(field) for field in FIELD_REQUIREMENTS)


def _field_requirements(path, walked=None):
    """The requirements a field of a declaration answers: its row in the table, or the row of the
    nearest field above it, or its Annex A row, or the blocks of its top-level field. The walk up
    the path keeps what it found for each field above, in walked, for the entries that follow."""
    walked = {} if walked is None else walked
    plain = re.sub(r"\[\d+\]", "[]", path)
    end, above, row = len(plain), [], None
    while end:
        probe = plain[:end]
        if end < len(plain) and probe in walked:
            row = walked[probe]
            break
        if end <= _LONGEST_FIELD and probe in FIELD_REQUIREMENTS:
            row = FIELD_REQUIREMENTS[probe]
            break
        if end < len(plain):
            above.append(probe)
        end = end - 2 if plain.endswith("[]", 0, end) else max(plain.rfind(".", 0, end), 0)
    if len(walked) + len(above) > 4096:  # each kept row depends only on its field, so the memory may start over
        walked.clear()
    for probe in above:
        walked[probe] = row
    if row is not None:
        return set(row.split())
    best = None
    for field, reqs in ANNEX_A:
        if (plain == field or plain.startswith(field + ".") or plain.startswith(field + "[")) \
                and (best is None or len(field) > len(best[0])):
            best = (field, reqs)
    if best:
        return set(best[1].split())
    top = re.split(r"[.\[]", plain)[0]
    return {r for r, blocks in REQUIREMENT_BLOCKS.items() if top in blocks}


def _gap_kind(text):
    """'is' where a text entry is one of the gap answers, 'begins with' where it starts with one."""
    core = text.strip().lower()
    end = len(core)
    while end and (core[end - 1].isspace() or core[end - 1] in ".;:,"):  # a trim from the end, in one pass
        end -= 1
    core = core[:end]
    if core in GAP_ANSWERS:
        return "is"
    return "begins with" if any(core.startswith(g + " ") for g in GAP_ANSWERS) else None


def _gap_entries(node, parts, pointer, names, length=0):
    """Each text entry that is, or begins with, a gap answer: its path, a pointer that names only
    keys the schema lists, and which of the two it is. The path is put together only for a gap
    answer, and one longer than MAX_GAP_PATH characters stops the check."""
    if isinstance(node, dict):
        for key, value in node.items():
            shown = key if key in names else "(a key the schema does not list)"
            part = f".{key}" if length else str(key)
            yield from _gap_entries(value, parts + (part,), f"{pointer}/{shown}", names, length + len(part))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            part = f"[{index}]"
            yield from _gap_entries(value, parts + (part,), f"{pointer}/{index}", names, length + len(part))
    elif isinstance(node, str):
        kind = _gap_kind(node)
        if kind:
            if length > MAX_GAP_PATH:
                raise CannotRun(f"a gap answer sits under a path longer than {MAX_GAP_PATH} characters")
            yield "".join(parts), pointer, kind


def _name_words(text):
    """A name with case, punctuation and spacing set aside, in any script."""
    return re.sub(r"[\W_]+", " ", str(text).casefold()).strip()


def _utc_day(text):
    """The UTC calendar day of an RFC 3339 date and time, as a day number."""
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?(?:Z|([+-])(\d{2}):(\d{2}))\n?",
                     text.upper(), re.ASCII)
    day = datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).toordinal()
    seconds = int(m.group(4)) * 3600 + int(m.group(5)) * 60 + int(m.group(6))
    if m.group(7):
        offset = int(m.group(8)) * 3600 + int(m.group(9)) * 60
        seconds -= offset if m.group(7) == "+" else -offset
    return day + (seconds // 86400)


EXPIRES_AT_WORDS = ("The date by which the vendor issues a new declaration for a feed, a refresh or a renewing "
                    "license (R7). It sets no end to the vendor's statement about the delivery this declaration "
                    "accompanies.")


def apply_rules(report, declaration, declaration_sha256, rules, names):
    """The buyer's rules against one declaration."""
    recorded = rules["declaration_sha256"]
    if recorded is None:
        report.notice("the buyer's file records no declaration SHA-256")
    else:
        report.check(recorded == declaration_sha256,
                     "the buyer's file names this declaration's SHA-256" if recorded == declaration_sha256
                     else "the buyer's file names another SHA-256 for the declaration", pin=True)
    for requirement in rules["needed"]:
        ok = _populated(declaration, requirement)
        report.check(ok, f"{requirement}, named by a warranty: the declaration has "
                         f"{'a' if ok else 'no'} populated block for it")
    deid = declaration.get("de_identification") if isinstance(declaration.get("de_identification"), dict) else {}
    att = declaration.get("attestation") if isinstance(declaration.get("attestation"), dict) else {}
    offered = att.get("offered")
    for pair in rules["pairs"]:
        requirement, tier = pair.split(":")
        ok = _populated(declaration, requirement)
        report.check(ok, f"pair {pair}: the declaration has {'a' if ok else 'no'} populated block for {requirement}",
                     pin=True)
        if tier == "A" or pair == "R4:met":
            report.check(offered is True, f"pair {pair}: attestation.offered is "
                                          f"{'true' if offered is True else 'not true'}", pin=True)
        if requirement == "R3" and ok:
            stated = deid.get("tier")
            rank = _STATED_RANK.get(stated) if isinstance(stated, str) else None
            if deid.get("claimed") is False:
                report.check(False, f"pair {pair}: de_identification.claimed is false", pin=True)
            elif rank is not None and rank < _PAIR_RANK[tier]:
                report.check(False, f"pair {pair}: the vendor states tier {stated}", pin=True)
            else:
                report.check(True, f"pair {pair}: the vendor states no tier below the pair's")
        if requirement == "R5" and isinstance(declaration.get("evidence_package"), dict):
            marked = [key for key, value in declaration["evidence_package"].items() if value is False]
            for key in marked:
                shown = key if key in names else "(a key the schema does not list)"
                report.check(False, f"pair {pair}: evidence_package.{shown} is false", pin=True)
            if not marked:
                report.check(True, f"pair {pair}: no part of the evidence package is marked false")
    nogap = rules["nogap"]
    if nogap:
        found = 0
        walked, listed = {}, set(nogap)
        for path, pointer, kind in _gap_entries(declaration, (), "", names):
            hit = sorted(_field_requirements(path, walked) & listed, key=REQUIREMENTS.index)
            if hit:
                found += 1
                report.check(False, ("a gap answer" if kind == "is" else "an entry that begins with a gap answer")
                             + f" at {pointer}, on the buyer's no-gap list ({', '.join(hit)})", pin=True)
        if not found:
            report.check(True, f"no gap answer on the buyer's no-gap list ({_listed(nogap)})")
    if offered is True:
        fixed, depends = att.get("fee_fixed_before_result"), att.get("fee_depends_on_finding_sale_or_price")
        attester = _name_words(att["attester"]) if isinstance(att.get("attester"), str) else ""
        attester_words = set(attester.split())
        same, near = [], []
        for position, party in enumerate(rules["parties"]):
            roles = ", ".join(sorted({_role(r) for r in party["roles"]}))
            other = _name_words(party["name"])
            if attester and attester == other:
                same.append((position, roles))
            elif attester and other and (attester_words <= set(other.split())
                                         or set(other.split()) <= attester_words):
                near.append((position, roles))
        report.check(fixed is True, "R4: attestation.fee_fixed_before_result "
                     + ("is true" if fixed is True else "is false" if fixed is False
                        else "holds no true or false value"))
        report.check(depends is False, "R4: attestation.fee_depends_on_finding_sale_or_price "
                     + ("is false" if depends is False else "is true" if depends is True
                        else "holds no true or false value"))
        report.check(bool(attester), "R4: attestation.attester " + ("names someone" if attester else "names no one"))
        for position, roles in same:
            report.check(False, f"R4: attestation.attester is parties[{position}] of the buyer's file, listed as: {roles}")
        for position, roles in near:
            report.check(False, f"R4: attestation.attester resembles the name of parties[{position}] of the buyer's "
                                f"file ({roles}); the buyer reads the two names")
        if attester and not same and not near:
            report.check(True, "R4: attestation.attester equals no party name in the buyer's file"
                         if rules["parties"] else "R4: the buyer's file names no party to compare the attester with")
        if fixed is False or depends is True or same:
            for pair in rules["pairs"]:
                if pair.endswith(":A") or pair == "R4:met":
                    report.check(False, f"pair {pair}: a condition of R4 fails on the inputs above", pin=True)
        report.notice("R4: attestation.attester_relationships and attestation.prior_engagements are left for "
                      "the buyer to read; the buyer scores R4")
    elif offered is False:
        report.notice("R4: attestation.offered is false; when no attestation is offered, R4 is not applicable; "
                      "the buyer scores R4")
    else:
        report.check(False, "R4: attestation.offered holds no true or false value")


# --- time-stamp tokens (RFC 3161) ------------------------------------------------------------
#
# A token file is a time-stamp response (RFC 3161, section 2.4.2). The gate reads every part of
# the file by its template, in DER, the encoding its signatures cover. A length in the indefinite
# form or longer than it needs to be, a tag in the long form, a constructed string, a set out of
# order (the bag of certificates aside, whose order OpenSSL also leaves as written) and bytes after
# the end each stop the run with exit 2. So does any algorithm, structure
# or critical extension this file does not implement.

OID_SIGNED_DATA = "1.2.840.113549.1.7.2"            # RFC 5652, section 5.1
OID_TST_INFO = "1.2.840.113549.1.9.16.1.4"          # RFC 3161, section 2.4.2
OID_CONTENT_TYPE = "1.2.840.113549.1.9.3"           # RFC 5652, section 11.1
OID_MESSAGE_DIGEST = "1.2.840.113549.1.9.4"         # RFC 5652, section 11.2
OID_SIGNING_CERT = "1.2.840.113549.1.9.16.2.12"     # RFC 2634, section 5.4; RFC 5035, section 5.4.2
OID_SIGNING_CERT_V2 = "1.2.840.113549.1.9.16.2.47"  # RFC 5035, section 5.4.1; RFC 5816, section 2.2.1
OID_RSA = "1.2.840.113549.1.1.1"                    # RFC 3279, section 2.3.1
OID_EC = "1.2.840.10045.2.1"                        # RFC 5480, section 2.1.1
OID_TIME_STAMPING = "1.3.6.1.5.5.7.3.8"             # RFC 3161, section 2.3
EXT_BASIC = "2.5.29.19"                             # RFC 5280, section 4.2.1.9
EXT_KEY_USAGE = "2.5.29.15"                         # RFC 5280, section 4.2.1.3
EXT_EXTENDED_KEY_USAGE = "2.5.29.37"                # RFC 5280, section 4.2.1.12
EXT_SUBJECT_KEY_ID = "2.5.29.14"                    # RFC 5280, section 4.2.1.2
EXT_AUTHORITY_KEY_ID = "2.5.29.35"                  # RFC 5280, section 4.2.1.1
EXT_ALT_NAME = "2.5.29.17"                          # RFC 5280, section 4.2.1.6
EXT_POLICIES = "2.5.29.32"                          # RFC 5280, section 4.2.1.4
EXT_CRL_POINTS = "2.5.29.31"                        # RFC 5280, section 4.2.1.13
EXT_ACCESS = "1.3.6.1.5.5.7.1.1"                    # RFC 5280, section 4.2.2.1
# Extensions the gate reads when they are marked critical.
EXT_READ_WHEN_CRITICAL = {EXT_BASIC, EXT_KEY_USAGE, EXT_EXTENDED_KEY_USAGE, EXT_ALT_NAME}
# Extensions that change which paths are valid, or that OpenSSL reads where the gate does not. The
# gate implements none of them, so a certificate that carries one stops the run whether or not it
# is marked critical.
EXT_PATH_RULES = {"2.5.29.30": "name constraints", "2.5.29.33": "policy mappings",
                  "2.5.29.36": "policy constraints", "2.5.29.54": "an inhibit any policy extension",
                  "1.3.6.1.5.5.7.1.7": "IP address blocks", "1.3.6.1.5.5.7.1.8": "autonomous system numbers",
                  "1.3.6.1.5.5.7.1.14": "a proxy certificate extension",
                  "2.16.840.1.113730.1.1": "a certificate type extension (2.16.840.1.113730.1.1)"}
# The hash algorithms the gate computes, by object identifier and by the schema's name.
HASH_BY_OID = {"2.16.840.1.101.3.4.2.1": "sha-256", "2.16.840.1.101.3.4.2.2": "sha-384",
               "2.16.840.1.101.3.4.2.3": "sha-512", "2.16.840.1.101.3.4.2.8": "sha3-256"}
HASHLIB_NAME = {"sha-256": "sha256", "sha-384": "sha384", "sha-512": "sha512", "sha3-256": "sha3_256"}
# Signature algorithms: RSASSA-PKCS1-v1_5 (RFC 8017; identifiers in RFC 4055, section 5) and ECDSA (RFC 5758,
# section 3.2), each with SHA-256, SHA-384 or SHA-512.
RSA_SIGNATURE = {"1.2.840.113549.1.1.11": "sha256", "1.2.840.113549.1.1.12": "sha384",
                 "1.2.840.113549.1.1.13": "sha512"}
ECDSA_SIGNATURE = {"1.2.840.10045.4.3.2": "sha256", "1.2.840.10045.4.3.3": "sha384",
                   "1.2.840.10045.4.3.4": "sha512"}
SIGNATURE_HASHES = {"sha-256": "sha256", "sha-384": "sha384", "sha-512": "sha512"}
# The encoding of DigestInfo before the hash, for EMSA-PKCS1-v1_5 (RFC 8017, section 9.2, notes).
DIGEST_INFO = {"sha256": bytes.fromhex("3031300d060960864801650304020105000420"),
               "sha384": bytes.fromhex("3041300d060960864801650304020205000430"),
               "sha512": bytes.fromhex("3051300d060960864801650304020305000440")}
# Curves P-256 and P-384 (RFC 5480, section 2.1.1.1), with a = p - 3: p, b, the base point and
# its order n, from the domain parameters of FIPS 186.
CURVES = {
    "1.2.840.10045.3.1.7": (
        0xffffffff00000001000000000000000000000000ffffffffffffffffffffffff,
        0x5ac635d8aa3a93e7b3ebbd55769886bc651d06b0cc53b0f63bce3c3e27d2604b,
        0x6b17d1f2e12c4247f8bce6e563a440f277037d812deb33a0f4a13945d898c296,
        0x4fe342e2fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5,
        0xffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551),
    "1.3.132.0.34": (
        0xfffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffeffffffff0000000000000000ffffffff,
        0xb3312fa7e23ee7e4988e056be3f82d19181d9c6efe8141120314088f5013875ac656398d8a2ed19d2a85c8edd3ec2aef,
        0xaa87ca22be8b05378eb1c71ef320ad746e1d3b628ba79b9859f741e082542a385502f25dbf55296c3a545e3872760ab7,
        0x3617de4a96262c6f5d9e98bf9292dc29f8f41dbd289a147ce9da3113b5f0b8c00a60b1ce1d7e819d7a431d7c90ea0e5f,
        0xffffffffffffffffffffffffffffffffffffffffffffffffc7634d81f4372ddf581a0db248b0a77aecec196accc52973),
}
OID_CPS_QUALIFIER = "1.3.6.1.5.5.7.2.1"
OID_USER_NOTICE = "1.3.6.1.5.5.7.2.2"
_DISPLAY_TEXT = (0x16, 0x1A, 0x1E, 0x0C)  # IA5String, VisibleString, BMPString, UTF8String
MIN_RSA_BITS = 2048
MAX_RSA_BITS = 16384  # OpenSSL's bound on a modulus (OPENSSL_RSA_MAX_MODULUS_BITS)
MIN_RSA_EXPONENT = 65537
MAX_RSA_EXPONENT_BITS = 64  # OpenSSL's bound on an exponent for a modulus over 3072 bits; the gate applies it to every size
MAX_CERTIFICATES = 32  # the most certificates the gate reads in one token
MAX_PATH = 8  # the most certificates between the signer and a root
TOKEN_LEFT_FOR_OPENSSL = ("Without a root file the gate checks nothing about who issued the token; those checks are "
                          "left for `openssl ts -verify`.")
NO_REVOCATION = ("The gate checks no certificate on the path for revocation, because it opens no network "
                 "connection.")
_TST_INFO_TYPE = bytes.fromhex("060b2a864886f70d0109100104")  # the object identifier, as an element
_GENERAL_NAME_TAGS = {0xA0, 0x81, 0x82, 0xA3, 0xA4, 0xA5, 0x86, 0x87, 0x88}  # RFC 5280, section 4.2.1.6


def _not_der():
    return CannotRun("a time-stamp token or certificate is not encoded as DER requires")


def _not_token():
    return CannotRun("the time-stamp token is not a time-stamp response (RFC 3161, section 2.4.2)")


def _not_certificate():
    return CannotRun("a certificate is not a certificate as RFC 5280, section 4.1, gives it")


def _unread(what):
    return CannotRun(f"this version of the gate does not read {what}")


# DER, read strictly.

def _element(data, pos, end):
    """One element that starts at pos: its tag, and where its content starts and ends."""
    if pos + 2 > end:
        raise _not_der()
    tag = data[pos]
    if tag & 0x1F == 0x1F:
        raise _not_der()
    first = data[pos + 1]
    pos += 2
    if first < 0x80:
        length = first
    else:
        count = first & 0x7F
        if count == 0 or count > 4 or pos + count > end or data[pos] == 0:
            raise _not_der()
        length = int.from_bytes(data[pos:pos + count], "big")
        if length < 0x80:
            raise _not_der()
        pos += count
    if pos + length > end:
        raise _not_der()
    return tag, pos, pos + length


def _elements(data, start, end):
    """The elements that fill start to end exactly, each as (tag, content start, content end,
    element start)."""
    found, pos = [], start
    while pos < end:
        tag, body, stop = _element(data, pos, end)
        found.append((tag, body, stop, pos))
        pos = stop
    return found


def _one(data, start, end, tag):
    """The one element that fills start to end, which carries the tag given."""
    parts = _elements(data, start, end)
    if len(parts) != 1 or parts[0][0] != tag:
        raise _not_der() if len(parts) != 1 else _not_token()
    return parts[0]


def _integer(data, start, end):
    if start >= end or (end - start > 1 and ((data[start] == 0x00 and data[start + 1] < 0x80)
                                             or (data[start] == 0xFF and data[start + 1] >= 0x80))):
        raise _not_der()
    return int.from_bytes(data[start:end], "big", signed=True)


def _oid(data, start, end):
    """An object identifier in its dotted form."""
    if start >= end or data[end - 1] & 0x80:
        raise _not_der()
    arcs, value, fresh = [], 0, True
    for byte in data[start:end]:
        if fresh and byte == 0x80:
            raise _not_der()
        value = (value << 7) | (byte & 0x7F)
        fresh = not (byte & 0x80)
        if fresh:
            arcs.append(value)
            value = 0
    first = min(arcs[0] // 40, 2)
    return ".".join(str(arc) for arc in [first, arcs[0] - 40 * first] + arcs[1:])


def _bits(data, start, end):
    """The octets of a BIT STRING with no unused bits."""
    if start >= end or data[start] != 0:
        raise _not_der() if start >= end or data[start] > 7 else _not_certificate()
    return bytes(data[start + 1:end])


_RE_UTC_TIME = re.compile(rb"(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})Z")
_RE_GENERALIZED_TIME = re.compile(rb"(\d{4})(\d{2})(\d{2})(\d{2})(\d{2})(\d{2})(?:\.(\d*[1-9]))?Z")


def _seconds(year, month, day, hour, minute, second):
    try:
        datetime.datetime(year, month, day, hour, minute, second)
    except ValueError:
        raise _not_der()
    return calendar.timegm((year, month, day, hour, minute, second, 0, 0, 0))


def _time(tag, content, whole=False):
    """A UTCTime or GeneralizedTime in DER, as seconds since 1970 UTC (RFC 5280, section 4.1.2.5)."""
    if tag == 0x17:
        m = _RE_UTC_TIME.fullmatch(content)
        if not m:
            raise _not_der()
        year = int(m.group(1))
        year += 1900 if year >= 50 else 2000
        return Fraction(_seconds(year, *(int(m.group(i)) for i in range(2, 7))))
    if tag == 0x18:
        m = _RE_GENERALIZED_TIME.fullmatch(content)
        if not m or (whole and m.group(7)):
            raise _not_der()
        value = Fraction(_seconds(*(int(m.group(i)) for i in range(1, 7))))
        return value + (Fraction(int(m.group(7)), 10 ** len(m.group(7))) if m.group(7) else 0)
    raise _not_der()


def _check_primitive(tag, data, start, end):
    content = data[start:end]
    if tag in (0x00, 0x10, 0x11):
        raise _not_der()
    if tag == 0x01 and content not in (b"\x00", b"\xff"):
        raise _not_der()
    if tag in (0x02, 0x0A):
        _integer(data, start, end)
    elif tag == 0x03:
        if not content or content[0] > 7 or (len(content) == 1 and content[0]) \
                or (len(content) > 1 and content[-1] & ((1 << content[0]) - 1)):
            raise _not_der()
    elif tag == 0x05 and content:
        raise _not_der()
    elif tag == 0x06:
        _oid(data, start, end)
    elif tag in (0x17, 0x18):
        _time(tag, bytes(content))
    elif tag == 0x0C:
        try:
            bytes(content).decode("utf-8")
        except UnicodeDecodeError:
            raise _not_der()
    elif tag in (0x1E, 0x1C):
        # OpenSSL brings these to UTF-8 when it reads a name, one code unit at a time, and refuses a
        # surrogate (paired or not) or a code point above U+10FFFF there; the gate refuses them
        # wherever they stand.
        try:
            bytes(content).decode("utf-16-be" if tag == 0x1E else "utf-32-be")
        except UnicodeDecodeError:
            raise _not_der()
        if tag == 0x1E and any(0xD8 <= content[i] <= 0xDF for i in range(0, len(content), 2)):
            raise _not_der()


def _in_order(data, members):
    """DER puts the members of a set in ascending order of their encodings (X.690, 11.6). No whole
    encoding is a prefix of another, so the order of the bytes as they stand is that order."""
    return all(data[members[i][3]:members[i][2]] <= data[members[i + 1][3]:members[i + 1][2]]
               for i in range(len(members) - 1))


def _check_der(data, start, end, depth=0):
    """Every element from start to end, and every element inside each, encoded as DER requires."""
    if depth > 40:
        raise _not_der()
    for tag, body, stop, _ in _elements(data, start, end):
        if tag & 0x20:
            if tag & 0xC0 == 0 and tag not in (0x30, 0x31):
                raise _not_der()
            _check_der(data, body, stop, depth + 1)
            if tag == 0x31 and not _in_order(data, _elements(data, body, stop)):
                raise _not_der()
        elif tag & 0xC0 == 0:
            _check_primitive(tag, data, body, stop)


def _not_name():
    return CannotRun("a name in a certificate or token is not a name as RFC 5280, section 4.1.2.4, gives it")


# The string types a name may hold (RFC 5280, section 4.1.2.4, and appendix A.1).
_NAME_VALUE_TAGS = {0x0C, 0x12, 0x13, 0x14, 0x16, 0x1C, 0x1E}


def _check_name(data, start, end):
    """The content of a Name: relative distinguished names, each a set of one or more pairs of an
    object identifier and a string."""
    for tag, body, stop, _ in _elements(data, start, end):
        pairs = _elements(data, body, stop)
        if tag != 0x31 or not pairs:
            raise _not_name()
        for pair_tag, pair_body, pair_stop, _ in pairs:
            parts = _elements(data, pair_body, pair_stop)
            if pair_tag != 0x30 or [p[0] for p in parts][:1] != [0x06] or len(parts) != 2 \
                    or parts[1][0] not in _NAME_VALUE_TAGS:
                raise _not_name()


def _check_general_name(data, tag, start, end):
    """One GeneralName (RFC 5280, section 4.2.1.6), read by its form."""
    if tag == 0xA4:
        inner = _one(data, start, end, 0x30)
        _check_name(data, inner[1], inner[2])
    elif tag == 0xA0:
        parts = _elements(data, start, end)
        if [p[0] for p in parts] != [0x06, 0xA0] or len(_elements(data, parts[1][1], parts[1][2])) != 1:
            raise _not_name()
    elif tag == 0x88:
        _oid(data, start, end)
    elif tag in (0xA3, 0xA5):
        raise _unread("a name in the x400Address or ediPartyName form")
    elif tag not in (0x81, 0x82, 0x86, 0x87):
        raise _not_name()


def _check_general_names(data, start, end):
    names = _elements(data, start, end)
    if not names:
        raise _not_name()
    for tag, body, stop, _ in names:
        _check_general_name(data, tag, body, stop)
    return names


def _check_policies(data, start, end, fail=None):
    """A sequence of PolicyInformation (RFC 5280, section 4.2.1.4). fail gives the error to raise:
    a certificate's by default, a token's for the policies of a signing-certificate attribute."""
    fail = fail or _not_certificate
    for tag, body, stop, _ in _elements(data, start, end):
        parts = _elements(data, body, stop)
        if tag != 0x30 or [p[0] for p in parts] not in ([0x06], [0x06, 0x30]):
            raise fail()
        if len(parts) == 2:
            for q_tag, q_body, q_stop, _ in _elements(data, parts[1][1], parts[1][2]):
                fields = _elements(data, q_body, q_stop)
                if q_tag != 0x30 or [f[0] for f in fields] not in ([0x06, 0x16], [0x06, 0x30]):
                    raise fail()
                qualifier = _oid(data, fields[0][1], fields[0][2])
                if qualifier == OID_CPS_QUALIFIER and fields[1][0] == 0x16:
                    continue
                if qualifier != OID_USER_NOTICE or fields[1][0] != 0x30:
                    raise _unread("a policy qualifier other than a CPS pointer or a user notice (RFC 5280, section 4.2.1.4)")
                _check_user_notice(data, fields[1][1], fields[1][2], fail)


def _check_user_notice(data, start, end, fail):
    """A UserNotice: an optional NoticeReference, then an optional DisplayText (RFC 5280, section 4.2.1.4)."""
    rest = _elements(data, start, end)
    if rest and rest[0][0] == 0x30:
        reference = _elements(data, rest[0][1], rest[0][2])
        if len(reference) != 2 or reference[0][0] not in _DISPLAY_TEXT or reference[1][0] != 0x30:
            raise fail()
        if any(n[0] != 0x02 for n in _elements(data, reference[1][1], reference[1][2])):
            raise fail()
        rest = rest[1:]
    if len(rest) > 1 or (rest and rest[0][0] not in _DISPLAY_TEXT):
        raise fail()


def _algorithm(data, start, end):
    """An AlgorithmIdentifier: its object identifier, and its parameters as None where they are
    absent, b"" where they are NULL, or else the bytes of the element that holds them."""
    parts = _elements(data, start, end)
    if not parts or parts[0][0] != 0x06 or len(parts) > 2:
        raise _not_token()
    oid = _oid(data, parts[0][1], parts[0][2])
    if len(parts) == 1:
        return oid, None
    tag, _, stop, at = parts[1]
    return oid, (b"" if tag == 0x05 else bytes(data[at:stop]))


def _hash_algorithm(data, start, end):
    """The schema's name of a hash AlgorithmIdentifier whose parameters are absent or NULL."""
    oid, parameters = _algorithm(data, start, end)
    if oid not in HASH_BY_OID or parameters not in (None, b""):
        raise _unread("a hash algorithm other than SHA-256, SHA-384, SHA-512 or SHA3-256")
    return HASH_BY_OID[oid]


def _signature_algorithm(data, start, end, rsa_encryption=False):
    """The family and hash of a signature AlgorithmIdentifier. With rsa_encryption, the plain RSA
    identifier of a signer is also read, and its hash is None: the signer's digest gives it."""
    oid, parameters = _algorithm(data, start, end)
    if oid in RSA_SIGNATURE and parameters == b"":
        return "rsa", RSA_SIGNATURE[oid]
    if oid in ECDSA_SIGNATURE and parameters is None:
        return "ec", ECDSA_SIGNATURE[oid]
    if rsa_encryption and oid == OID_RSA and parameters == b"":
        return "rsa", None
    raise _unread("a signature algorithm other than RSASSA-PKCS1-v1_5 (RFC 8017) or ECDSA, "
                  "each with SHA-256, SHA-384 or SHA-512")


# Certificates (RFC 5280, section 4.1).

NAMES_THAT_FOLD = "names that differ only in case, spaces or string type"
_STRING_TAGS = {0x0C: "utf-8", 0x12: "latin-1", 0x13: "latin-1", 0x14: "latin-1", 0x15: "latin-1", 0x16: "latin-1",
                0x19: "latin-1", 0x1A: "latin-1", 0x1B: "latin-1", 0x1C: "utf-32-be", 0x1E: "utf-16-be"}


def _folded(name):
    """The folded form of a name, worked out once while it is among the 64 last used. Each token's
    check starts with none kept, and the server keeps none from one request to the next."""
    return _fold(bytes(name))


@functools.lru_cache(maxsize=64)
def _fold(name):
    """A name folded more coarsely than OpenSSL folds it to compare names: each string value as
    text in lower case, its white space made single spaces and trimmed, whatever its string type,
    and the values of each relative name in any order. Names OpenSSL counts as equal fold equal.
    The gate compares names byte for byte, and stops where two names fold equal and differ."""
    top = _one(name, 0, len(name), 0x30)
    folded = []
    for _, rdn_body, rdn_stop, _ in _elements(name, top[1], top[2]):
        values = []
        for _, ava_body, ava_stop, _ in _elements(name, rdn_body, rdn_stop):
            parts = _elements(name, ava_body, ava_stop)
            kind = bytes(name[parts[0][3]:parts[0][2]])
            tag, body, stop, at = parts[1]
            if tag in _STRING_TAGS:
                text = bytes(name[body:stop]).decode(_STRING_TAGS[tag], "replace")
                values.append((kind, " ".join(text.casefold().split()).encode("utf-8")))
            else:
                values.append((kind, bytes(name[at:stop])))
        folded.append(tuple(sorted(values)))
    return tuple(folded)

class Certificate:
    """One X.509 version 3 certificate, read by its template."""

    def __init__(self, data, at, stop):
        tag, body, end = _element(data, at, stop)
        parts = _elements(data, body, end)
        if tag != 0x30 or end != stop or [p[0] for p in parts] != [0x30, 0x30, 0x03]:
            raise _not_certificate()
        tbs, algorithm, signature = parts
        self.raw = bytes(data[at:stop])
        self.tbs = bytes(data[tbs[3]:tbs[2]])
        self.signature_algorithm = bytes(data[algorithm[3]:algorithm[2]])
        self.signature = _bits(data, signature[1], signature[2])
        fields = _elements(data, tbs[1], tbs[2])
        tags = [f[0] for f in fields]
        if 0x81 in tags or 0x82 in tags:
            raise _unread("a certificate with unique identifiers")
        if tags[:7] != [0xA0, 0x02, 0x30, 0x30, 0x30, 0x30, 0x30] or tags[7:] not in ([], [0xA3]):
            raise _not_certificate()
        version = _one(data, fields[0][1], fields[0][2], 0x02)
        if _integer(data, version[1], version[2]) != 2:
            raise _unread("a certificate of a version other than 3")
        _integer(data, fields[1][1], fields[1][2])
        self.serial = bytes(data[fields[1][1]:fields[1][2]])
        _algorithm(data, fields[2][1], fields[2][2])
        _algorithm(data, algorithm[1], algorithm[2])
        self.tbs_signature_algorithm = bytes(data[fields[2][3]:fields[2][2]])
        _check_name(data, fields[3][1], fields[3][2])
        _check_name(data, fields[5][1], fields[5][2])
        self.issuer = bytes(data[fields[3][3]:fields[3][2]])
        validity = _elements(data, fields[4][1], fields[4][2])
        if len(validity) != 2:
            raise _not_certificate()
        self.not_before, self.not_after = (_time(t, bytes(data[s:e]), whole=True) for t, s, e, _ in validity)
        self.subject = bytes(data[fields[5][3]:fields[5][2]])
        self.key = _read_key(data, fields[6][1], fields[6][2])
        self.self_issued = self.subject == self.issuer
        if not self.self_issued and _folded(self.subject) == _folded(self.issuer):
            raise _unread(NAMES_THAT_FOLD)
        self.extensions = {}
        if len(fields) == 8:
            listed = _one(data, fields[7][1], fields[7][2], 0x30)
            items = _elements(data, listed[1], listed[2])
            if not items:
                raise _not_certificate()
            for item_tag, item_body, item_end, _ in items:
                sub = _elements(data, item_body, item_end)
                kinds = [s[0] for s in sub]
                if item_tag != 0x30 or kinds not in ([0x06, 0x04], [0x06, 0x01, 0x04]):
                    raise _not_certificate()
                if len(sub) == 3 and data[sub[1][1]:sub[1][2]] != b"\xff":
                    raise _not_der()  # DER leaves out a value equal to its default, here FALSE
                oid = _oid(data, sub[0][1], sub[0][2])
                if oid in self.extensions:
                    raise _unread("a certificate that carries one extension twice")
                value = bytes(data[sub[-1][1]:sub[-1][2]])
                _check_der(value, 0, len(value))
                if len(_elements(value, 0, len(value))) != 1:
                    raise _not_certificate()
                self.extensions[oid] = (len(sub) == 3, value)
        self._read_extensions()

    def _read_extensions(self):
        for oid, (critical, value) in self.extensions.items():
            if oid in EXT_PATH_RULES:
                raise _unread("a certificate that carries " + EXT_PATH_RULES[oid])
            if critical and oid not in EXT_READ_WHEN_CRITICAL:
                raise _unread("a critical extension of a certificate that it does not list")
        self.ca, self.path_length = False, None
        if EXT_BASIC in self.extensions:
            value = self.extensions[EXT_BASIC][1]
            inner = _one(value, 0, len(value), 0x30)
            parts = _elements(value, inner[1], inner[2])
            kinds = [p[0] for p in parts]
            if kinds not in ([], [0x01], [0x02], [0x01, 0x02]):
                raise _not_certificate()
            if 0x01 in kinds:
                if value[parts[0][1]:parts[0][2]] != b"\xff":
                    raise _not_der()
                self.ca = True
            if 0x02 in kinds:
                self.path_length = _integer(value, parts[-1][1], parts[-1][2])
                if self.path_length < 0 or not self.ca:
                    raise _unread("basic constraints with a path length and no authority")
        self.key_usage = None
        if EXT_KEY_USAGE in self.extensions:
            value = self.extensions[EXT_KEY_USAGE][1]
            bits = _one(value, 0, len(value), 0x03)
            content = value[bits[1]:bits[2]]
            usable = (len(content) - 1) * 8 - content[0]
            self.key_usage = {i for i in range(usable) if content[1 + i // 8] & (0x80 >> (i % 8))}
            if not self.key_usage:
                raise _not_certificate()
        self.extended_key_usage = None
        if EXT_EXTENDED_KEY_USAGE in self.extensions:
            value = self.extensions[EXT_EXTENDED_KEY_USAGE][1]
            listed = _one(value, 0, len(value), 0x30)
            purposes = _elements(value, listed[1], listed[2])
            if not purposes or any(p[0] != 0x06 for p in purposes):
                raise _not_certificate()
            self.extended_key_usage = [_oid(value, p[1], p[2]) for p in purposes]
        self.key_id = None
        if EXT_SUBJECT_KEY_ID in self.extensions:
            value = self.extensions[EXT_SUBJECT_KEY_ID][1]
            octets = _one(value, 0, len(value), 0x04)
            self.key_id = bytes(value[octets[1]:octets[2]])
        self.authority_key_id = self.authority_issuer = self.authority_serial = None
        if EXT_AUTHORITY_KEY_ID in self.extensions:
            value = self.extensions[EXT_AUTHORITY_KEY_ID][1]
            listed = _one(value, 0, len(value), 0x30)
            parts = _elements(value, listed[1], listed[2])
            kinds = [p[0] for p in parts]
            if kinds != [k for k in (0x80, 0xA1, 0x82) if k in kinds]:
                raise _not_certificate()
            for kind, start, end, _ in parts:
                if kind == 0x80:
                    self.authority_key_id = bytes(value[start:end])
                elif kind == 0xA1:
                    names = _check_general_names(value, start, end)
                    directories = [bytes(value[n[1]:n[2]]) for n in names if n[0] == 0xA4]
                    self.authority_issuer = directories[0] if directories else None
                else:
                    _integer(value, start, end)
                    self.authority_serial = bytes(value[start:end])
        self.alt_names = []
        if EXT_ALT_NAME in self.extensions:
            value = self.extensions[EXT_ALT_NAME][1]
            listed = _one(value, 0, len(value), 0x30)
            names = _check_general_names(value, listed[1], listed[2])
            self.alt_names = [bytes(value[n[3]:n[2]]) for n in names]
        if EXT_POLICIES in self.extensions:
            value = self.extensions[EXT_POLICIES][1]
            listed = _one(value, 0, len(value), 0x30)
            _check_policies(value, listed[1], listed[2])
        if EXT_CRL_POINTS in self.extensions:  # RFC 5280, section 4.2.1.13
            value = self.extensions[EXT_CRL_POINTS][1]
            listed = _one(value, 0, len(value), 0x30)
            for tag, body, stop, _ in _elements(value, listed[1], listed[2]):
                parts = _elements(value, body, stop)
                kinds = [p[0] for p in parts]
                if tag != 0x30 or not kinds or kinds != [k for k in (0xA0, 0x81, 0xA2) if k in kinds]:
                    raise _not_certificate()
                if 0xA0 not in kinds and 0xA2 not in kinds:  # "distributionPoint or cRLIssuer MUST be present"
                    raise _not_certificate()
                for kind, start, end, _ in parts:
                    if kind == 0xA0:
                        point = _elements(value, start, end)
                        if len(point) != 1 or point[0][0] not in (0xA0, 0xA1):
                            raise _not_certificate()
                        if point[0][0] == 0xA0:
                            _check_general_names(value, point[0][1], point[0][2])
                        else:
                            members = _elements(value, point[0][1], point[0][2])
                            if not members:
                                raise _not_certificate()
                            for m_tag, m_body, m_stop, _ in members:
                                pair = _elements(value, m_body, m_stop)
                                if m_tag != 0x30 or len(pair) != 2 or pair[0][0] != 0x06 or pair[1][0] not in _NAME_VALUE_TAGS:
                                    raise _not_name()
                    elif kind == 0x81:
                        _check_primitive(0x03, value, start, end)
                    elif kind == 0xA2:
                        _check_general_names(value, start, end)
        if EXT_ACCESS in self.extensions:  # RFC 5280, section 4.2.2.1
            value = self.extensions[EXT_ACCESS][1]
            listed = _one(value, 0, len(value), 0x30)
            for tag, body, stop, _ in _elements(value, listed[1], listed[2]):
                parts = _elements(value, body, stop)
                if tag != 0x30 or len(parts) != 2 or parts[0][0] != 0x06:
                    raise _not_certificate()
                _check_general_name(value, *parts[1][:3])


def _read_key(data, start, end):
    """A subject public key: RSA (RFC 3279, section 2.3.1) or an uncompressed point on P-256 or
    P-384 (RFC 5480, sections 2.1.1 and 2.2)."""
    parts = _elements(data, start, end)
    if [p[0] for p in parts] != [0x30, 0x03]:
        raise _not_certificate()
    oid, parameters = _algorithm(data, parts[0][1], parts[0][2])
    key = _bits(data, parts[1][1], parts[1][2])
    if oid == OID_RSA and parameters == b"":
        listed = _one(key, 0, len(key), 0x30)
        numbers = _elements(key, listed[1], listed[2])
        if [n[0] for n in numbers] != [0x02, 0x02]:
            raise _not_certificate()
        modulus, exponent = (_integer(key, n[1], n[2]) for n in numbers)
        if modulus <= 0 or exponent <= 0:
            raise _not_certificate()
        return ("rsa", modulus, exponent)
    if oid == OID_EC and parameters is not None and parameters[:1] == b"\x06":
        named = _one(parameters, 0, len(parameters), 0x06)
        curve = _oid(parameters, named[1], named[2])
        if curve in CURVES:
            p, b = CURVES[curve][0], CURVES[curve][1]
            size = (p.bit_length() + 7) // 8
            if len(key) != 1 + 2 * size or key[0] != 0x04:
                raise _unread("an elliptic curve key in a form other than uncompressed")
            x, y = int.from_bytes(key[1:1 + size], "big"), int.from_bytes(key[1 + size:], "big")
            if x >= p or y >= p or (y * y - x * x * x + 3 * x - b) % p:
                raise CannotRun("a certificate holds an elliptic curve key that is not a point on its curve")
            return ("ec", curve, x, y)
    raise _unread("a key of a kind other than RSA, or ECDSA on P-256 or P-384")


# Signatures.

def _rsa_verify(n, e, hash_name, message, signature):
    """RSASSA-PKCS1-V1_5-VERIFY (RFC 8017, section 8.2.2), with the whole expected encoding built
    here and compared (EMSA-PKCS1-v1_5, section 9.2)."""
    k = (n.bit_length() + 7) // 8
    if len(signature) != k:
        return False
    s = int.from_bytes(signature, "big")
    if not 0 < s < n:
        return False
    encoded = pow(s, e, n).to_bytes(k, "big")
    digest_info = DIGEST_INFO[hash_name] + hashlib.new(hash_name, message).digest()
    if k < len(digest_info) + 11:
        return False
    expected = b"\x00\x01" + b"\xff" * (k - len(digest_info) - 3) + b"\x00" + digest_info
    return hmac.compare_digest(encoded, expected)


def _point_add(curve, first, second):
    """The sum of two points in affine form, where None is the point at infinity."""
    if first is None:
        return second
    if second is None:
        return first
    p = CURVES[curve][0]
    (x1, y1), (x2, y2) = first, second
    if x1 == x2:
        if (y1 + y2) % p == 0:
            return None
        slope = (3 * x1 * x1 - 3) * pow(2 * y1, -1, p) % p
    else:
        slope = (y2 - y1) * pow(x2 - x1, -1, p) % p
    x3 = (slope * slope - x1 - x2) % p
    return x3, (slope * (x1 - x3) - y1) % p


def _ecdsa_verify(curve, qx, qy, hash_name, message, signature):
    """ECDSA verification: r and s from Ecdsa-Sig-Value (RFC 3279, section 2.2.3), each from 1 to
    one less than the order n; u1 = e / s and u2 = r / s modulo n; the signature holds when the x
    coordinate of u1 G + u2 Q, modulo n, equals r (RFC 6090, sections 5.4.3 and 7.2)."""
    p, _, gx, gy, n = CURVES[curve]
    try:
        listed = _one(signature, 0, len(signature), 0x30)
        numbers = _elements(signature, listed[1], listed[2])
        if [m[0] for m in numbers] != [0x02, 0x02]:
            return False
        r, s = (_integer(signature, m[1], m[2]) for m in numbers)
    except CannotRun:
        return False
    if not (1 <= r < n and 1 <= s < n):
        return False
    digest = hashlib.new(hash_name, message).digest()
    e = int.from_bytes(digest, "big") >> max(0, len(digest) * 8 - n.bit_length())
    w = pow(s, -1, n)
    u1, u2 = e * w % n, r * w % n
    total, both = None, _point_add(curve, (gx, gy), (qx, qy))
    for i in range(max(u1.bit_length(), u2.bit_length()) - 1, -1, -1):
        total = _point_add(curve, total, total)
        step = ((u1 >> i) & 1, (u2 >> i) & 1)
        if step == (1, 1):
            total = _point_add(curve, total, both)
        elif step == (1, 0):
            total = _point_add(curve, total, (gx, gy))
        elif step == (0, 1):
            total = _point_add(curve, total, (qx, qy))
    return total is not None and total[0] % n == r


def _verify(key, family, hash_name, message, signature):
    """Whether signature is a valid signature of message with key. A key or an algorithm the gate
    does not implement stops the run with exit 2."""
    if family != key[0]:
        raise _unread("a signature whose algorithm does not fit its key")
    if family == "rsa":
        _, n, e = key
        if n.bit_length() < MIN_RSA_BITS or n % 2 == 0:
            raise _unread(f"an RSA key with a modulus under {MIN_RSA_BITS} bits, or an even one")
        if e < MIN_RSA_EXPONENT or e % 2 == 0:
            raise _unread(f"an RSA key with a public exponent under {MIN_RSA_EXPONENT}, or an even one")
        if n.bit_length() > MAX_RSA_BITS or e.bit_length() > MAX_RSA_EXPONENT_BITS or e >= n:
            raise _unread(f"an RSA key with a modulus over {MAX_RSA_BITS} bits, a public exponent over "
                          f"{MAX_RSA_EXPONENT_BITS} bits, or an exponent not under the modulus")
        return _rsa_verify(n, e, hash_name, message, signature)
    return _ecdsa_verify(key[1], key[2], key[3], hash_name, message, signature)


# The response, read by its template (RFC 3161, section 2.4.2; RFC 5652, sections 3 and 5).

def _attributes(data, start, end):
    """A set of attributes: each type once, each with one or more values, in DER's order."""
    members = _elements(data, start, end)
    if not members or not _in_order(data, members):
        raise _not_der() if members else _not_token()
    found = {}
    for tag, body, stop, _ in members:
        parts = _elements(data, body, stop)
        if tag != 0x30 or [p[0] for p in parts] != [0x06, 0x31]:
            raise _not_token()
        oid = _oid(data, parts[0][1], parts[0][2])
        values = _elements(data, parts[1][1], parts[1][2])
        if oid in found or not values:
            raise _not_token()
        found[oid] = [bytes(data[v[3]:v[2]]) for v in values]
    return found


def _read_signer(data, element):
    tag, body, stop, at = element
    parts = _elements(data, body, stop)
    kinds = [p[0] for p in parts]
    if tag != 0x30:
        raise _not_token()
    if len(kinds) > 1 and kinds[1] == 0x80:
        raise _unread("a signer named by its key identifier")
    if kinds not in ([0x02, 0x30, 0x30, 0xA0, 0x30, 0x04], [0x02, 0x30, 0x30, 0xA0, 0x30, 0x04, 0xA1]):
        raise _not_token()
    if _integer(data, parts[0][1], parts[0][2]) != 1:
        raise _not_token()
    named = _elements(data, parts[1][1], parts[1][2])
    if [n[0] for n in named] != [0x30, 0x02]:
        raise _not_token()
    _check_name(data, named[0][1], named[0][2])
    digest = _hash_algorithm(data, parts[2][1], parts[2][2])
    if digest not in SIGNATURE_HASHES:
        raise _unread("a signer's digest other than SHA-256, SHA-384 or SHA-512")
    signed_at, signed_stop = parts[3][3], parts[3][2]
    signer = {
        "issuer": bytes(data[named[0][3]:named[0][2]]),
        "serial": bytes(data[named[1][1]:named[1][2]]),
        "digest": SIGNATURE_HASHES[digest],
        "digest_oid": bytes(data[parts[2][3]:parts[2][2]]),
        "attributes": _attributes(data, parts[3][1], parts[3][2]),
        # RFC 5652, section 5.4: the signature covers the attributes under an EXPLICIT SET OF tag.
        "signed_bytes": b"\x31" + bytes(data[signed_at + 1:signed_stop]),
        "algorithm": _signature_algorithm(data, parts[4][1], parts[4][2], rsa_encryption=True),
        "signature": bytes(data[parts[5][1]:parts[5][2]]),
    }
    if len(parts) == 7:
        _attributes(data, parts[6][1], parts[6][2])
    return signer


def _read_tst_info(tst):
    """TSTInfo (RFC 3161, section 2.4.2), read by its template."""
    _check_der(tst, 0, len(tst))
    top = _one(tst, 0, len(tst), 0x30)
    fields = _elements(tst, top[1], top[2])
    if [f[0] for f in fields[:5]] != [0x02, 0x06, 0x30, 0x02, 0x18]:
        raise _not_token()
    if _integer(tst, fields[0][1], fields[0][2]) != 1:
        raise _unread("a time-stamp token of a version other than 1")
    imprint = _elements(tst, fields[2][1], fields[2][2])
    if [i[0] for i in imprint] != [0x30, 0x04]:
        raise _not_token()
    info = {"imprint_hash": _hash_algorithm(tst, imprint[0][1], imprint[0][2]),
            "imprint": bytes(tst[imprint[1][1]:imprint[1][2]]),
            "gen_time": _time(0x18, bytes(tst[fields[4][1]:fields[4][2]])),
            "tsa": None}
    later = fields[5:]
    kinds = [f[0] for f in later]
    if kinds != [k for k in (0x30, 0x01, 0x02, 0xA0, 0xA1) if k in kinds]:
        raise _not_token()
    for kind, start, end, at in later:
        if kind == 0x30:  # accuracy: seconds, then millis [0] and micros [1], each from 1 to 999
            parts = _elements(tst, start, end)
            if [p[0] for p in parts] != [k for k in (0x02, 0x80, 0x81) if k in [p[0] for p in parts]]:
                raise _not_token()
            for part_kind, part_start, part_end, _ in parts:
                value = _integer(tst, part_start, part_end)
                if value < 0 or (part_kind != 0x02 and not 1 <= value <= 999):
                    raise _not_token()
        elif kind == 0x01 and tst[start:end] != b"\xff":
            raise _not_der()  # DER leaves out ordering when it is FALSE, its default
        elif kind == 0xA0:
            name = _elements(tst, start, end)
            if len(name) != 1:
                raise _not_token()
            _check_general_name(tst, *name[0][:3])
            info["tsa"] = bytes(tst[name[0][3]:name[0][2]])
        elif kind == 0xA1:
            raise _unread("extensions in a time-stamp token")
    return info


def read_token(raw):
    """Every part of a time-stamp response, read by its template. Returns its status and, where it
    grants a token, the token's parts."""
    top = _elements(raw, 0, len(raw))
    if len(top) != 1 or top[0][0] != 0x30:
        raise _not_token()
    _check_der(raw, 0, len(raw))
    parts = _elements(raw, top[0][1], top[0][2])
    if not parts or len(parts) > 2 or parts[0][0] != 0x30:
        raise _not_token()
    status = _elements(raw, parts[0][1], parts[0][2])
    kinds = [s[0] for s in status]
    if kinds not in ([0x02], [0x02, 0x30], [0x02, 0x03], [0x02, 0x30, 0x03]):
        raise _not_token()
    if 0x30 in kinds:
        texts = _elements(raw, status[1][1], status[1][2])
        if not texts or any(t[0] != 0x0C for t in texts):
            raise _not_token()
    code = _integer(raw, status[0][1], status[0][2])
    if code not in (0, 1):
        if len(parts) != 1:  # "a TimeStampToken MUST NOT be present"
            raise _not_token()
        return {"status": code}
    if len(parts) != 2 or parts[1][0] != 0x30:  # "a TimeStampToken MUST be present"
        raise _not_token()
    content = _elements(raw, parts[1][1], parts[1][2])
    if [c[0] for c in content] != [0x06, 0xA0] or _oid(raw, content[0][1], content[0][2]) != OID_SIGNED_DATA:
        raise _not_token()
    wrapped = _one(raw, content[1][1], content[1][2], 0x30)
    signed = _elements(raw, wrapped[1], wrapped[2])
    kinds = [s[0] for s in signed]
    if kinds[:3] != [0x02, 0x31, 0x30] or kinds[-1:] != [0x31] or kinds[3:-1] not in ([], [0xA0], [0xA1], [0xA0, 0xA1]):
        raise _not_token()
    if _integer(raw, signed[0][1], signed[0][2]) not in (1, 3):
        raise _not_token()
    digests = []
    for kind, start, end, at in _elements(raw, signed[1][1], signed[1][2]):
        if kind != 0x30:
            raise _not_token()
        _hash_algorithm(raw, start, end)
        digests.append(bytes(raw[at:end]))
    capsule = _elements(raw, signed[2][1], signed[2][2])
    if [c[0] for c in capsule] != [0x06, 0xA0] or _oid(raw, capsule[0][1], capsule[0][2]) != OID_TST_INFO:
        raise _not_token()
    octets = _one(raw, capsule[1][1], capsule[1][2], 0x04)
    econtent = bytes(raw[octets[1]:octets[2]])
    certificates = []
    if 0xA0 in kinds:
        bag = signed[3]
        carried = _elements(raw, bag[1], bag[2])
        if len(carried) > MAX_CERTIFICATES:
            raise _unread(f"a time-stamp token that carries more than {MAX_CERTIFICATES} certificates")
        for tag, _, stop, at in carried:
            if tag != 0x30:
                raise _unread("a certificate in a format other than X.509")
            certificates.append(Certificate(raw, at, stop))
    if 0xA1 in kinds:
        raise _unread("revocation lists carried in a time-stamp token")
    signers = _elements(raw, signed[-1][1], signed[-1][2])
    if len(signers) != 1:  # "MUST NOT contain any signatures other than the signature of the TSA"
        raise _not_token()
    signer = _read_signer(raw, signers[0])
    if signer["digest_oid"] not in digests:
        raise _not_token()
    token = {"status": code, "econtent": econtent, "certificates": certificates, "signer": signer}
    token.update(_read_tst_info(econtent))
    return token


def read_roots(raw):
    """The roots a buyer names with --root: up to 16 certificates in PEM, the form `openssl ts
    -verify -CAfile` reads. Every line that begins or ends a PEM block belongs to a certificate.
    Each root is self-signed as OpenSSL reads it: its subject is its issuer, its key identifiers
    fit its own, and its signature algorithm fits its key. The gate does not verify a root's
    signature on itself, because the buyer's file is what makes it a root."""
    blocks = re.findall(rb"(?m)^-----BEGIN CERTIFICATE-----\r?\n((?:[A-Za-z0-9+/=]+\r?\n)+?)^-----END CERTIFICATE-----\r?$", raw)
    markers = re.findall(rb"-----(?:BEGIN|END) ", raw)
    if not blocks or len(blocks) > 16 or len(markers) != 2 * len(blocks):
        raise CannotRun("the root file is not one to 16 certificates in PEM, or it holds another kind of PEM block")
    texts = [re.sub(rb"\s+", b"", b) for b in blocks]
    if any(len(text) % 4 or not re.fullmatch(rb"[A-Za-z0-9+/]*={0,2}", text) for text in texts):
        raise CannotRun("the root file holds a certificate whose base64 cannot be read")
    try:
        encoded = [base64.b64decode(text, validate=True) for text in texts]
    except ValueError:
        raise CannotRun("the root file holds a certificate whose base64 cannot be read")
    roots = []
    for der in encoded:
        top = _elements(der, 0, len(der))
        if len(top) != 1:
            raise _not_certificate()
        _check_der(der, 0, len(der))
        root = Certificate(der, 0, len(der))
        if _fits(root, root, exact=False) and not _fits(root, root, exact=True):
            raise _unread(NAMES_THAT_FOLD)
        if not root.self_issued or not _fits(root, root, exact=True):
            raise CannotRun("the root file holds a certificate the gate does not take as self-signed: its "
                            "subject is not its issuer, its key identifiers do not fit its own, or its signature "
                            "algorithm is not one the gate reads for its key")
        roots.append(root)
    return roots


# The checks of a token against the roots (RFC 3161, sections 2.3 and 2.4.2; RFC 5652, section
# 5.6; RFC 5280, section 6.1; RFC 2634 and RFC 5035, section 5.4).

def _family(algorithm):
    """The key family a signature AlgorithmIdentifier needs, for the algorithms the gate reads:
    "rsa", "ec", or None for any other."""
    _, body, stop = _element(algorithm, 0, len(algorithm))
    oid, _ = _algorithm(algorithm, body, stop)
    return "rsa" if oid in RSA_SIGNATURE else "ec" if oid in ECDSA_SIGNATURE else None


def _fits(child, parent, exact=True):
    """Whether parent may have issued child, as OpenSSL decides before it checks a signature: the
    names, the authority key identifier's fields, and the key family that child's signature
    algorithm needs. With exact, names are compared byte for byte; without, as _folded folds them."""
    def same(a, b):
        return a == b if exact else _folded(a) == _folded(b)
    if not same(child.issuer, parent.subject):
        return False
    if child.authority_key_id is not None and parent.key_id is not None and child.authority_key_id != parent.key_id:
        return False
    if child.authority_serial is not None and child.authority_serial != parent.serial:
        return False
    if child.authority_issuer is not None and not same(child.authority_issuer, parent.issuer):
        return False
    return _family(child.tbs_signature_algorithm) == parent.key[0]


def _valid_at(certificate, moment):
    """Valid at moment as OpenSSL 3.0 counts it: from notBefore, and up to but not at notAfter."""
    return certificate.not_before <= moment < certificate.not_after


def _fitting(child, pool):
    """The certificates in pool that may have issued child. Where one fits only when names are
    folded, the gate stops: OpenSSL would count it, and the gate compares names byte for byte."""
    fitting = [c for c in pool if _fits(child, c, exact=False)]
    if any(not _fits(child, c, exact=True) for c in fitting):
        raise _unread(NAMES_THAT_FOLD)
    return fitting


def _signed_by(child, parent):
    """Whether parent's key verifies child's signature (RFC 5280, sections 4.1.1.2 and 6.1.3)."""
    if child.signature_algorithm != child.tbs_signature_algorithm:
        return False
    _, body, stop = _element(child.signature_algorithm, 0, len(child.signature_algorithm))
    family, hash_name = _signature_algorithm(child.signature_algorithm, body, stop)
    return _verify(parent.key, family, hash_name, child.tbs, child.signature)


def _path(signer, certificates, roots, moment):
    """The certificates from the signer's to a root, chosen as OpenSSL 3.0 chooses them before it
    checks any signature. A self-signed certificate ends the path where it is itself the one root
    that fits it, and fails it otherwise. Any other certificate takes the root that fits it; failing
    one, the first certificate the token carries that fits and is valid at moment, or else the
    fitting one valid longest. The path fails where the certificate taken does not verify the one
    below it."""
    path = [signer]
    for _ in range(MAX_PATH + 1):
        current = path[-1]
        fitting = _fitting(current, roots)
        if len(fitting) > 1:
            raise _unread("two roots in the root file that fit one certificate")
        if _fitting(current, [current]):
            return path if fitting and fitting[0].raw == current.raw else None
        if fitting:
            return path + fitting if _signed_by(current, fitting[0]) else None
        fitting = _fitting(current, [c for c in certificates if all(c.raw != p.raw for p in path)])
        if not fitting:
            return None
        chosen = next((c for c in fitting if _valid_at(c, moment)), None)
        if chosen is None:
            chosen = fitting[0]
            for c in fitting[1:]:
                if c.not_after > chosen.not_after:
                    chosen = c
        if not _signed_by(current, chosen):
            return None
        path.append(chosen)
    return None


def _issuers_hold(path):
    """Each issuer on the path is an authority that may sign certificates, within its path
    length (RFC 5280, section 6.1.4, steps (k) to (n))."""
    below = 0
    for index, certificate in enumerate(path[1:], start=1):
        if not certificate.ca or (certificate.key_usage is not None and 5 not in certificate.key_usage):
            return False
        if index > 1 and certificate.path_length is not None and below > certificate.path_length:
            return False
        if not certificate.self_issued:
            below += 1
    return True


def _for_time_stamping(certificate):
    """The signer's certificate names time-stamping as its one purpose, in an extension marked
    critical (RFC 3161, section 2.3). A key usage, where present, allows signing alone."""
    critical, _ = certificate.extensions.get(EXT_EXTENDED_KEY_USAGE, (False, None))
    if not critical or certificate.extended_key_usage != [OID_TIME_STAMPING]:
        return False
    usage = certificate.key_usage
    return usage is None or (usage <= {0, 1} and bool(usage))


def _certificate_ids(value, second_version):
    """The certificate identifiers of a signing-certificate attribute: (hash, digest, issuer and
    serial or None) for each."""
    top = _one(value, 0, len(value), 0x30)
    parts = _elements(value, top[1], top[2])
    if [p[0] for p in parts] not in ([0x30], [0x30, 0x30]):
        raise _not_token()
    if len(parts) == 2:
        _check_policies(value, parts[1][1], parts[1][2], _not_token)
    found = []
    for tag, body, stop, _ in _elements(value, parts[0][1], parts[0][2]):
        fields = _elements(value, body, stop)
        hash_name = "sha1"
        if second_version and fields and fields[0][0] == 0x30:
            hash_name = HASHLIB_NAME[_hash_algorithm(value, fields[0][1], fields[0][2])]
            fields = fields[1:]
        elif second_version:
            hash_name = "sha256"
        if tag != 0x30 or [f[0] for f in fields] not in ([0x04], [0x04, 0x30]):
            raise _not_token()
        issuer_serial = None
        if len(fields) == 2:
            pair = _elements(value, fields[1][1], fields[1][2])
            if [p[0] for p in pair] != [0x30, 0x02]:
                raise _not_token()
            names = _check_general_names(value, pair[0][1], pair[0][2])
            name = None
            if len(names) == 1 and names[0][0] == 0xA4:
                inner = _one(value, names[0][1], names[0][2], 0x30)
                name = bytes(value[inner[3]:inner[2]])
            issuer_serial = (name, bytes(value[pair[1][1]:pair[1][2]]))
        found.append((hash_name, bytes(value[fields[0][1]:fields[0][2]]), issuer_serial))
    return found


def _names_signer(attributes, path):
    """Each signing-certificate attribute names the signer's certificate first, and each other
    certificate it names is on the path above the signer's."""
    present = False
    for oid, second_version in ((OID_SIGNING_CERT, False), (OID_SIGNING_CERT_V2, True)):
        if oid not in attributes:
            continue
        present = True
        if len(attributes[oid]) != 1:
            return False
        ids = _certificate_ids(attributes[oid][0], second_version)
        if not ids:
            return False
        digests = {}
        for index, (hash_name, digest, issuer_serial) in enumerate(ids):
            pool = path[:1] if index == 0 else path[1:]
            for c in pool:
                if (hash_name, id(c)) not in digests:
                    digests[(hash_name, id(c))] = hashlib.new(hash_name, c.raw).digest()
            if not any(digests[(hash_name, id(c))] == digest
                       and (issuer_serial is None or issuer_serial == (c.issuer, c.serial)) for c in pool):
                return False
    return present


def _tsa_is_signer(tsa, signer):
    if tsa[0] == 0xA4:
        tag, body, stop = _element(tsa, 0, len(tsa))
        if bytes(tsa[body:stop]) == signer.subject:
            return True
    return tsa in signer.alt_names


def verify_token(token, roots, label):
    """The checks of one granted token against the roots: (passed, sentence) for each."""
    rows = []

    def row(passed, yes, no):
        rows.append((bool(passed), f"{label}: " + (yes if passed else no)))

    _fold.cache_clear()  # names folded for an earlier token are not kept
    if token["gen_time"] < 0:  # `openssl ts -verify -attime` takes whole POSIX seconds; before 1970 a fraction rounds two ways
        raise _unread("a time-stamp token dated before 1970-01-01T00:00:00Z")
    signer_info = token["signer"]
    matches = [c for c in token["certificates"]
               if c.issuer == signer_info["issuer"] and c.serial == signer_info["serial"]]
    if sum(c.serial == signer_info["serial"] for c in token["certificates"]) > 1:
        raise CannotRun("the time-stamp token carries two certificates with its signer's serial number")
    row(matches, "the token carries its signer's certificate", "the token does not carry its signer's certificate")
    if not matches:
        return rows
    signer = matches[0]
    attributes = signer_info["attributes"]
    row(attributes.get(OID_CONTENT_TYPE) == [_TST_INFO_TYPE],
        "its signed attributes name the content type of a time-stamp token",
        "its signed attributes do not name the content type of a time-stamp token")
    digest = hashlib.new(signer_info["digest"], token["econtent"]).digest()
    row(attributes.get(OID_MESSAGE_DIGEST) == [bytes([0x04, len(digest)]) + digest],
        "the digest in its signed attributes is the digest of its content",
        "the digest in its signed attributes is not the digest of its content")
    family, hash_name = signer_info["algorithm"]
    if hash_name is not None and hash_name != signer_info["digest"]:
        raise _unread("a signature algorithm whose hash differs from the signer's digest")
    row(_verify(signer.key, family, signer_info["digest"], signer_info["signed_bytes"], signer_info["signature"]),
        "its signature verifies with its signer's certificate",
        "its signature does not verify with its signer's certificate")
    path = _path(signer, token["certificates"], roots, token["gen_time"])
    row(path, "a path of certificates runs from its signer's to a root in the root file, each signed by the next",
        "no path of certificates runs from its signer's to a root in the root file, each signed by the next")
    if path:
        row(all(_valid_at(c, token["gen_time"]) for c in path),
            "each certificate on the path was valid at the token's time",
            "a certificate on the path was not valid at the token's time")
        row(_issuers_hold(path),
            "each issuer on the path may sign certificates, within its path length",
            "an issuer on the path may not sign certificates, or its path length is exceeded")
    row(_for_time_stamping(signer),
        "its signer's certificate names time-stamping as its one purpose, marked critical",
        "its signer's certificate does not name time-stamping as its one purpose, marked critical")
    row(_names_signer(attributes, path or [signer]),
        "its signing-certificate attribute names its signer's certificate",
        "its signing-certificate attribute does not name its signer's certificate")
    if token["tsa"] is not None:
        row(_tsa_is_signer(token["tsa"], signer), "the TSA name in the token is its signer's",
            "the TSA name in the token is not its signer's")
    return rows


def _token_rows(report, label, token, roots):
    if roots is None:
        report.notice(f"{label}: " + TOKEN_LEFT_FOR_OPENSSL)
        return
    for passed, sentence in verify_token(token, roots, label):
        report.check(passed, sentence)
    report.notice(f"{label}: " + NO_REVOCATION)


def check_declaration_token(report, token_raw, declaration_raw, rules, roots=None):
    """The token over the declaration: it is granted, its imprint is the declaration's digest and,
    with roots, it verifies against them."""
    token = read_token(token_raw)
    granted = token["status"] in (0, 1)
    report.check(granted, "declaration token: the response " + ("grants a token" if granted else "grants no token"))
    if granted:
        name = token["imprint_hash"]
        same = hmac.compare_digest(hashlib.new(HASHLIB_NAME[name], declaration_raw).digest(), token["imprint"])
        report.check(same, f"declaration token: its imprint ({name}) "
                           f"{'is' if same else 'is not'} the declaration's digest")
    recorded = rules["declaration_tsr_sha256"] if rules else None
    if recorded is not None:
        same = recorded == hashlib.sha256(token_raw).hexdigest()
        report.check(same, "declaration token: the buyer's file names "
                           + ("this token's SHA-256" if same else "another SHA-256 for the token"), pin=True)
    if granted:
        _token_rows(report, "declaration token", token, roots)


def _delivery(declaration):
    delivery = declaration.get("delivery") if isinstance(declaration.get("delivery"), dict) else {}
    algorithm, stated = delivery.get("hash_algorithm"), delivery.get("manifest_hash")
    known = isinstance(algorithm, str) and (algorithm in HASHLIB_NAME or algorithm == "blake3")
    usable = known and isinstance(stated, str) and re.fullmatch(r"[0-9a-f]+", stated) is not None
    return delivery, (algorithm if known else None), (stated if usable else None)


def check_manifest(report, declaration, manifest_digest):
    """The manifest file's digest, under the algorithm the declaration names, against
    delivery.manifest_hash."""
    _, algorithm, stated = _delivery(declaration)
    if algorithm is None or stated is None:
        report.check(False, "manifest: the declaration names no algorithm and manifest hash the gate can compare")
        return
    if algorithm == "blake3":
        raise CannotRun("the declaration names blake3, which the Python standard library does not compute")
    same = hmac.compare_digest(manifest_digest(HASHLIB_NAME[algorithm]), stated)
    report.check(same, f"manifest: its {algorithm} digest {'is' if same else 'is not'} delivery.manifest_hash")


def check_manifest_token(report, token_raw, declaration, roots=None):
    """The token over the manifest: it is granted, the hash it carries equals the manifest hash
    (R1), its own SHA-256 is the one the declaration names and, with roots, it verifies."""
    token = read_token(token_raw)
    delivery, algorithm, stated = _delivery(declaration)
    granted = token["status"] in (0, 1)
    report.check(granted, "manifest token: the response " + ("grants a token" if granted else "grants no token"))
    if granted:
        same = stated is not None and hmac.compare_digest(token["imprint"].hex(), stated)
        report.check(same, "manifest token: the hash it carries "
                           + ("equals" if same else "does not equal") + " delivery.manifest_hash")
        if algorithm is not None:
            same = token["imprint_hash"] == algorithm
            report.check(same, f"manifest token: it names {token['imprint_hash']}, "
                               + ("as the declaration does" if same else f"and the declaration names {algorithm}"))
    recorded = delivery.get("timestamp_token_hash")
    if isinstance(recorded, str) and _RE_HEX64.fullmatch(recorded):
        same = recorded == hashlib.sha256(token_raw).hexdigest()
        report.check(same, "manifest token: its SHA-256 " + ("is" if same else "is not")
                           + " delivery.timestamp_token_hash")
    else:
        report.notice("manifest token: the declaration names no timestamp_token_hash to compare")
    if granted:
        _token_rows(report, "manifest token", token, roots)


def evaluate(schema, names, declaration_raw, reading_raw=None, as_of=None,
             declaration_token=None, manifest_digest=None, manifest_token=None, roots=None):
    """Every check of one run. manifest_digest, where given, takes a hashlib name and returns the
    manifest file's digest in hex. roots, where given, are the certificates of the root file.
    Returns the report."""
    declaration = load_json(declaration_raw, "declaration")
    if not isinstance(declaration, dict):
        raise CannotRun("the declaration is not a JSON object")
    rules = reading_rules(load_json(reading_raw, "license reading file")) if reading_raw is not None else None
    if as_of is not None and not _is_date(as_of):
        raise CannotRun("the as-of value is not a date such as 2026-12-05")
    report = Report()
    digest = hashlib.sha256(declaration_raw).hexdigest()
    findings = form_findings(schema, declaration, names)
    report.findings = findings
    report.check(not findings, f"form: the declaration meets schema {SCHEMA_VERSION}" if not findings else
                 f"form: the declaration does not meet schema {SCHEMA_VERSION} in {len(findings)} "
                 f"place{'s' if len(findings) != 1 else ''}", pin=True)
    signed = isinstance(declaration.get("signature"), dict) and bool(declaration["signature"].get("artifact_hash"))
    report.check(signed, "signature: a signature artifact is named" if signed
                 else "signature: no signature artifact is named", pin=True)
    if rules is not None:
        apply_rules(report, declaration, digest, rules, names)
    if declaration_token is not None:
        check_declaration_token(report, declaration_token, declaration_raw, rules, roots)
    if manifest_digest is not None:
        check_manifest(report, declaration, manifest_digest)
    if manifest_token is not None:
        check_manifest_token(report, manifest_token, declaration, roots)
    expires = declaration.get("expires_at")
    if as_of is not None and isinstance(expires, str) and _is_date_time(expires):
        year, month, day = (int(part) for part in as_of.split("-"))
        if datetime.date(year, month, day).toordinal() > _utc_day(expires):
            report.notice(f"as of {as_of} the date in expires_at has passed. The schema says of that field: "
                          f"\"{EXPIRES_AT_WORDS}\"")
    return report


# --- the command line ------------------------------------------------------------------------

USAGE = ("usage: tdls-gate.py check --declaration FILE [--reading FILE] [--declaration-tsr FILE] "
         "[--manifest FILE] [--manifest-tsr FILE] [--root FILE] [--as-of DATE] [--schema FILE], "
         "or tdls-gate.py serve --dir FOLDER, or tdls-gate.py selftest [--vectors FOLDER]")
MAX_LISTED = 40  # the most places of the form check that one run lists


def _arguments(argv, allowed):
    """Flags and their values, each flag at most once. Anything else is a wrong input."""
    given, rest = {}, list(argv)
    while rest:
        flag = rest.pop(0)
        if flag not in allowed or flag in given or not rest:
            raise CannotRun(USAGE)
        given[flag] = rest.pop(0)
    return given


def render(report, hashes):
    lines = [f"tdls-gate {VERSION}, schema {SCHEMA_VERSION}"]
    for passed, sentence, _ in report.rows:
        lines.append(("passes  " if passed else "fails   ") + sentence)
        if sentence.startswith("form:") and not passed:
            shown = report.findings[:MAX_LISTED]
            lines.extend(f"          {pointer or '/'} ({keyword})" for pointer, keyword in shown)
            if len(report.findings) > len(shown):
                lines.append(f"          and {len(report.findings) - len(shown)} more")
    lines.extend("notice  " + sentence for sentence in report.notices)
    lines.append(f"checks run: {len(report.rows)}; failed: {report.failed}")
    lines.extend(f"{label} SHA-256: {value}" for label, value in hashes)
    return "\n".join(lines) + "\n"


def run_check(argv, out, folder=None):
    given = _arguments(argv, {"--declaration", "--reading", "--declaration-tsr", "--manifest", "--manifest-tsr",
                              "--root", "--as-of", "--schema"})
    if "--declaration" not in given:
        raise CannotRun(USAGE)
    schema, names = load_schema(given.get("--schema"))

    def optional(flag, kind):
        return read_file(given[flag], kind, folder) if flag in given else None

    declaration_raw = read_file(given["--declaration"], "declaration", folder)
    reading_raw = optional("--reading", "license reading file")
    declaration_token = optional("--declaration-tsr", "time-stamp token")
    manifest_token = optional("--manifest-tsr", "time-stamp token")
    manifest_digest = None
    if "--manifest" in given:
        def manifest_digest(algorithm):
            return digest_file(given["--manifest"], "manifest", algorithm, folder)
    roots = read_roots(read_file(given["--root"], "root file", folder)) if "--root" in given else None
    report = evaluate(schema, names, declaration_raw, reading_raw, given.get("--as-of"),
                      declaration_token, manifest_digest, manifest_token, roots)
    hashes = []
    if reading_raw is not None:
        hashes.append(("license reading file", hashlib.sha256(reading_raw).hexdigest()))
    hashes.append(("declaration", hashlib.sha256(declaration_raw).hexdigest()))
    out.write(render(report, hashes))
    return EXIT_FAILED if report.failed else EXIT_OK


# --- the agent server: serve --dir FOLDER ------------------------------------------------------
#
# A Model Context Protocol server over stdio: one JSON-RPC 2.0 message to a line, in UTF-8, on
# standard input and standard output, and nothing else on standard output (the stdio transport of
# versions 2025-11-25 and 2026-07-28). It serves both versions. A request whose _meta names
# 2026-07-28 is served on its own, with no handshake. An initialize request opens version
# 2025-11-25 for the rest of the process. It offers one tool, which runs the checks of `check` on
# files inside the folder named with --dir and answers with the gate's fixed sentences, counts,
# requirement numbers and hashes. No free text a vendor wrote reaches an answer; a value from a vendor's
# file appears only where the schema lists the values it may take, such as a tier or a hash algorithm.

MODERN_VERSION = "2026-07-28"
LEGACY_VERSION = "2025-11-25"
MAX_MESSAGE = 64 * 1024  # the longest message the server reads, in bytes
TOOL_NAME = "check_declaration"
SERVER_INFO = {"name": "tdls-gate", "version": VERSION}
INSTRUCTIONS = ("Checks a vendor's TDLS-AI declaration against the buyer's own files in one folder. "
                "Each answer holds counts, hashes, requirement numbers and the gate's fixed sentences.")
_PATH_ARGUMENTS = {"declaration": "the vendor's declaration",
                   "reading": "the buyer's license reading file",
                   "declaration_tsr": "the time-stamp token over the declaration",
                   "manifest": "the delivery's hash manifest",
                   "manifest_tsr": "the time-stamp token over the manifest",
                   "root": "the buyer's root file, up to 16 certificates in PEM"}
TOOL = {
    "name": TOOL_NAME,
    "title": "TDLS-AI buyer gate",
    "description": ("Runs the checks of tdls-gate.py check on files in the folder this server was started with: the "
                    "declaration's form under schema " + SCHEMA_VERSION + ", the buyer's rules from a license "
                    "reading file, the manifest and its token, the declaration's token and, with a root file, "
                    "each token's signature and path. Paths are relative to that folder. The exit code is 0 "
                    "when every check run passes, 1 when any fails and 2 when an input is of the wrong kind or "
                    "a check cannot run."),
    "inputSchema": {
        "type": "object",
        "additionalProperties": False,
        "required": ["declaration"],
        "properties": dict(
            {key: {"type": "string", "minLength": 1, "maxLength": 512,
                   "description": f"Path of {what}, relative to the folder."}
             for key, what in _PATH_ARGUMENTS.items()},
            as_of={"type": "string", "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$",
                   "description": "A date. Where the declaration's expires_at has passed by then, the "
                                  "answer adds a notice and changes no count."}),
    },
    "outputSchema": {
        "type": "object",
        "required": ["exit_code", "checks_run", "failed", "checks", "notices", "form_places", "sha256"],
        "properties": {
            "exit_code": {"type": "integer", "enum": [0, 1, 2]},
            "checks_run": {"type": "integer", "minimum": 0},
            "failed": {"type": "integer", "minimum": 0},
            "checks": {"type": "array", "items": {
                "type": "object", "required": ["passed", "sentence"],
                "properties": {"passed": {"type": "boolean"}, "sentence": {"type": "string"}}}},
            "notices": {"type": "array", "items": {"type": "string"}},
            "form_places": {"type": "array", "items": {
                "type": "object", "required": ["pointer", "keyword"],
                "properties": {"pointer": {"type": "string"}, "keyword": {"type": "string"}}}},
            "sha256": {"type": "object", "additionalProperties": {"type": "string"}},
            "cannot_run": {"type": "string"},
        },
    },
}


class _Refusal(Exception):
    """A JSON-RPC error: its code and message."""

    def __init__(self, code, message, data=None):
        super().__init__(message)
        self.code, self.message, self.data = code, message, data


def _call_tool(arguments, folder):
    """The answer of the tool for one set of arguments: (structured answer, is it an error)."""
    if not isinstance(arguments, dict) or "declaration" not in arguments \
            or any(key not in _PATH_ARGUMENTS and key != "as_of" for key in arguments) \
            or any(not isinstance(value, str) or not 1 <= len(value) <= 512 for value in arguments.values()):
        raise _Refusal(-32602, "the arguments do not meet the tool's inputSchema")
    answer = {"exit_code": 2, "checks_run": 0, "failed": 0, "checks": [], "notices": [], "form_places": [],
              "sha256": {}}
    try:
        schema, names = load_schema()

        def optional(key, kind):
            return read_file(arguments[key], kind, folder) if key in arguments else None

        declaration_raw = read_file(arguments["declaration"], "declaration", folder)
        reading_raw = optional("reading", "license reading file")
        declaration_token = optional("declaration_tsr", "time-stamp token")
        manifest_token = optional("manifest_tsr", "time-stamp token")
        manifest_digest = None
        if "manifest" in arguments:
            def manifest_digest(algorithm):
                return digest_file(arguments["manifest"], "manifest", algorithm, folder)
        roots = read_roots(optional("root", "root file")) if "root" in arguments else None
        report = evaluate(schema, names, declaration_raw, reading_raw, arguments.get("as_of"),
                          declaration_token, manifest_digest, manifest_token, roots)
    except CannotRun as stop:
        answer["cannot_run"] = str(stop)
        return answer, True
    except RecursionError:
        answer["cannot_run"] = "an input is nested too deeply to read"
        return answer, True
    answer.update(exit_code=EXIT_FAILED if report.failed else EXIT_OK, checks_run=len(report.rows),
                  failed=report.failed,
                  checks=[{"passed": passed, "sentence": sentence} for passed, sentence, _ in report.rows],
                  notices=list(report.notices),
                  form_places=[{"pointer": pointer or "/", "keyword": keyword}
                               for pointer, keyword in report.findings[:MAX_LISTED]])
    answer["sha256"]["declaration"] = hashlib.sha256(declaration_raw).hexdigest()
    if reading_raw is not None:
        answer["sha256"]["license_reading_file"] = hashlib.sha256(reading_raw).hexdigest()
    return answer, False


def _tool_result(answer, is_error, modern):
    result = {"content": [{"type": "text", "text": json.dumps(answer, ensure_ascii=True, sort_keys=True)}],
              "structuredContent": answer, "isError": is_error}
    if modern:
        result = dict(resultType="complete", _meta={"io.modelcontextprotocol/serverInfo": SERVER_INFO}, **result)
    return result


def _readable_id(value):
    """Whether a request id can be echoed: a string or an integer, echoed as read. A number written
    with a fraction or an exponent is read as a float, whose text is gone, so it is not echoed."""
    return isinstance(value, (str, int)) and not isinstance(value, bool)


def _error_answer(request_id, error):
    """An error answer. It carries the request's id wherever the gate's reader could read the message and
    the id is a string or an integer, and no id otherwise: both protocol versions' schemas allow an error
    answer without one, and neither allows a null id."""
    answer = {"jsonrpc": "2.0", "error": error}
    if request_id is not None:
        answer["id"] = request_id
    return answer


def _handle(message, state, folder):
    """The result of one request, or None for a notification. Raises _Refusal for an error."""
    method, params = message["method"], message.get("params", {})
    if not isinstance(params, dict):
        raise _Refusal(-32602, "params is not an object")
    meta = params.get("_meta", {})
    if not isinstance(meta, dict):
        raise _Refusal(-32602, "_meta is not an object")
    version = meta.get("io.modelcontextprotocol/protocolVersion")
    if version is not None:  # version 2026-07-28 and later: every request names its version
        if version != MODERN_VERSION:
            # The version error names the version asked for: a date as sent, anything else as the empty string,
            # so the server repeats no free text it receives.
            requested = version if isinstance(version, str) and _is_date(version) else ""
            raise _Refusal(-32022, "Unsupported protocol version",
                           {"requested": requested, "supported": [MODERN_VERSION, LEGACY_VERSION]})
        if not isinstance(meta.get("io.modelcontextprotocol/clientCapabilities"), dict):
            raise _Refusal(-32602, "_meta lacks io.modelcontextprotocol/clientCapabilities")
        stamp = {"resultType": "complete", "_meta": {"io.modelcontextprotocol/serverInfo": SERVER_INFO}}
        # Version 2026-07-28 requires a cache hint on these two answers; neither holds anything about the user.
        cacheable = dict(stamp, ttlMs=0, cacheScope="public")
        if method == "server/discover":
            return dict(cacheable, supportedVersions=[MODERN_VERSION, LEGACY_VERSION], capabilities={"tools": {}},
                        instructions=INSTRUCTIONS)
        if method == "tools/list":
            return dict(cacheable, tools=[TOOL])
        if method == "tools/call":
            if params.get("name") != TOOL_NAME:
                raise _Refusal(-32602, "Unknown tool")
            return _tool_result(*_call_tool(params.get("arguments", {}), folder), modern=True)
        raise _Refusal(-32601, "Method not found")  # version 2026-07-28 has no ping
    if method == "initialize":  # version 2025-11-25: a handshake opens the process
        state["legacy"] = True
        return {"protocolVersion": LEGACY_VERSION, "capabilities": {"tools": {}}, "serverInfo": SERVER_INFO,
                "instructions": INSTRUCTIONS}
    if method == "ping":
        return {}
    if not state.get("legacy"):
        raise _Refusal(-32602, "the request names no protocol version in _meta, and no initialize came first; "
                               f"this server supports {MODERN_VERSION} and {LEGACY_VERSION}",
                       {"supported": [MODERN_VERSION, LEGACY_VERSION]})
    if method == "tools/list":
        return {"tools": [TOOL]}
    if method == "tools/call":
        if params.get("name") != TOOL_NAME:
            raise _Refusal(-32602, "Unknown tool")
        return _tool_result(*_call_tool(params.get("arguments", {}), folder), modern=False)
    raise _Refusal(-32601, "Method not found")


def _lines(stream):
    """Each line of the stream as bytes, without its newline. A line longer than MAX_MESSAGE is
    read to its end and given as None."""
    while True:
        line = stream.readline(MAX_MESSAGE + 1)
        if not line:
            return
        if len(line) > MAX_MESSAGE and not line.endswith(b"\n"):
            while True:
                rest = stream.readline(MAX_MESSAGE + 1)
                if not rest or rest.endswith(b"\n"):
                    break
            yield None
            continue
        yield line.rstrip(b"\r\n")


def _write(out, message):
    out.write(json.dumps(message, ensure_ascii=True, separators=(",", ":")).encode("ascii") + b"\n")
    out.flush()


def serve(folder, stdin, stdout):
    """Answer messages on stdin until it ends."""
    state = {}
    for line in _lines(stdin):
        if line is not None and not line.strip():
            continue
        request_id = None
        try:
            if line is None:
                raise _Refusal(-32600, f"the message is longer than {MAX_MESSAGE} bytes")
            try:
                message = load_json(line, "message")
            except CannotRun:
                raise _Refusal(-32700, "Parse error")
            if isinstance(message, dict) and _readable_id(message.get("id")):
                request_id = message["id"]  # read first, so that an error answer carries it
            if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
                raise _Refusal(-32600, "Invalid Request")
            if "method" not in message:
                if "result" in message or "error" in message:
                    continue  # a response from the client: the server sends no requests, so none is awaited
                raise _Refusal(-32600, "Invalid Request")  # neither a request nor a response
            if not isinstance(message["method"], str):
                raise _Refusal(-32600, "Invalid Request")
            if "id" not in message:
                continue  # a notification: notifications/initialized, notifications/cancelled and the like
            if request_id is None:
                raise _Refusal(-32600, "Invalid Request")
            _write(stdout, {"jsonrpc": "2.0", "id": request_id, "result": _handle(message, state, folder)})
        except _Refusal as refusal:
            error = {"code": refusal.code, "message": refusal.message}
            if refusal.data is not None:
                error["data"] = refusal.data
            _write(stdout, _error_answer(request_id, error))
        except Exception:  # anything unforeseen answers as an internal error and the server goes on
            _write(stdout, _error_answer(request_id, {"code": -32603, "message": "Internal error"}))
        finally:
            _fold.cache_clear()  # no folded name is kept from one request to the next
    return EXIT_OK


def run_serve(argv):
    given = _arguments(argv, {"--dir"})
    if "--dir" not in given or not os.path.isdir(given["--dir"]):
        raise CannotRun("usage: tdls-gate.py serve --dir FOLDER (an existing folder)")
    load_schema()  # a schema file other than the published one stops the server before it answers
    return serve(given["--dir"], sys.stdin.buffer, sys.stdout.buffer)


# --- selftest: the shipped vectors ----------------------------------------------------------------
#
# The folder gate-vectors beside this file holds the vectors and vectors.json, which lists each case
# with the answer expected of the gate. For each token case it also records the answer of
# `openssl ts -verify` (OpenSSL 3.0.13, run at the token's own time when the cases were made), which
# this command does not run. Every case reads no clock and opens no network connection.

def _vector_token(case, base):
    """The gate's answer on one token case: accepts, refuses or cannot run."""
    raw = read_file(os.path.join(base, case["token"]), "time-stamp token")
    data = read_file(os.path.join(base, case["data"]), "manifest")
    try:
        roots = read_roots(read_file(os.path.join(base, case["root"]), "root file"))
        token = read_token(raw)
        if token["status"] not in (0, 1):
            return "refuses"
        same = hmac.compare_digest(hashlib.new(HASHLIB_NAME[token["imprint_hash"]], data).digest(), token["imprint"])
        rows = verify_token(token, roots, "token")
    except CannotRun:
        return "cannot run"
    return "accepts" if same and all(passed for passed, _ in rows) else "refuses"


def _curves_hold():
    """Each curve's base point lies on the curve and has the order the table gives it."""
    for curve, (p, b, gx, gy, n) in CURVES.items():
        if (gy * gy - gx * gx * gx + 3 * gx - b) % p:
            return False
        total = None
        for i in range((n - 1).bit_length() - 1, -1, -1):
            total = _point_add(curve, total, total)
            if ((n - 1) >> i) & 1:
                total = _point_add(curve, total, (gx, gy))
        if total != (gx, (-gy) % p):
            return False
    return True


def _vector_serve(case, base):
    """Whether the agent server answers the case's messages as expected."""
    stdin = io.BytesIO(b"".join(json.dumps(m).encode("ascii") + b"\n" for m in case["messages"]))
    stdout = io.BytesIO()
    serve(base, stdin, stdout)
    answers = {a.get("id"): a for a in (json.loads(line) for line in stdout.getvalue().splitlines())}
    for want in case["expect"]:
        got = answers.get(want["id"], {})
        if "result" in want and "result" not in got:
            return False
        if "error" in want and got.get("error", {}).get("code") != want["error"]:
            return False
        if "exit_code" in want and got.get("result", {}).get("structuredContent", {}).get("exit_code") != want["exit_code"]:
            return False
    return True


def run_selftest(argv, out):
    given = _arguments(argv, {"--vectors"})
    base = given.get("--vectors", os.path.join(os.path.dirname(os.path.abspath(__file__)), "gate-vectors"))
    listed = load_json(read_file(os.path.join(base, "vectors.json"), "vectors file"), "vectors file")
    if not isinstance(listed, dict) or not isinstance(listed.get("cases"), list) or not listed["cases"]:
        raise CannotRun("vectors.json lists no cases")
    failed = []
    for case in listed["cases"]:
        kind = case.get("kind") if isinstance(case, dict) else None
        try:
            if kind == "curves":
                held = _curves_hold()
            elif kind == "token":
                held = _vector_token(case, base) == case["expect"]
            elif kind == "check":
                arguments = {key: (value if key == "as_of" else os.path.join(base, value))
                             for key, value in case["arguments"].items()}
                answer, _ = _call_tool(arguments, None)
                held = all(answer[key] == value for key, value in case["expect"].items())
            elif kind == "serve":
                held = _vector_serve(case, base)
            else:
                raise CannotRun("vectors.json lists a case of a kind this version does not run")
        except (KeyError, TypeError):
            raise CannotRun("vectors.json lists a case that is not complete")
        if not held:
            failed.append(case["name"])
    for name in failed:
        out.write(f"fails   {name}\n")
    out.write(f"selftest: {len(listed['cases'])} cases run; failed: {len(failed)}\n")
    return EXIT_FAILED if failed else EXIT_OK


def main(argv):
    if sys.version_info < (3, 11):  # the schema's pattern runs in a form that Python 3.11 first reads
        sys.stderr.write("cannot run: this gate needs Python 3.11 or later\n")
        return EXIT_CANNOT_RUN
    try:
        if len(argv) >= 2 and argv[1] == "check":
            return run_check(argv[2:], sys.stdout)
        if len(argv) >= 2 and argv[1] == "serve":
            return run_serve(argv[2:])
        if len(argv) >= 2 and argv[1] == "selftest":
            return run_selftest(argv[2:], sys.stdout)
        raise CannotRun(USAGE)
    except CannotRun as stop:
        sys.stderr.write(f"cannot run: {stop}\n")
    except RecursionError:
        sys.stderr.write("cannot run: an input is nested too deeply to read\n")
    except Exception:  # anything unforeseen is a run that did not happen
        sys.stderr.write("cannot run: the gate stopped on an input it does not read\n")
    return EXIT_CANNOT_RUN


if __name__ == "__main__":
    sys.exit(main(sys.argv))
