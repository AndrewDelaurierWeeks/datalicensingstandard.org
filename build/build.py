#!/usr/bin/env python3
"""Build datalicensingstandard.org from the sealed files of The Data Licensing Standard for AI (TDLS-AI) v0.1.

    python3 build/build.py --venue PATH_TO_VENUE_CHECKOUT --out docs

The venue is https://github.com/AndrewDelaurierWeeks/data-licensing-standard at commit 13909fb, the commit the schema
page's footer names. Compared with commit de671fb, where the PDF, the source text, their SHA-256 list and their tokens
were sealed, a checkout at 13909fb holds those files unchanged, has schema/validate.py at version 0.3.1, and holds in
addition: the binding profile, its list of SHA-256 values and its token, crosswalk 0.3.1 and six example files; the buyer
gate 0.1.0, its list of SHA-256 values, its token and its test cases, with one sentence more in schema/LICENSE; and
validator 0.3.2 (schema/validate-0.3.2.py), its SHA-256 list and its token. Of these, commit 13909fb itself adds validator
0.3.2, its SHA-256 list and its token. Every sealed file is copied byte for byte and checked against the SHA-256 pinned
below; the build stops on any difference.
Each Part, Requirement and Annex gets a page at https://datalicensingstandard.org/v0.1/<id>/ whose sealed block
is that section's text, and a Markdown copy at /v0.1/<id>.md that is the section's bytes. The build checks that
the Markdown copies put together give back the sealed source byte for byte, and that the words of every page's
sealed block equal the words of its section. Needs Python 3.12 or later, pandoc 3, pdftotext and openssl."""
import argparse, datetime, hashlib, html, html.parser, json, re, shutil, subprocess, sys, urllib.parse
from pathlib import Path

SITE = "https://datalicensingstandard.org"
SITE_HOST = SITE.removeprefix("https://")
VENUE = "https://github.com/AndrewDelaurierWeeks/data-licensing-standard"
VENUE_COMMIT = "de671fb7d37a0aff6b5c247635004bf6b41facec"
V = "v0.1"
SRC = "TDLS-AI-v0.1.md"
SCHEMA_DIR = "schema/0.3.0"                                  # the path in the schema's $id
SCHEMA_ID = f"{SITE}/{SCHEMA_DIR}/tdls-ai-vendor-declaration.schema.json"

# The sealed files, as published at the venue commit above (read 2026-11-25).
SEALED = {
    "TDLS-AI-v0.1.md":      "e2a4c2f89cb919f0757333c8b96200dd389d23674a35e627c2e5e4cc4ae29ea1",
    "TDLS-AI-v0.1.pdf":     "80bdad17c7749bd944384ebba6f148ef183626d10642c4f887aa9ed835ab1544",
    "TDLS-AI-v0.1.md.tsr":  "3d7681f997b4cccef9a57b176ce4eff5d9949960fa3e2bb6426cbaab74f205f2",
    "TDLS-AI-v0.1.tsr":     "62a46a861c67a7c1887157c9ac4a19cc62ae9c0972ab6605b45a9c42bb769a46",
    "TDLS-AI-v0.1.sha256":  None,                              # checked by content below
}
SCHEMA_FILES = {
    "tdls-ai-vendor-declaration.schema.json": "7abafb0f17069c25e3576fc80aba148976a4f061f21af1f0a91d973cc81653ba",
    "example-declaration.json":               "5fb0cdc4fe3ce1873d83be3566b96d5bd892c70302e93e4fec18d6374c4f0071",
    "crosswalk-0.3.0.json":                   "edd3995f5f400eb55a570be690797c6d4de8fd1cead145b17b7e5abf603737cc",
    "LICENSE":                                "7d53b031a0bc7655f0046cc2444f7e2a55caed6f9d6f82b386324b36835bb9ab",
    # validator 0.3.1 and the files published with the binding profile; each value is its line in the profile's list
    "validate.py":                            "383f43b4457f4d715ceadaf1d5fe4c046df8357ba05245f144fcdcfb29989ca3",
    "crosswalk-0.3.1.json":                   "d344ddb85b1942f8bceba081c05f2c7215f6e48de9800ddf095120e272715d94",
    "example-license-reading.json":           "068c13c94cde031b09d8b20be7a6e811bae4fe8725ec1210b7b21f8de06a0a9e",
    "example-croissant.json":                 "b07c15c32b57cf7a1a189ec4d2abce429d5daabfe19d18d632b20c23d3276729",
    "example-declaration-attested.json":      "d49937cdb3a54792e8ea7fb9030dd2fc6baf3f35a861e7147894332b1d36bbfa",
    "example-declaration-conflict.json":      "dc4bb3513bdf1a037ea450c77ebe05e5ac8c1e79c9efc0050ce483a7fc134cda",
    "example-declaration-fee.json":           "85439f8575d6827c617d4a17b12ba9e9547d5eb8b7f06fd72d51c52d49063384",
    "example-declaration-gap.json":           "edb5d1edac5bb6fb892a3c31782ba0894c32cab025aef4d9d859f243c2695337",
    # validator 0.3.2; the value is its line in its own list
    "validate-0.3.2.py":                      "14e66dd253d8e07920d1c8e1fa1c98ca1cb0c10a582fe844af2d0777f9dba535",
    # the buyer gate 0.1.0; the value is its line in the gate's list
    "tdls-gate.py":                           "a94fc3bd7554e3da74c17549c9b74f3a4002e1519c290b872bc2b30f1b85e4d2",
}
# The binding profile, as published at the venue commit below (read 2026-12-04): the profile, the list of SHA-256 values
# of the profile and of the schema files named in BP_SCHEMA, and the RFC 3161 token over that list.
PROFILE_COMMIT = "592e0d4d7c8a84dedb1303b4f5f8708e5512b65d"
BP = "TDLS-AI-Binding-Profile-v1.0"
BP_PATH = "/binding-profile/v1.0/"
BP_CHANGED = "2026-12-07"    # the date of the profile's page as this build changes it, in place of CHANGED; the profile itself keeps its date
BP_SEALED = {
    f"{BP}.md":         "dbd0f0884d5098ee2cea4b821e749dda17bed2ccba252d0984843b6ef5847ca0",
    f"{BP}.sha256":     "320a7d198f24132e417323d26cf7a18b784fc434dfae6a15c88b1477fb355a42",
    f"{BP}.sha256.tsr": "c4da5a0c7735efa98a0d6e67add658e13b93a0963fa0d41c425894a86e584879",
}
BP_SCHEMA = ["validate.py", "crosswalk-0.3.1.json", "example-license-reading.json", "example-croissant.json",
             "example-declaration-attested.json", "example-declaration-conflict.json", "example-declaration-fee.json",
             "example-declaration-gap.json"]
# The buyer gate, as published at the venue commit below (read 2026-12-06): the program schema/tdls-gate.py, the list of the
# SHA-256 values of the program and of the files under schema/gate-vectors/, and the time-stamp token over that list. The
# program is served beside the schema; the list and the token are served at the site's root; the files under
# schema/gate-vectors/ stay at the venue. The schema page is built from venue commit 13909fb (V032_COMMIT below), which holds
# these files unchanged and every file that page serves; the build refuses a checkout without validator 0.3.2.
GATE_COMMIT = "e2a2cca72bee60af899e8f6bd0bffb4631dac535"
GATE = "TDLS-AI-Gate-0.1.0"
GATE_SEALED = {
    f"{GATE}.sha256":     "93533bbe47b6651bdf55e5182cd7c21d67be77e1ff503719cbe65eb59045b8bf",
    f"{GATE}.sha256.tsr": "98787136d189e0257e2323a0f5c3122eba699817c41c72caf4677f94ce43fab0",
}
# validator 0.3.2 (his letters of 2026-12-09 and 2026-12-10): served beside validate.py 0.3.1, from the venue commit that published it;
# each value is the file's SHA-256 as the venue holds it
V032_COMMIT = "13909fbca6c78233b4e506c0ef4ef582a8885ca7"
V032 = "TDLS-AI-Validator-0.3.2"
V032_SEALED = {
    f"{V032}.sha256":     "7858559f7e183de832f4cc4ffb53a725f5081639f81a8d6fcce6c92ec47e94a3",
    f"{V032}.sha256.tsr": "6f106489e6a115592d86c4dcb567477e2de9e6ab4696bbeebfd9cd684dd0c1d4",
}
SCHEMA_CHANGED = "2026-12-11"    # the date of the schema page: the buyer gate from 2026-12-07, the tools from 2026-12-10, validator 0.3.2 from 2026-12-11
CHANGED = "2026-12-04"    # the date of the home page and the contents, and the date the profile carries; a page changed since then has a date constant of its own
# The two tools the site links to, each pinned to its release: the tag on GitHub and the release on PyPI (read 2026-12-09)
TOOLS = {"Data Raisonné": ("dataraisonne", "0.1.1"), "Data Touchstone": ("datatouchstone", "0.1.0")}
V0_SHA = "626b49613704368ae40b17d5cbbe20dfd3559961883d25cb8a1e9366dd21bf86"
V0_ARCHIVE = f"{VENUE}/commit/9ef537703d4ef6d2fe7114da85f2dd584f31ba78"

e = html.escape
def sha(b): return hashlib.sha256(b).hexdigest()
def die(msg): sys.exit("build refused: " + msg)

# ------------------------------------------------------------------ the source, cut at its headings
def front_matter(md):
    m = re.match(r"^---\n(.*?)\n---\n", md, re.S)
    if not m: die("no front matter")
    fm = {}
    for line in m.group(1).splitlines():
        k, _, v = line.partition(":")
        fm[k.strip()] = json.loads(v.strip()) if v.strip().startswith('"') else v.strip()
    return fm, m.end()

def sections(md):
    """Cut the source after its front matter at each '## ' heading, and inside Part 3 at each '### R' heading.
    Returns [(id, kind, number, title, text)], the texts in order; with the front matter they give back the source."""
    fm, start = front_matter(md)
    body = md[start:]
    cuts = [m.start() for m in re.finditer(r"(?m)^## ", body)]
    p3 = re.search(r"(?m)^## 3\. ", body).start(); p4 = re.search(r"(?m)^## 4\. ", body).start()
    cuts += [p3 + m.start() for m in re.finditer(r"(?m)^### R\d+ · ", body[p3:p4])]
    cuts = sorted(set(cuts))
    if cuts[0] != 0 and body[:cuts[0]].strip(): die("text before the first heading")
    if cuts[0] != 0: cuts[0] = 0
    out = []
    for i, c in enumerate(cuts):
        text = body[c: cuts[i + 1] if i + 1 < len(cuts) else len(body)]
        head = text.lstrip("\n").split("\n", 1)[0]
        if m := re.match(r"^## (\d)\. (.+)$", head):
            out.append((f"part-{m.group(1)}", "Part", m.group(1), m.group(2), text))
        elif m := re.match(r"^### R(\d+) · (.+)$", head):
            out.append((f"r{m.group(1)}", "R", m.group(1), m.group(2), text))
        elif m := re.match(r"^## Annex ([A-C]) · (.+)$", head):
            out.append((f"annex-{m.group(1).lower()}", "Annex", m.group(1), m.group(2), text))
        else:
            die("unexpected heading: " + head)
    if md[:start] + "".join(t for *_, t in out) != md: die("the sections do not give back the source")
    return fm, md[:start], out

def label(kind, num):        return {"Part": f"Part {num}", "R": f"R{num}", "Annex": f"Annex {num}"}[kind]
def cite(kind, num):         return f"TDLS-AI {V} {label(kind, num)}"
def nav_title(kind, num, t): return f"{label(kind, num)} · {t}"

# ------------------------------------------------------------------ Markdown to HTML
def pandoc(text, to, shift=0):
    args = ["pandoc", "-f", "markdown-smart", "-t", to, "--wrap=none"]
    if to == "html5": args += ["--no-highlight", f"--shift-heading-level-by={shift}"]
    return subprocess.run(args, input=text.encode("utf-8"), capture_output=True, check=True).stdout.decode("utf-8")

LINKABLE = re.compile(r"\b(R(1[0-2]|[1-9]))\b(?!\.\d)|\b(Part ([0-7]))\b|\b(Annex ([A-C])(?:\.(\d{1,2}))?)\b|\b(question (\d{1,2}))\b")
def link_refs(fragment, self_id):
    """Link requirement numbers, Part and Annex names and single question numbers in text, outside links,
    code and headings. The text itself is unchanged."""
    out, skip = [], 0
    for tok in re.split(r"(<[^>]+>)", fragment):
        if tok.startswith("<"):
            m = re.match(r"</?(a|code|pre|h[1-6])\b", tok)
            if m: skip += -1 if tok.startswith("</") else 1
            out.append(tok); continue
        if skip > 0 or not tok: out.append(tok); continue
        def rep(m):
            if m.group(1):   target = f"r{m.group(2)}"; anchor = ""
            elif m.group(3):
                if self_id == "annex-b": return m.group(0)        # Annex B quotes outside documents, whose own titles name their parts
                target = f"part-{m.group(4)}"; anchor = ""
            elif m.group(5):
                target = f"annex-{m.group(6).lower()}"
                anchor = f"#b{m.group(7)}" if m.group(6) == "B" and m.group(7) and 1 <= int(m.group(7)) <= 12 else ""
                if m.group(7) and not anchor: return m.group(0)
            else:
                n = int(m.group(9))
                if not 1 <= n <= 25: return m.group(0)
                target = "part-4"; anchor = f"#q{n}"
            if target == self_id and not anchor: return m.group(0)
            return f'<a href="/{V}/{target}/{anchor}">{m.group(0)}</a>'
        out.append(LINKABLE.sub(rep, tok))
    return "".join(out)

def anchor_disclosure(fragment):
    """Part 0's conflict disclosure gets an address, so every footer can link to it. Words unchanged."""
    a = "<p><strong>Conflict disclosure.</strong>"
    if fragment.count(a) != 1: die("Part 0 has no single conflict disclosure paragraph")
    return fragment.replace(a, '<p id="conflict-disclosure"><strong>Conflict disclosure.</strong>')

def instrument(fragment):
    """Part 5 below the scoring table, set as an instrument (his letter of 2026-11-25, "Part 5, V2, the instrument").
    The same words in the same order; the sealed-block check below still compares them with the section."""
    split = lambda h, pat: [x for x in re.split(pat, h) if x != ""]
    m = re.search(r'<p><strong>Scoring\.</strong> (.*?)</p>\n<p><strong>Suggested thresholds\.</strong> (.*?)</p>\n'
                  r'<p><strong>What the sheet is for\.</strong> (.*?)</p>\n<p>(From The Data Licensing Standard for AI .*?)</p>\n', fragment, re.S)
    if not m: die("Part 5: the four paragraphs below the table are not where the instrument expects them")
    sc, th, fo, ci = m.groups()
    s = split(sc, r"(?<=[.:])\s+(?=[A-Z<])")
    if len(s) != 9 or s[0] != "None = 0, D = 1, M = 2, A = 3 per requirement." or not s[5].endswith("total:"): die("Part 5: the scoring sentences changed")
    code_row = lambda i: re.sub(r'^(<a href="/v0\.1/r\d+/">R\d+</a>) (.*)$', r'<div><span class="c">\1</span> <span>\2</span></div>', i, flags=re.S)
    na = " ".join(code_row(i) for i in split(s[6], r'(?<=,)\s+(?=<a href="/v0\.1/r\d+/">R\d+</a> when)'))
    t_head, t_rest = th.split(": ", 1)
    t = re.match(r"(.*?where it applies\.) (For a purchase used in evaluation: additionally .*? at M or better\.) (A buyer may set .*)$", t_rest, re.S)
    if not t: die("Part 5: the thresholds changed")
    e_head, e_body = t.group(2).split(": ", 1)
    f = re.match(r"(.*?can check\.) (The sheet records .*)$", fo, re.S)
    if not f: die("Part 5: what the sheet is for changed")
    rows = lambda items, tag, cls: " ".join(f'<{tag} class="{cls}">{i}</{tag}>' for i in items)
    block = f"""<div class="p5i">
<section class="blk"><p class="blk-lab"><strong>Scoring.</strong></p>
<div class="keys"><span class="kn"><b>None</b> <i>= 0,</i></span> <span class="kd"><b>D</b> <i>= 1,</i></span> <span class="km"><b>M</b> <i>= 2,</i></span> <span class="ka"><b>A</b> <i>= 3</i></span> <span class="kpr">per requirement.</span></div>
<p class="met">{s[1]}</p>
<div class="cards"><p>{s[2]}</p> <p>{s[3]}</p> <p>{s[4]}</p></div>
<div class="na"><p class="head">{s[5]}</p> <div class="rows">{na}</div></div>
<div class="cards two"><p>{s[7]}</p> <p>{s[8]}</p></div>
</section>
<section class="blk"><p class="blk-lab"><strong>Suggested thresholds.</strong></p>
<div class="th"><div class="panel"><p class="ph">{t_head}:</p> {rows(split(t.group(1), r"(?<=;)\s+"), "div", "pr")}</div>
<div class="panel eval"><p class="ph">{e_head}:</p> <div class="pr">{e_body}</div></div></div>
<p class="note">{t.group(3)}</p>
</section>
<section class="blk"><p class="blk-lab"><strong>What the sheet is for.</strong></p>
<div class="for">{rows(split(f.group(1), r"(?<=;)\s+"), "p", "f")}</div>
<p>{f.group(2)}</p>
</section>
<p class="cite">{ci}</p>
</div>
"""
    return fragment[:m.start()] + block + fragment[m.end():]

TIER_CLASS = {"M": "t-m", "met": "t-m", "D": "t-k", "none": "t-k", "not met": "t-k", "N/A": "t-k", "assertion": "t-a"}

def dress_guidance(fragment):
    """Classes for the guidance colours the PDF uses: the purpose, the examples' tier words, the failure list. Words unchanged."""
    fragment = fragment.replace("<dt>Purpose</dt>\n<dd>", '<dt>Purpose</dt>\n<dd class="purpose">')
    fragment = fragment.replace("<dt>Where a check fails</dt>\n<dd>", '<dt>Where a check fails</dt>\n<dd class="fails">')
    fragment = fragment.replace("<dt>Examples, illustrative</dt>\n<dd>", '<dt>Examples, illustrative</dt>\n<dd class="examples">')
    def tier(m):
        if m.group(1) not in TIER_CLASS: die(f"unknown tier word in guidance: {m.group(1)}")
        return f'<li><strong class="{TIER_CLASS[m.group(1)]}">{m.group(1)}</strong> ·'
    return re.sub(r"<li><strong>([^<]{1,12})</strong> ·", tier, fragment)

SCORE_LABEL = {"M": "SCORE 2", "met": "SCORE 3", "D": "SCORE 1", "A": "SCORE 3", "none": "SCORE 0", "not met": "SCORE 0", "assertion": "SCORE 0", "N/A": ""}

def requirement_layout(fragment, num):
    """A requirement page as lettered on 2026-11-26 ("Requirement page V4, your combination"): the requirement on the left,
    the guidance beside it in a column held in view, set as the PDF sets its guidance. Wrappers and classes only; the
    words and their order are unchanged, and the sealed-block check below still compares them with the section."""
    m = re.match(r'(\n?<h1 [^>]*>.*?</h1>\n)(.*?)(<div class="guidance">\n.*</div>\n)$', fragment, re.S)
    if not m: die(f"R{num}: the heading, requirement and guidance are not where the page layout expects them")
    head, req, gd = m.groups()
    if re.sub(r"<p>.*?</p>\n", "", req, flags=re.S) != "": die(f"R{num}: the requirement holds something other than paragraphs")
    if gd.count("<div") != 1: die(f"R{num}: the guidance is not shaped as expected")
    labels = ["Purpose", "What the buyer checks", "Good practice", "Examples, illustrative", "Where a check fails"]
    if re.findall(r"<dt>(.*?)</dt>", gd) != labels: die(f"R{num}: the guidance's labels are not the five expected, in order")
    gd = gd.replace("<dt>Good practice</dt>\n<dd>", '<dt>Good practice</dt>\n<dd class="gp">')
    def wrap_items(block):
        if re.search(r"<li>(?:(?!</li>).)*?<(?:ul|ol|p)[ >]", block, re.S): die(f"R{num}: a nested list or a paragraph inside a guidance item")
        return re.sub(r"<li>(.*?)</li>", r'<li><span class="tx">\1</span></li>', block, flags=re.S)
    for pat in (r'(<dt>What the buyer checks</dt>\n<dd>\n<ol[^>]*>.*?</ol>)', r'(<dd class="gp">.*?</dd>)', r'(<dd class="fails">.*?</dd>)'):
        gd, n_wrap = re.subn(pat, lambda x: wrap_items(x.group(1)), gd, count=1, flags=re.S)
        if n_wrap != 1: die(f"R{num}: a guidance list is not where the page layout expects it")
    def example(x):
        word = x.group(2)
        if word not in SCORE_LABEL: die(f"R{num}: unknown tier word in an example: {word}")
        small = " small" if len(word) > 2 else ""
        return (f'<li><span class="tier{small}" data-score="{SCORE_LABEL[word]}">{x.group(1)}</span>'
                f'<span class="sep"> · </span><span class="txt">{x.group(3)}</span></li>')
    ex = re.search(r'<dd class="examples">.*?</dd>', gd, re.S)
    if not ex: die(f"R{num}: no examples in the guidance")
    exb, n_ex = re.subn(r'<li>(<strong class="t-[a-z]">([^<]{1,12})</strong>) · (.*?)</li>', example, ex.group(0), flags=re.S)
    if n_ex == 0 or n_ex != ex.group(0).count("<li>"): die(f"R{num}: an example without its tier word")
    gd = gd[:ex.start()] + exb + gd[ex.end():]
    return (f'{head}<div class="split"><div class="rqcol">{req}</div>\n'
            f'<aside class="gd" aria-label="Guidance for R{num}">{gd}</aside></div>\n')

def dress_tables(fragment, sid):
    """Give each cell its column label (for the phone layout), wrap each table, and give Part 4's rows q<n> ids."""
    def one(m):
        t = m.group(0)
        heads = [re.sub(r"<[^>]+>", "", h).strip() for h in re.findall(r"<th[^>]*>(.*?)</th>", t, re.S)]
        def row(rm):
            r = rm.group(0); i = [0]
            def cell(cm):
                k = i[0]; i[0] += 1
                lab = f' data-label="{e(heads[k])}"' if k < len(heads) and heads[k] else ""
                return f"<td{cm.group(1)}{lab}>"
            r = re.sub(r"<td([^>]*)>", cell, r)
            if sid == "part-4":
                q = re.search(r"<td[^>]*>(\d{1,2})</td>", r)
                if q: r = r.replace("<tr", f'<tr id="q{q.group(1)}"', 1)
            return r
        t = re.sub(r"<tr[^>]*>.*?</tr>", row, t, flags=re.S)
        return f'<div class="tbl">{t}</div>'
    return re.sub(r"<table.*?</table>", one, fragment, flags=re.S)

def heading_ids(fragment, sid):
    if sid == "annex-b":
        fragment = re.sub(r'<h2 id="[^"]*">B\.(\d+) ', lambda m: f'<h2 id="b{m.group(1)}">B.{m.group(1)} ', fragment)
    return fragment

def inline_md(text):
    return pandoc(text, "html5").strip().removeprefix("<p>").removesuffix("</p>")

def kick(t):
    """A kicker's text, escaped, with the version kept in lower case under the kicker's capitals."""
    return e(t).replace(V, f'<span class="v">{V}</span>')

def words(s):
    return re.findall(r"[\w$]+", html.unescape(s).replace(" ", " "))

# M (lettered 2026-12-04): runs of text that hold a hyphen or a slash, wrapped so that print keeps each on one line; an address
# may break after a slash; no character of the page changes. On screen the commands of the schema page keep each such run on
# one line by the same spans (item 3 of the letter of 2026-12-07).
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
def nb_piece(x):
    return f'<span class="nb">{x}</span>' if re.search(r"-\S|/", x) else x
def nb_run(r):
    run = r.group(0)
    return "".join(nb_piece(x) for x in (re.split(r"(?<=/)", run) if "://" in run else [run]))
def nobreak(doc):
    m = re.search(r"<body[^>]*>", doc)
    if not m: die("a page without a body")
    out, stack = [doc[:m.end()]], []
    for tag, text in re.findall(r"(<[^>]+>)|([^<]+)", doc[m.end():]):
        if tag:
            out.append(tag)
            t = re.match(r"<(/?)([a-zA-Z][a-zA-Z0-9]*)", tag)
            if not t or tag.endswith("/>"): continue
            if t.group(1):
                while stack and stack.pop() != t.group(2).lower(): pass
            elif t.group(2).lower() not in VOID: stack.append(t.group(2).lower())
        elif {"script", "style", "svg"} & set(stack): out.append(text)
        else: out.append(re.sub(r"\S+", nb_run, text))
    new = "".join(out)
    if re.sub(r"<[^>]+>", "", new) != re.sub(r"<[^>]+>", "", doc): die("the print spans changed a character of the page")
    return new
# ------------------------------------------------------------------ the mark, as on the cover (design_b.mark)
def mark_svg(h, color="#000"):
    n, size = 15, 21.2; c = size / (n + 1)
    cells = "".join(f'<rect x="{0.6+i*c:.2f}" y="{0.6+j*c:.2f}" width="{c*0.95:.2f}" height="{c*0.95:.2f}"/>'
                    for i in range(n) for j in range(n) if int(h[(i * n + j) % 64], 16) % 2)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-0.2 -0.2 21.6 21.6">'
            f'<!-- The square mark of TDLS-AI v0.1, drawn from the source SHA-256 {h} as on the cover: 15 by 15 cells, '
            f'a cell filled where the hex digit at (column * 15 + row) mod 64 is odd. -->'
            f'<rect x="0" y="0" width="{size}" height="{size}" fill="none" stroke="{color}" stroke-width="0.3"/>'
            f'<g fill="{color}">{cells}</g></svg>')

# ------------------------------------------------------------------ descriptions and structured data
BUILD_DATE = "2026-11-25"           # the date these pages were last built; the sealed files keep 2026-11-24
INDEXNOW_KEY = "6e8660927ac2f49e537b7f06d15d8c5d"   # public by design: it proves to search engines that a change notice comes from this site

def first_sentence(text, limit=260):
    """The section's first sentence of prose, its own words, for the page's description (a leading label such as
    'Requirement.' is skipped)."""
    paras = [re.sub(r"\s+", " ", p).strip() for p in pandoc(text, "plain").split("\n\n")]
    for p in paras[1:]:
        if not p or p[0] in "|-+*>" or re.match(r"^\d+\.\s", p) or p.isupper(): continue
        p = re.sub(r"^[A-Z][\w-]*(?: [\w-]+){0,2}\. (?=\S)", "", p)
        m = re.match(r"(.+?[.?!])(?:\s+(?=[A-Z(\"])|$)", p)
        out = m.group(1) if m else p
        if len(out.split()) < 6: continue
        if len(out) > limit:
            cut = out[:limit]
            at = max(cut.rfind("; "), cut.rfind(": "))
            out = (cut[:at] if at > limit // 2 else cut.rsplit(" ", 1)[0]) + " …"
        return out
    return ""

def ld_person(fm, full=False):
    n = {"@type": "Person", "@id": PERSON_ID, "name": fm["author"], "url": PERSON_ID}
    if full: n.update({"description": fm["credentials_full"] + " " + fm["capacity"], "sameAs": ["https://github.com/AndrewDelaurierWeeks"]})
    return n

def ld_standard(fm, full=False, parts=None, h=None):
    n = {"@type": "CreativeWork", "@id": STD_ID, "name": fm["title_display"], "alternateName": [fm["short_name"], f"{fm['short_name']} {V}"],
         "url": SITE + "/", "version": V.lstrip("v"), "datePublished": fm["date"], "author": {"@id": PERSON_ID},
         "publishingPrinciples": {"@type": "CreativeWork", "name": "Conflict disclosure", "url": f"{SITE}/{V}/part-0/#conflict-disclosure", "text": CONFLICT_TEXT}}
    if full:
        n.update({"headline": f"{fm['title_display']}: {fm['subtitle']}", "description": f"{fm['subtitle']}. {fm['scope_line']}",
                  "genre": "procurement standard", "identifier": fm["serial"], "inLanguage": "en", "creator": {"@id": PERSON_ID},
                  "license": PART7, "isAccessibleForFree": True, "keywords": ", ".join(KEYWORDS),
                  "image": {"@type": "ImageObject", "url": OG, "width": 1200, "height": 630}, "disambiguatingDescription": ONE_AUTHOR,
                  "encoding": [{"@type": "MediaObject", "name": "TDLS-AI-v0.1.pdf", "contentUrl": f"{SITE}/TDLS-AI-v0.1.pdf", "encodingFormat": "application/pdf", "sha256": SEALED["TDLS-AI-v0.1.pdf"]},
                               {"@type": "MediaObject", "name": SRC, "contentUrl": f"{SITE}/{SRC}", "encodingFormat": "text/markdown", "sha256": h}],
                  "hasPart": parts or []})
    return n

def ld_page(url, name, desc, typ="WebPage", about=None, crumbs=None, modified=None):
    about = about or STD_ID
    g = [{"@type": typ, "@id": url + "#webpage", "url": url, "name": name, "description": desc, "inLanguage": "en",
          "isPartOf": {"@id": SITE_ID}, "about": {"@id": about}, "thumbnailUrl": OG, "dateModified": modified or BUILD_DATE},
         {"@type": "WebSite", "@id": SITE_ID, "url": SITE + "/", "name": SITE_NAME[0], "alternateName": SITE_NAME[1],
          "inLanguage": "en", "publisher": {"@id": PERSON_ID}}]
    if crumbs:
        g[0]["breadcrumb"] = {"@id": url + "#breadcrumb"}
        g.append({"@type": "BreadcrumbList", "@id": url + "#breadcrumb",
                  "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u} for i, (n, u) in enumerate(crumbs)]})
    return g

def glossary(text):
    """Annex C's entries, as sealed: '**Term.** Definition.'"""
    return [(m.group(1), re.sub(r"[*`]", "", m.group(2)).strip()) for m in re.finditer(r"(?m)^\*\*(.+?)\.\*\* (.+)$", text)]

# ------------------------------------------------------------------ the page frame
NAV = [(f"/{V}/", "Contents"), (f"/{V}/part-4/", "Questions"), (f"/{V}/part-5/", "Scoring"), (BP_PATH, '<span class="nw">Binding </span>Profile'),
       ("/schema/", "Schema"), ("/verify/", "Verify"), ("/security-elements/", 'Security<span class="nw"> elements</span>'),   # 2 (lettered 2026-12-08)
       ("/colophon/", "Colophon"), ("/TDLS-AI-v0.1.pdf", "PDF")]
HERO_SCRIPT = ""          # set in main(): the home page's one script, served from this site, with its integrity hash
SHEET_HEAD = ""           # set in main(): the score sheet's stylesheet and script, served from this site, with their integrity hashes
CSS_LINK = ""             # set in main(): the stylesheet, with its integrity hash
# The page's own security policy, as a meta tag, since GitHub Pages lets a site set no headers: everything from this
# site, nothing inline but the structured data, which is not run. The home page and the score sheet's page run a script; only the
# home page fetches data.
def csp(script, fetch=None):
    run = lambda on: "'self'" if on else "'none'"
    return (f"default-src 'none'; script-src {run(script)}; style-src 'self'; img-src 'self'; font-src 'self'; connect-src {run(script if fetch is None else fetch)}; "
            "base-uri 'none'; form-action 'none'; object-src 'none'; "
            "require-trusted-types-for 'script'; trusted-types 'none'; upgrade-insecure-requests")
# Search and AI terms, each one the sealed text's own words (checked against the source at build time).
KEYWORDS = ["TDLS-AI", "AI training data", "training data", "data licensing", "vendor questionnaire", "scoring sheet", "procurement",
            "request for proposal", "diligence", "provenance", "chain of custody", "consent basis", "de-identification",
            "synthetic data", "human data", "sensor records", "evaluation data", "contamination", "RL environment",
            "reinforcement learning", "deletion", "evidence package", "attestation", "health data", "financial and payment data",
            "brokers", "marketplaces", "JSON Schema", "vendor declaration", "RFC 3161"]
PART7 = f"{SITE}/{V}/part-7/"        # the license, with its exclusions (quoted material, outside specifications' names)
OG = f"{SITE}/assets/og.png"
PERSON_ID = f"{SITE}/colophon/#about-the-author"
STD_ID = f"{SITE}/#standard"
SITE_ID = f"{SITE}/#website"
FONTS_PRELOAD = ("inter-latin-400-normal", "ibm-plex-mono-latin-500-normal", "eb-garamond-latin-500-normal")

def jsonld(graph):
    return '<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c") + "</script>"

# ------------------------------------------------------------------ the footer
# Version Omega, corrected (his letters of 2026-12-08): the footer he pasted that day, with its look kept, and only the changes
# he lettered. Every value it restates is read by this build from its file (FOOT, set in main()).
FOOT = {}
# The short pages, where the footer leaves out its band: the colophon, the verify page, the security elements page and the 404 page.
COMPACT = {"/colophon/", "/verify/", "/security-elements/", "/404.html"}
# The arrow, drawn in the colour of the text it follows (his letter of 2026-12-08: inline SVG, in place of the character).
# The arrow ink of the pasted glyph is 8 by 4.8 px at the doors' 15 px, standing on the baseline; the masthead's link carries a
# smaller one (11.5 px), with its own length of the link's underline, so the underline runs on under the arrow as it did.
ARROW = ('<svg class="ar" viewBox="0 0 8 4.8" width="8" height="4.8" aria-hidden="true" focusable="false">'
         '<path d="M0 2.4H7.5M5.3.3 7.6 2.4 5.3 4.5" fill="none" stroke="currentColor" stroke-width=".9"/></svg>')
ARROW_LINK = ('<svg class="ar" viewBox="0 0 6.2 10" width="6.2" height="10" aria-hidden="true" focusable="false">'
              '<path d="M0 2H5.8M4.1.2 5.85 2 4.1 3.8" fill="none" stroke="currentColor" stroke-width=".75"/>'
              '<rect x="0" y="9.25" width="6.2" height=".75" fill="currentColor"/></svg>')
NUMBER = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine"}
NEXT_TXT = ("The first quarterly assessment of training-data diligence is published by 2027-02-14; its sections and method are fixed "
            "and sealed before the first issue.")      # the colophon's entry 04, checked against page 3 of the sealed PDF below

def readme_section(readme, title):
    """One reader for every section the build slices from the venue README (his letter of 2026-12-10): the section headed by the
    line "## " + title runs from that line to the next line that starts with "## " outside a code fence, or to the end, without the
    line break before that next heading. Lines end at "\n" alone. A fence opens with a run of three or more backticks or tildes,
    indented by at most three spaces; a backtick run whose info string holds a backtick opens none. It closes with a line of the
    same character, at least as long, indented by at most three spaces and followed by spaces or tabs only; a fence left open runs
    to the end. Returns the section and None, or None and the message the build stops with: when the heading is missing, when it
    is repeated, or when a line opens a fence after a list or quote marker, which this reader does not read."""
    starts, fence, pos = [], None, 0
    for n, m in enumerate(re.finditer(r"[^\n]*\n|[^\n]+\Z", readme), 1):
        s = m.group(0).removesuffix("\n")
        f = re.match(r" {0,3}(`{3,}|~{3,})(.*)$", s)
        if fence:
            if f and f.group(1)[0] == fence[0] and len(f.group(1)) >= len(fence) and not f.group(2).strip(" \t"): fence = None
        elif f and not (f.group(1)[0] == "`" and "`" in f.group(2)): fence = f.group(1)
        elif (g := re.match(r" {0,3}(?:(?:[-*+]|\d+[.)])[ \t]+|>[ \t]*)(`{3,}|~{3,})(.*)$", s)) and not (g.group(1)[0] == "`" and "`" in g.group(2)):
            return None, f"the venue README opens a code fence after a list or quote marker on line {n}, which the build's reader does not read"
        elif s.startswith("## "): starts.append((pos, s[3:]))
        pos = m.end()
    found = [k for k, (_, t) in enumerate(starts) if t == title]
    if not found: return None, f'the venue README has no heading "## {title}" outside a code fence'
    if len(found) > 1: return None, f'the venue README has the heading "## {title}" {len(found)} times outside a code fence'
    k = found[0]
    return readme[starts[k][0]:starts[k + 1][0] - 1 if k + 1 < len(starts) else len(readme)], None

def assessment_open(today, due):
    """The build stop (his letter of 2026-12-08, "As lettered, with a build stop"): the footer's masthead line and its "Next issue"
    row say the first quarterly assessment is published by a date, which they read from the colophon's entry 04 (NEXT_TXT). A build
    runs on that date and before it, and stops after it, the date read in UTC. The colophon's sentence is sealed (page 3 of the PDF)
    and stays; after the date, the footer's two lines need new words, lettered, read from a source of their own."""
    return today <= due

def token(path):
    """An RFC 3161 token's date and time in UTC, and the organization of its signing certificate, as openssl reads them."""
    try:
        t = subprocess.run(["openssl", "ts", "-reply", "-in", str(path), "-text"], capture_output=True, check=True).stdout.decode("utf-8")
        der = subprocess.run(["openssl", "ts", "-reply", "-in", str(path), "-token_out"], capture_output=True, check=True).stdout
        certs = subprocess.run(["openssl", "pkcs7", "-inform", "DER", "-print_certs", "-noout"], input=der, capture_output=True, check=True).stdout.decode("utf-8")
    except OSError as x: no_openssl(x)
    except subprocess.CalledProcessError: die("openssl could not read the time-stamp tokens")
    m = re.search(r"(?m)^Time stamp: (\w{3}) +(\d+) (\d\d:\d\d:\d\d) (\d{4}) GMT$", t)
    o = re.search(r'(?m)^subject=C ?= ?US, ?O ?= ?"?([^",]+)', certs)
    if not (m and o): die(f"{path.name}: no time or no signer in the token")
    month = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split().index(m.group(1)) + 1
    return f"{m.group(4)}-{month:02d}-{int(m.group(2)):02d}", m.group(3), o.group(1)

def slashes(a):
    """A printed address as pieces split after each slash, each kept whole, so where the address may wrap it breaks only after a slash."""
    return "".join(f'<span class="nw">{x}</span>' for x in re.split(r"(?<=/)", a) if x)

def footer(*, venue_commit, verify_href, license_html, license_rel, compact, edition="This edition", license_lines=True, authority="this text"):
    F = FOOT
    rl = ' rel="license"' if license_rel else ""
    door = lambda i, href, title, text: (
        f'<a class="om-door" href="{href}" aria-labelledby="om-d{i}t" aria-describedby="om-d{i}d"><span class="dn" aria-hidden="true">0{i}</span>'
        f'<span class="dt" id="om-d{i}t">{title}{ARROW}</span><span class="dd" id="om-d{i}d">{text}</span></a>')
    row = lambda dt, dd: f"<div><dt>{dt}</dt><dd>{dd}</dd></div>"
    col = lambda n, head, links: (f'<div class="om-col"><h2><span class="n" aria-hidden="true">0{n}</span>{head}</h2><ul>'
                                  + "".join(f"<li><a{r} href=\"{h}\">{t}</a></li>" for t, h, r in links) + "</ul></div>")
    lic = license_html or (F["license"].replace(F["cc"], f'<a{rl} href="/{V}/part-7/">{F["cc"]}</a>').replace(F["mit"], f'<a{rl} href="/{V}/part-7/">{F["mit"]}</a>')
                           + f' Full&nbsp;terms: <a href="/{V}/part-7/">Part&nbsp;7</a>.')
    return f"""<footer class="{"om om--compact" if compact else "om"}" id="site-footer" aria-label="Site footer and edition record">
<div class="om-hero"><div class="om-in">
<div class="om-status"><span>{F["short"]} <span class="v">{V}</span> &middot; Serial {F["serial"]} &middot; {F["draft"][:1].upper()}{F["draft"][1:]}</span>
<span class="om-seal-pill">RFC&nbsp;3161 Sealed &middot; <time datetime="{F["sealed"]}">{F["sealed"]}</time></span></div>
<p class="om-line">{F["line"]}</p>
<nav class="om-doors" aria-label="Primary actions">
{door(1, f"/{V}/part-4/", "Deploy in procurement", f'Send the {F["questions"]} questions of Part&nbsp;4 to the vendor with the request for proposal or before contract, and score the answers with Part&nbsp;5. Binding Profile&nbsp;v{F["profile"]} gives one way to reference the signed declaration in the license by its hash.')}
{door(2, "/schema/", "Validate a declaration", f'Declaration schema&nbsp;{F["schema"]}, validator&nbsp;{F["validator"]}, and crosswalk&nbsp;{F["crosswalk"]} from {F["specs"]} outside specifications into Annex&nbsp;A, MLCommons Croissant&nbsp;{F["croissant"]} among them.')}
{door(3, "/verify/", "Verify the seal", f'Check the PDF and Markdown source independently against {F["tsa"]} RFC&nbsp;3161 tokens.')}
{door(4, "/TDLS-AI-v0.1.pdf", "Download the PDF", f'Sealed edition {V} &middot; {F["mb"]}&nbsp;MB &middot; published&nbsp;<span class="nw">{F["date"]}</span>.')}
</nav>
</div></div>
<div class="om-in om-body">
<div class="om-mast">
<div class="om-id"><span class="mk" aria-hidden="true"></span><div><p class="om-t">{F["title"]}</p><p class="om-au"><strong>{F["author"]}</strong></p></div></div>
<div class="om-cadence"><span>{F["next_what"].replace("training-data", "<span class=\"nw\">training-data</span>")}</span><a href="/colophon/#next-assessment">Published by <time datetime="{F["next"]}">{F["next"]}</time> {ARROW_LINK}</a></div>
</div>
<div class="om-grid">
<section class="om-reg" aria-labelledby="om-reg-h"><h2 id="om-reg-h"><span class="n" aria-hidden="true">00</span>{edition}</h2><dl>
{row("Edition", f'{F["short"]} {V}, {F["draft"].rsplit(" ", 1)[0]}&nbsp;{F["draft"].rsplit(" ", 1)[1]}')}
{row("Published", f'<time datetime="{F["date"]}">{F["date"]}</time>')}
{row("Serial", F["serial"])}
{row("Seal", f'SHA-256 of the PDF and of the source, each with a {F["tsa"]} RFC&nbsp;3161 token: <time datetime="{F["date"]}T{F["pdf_t"]}Z">{F["pdf_t"]}&nbsp;UTC</time> for the PDF, <time datetime="{F["date"]}T{F["src_t"]}Z">{F["src_t"]}&nbsp;UTC</time> for the source')}
{row("Source SHA-256", f'<code class="om-hash" title="Click to select full Source SHA-256">{F["sha"]}</code><span class="om-hash-cue" aria-hidden="true">Click hash to select full 64-hex digest</span>')}
{row("Venue commit", f'<a href="{VENUE}/commit/{VENUE_COMMIT}"><code>{VENUE_COMMIT[:7]}</code></a>')}
{row("Next issue", f'<a href="/colophon/#next-assessment">First assessment by {F["next"]}</a>')}
{row("Verify", '<a href="/verify/">Check both files against their&nbsp;tokens</a>')}
</dl></section>
<div class="om-right">
<nav class="om-cols" aria-label="Footer navigation">
{col(1, "The standard", [("Contents", f"/{V}/", ""), ("Questions", f"/{V}/part-4/", ""), ("Scoring", f"/{V}/part-5/", ""), ("Binding Profile", BP_PATH, ""), ("Schema", "/schema/", ""), ("PDF", "/TDLS-AI-v0.1.pdf", "")])}
{col(2, "Seal and disclosures", [("Conflict disclosure", f"/{V}/part-0/#conflict-disclosure", ""), ("Security elements", "/security-elements/", ""), ("Verify the seal", "/verify/", ""), ("Capacity statement", "/colophon/#about-the-author", ""), ("Colophon", "/colophon/", "")])}
{col(3, "Sources and terms", [("License, Part 7", f"/{V}/part-7/", rl), ("Cite as", "/colophon/#cite-as", ""), ("Sealed source", f"/{SRC}", ""), ("Venue on GitHub", VENUE, "")])}
</nav>
<div class="om-auth">
<p>The sealed files are the authority for {authority}: <a href="{verify_href}">verify them</a>. Venue: <a href="{VENUE}"><span class="nw">github.com/</span><wbr><span class="nw">AndrewDelaurierWeeks/</span><wbr><span class="nw">data-licensing-standard</span></a>, <span class="nw">commit <span class="hash">{venue_commit[:7]}</span></span>.</p>
{f"<p>{lic}</p>{chr(10)}" if license_lines else ""}<p class="om-print">Capacity statement: <span class="u">{slashes(SITE.removeprefix("https://") + "/colophon/#about-the-author")}</span>. Conflict disclosure: <span class="u">{slashes(SITE.removeprefix("https://") + f"/{V}/part-0/#conflict-disclosure")}</span>.</p>
</div>
</div>
</div>
</div>
<div class="om-rail"><div class="om-in"><p class="recl"><span>{F["author"]}</span><span>{F["serial"]}</span><span>Source SHA-256 {F["sha"][:16]}</span>{"<span>CC BY 4.0 (text)</span><span>MIT (schema)</span>" if license_lines else ""}</p></div></div>
</footer>"""

def page(*, title, desc, path, body, current=None, wide=False, req=False, home=False, sheet=False, fm, ld=None, md=None, md_title="This section as sealed",
         venue_commit=VENUE_COMMIT, verify_href="/verify/", license_html=None, license_rel=True, source_alt=True, robots="index, follow, max-snippet:-1, max-image-preview:large, max-video-preview:-1"):
    nav = "".join(f'<a href="{u}"{" class=\"pdf\"" if t == "PDF" else ""}{" aria-current=\"page\"" if u == current else ""}>{t}</a>' for u, t in NAV)
    canon = f"{SITE}{path}"
    cls = ' class="home"' if home else (' class="sheet"' if sheet else (' class="wide"' if wide else (' class="rpage"' if req else "")))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{csp(home or sheet, fetch=home)}">
<meta name="referrer" content="no-referrer">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<meta name="robots" content="{robots}">
<meta name="author" content="{e(fm["author"])}">
<meta name="keywords" content="{e(", ".join(KEYWORDS))}">
{f'<link rel="canonical" href="{canon}">{chr(10)}' if path != "/404.html" else ""}{f'<link rel="license" href="/{V}/part-7/">{chr(10)}' if license_rel else ""}<meta name="format-detection" content="telephone=no">
{"".join(f'<link rel="preload" href="/assets/fonts/{f}.woff2" as="font" type="font/woff2" crossorigin>{chr(10)}' for f in FONTS_PRELOAD)}{'<link rel="preload" href="/assets/device/plate.webp" as="image" fetchpriority="high">' + chr(10) if home else ""}{CSS_LINK}
<link rel="icon" href="/assets/icons/favicon-32.png" sizes="32x32" type="image/png">
<link rel="icon" href="/assets/icons/favicon-16.png" sizes="16x16" type="image/png">
<link rel="icon" href="/assets/icons/favicon-48.png" sizes="48x48" type="image/png">
<link rel="apple-touch-icon" href="/assets/apple-touch-icon.png">
{f'<link rel="alternate" type="text/markdown" href="/{SRC}" title="The sealed source text">{chr(10)}' if source_alt else ""}{f'<link rel="alternate" type="text/markdown" href="{md}" title="{md_title}">{chr(10)}' if md else ""}<meta property="og:site_name" content="{e(fm["title_display"])} ({e(fm["short_name"])})">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
{f'<meta property="og:url" content="{canon}">{chr(10)}' if path != "/404.html" else ""}<meta property="og:type" content="website">
<meta property="og:locale" content="en_US">
<meta property="og:image" content="{OG}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{e(fm["title_display"])}: {e(fm["subtitle"])}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{e(title)}">
<meta name="twitter:description" content="{e(desc)}">
<meta name="twitter:image" content="{OG}">
<meta name="twitter:image:alt" content="{e(fm["title_display"])}: {e(fm["subtitle"])}">
{jsonld(ld) + chr(10) if ld else ""}{HERO_SCRIPT + chr(10) if home else ""}{SHEET_HEAD + chr(10) if sheet else ""}</head>
<body>
<a class="skip" href="#main">Skip to the text</a>
<header class="site">
<a class="brand" href="/" aria-label="{e(fm["short_name"])} {V}, {e(fm["title_display"])}, home"><span class="mk" aria-hidden="true"></span><span>{e(fm["short_name"])} {V}</span></a>
<nav class="top" aria-label="Site">{nav}</nav>
</header>
<main id="main"{cls}>
{body}
</main>
{footer(venue_commit=venue_commit, verify_href=verify_href, license_html=license_html, license_rel=license_rel, compact=path in COMPACT,
        edition="This edition of the standard" if path == BP_PATH or sheet else "This edition", license_lines=not sheet,
        authority="the standard's text" if sheet else "this text")}
</body>
</html>
"""

CONFLICT_TEXT = ""        # set in main(): Part 0's conflict disclosure, as sealed, in plain text
ONE_AUTHOR = ""           # set in main(): Part 0's sentence on whose work this is, plain
SITE_NAME = ("", "")      # set in main(): the site's name and short name
# "Tie the description to the pins" (lettered 2026-12-14): the commits the description at the top of this file names are the
# pins. It names the venue's commit after "data-licensing-standard at commit" and the sealed text's after "Compared with commit",
# each once, and every other commit it names is the venue's. A named commit is any run of seven to forty hex characters, in
# either case, that holds a digit and a letter and stands alone, wherever it is; a named commit is a pin when it is the start of
# that pin
def described(doc):
    run = r"([0-9a-fA-F]{7,40})(?![0-9A-Za-z])"
    return (re.findall(r"data-licensing-standard\s+at\s+commit\s+" + run, doc), re.findall(r"Compared\s+with\s+commit\s+" + run, doc),
            re.findall(r"(?<![0-9A-Za-z])(?=[0-9a-fA-F]*[0-9])(?=[0-9a-fA-F]*[a-fA-F])([0-9a-fA-F]{7,40})(?![0-9A-Za-z])", doc))
def pins_ok(doc, venue_pin, sealed_pin):
    venue, sealed, named = described(doc)
    is_pin = lambda c, pin: pin.startswith(c)          # c as written: a capital or a wrong character is not the pin
    if len(venue) != 1 or len(sealed) != 1 or not is_pin(venue[0], venue_pin) or not is_pin(sealed[0], sealed_pin): return False
    rest = list(named); rest.remove(sealed[0])
    return all(is_pin(c, venue_pin) for c in rest)
# his letter of 2026-12-14: "A missing openssl: the build stops with a message that names openssl and the command that installs it."
NO_OPENSSL = ("openssl is needed to read the time-stamp tokens and to verify validator 0.3.2's token. Install it with "
              "\"sudo apt-get install openssl\" (Debian or Ubuntu), then build again")
def no_openssl(x):
    """Stop the build where openssl is not found, or is found and cannot start, with the message above."""
    die(NO_OPENSSL if isinstance(x, FileNotFoundError) else f"openssl could not start ({x.strerror}). {NO_OPENSSL}")

# His score sheet, a page of its own. His letter of 2026-12-14: "my score sheet: "A page of its own on the site", built from Sheet-Omega-Sovereign-Ledger-2026-12-13.html
# as your assessment of 2026-12-10, section 11, sets it out": /score-sheet/, its script in a file of its own served from the site,
# script-src 'self' on that page alone, the inline styles moved into a stylesheet, the site's own fonts, the build's checks extended
# to that page. His file is kept byte for byte in sheet/ (at the repository's top, by his letter C of 2026-12-15, "Sheet folder out of
# build/") and checked against the SHA-256 below; the build cuts it into the
# page's markup, its stylesheet and its script, and changes only what SHEET_DATA lists and what the cut needs.
SHEET_FILE = "sheet/Sheet-Omega-Sovereign-Ledger-2026-12-13.html"
SHEET_SHA = "e0c1448d5dd402144fd6c69d20d30c6538db046001378a102e8a714d9f02c498"
SHEET_PATH = "/score-sheet/"
SHEET_CHANGED = "2026-12-15"    # the date the page's text last changed (his letters of 2026-12-15)
# his letter of 2026-12-15, "Strings beside his file": the five lines of his file's head that the cut leaves out, and each change
# his letters make to his file, are kept in sheet/ beside his file, where the README states no license; this script holds
# none of them
SHEET_DATA = "sheet/sheet-edits.json"
def sheet_data(here):
    """The head lines and the changes from SHEET_DATA, each checked for its form."""
    try: d = json.loads((here.parent / SHEET_DATA).read_text(encoding="utf-8"))
    except (OSError, ValueError) as x: die(f"{SHEET_DATA} could not be read: {x}")
    ok = (isinstance(d, dict) and set(d) == {"file", "head", "edits"} and d["file"] == Path(SHEET_FILE).name
          and isinstance(d["head"], list) and all(isinstance(h, str) and h for h in d["head"]) and isinstance(d["edits"], list)
          and all(isinstance(x, dict) and set(x) == {"why", "old", "new"} and all(isinstance(v, str) for v in x.values()) and x["old"]
                  for x in d["edits"]))
    if not ok: die(f"{SHEET_DATA} is not a file name, a list of head lines and a list of changes, each with why, old and new")
    return d["head"], [(x["old"], x["new"]) for x in d["edits"]]
# his letter of 2026-12-15, with A and B carrying out his letter 3 ("No grant for now"): the sheet's page states no license to a
# machine either. The footer's link "License, Part 7" and its words stay; the build stops if any license mark comes back
def license_marks(doc, page_url):
    """What on a page states a license, or is missing from its footer: each rel, property or itemprop attribute, in any quotes or
    case, with a token that is license or ends in :license; the footer's license lines (any of Creative Commons, CC BY or MIT in the
    footer); a license member anywhere inside a JSON-LD node of the page's own address (its @id or url, resolved against the page,
    without fragment or end slash); and the footer's link "License, Part 7", if the footer and the page do not hold it once each."""
    found = []
    for m in re.finditer(r"""\s(?:rel|property|itemprop)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+))""", doc, re.I):
        if any(t == "license" or t.endswith(":license") for t in next(g for g in m.groups() if g is not None).lower().split()):
            found.append("a rel, property or itemprop of license")
    foot = re.search(r'<footer[^>]*id="site-footer".*?</footer>', doc, re.S)
    if foot and re.search(r"Creative Commons|CC BY|\bMIT\b", foot.group(0)): found.append("a license line in the footer")
    norm = lambda u: urllib.parse.urljoin(page_url, str(u)).split("#")[0].rstrip("/")
    def has_license(x):
        return isinstance(x, dict) and ("license" in x or any(has_license(v) for v in x.values())) or (
            isinstance(x, list) and any(has_license(v) for v in x))
    def own(x):
        if isinstance(x, dict):
            if ((("@id" in x and norm(x["@id"]) == norm(page_url)) or ("url" in x and norm(x["url"]) == norm(page_url)))
                    and has_license(x)): return True
            return any(own(v) for v in x.values())
        return isinstance(x, list) and any(own(v) for v in x)
    for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', doc, re.S):
        try: g = json.loads(b)
        except ValueError: found.append("structured data that does not parse"); continue
        if own(g): found.append("a license member on the page's own entry")
    lk = f'<a href="/{V}/part-7/">License, Part 7</a>'
    if doc.count(lk) != 1 or not foot or foot.group(0).count(lk) != 1: found.append("the footer's link License, Part 7 missing or changed")
    return found
def footer_license_lines(doc):
    """On a page with the site's footer: whether it holds the footer's license line (Creative Commons Attribution 4.0 International
    in a paragraph of the footer) and the rail's two license marks."""
    foot = re.search(r'<footer[^>]*id="site-footer".*?</footer>', doc, re.S)
    return bool(foot) and all(x in foot.group(0) for x in ("<span>CC BY 4.0 (text)</span>", "<span>MIT (schema)</span>")) and bool(
        re.search(r"<p>[^<]*(?:<[^/][^>]*>[^<]*)*Creative Commons Attribution 4\.0 International", foot.group(0)))
# his letter D of 2026-12-15, "Name the standard there too": the footer's heading reads "This edition of the standard" on the
# sheet's page and on the binding profile's (his letter of 2026-12-08, "Name the standard there"), and on no other; the authority
# line names the standard's text on the sheet's page alone
def footer_names_ok(doc, kind):
    heading = doc.count('</span>This edition of the standard</h2>')
    authority = doc.count("The sealed files are the authority for the standard's text:")
    return (heading, authority) == {"sheet": (1, 1), "profile": (1, 0)}.get(kind, (0, 0))
# his letter of 2026-12-15, "From Part 5": one row in Part 5's record list, after "This section as sealed", links the sheet; no
# other page links it, and the sitemap lists it
SHEET_ROW = f'<dt>Score sheet</dt><dd><a href="{SHEET_PATH}">Score Sheet Ω</a></dd>\n'
class _Hrefs(html.parser.HTMLParser):
    """Every href of an <a> or <area> start tag, as the HTML parser reads it (entities decoded, any quotes, > inside a value)."""
    def __init__(self):
        super().__init__(convert_charrefs=True); self.refs = []
    def handle_starttag(self, tag, attrs):
        if tag in ("a", "area"): self.refs += [v for k, v in attrs if k == "href" and v is not None]
    handle_startendtag = handle_starttag
def sheet_links(doc, page_url):
    """How many links on a page go to the score sheet: each <a> or <area> href, resolved against the page's own address, with its
    percent escapes decoded and its query and fragment dropped, that lands on this site (on port 443, 80 or none) at /score-sheet,
    /score-sheet/ or /score-sheet/index.html, dot segments resolved. A link to a place on the same page (an href that starts with #)
    goes to no other page and is not counted."""
    p = _Hrefs(); p.feed(doc); p.close()
    n = 0
    for ref in p.refs:
        ref = ref.strip()
        if ref.startswith("#"): continue
        u = urllib.parse.urlsplit(urllib.parse.urljoin(page_url, ref))
        try: port = u.port
        except ValueError: continue
        path = urllib.parse.unquote(u.path)
        if (u.scheme in ("http", "https") and (u.hostname or "") in (SITE_HOST, "www." + SITE_HOST) and port in (None, 80, 443)
                and urllib.parse.urlsplit(urllib.parse.urljoin(SITE + "/", path)).path in (SHEET_PATH.rstrip("/"), SHEET_PATH, SHEET_PATH + "index.html")):
            n += 1
    return n
# the faces his file asks Google for that site.css does not declare, declared in the sheet's stylesheet alone: EB Garamond 400 and
# 600 from the site's own files, and, by his letter of 2026-12-15 "Add the three faces", Inter 500 and 700 and IBM Plex Mono 600, from
# the packages the site's faces of those families came from, @fontsource/inter 5.2.5 and @fontsource/ibm-plex-mono 5.2.5, whose
# files of the site's faces equal the site's byte for byte; his file asks for no IBM Plex Mono 700, so mono text set at 700 uses 600
SHEET_FONTS = ('@font-face{font-family:"EB Garamond";font-style:normal;font-weight:400;font-display:swap;src:url(fonts/eb-garamond-latin-400-normal.woff2) format("woff2")}\n'
               '@font-face{font-family:"EB Garamond";font-style:normal;font-weight:600;font-display:swap;src:url(fonts/eb-garamond-latin-600-normal.woff2) format("woff2")}\n'
               '@font-face{font-family:"Inter";font-style:normal;font-weight:500;font-display:swap;src:url(fonts/inter-latin-500-normal.woff2) format("woff2")}\n'
               '@font-face{font-family:"Inter";font-style:normal;font-weight:700;font-display:swap;src:url(fonts/inter-latin-700-normal.woff2) format("woff2")}\n'
               '@font-face{font-family:"IBM Plex Mono";font-style:normal;font-weight:600;font-display:swap;src:url(fonts/ibm-plex-mono-latin-600-normal.woff2) format("woff2")}\n')

def split_selectors(s):
    """A selector list split at its top-level commas (a comma inside parentheses or brackets stays)."""
    out, depth, cur = [], 0, ""
    for ch in s:
        if ch in "([": depth += 1
        elif ch in ")]": depth -= 1
        if ch == "," and depth == 0: out.append(cur.strip()); cur = ""
        else: cur += ch
    return out + [cur.strip()] if cur.strip() else out

def scope_selector(s):
    """One selector of the sheet's stylesheet, scoped to main.sheet: :root and body become main.sheet, a selector that starts with
    body keeps body and puts main.sheet after it, * also matches main.sheet as it matched the document's body. html stays html, so
    its rule (text size and smooth scrolling) holds for the whole of that page, the site's header and footer included."""
    if s in (":root", "body"): return ["main.sheet"]
    if s == "html": return ["html"]
    if s == "*": return ["main.sheet", "main.sheet *"]
    m = re.match(r"body((?:[.:#\[][^\s>+~]*)?)(\s*[>+~]?\s*)(.*)$", s)
    if m and m.group(3): return [f"body{m.group(1)} main.sheet {m.group(3)}"]
    if m: return [f"body{m.group(1)} main.sheet"] if m.group(1) else ["main.sheet"]
    return [f"main.sheet {s}"]

def scope_css(css):
    """The sheet's stylesheet with every rule but the html rule scoped to main.sheet, so that the site's header and footer keep their
    own look on that page; @media blocks are scoped inside, @page stays as it is. The stylesheet is plain: rules, comments, @media,
    @page."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out, i = [], 0
    def rules(block):
        res, j = [], 0
        while True:
            k = block.find("{", j)
            if k < 0:
                if block[j:].strip(): die(f"the sheet's stylesheet has text outside a rule: {block[j:].strip()[:60]}")
                return res
            sel = block[j:k].strip(); end = block.find("}", k)
            if "{" in block[k + 1:end]: die(f"the sheet's stylesheet nests a block inside {sel[:60]}")
            scoped = [x for s_ in split_selectors(sel) for x in scope_selector(s_)]
            res.append(",".join(scoped) + "{" + block[k + 1:end].strip() + "}")
            j = end + 1
    while i < len(css):
        k = css.find("{", i)
        if k < 0:
            if css[i:].strip(): die(f"the sheet's stylesheet has text outside a rule: {css[i:].strip()[:60]}")
            break
        head = css[i:k].strip()
        if head.startswith("@media"):
            depth, j = 1, k + 1
            while depth:
                depth += {"{": 1, "}": -1}.get(css[j], 0); j += 1
            out.append(head + "{" + "\n".join(rules(css[k + 1:j - 1])) + "}")
            i = j
        elif head.startswith("@page"):
            end = css.find("}", k); out.append(head + "{" + css[k + 1:end].strip() + "}"); i = end + 1
        elif head.startswith("@"):
            die(f"the sheet's stylesheet has an at-rule the cut does not know: {head[:40]}")
        else:
            end = css.find("}", k)
            out += rules(css[i:end + 1]); i = end + 1
    return "\n".join(out) + "\n"

def cut_sheet(src, head_lines, edits):
    """His file cut into the page's markup, its stylesheet and its script, with the changes from SHEET_DATA applied. Every other change the cut
    makes is listed here: the head's five lines are left out (the page has the site's head, the site's fonts in place of
    Google's, with five faces declared in the sheet's stylesheet alone: see SHEET_FONTS); his main element becomes a div; each inline style
    attribute, and each style the script sets through its el() helper, becomes a class whose rule ends the stylesheet; the
    stylesheet loses its comments and is scoped to main.sheet,
    opens with a rule that keeps the site's stylesheet out of the sheet, and ends with one that keeps the site's header and footer off the
    paper, so the page prints as his file prints."""
    for old, new in edits:
        if src.count(old) != 1: die(f"a change to the score sheet does not find its text once: {old[:60]}")
        src = src.replace(old, new)
    m = re.fullmatch(r"<!doctype html>\n<html lang=\"en\">\n<head>\n(.*?)\n<style>\n(.*?)\n</style>\n</head>\n<body>\n(.*?)<script>\n(.*?)\n</script>\n</body>\n</html>\n?",
                     src, re.S)
    if not m: die("the score sheet's file is not one head, one style block, one body and one script")
    head, css, body, js = m.groups()
    if head.split("\n") != head_lines: die("the score sheet's head is not the five lines the cut leaves out")
    # the styles his script sets: each { style: "..." } it passes to its el() helper becomes a class whose rule ends the stylesheet
    js_styles = []
    def js_class(mt):
        if mt.group(1) not in js_styles: js_styles.append(mt.group(1))
        return f'{{ class: "inl-js-{js_styles.index(mt.group(1)) + 1}"{mt.group(2)}'
    js = re.sub(r'\{ style: "([^"\\]*)"(,| \})', js_class, js)
    for bad in (r"\binnerHTML\b", r"\bouterHTML\b", r"\binsertAdjacentHTML\b", r"\bdocument\.write", r"\beval\s*\(", r"\bnew\s+Function\b",
                r"\bstyle\s*:", r"[\"'`]style[\"'`]\s*:", r"[{,]\s*[\"'`]?on[a-z]+[\"'`]?\s*:", r"setAttribute\(\s*[\"'`](?:style|on)", r"\.cssText\b",
                r"\bset(?:Timeout|Interval)\(\s*[\"'`]", r"\bDOMParser\b", r"createContextualFragment", r"\b(?:set|parse)HTMLUnsafe\b", r"\bsrcdoc\b",
                r"<script", r"https?://", r"[\"'`]//[A-Za-z0-9]", r"\bfetch\s*\(", r"\bXMLHttpRequest\b", r"\bsendBeacon\b", r"\bWebSocket\b",
                r"\bEventSource\b", r"\bimport\s*\(", r"\b(?:Shared)?Worker\b", r"\bserviceWorker\b", r"\.src\s*=", r"\bnew\s+Image\b",
                r"\bwindow\.open\b", r"\blocation\s*(?:\.\s*(?:href|assign|replace)\b|=)"):
        if re.search(bad, js): die(f"the score sheet's script matches {bad}, one of the calls this check lists: the page's policy refuses it, or it makes a request or names another host")
    if re.search(r"\son[a-z]+=", body) or "javascript:" in body or "<script" in body or "<link" in body or "<img" in body:
        die("the score sheet's markup has an inline handler, a script, a link or an image")
    styles = []
    def to_class(mt):
        tag, before, style, after = mt.groups()
        if style not in styles: styles.append(style)
        c = f"inl-{styles.index(style) + 1}"
        attrs = before + after
        if 'class="' in attrs: attrs = re.sub(r'class="([^"]*)"', lambda x: f'class="{x.group(1)} {c}"', attrs, count=1)
        else: attrs += f' class="{c}"'
        return f"<{tag}{attrs}>"
    body = re.sub(r'<([a-z][a-z0-9]*)\b([^>]*?)\sstyle="([^"]*)"([^>]*)>', to_class, body)
    # his own <main> (the workspace's score column) becomes a div, so the site's main is the page's one main landmark and his
    # masthead stays inside it; neither his stylesheet nor his script selects main
    if body.count("<main>") != 1 or body.count("</main>") != 1 or re.search(r"<main\s", body): die("the score sheet's markup does not have its one plain <main>")
    body = body.replace("<main>", "<div>").replace("</main>", "</div>")
    if re.search(r'\sstyle="', body): die("the score sheet's markup keeps an inline style")
    isolate = "main.sheet,main.sheet *{all:revert}\n"
    # on paper the page prints as his file prints: the site's header and footer stay on the screen
    paper = "@media print{header.site,#site-footer{display:none}}\n"
    inline = "".join(f"main.sheet .inl-{i + 1}{{{s_}}}\n" for i, s_ in enumerate(styles))
    inline += "".join(f"main.sheet .inl-js-{i + 1}.inl-js-{i + 1}{{{s_}}}\n" for i, s_ in enumerate(js_styles))
    return body.rstrip("\n"), SHEET_FONTS + isolate + scope_css(css) + inline + paper, js + "\n", len(styles)

# ------------------------------------------------------------------ build
def main():
    global CONFLICT_TEXT, ONE_AUTHOR, SITE_NAME, HERO_SCRIPT, CSS_LINK, OG, SHEET_HEAD
    ap = argparse.ArgumentParser()
    ap.add_argument("--venue", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args()
    here = Path(__file__).resolve().parent
    # the rule's own cases (DR-5), on both sides, on a sample worded as the description is. Pass: the sample; the sample with the
    # venue's commit in full (forty characters); the sample broken across lines inside "Compared with commit"; a seven-digit number,
    # after "at" or not; a seven-letter word of hex letters. Stop: the venue's commit or the sealed text's changed by one character;
    # either one missing; the two swapped; one later mention of the venue's commit swapped for the sealed text's, after "at" or
    # after "of"; either anchor named twice; a third commit named in seven characters, in eight, in capitals, or after "commits"; the
    # venue's commit in capitals
    v7, s7 = V032_COMMIT[:7], VENUE_COMMIT[:7]
    sample = (f"The venue is https://github.com/AndrewDelaurierWeeks/data-licensing-standard at commit {v7}, the commit the schema "
              f"page's footer names. Compared with commit {s7}, a checkout at {v7} holds those files unchanged. Of these, commit {v7} "
              f"itself adds validator 0.3.2.")
    one_off = lambda c: c[:6] + ("0" if c[6] != "0" else "1")
    pin_cases = [(sample, True), (sample.replace(f"at commit {v7}", f"at commit {V032_COMMIT}"), True),
                 (sample.replace("Compared with commit", "Compared with\ncommit"), True), (sample + " It lists 1000000 rows.", True),
                 (sample + " It holds at 1000000 bytes.", True), (sample + " The word defaced.", True),
                 (sample.replace(f"a checkout at {v7}", f"a checkout of {s7}"), False), (sample + " After commits e2a2cca and 592e0d4.", False),
                 (sample.replace(f"at commit {v7}", f"at commit {one_off(v7)}"), False),
                 (sample.replace(f"commit {s7}", f"commit {one_off(s7)}"), False),
                 (sample.replace(f"data-licensing-standard at commit {v7}", "data-licensing-standard"), False),
                 (sample.replace(f"Compared with commit {s7}", "Compared with the sealed commit"), False),
                 (sample.replace(v7, "\0").replace(s7, v7).replace("\0", s7), False),
                 (sample.replace(f"a checkout at {v7}", f"a checkout at {s7}"), False),
                 (sample + f" data-licensing-standard at commit {v7}.", False), (sample + f" Compared with commit {s7}.", False),
                 (sample + " Before this, commit e2a2cca.", False), (sample + " Before this, commit e2a2cca7.", False),
                 (sample + " Before this, commit E2A2CCA.", False), (sample.replace(f"at commit {v7}", f"at commit {v7.upper()}"), False)]
    if [pins_ok(d, V032_COMMIT, VENUE_COMMIT) for d, _ in pin_cases] != [want for _, want in pin_cases]:
        die("the description's own cases fail")
    # the license rule's own cases (DR-5), on the sheet's address. None: a footer with its link alone; the standard's own node with
    # a license; rel="licenses". One each: a rel of license in the head, on the footer's link (which also drops the link as worded),
    # in single quotes, in capitals, unquoted, among other tokens; the footer's text line; the rail's CC BY; a license on the page's
    # own node by @id and by url, nested inside it, by a relative @id and by a url without its end slash; a property or itemprop of
    # license; the link missing, reworded, twice, or moved out of the footer; and none for another property
    s_url = f"{SITE}{SHEET_PATH}"
    lk = f'<a href="/{V}/part-7/">License, Part 7</a>'
    ft = lambda inner: f'<footer class="om" id="site-footer">{inner}</footer>'
    ld = lambda node: f'<script type="application/ld+json">{json.dumps({"@graph": [node]})}</script>'
    lic_cases = [(ft(lk), 0), (ld({"@id": "https://x/#standard", "license": "x"}) + ft(lk), 0), ('<link rel="licenses" href="/a/">' + ft(lk), 0),
                 ('<link rel="license" href="/v0.1/part-7/">' + ft(lk), 1), (ft(f'<a rel="license" href="/{V}/part-7/">License, Part 7</a>'), 2),
                 ("<link rel='license' href='/a/'>" + ft(lk), 1), ('<link rel="LICENSE" href="/a/">' + ft(lk), 1), ("<link rel=license href=/a/>" + ft(lk), 1),
                 ('<a rel="noopener license" href="/a/">a</a>' + ft(lk), 1), (ft(lk + "<p>Text: Creative Commons Attribution 4.0 International.</p>"), 1),
                 (ft(lk + "<span>CC BY 4.0 (text)</span>"), 1), (ld({"@id": s_url + "#webpage", "license": "x"}) + ft(lk), 1),
                 (ld({"@type": "WebPage", "url": s_url, "license": "x"}) + ft(lk), 1), (ft(""), 1), (ft(lk.replace("Part 7", "part 7")), 1), (ft(lk + lk), 1),
                 (ld({"@id": s_url + "#webpage", "mainEntity": {"@id": s_url + "#sheet", "license": "x"}}) + ft(lk), 1),
                 (ld({"@graph": [{"@id": "/score-sheet/#webpage", "license": "x"}]}) + ft(lk), 1), (ld({"url": s_url.rstrip("/"), "license": "x"}) + ft(lk), 1),
                 ('<a property="cc:license" href="/a/">a</a>' + ft(lk), 1), ('<a itemprop="license" href="/a/">a</a>' + ft(lk), 1),
                 (lk + ft('<a href="/v0.1/part-7/">Terms</a>'), 1), ('<a property="dc:title" href="/a/">a</a>' + ft(lk), 0)]
    if [len(license_marks(d, s_url)) for d, _ in lic_cases] != [want for _, want in lic_cases]:
        die("the license rule's own cases fail")
    # the footer check on every other page, both sides: the line and both rail marks pass; without any one of the three it stops
    full = ft('<p>Text: <a href="/v0.1/part-7/">Creative Commons Attribution 4.0 International</a>.</p><span>CC BY 4.0 (text)</span><span>MIT (schema)</span>')
    foot_cases = [(full, True), (full.replace("<span>MIT (schema)</span>", ""), False), (full.replace("<span>CC BY 4.0 (text)</span>", ""), False),
                  (re.sub(r"<p>.*?</p>", "", full), False), (ft("<p>Text under Creative Commons Attribution 4.0 International.</p><span>CC BY 4.0 (text)</span><span>MIT (schema)</span>"), True)]
    if [footer_license_lines(d) for d, _ in foot_cases] != [want for _, want in foot_cases]:
        die("the footer check's own cases fail")
    # letter D's rule, both sides: the sheet's page with both passes, with either reverted or doubled stops; the profile's page
    # with the heading passes, with the authority line too stops; another page with neither passes, with either stops
    hd, au = '<h2><span class="n">00</span>This edition of the standard</h2>', "<p>The sealed files are the authority for the standard's text: x</p>"
    hd0, au0 = '<h2><span class="n">00</span>This edition</h2>', "<p>The sealed files are the authority for this text: x</p>"
    names_cases = [(hd + au, "sheet", True), (hd0 + au, "sheet", False), (hd + au0, "sheet", False), (hd + hd + au, "sheet", False),
                   (hd + au + au, "sheet", False), (hd + au0, "profile", True), (hd + au, "profile", False), (hd0 + au0, "other", True),
                   (hd + au0, "other", False), (hd0 + au, "other", False)]
    if [footer_names_ok(d, k) for d, k, _ in names_cases] != [w for _, _, w in names_cases]:
        die("letter D's rule's own cases fail")
    # the link rule's own cases (DR-5), counted from Part 4's address: none; the row; the row twice; the sheet's address relative,
    # without its slash, with a fragment, with a query, as index.html, in full, in full without its slash, on www, in single quotes,
    # unquoted, entity-encoded, in an <area>; and six that are not: the site's own stylesheet in a <link>, another host,
    # /score-sheets/, a page below the sheet, Part 5, a place on the same page and another port; and five more that are: a percent
    # escape, port 443, a > inside another attribute, a scheme-relative address and a dot segment. On the sheet's own page, a place
    # on it is not counted and "./" is
    p4 = f"{SITE}/{V}/part-4/"
    link_cases = [("", 0), (SHEET_ROW, 1), (SHEET_ROW * 2, 2), ('<a href="../../score-sheet/">s</a>', 1), ('<a href="/score-sheet">s</a>', 1),
                  ('<a class="x" href="/score-sheet/#t">s</a>', 1), ('<a href="/score-sheet/?q=1">s</a>', 1), ('<a href="/score-sheet/index.html">s</a>', 1),
                  (f'<a href="{SITE}/score-sheet/">s</a>', 1), (f'<a href="{SITE}/score-sheet">s</a>', 1), ('<a href="https://www.datalicensingstandard.org/score-sheet/">s</a>', 1),
                  ("<a href='/score-sheet/'>s</a>", 1), ("<a href=/score-sheet/>s</a>", 1), ('<a href="&#47;score-sheet&#47;">s</a>', 1),
                  ('<area href="/score-sheet/">', 1), ('<link rel="stylesheet" href="/assets/score-sheet.0000000000.css">', 0),
                  ('<a href="https://example.org/score-sheet/">s</a>', 0), ('<a href="/score-sheets/">s</a>', 0), ('<a href="/score-sheet/x/">s</a>', 0),
                  (f'<a href="/{V}/part-5/">s</a>', 0), ('<a href="#main">s</a>', 0), ('<a href="/score%2Dsheet/">s</a>', 1),
                  ('<a href="https://datalicensingstandard.org:443/score-sheet/">s</a>', 1), ('<a title="a>b" href="/score-sheet/">s</a>', 1),
                  ('<a href="//datalicensingstandard.org/score-sheet/">s</a>', 1), ('<a href="/v0.1/../score-sheet/">s</a>', 1),
                  ('<a href="https://datalicensingstandard.org:8443/score-sheet/">s</a>', 0)]
    if ([sheet_links(d, p4) for d, _ in link_cases] != [want for _, want in link_cases]
            or sheet_links('<a href="#main">s</a><a href="./">s</a>', f"{SITE}{SHEET_PATH}") != 1):
        die("the link rule's own cases fail")
    if not pins_ok(__doc__, V032_COMMIT, VENUE_COMMIT):
        d_venue, d_sealed, d_words = described(__doc__)
        die(f"the description at the top of build/build.py names venue commit {', '.join(d_venue) or 'none'} and sealed commit "
            f"{', '.join(d_sealed) or 'none'} (commits named: {', '.join(sorted(d_words)) or 'none'}), where the pins are {v7} (V032_COMMIT) "
            f"and {s7} (VENUE_COMMIT): change the description or the pins so that they agree")
    try: ver = subprocess.run(["openssl", "version"], capture_output=True)    # before anything is written
    except OSError as x: no_openssl(x)
    if ver.returncode: die(f"openssl could not start (\"openssl version\" exits {ver.returncode}). {NO_OPENSSL}")
    out = a.out
    if out.exists(): shutil.rmtree(out)
    out.mkdir(parents=True)

    # 1. the sealed files, byte for byte
    for name, want in SEALED.items():
        b = (a.venue / name).read_bytes()
        if want and sha(b) != want: die(f"{name} has SHA-256 {sha(b)}, not the sealed {want}")
        (out / name).write_bytes(b)
    sums = (out / "TDLS-AI-v0.1.sha256").read_text()
    for name in ("TDLS-AI-v0.1.pdf", "TDLS-AI-v0.1.md"):
        if f"{SEALED[name]}  {name}" not in sums: die(f"the .sha256 file does not list {name} with its sealed value")
    (out / SCHEMA_DIR).mkdir(parents=True)
    for name, want in SCHEMA_FILES.items():
        if not (a.venue / "schema" / name).is_file(): die(f"the venue checkout has no schema/{name}; build from venue commit {V032_COMMIT[:7]} or later")
        b = (a.venue / "schema" / name).read_bytes()
        if want and sha(b) != want: die(f"schema/{name} has SHA-256 {sha(b)}, not {want}")
        (out / SCHEMA_DIR / name).write_bytes(b)
    sid_in_schema = json.loads((out / SCHEMA_DIR / "tdls-ai-vendor-declaration.schema.json").read_text())["$id"]
    if sid_in_schema != SCHEMA_ID: die(f"the schema's $id is {sid_in_schema}, not {SCHEMA_ID}")
    # the binding profile, its list and its token, byte for byte; every line of the list must name a file served here with that SHA-256
    for name, want in BP_SEALED.items():
        b = (a.venue / name).read_bytes()
        if sha(b) != want: die(f"{name} has SHA-256 {sha(b)}, not the sealed {want}")
        (out / name).write_bytes(b)
    bp_list = [re.fullmatch(r"([0-9a-f]{64})  (\S+)", l) for l in (out / f"{BP}.sha256").read_text().splitlines()]
    if not all(bp_list): die(f"{BP}.sha256 has a line not in sha256sum's form")
    bp_list = [(m.group(2), m.group(1)) for m in bp_list]
    if [n for n, _ in bp_list] != [f"{BP}.md"] + [f"schema/{n}" for n in BP_SCHEMA]: die(f"{BP}.sha256 does not list the nine expected files in order")
    served = lambda n: out / SCHEMA_DIR / n.removeprefix("schema/") if n.startswith("schema/") else out / n
    for n, hx in bp_list:
        if sha(served(n).read_bytes()) != hx: die(f"{n} served here does not have the SHA-256 the profile's list gives")
    BP_SUMS = dict(bp_list)
    # the buyer gate's list and its token, byte for byte; the list names the program served here, with the SHA-256 it has here,
    # and 254 files under schema/gate-vectors/, which stay at the venue
    for name, want in GATE_SEALED.items():
        b = (a.venue / name).read_bytes()
        if sha(b) != want: die(f"{name} has SHA-256 {sha(b)}; the build expects {want}")
        (out / name).write_bytes(b)
    gate_list = [re.fullmatch(r"([0-9a-f]{64})  (\S+)", l) for l in (out / f"{GATE}.sha256").read_text().splitlines()]
    if not all(gate_list): die(f"{GATE}.sha256 has a line not in sha256sum's form")
    GATE_SUMS = {m.group(2): m.group(1) for m in gate_list}
    if (len(gate_list), len(GATE_SUMS), sum(n.startswith("schema/gate-vectors/") for n in GATE_SUMS)) != (255, 255, 254) or "schema/tdls-gate.py" not in GATE_SUMS:
        die(f"{GATE}.sha256 does not name schema/tdls-gate.py and 254 files under schema/gate-vectors/")
    if not GATE_SUMS["schema/tdls-gate.py"] == SCHEMA_FILES["tdls-gate.py"] == sha((out / SCHEMA_DIR / "tdls-gate.py").read_bytes()):
        die("schema/tdls-gate.py served here does not have the SHA-256 the gate's list gives")
    # validator 0.3.2's list and its token, byte for byte; the list names the one file it seals, with the SHA-256 it has here; the
    # token is checked with openssl against the root the venue keeps for the gate, at the token's own time
    for name, want in V032_SEALED.items():
        b = (a.venue / name).read_bytes()
        if sha(b) != want: die(f"{name} has SHA-256 {sha(b)}; the build expects {want}")
        (out / name).write_bytes(b)
    if (out / f"{V032}.sha256").read_text() != f'{SCHEMA_FILES["validate-0.3.2.py"]}  schema/validate-0.3.2.py\n':
        die(f"{V032}.sha256 is not one line naming schema/validate-0.3.2.py with the SHA-256 served here")
    try:
        v032_time = re.search(r"(?m)^Time stamp: (.+)$", subprocess.run(["openssl", "ts", "-reply", "-in", str(out / f"{V032}.sha256.tsr"), "-text"],
                              capture_output=True, text=True).stdout)
    except OSError as x: no_openssl(x)
    if not v032_time: die(f"openssl gives no time for {V032}.sha256.tsr")
    v032_at = int(datetime.datetime.strptime(re.sub(r"\s+", " ", v032_time.group(1).strip()), "%b %d %H:%M:%S %Y %Z").replace(tzinfo=datetime.timezone.utc).timestamp())
    try:
        v032_ok = subprocess.run(["openssl", "ts", "-verify", "-data", str(out / f"{V032}.sha256"), "-in", str(out / f"{V032}.sha256.tsr"),
                                  "-CAfile", str(a.venue / "schema/gate-vectors/roots/digicert-trusted-root-g4.pem"), "-attime", str(v032_at)],
                                 capture_output=True, text=True)
    except OSError as x: no_openssl(x)
    if v032_ok.returncode or "Verification: OK" not in v032_ok.stdout: die(f"openssl does not verify {V032}.sha256.tsr against the list")
    # the venue README's words for these files and for verifying the profile's seal, used as written (checked here)
    readme = (a.venue / "README.md").read_text()
    # the reader's own cases (DR-5), each on both sides of its boundary: a heading found once, missing, twice and three times; the
    # last section, with and without a final line break; a "## " line inside a fence of backticks or of tildes, and the line after
    # the fence closes; a run of two, which opens no fence; a closing run longer, and one shorter, than the opening run; a closing
    # run of the other character; opening and closing runs indented 3 spaces (a fence) and 4 (none); a closing run followed by
    # spaces or a tab (it closes), by text or by a no-break space (it does not); an unclosed fence, which runs to the end; a
    # backtick info string holding a backtick (no fence) and a tilde one (a fence); a fence opened after "-", "*", "+", "1.", "1)"
    # or ">", indented up to 3 spaces, which stops the build with its line number, and the lines that open no fence after a marker:
    # 4 spaces of indent, no space after the marker, or inline code; a line separator inside a line; "### " and "##" with no space
    reader_cases = [
        ("## A\nx\n## B\ny\n", "A", "## A\nx"),
        ("## A\nx\n", "A", "## A\nx\n"),
        ("## A\nx", "A", "## A\nx"),
        ("## A\n", "Z", "missing"),
        ("## A\nx\n## A\ny\n", "A", "repeated"),
        ("## A\n## B\n## A\n## A\n", "A", "repeated"),
        ("## A\n```\n## A\n```\n", "A", "## A\n```\n## A\n```\n"),
        ("## A\n```\n## B\n```\n## C\n", "A", "## A\n```\n## B\n```"),
        ("## A\n```\n## B\n```\n## C\n", "B", "missing"),
        ("## A\n```\n## B\n", "A", "## A\n```\n## B\n"),
        ("## A\n``\n## B\n", "A", "## A\n``"),
        ("## A\n```\n## B\n`````\n## C\n", "A", "## A\n```\n## B\n`````"),
        ("## A\n````\n```\n## B\n````\n## C\n", "A", "## A\n````\n```\n## B\n````"),
        ("## A\n~~~\n```\n## B\n~~~\n## C\n", "A", "## A\n~~~\n```\n## B\n~~~"),
        ("## A\n   ```\n## B\n   ```\n## C\n", "A", "## A\n   ```\n## B\n   ```"),
        ("## A\n    ```\n## B\n", "A", "## A\n    ```"),
        ("## A\n```\n## B\n    ```\n## C\n```\n## D\n", "A", "## A\n```\n## B\n    ```\n## C\n```"),
        ("## A\n```\n## B\n```  \n## C\n", "A", "## A\n```\n## B\n```  "),
        ("## A\n```\n## B\n``` x\n## C\n```\n## D\n", "A", "## A\n```\n## B\n``` x\n## C\n```"),
        ("## A\n``` x`y\n## B\n", "A", "## A\n``` x`y"),
        ("## A\n~~~ x`y\n## B\n~~~\n## C\n", "A", "## A\n~~~ x`y\n## B\n~~~"),
        ("## A\n- ```\n  x\n  ```\n## B\n", "A", "marker:2"),
        ("## A\n> ```\n## B\n", "A", "marker:2"),
        ("## A\nsee\u2028## X\n## B\n", "A", "## A\nsee\u2028## X"),
        ("## A\n### A1\n##B\n## C\n", "A", "## A\n### A1\n##B"),
        ("## A\n```\n## B\n```\u00a0\n## C\n", "A", "## A\n```\n## B\n```\u00a0\n## C\n"),
        ("## A\n```\n## B\n```\t\n## C\n", "A", "## A\n```\n## B\n```\t"),
        ("## A\n   - ```\n## B\n", "A", "marker:2"),
        ("## A\n    - ```\n## B\n", "A", "## A\n    - ```"),
        ("## A\nx\n1. ```\n", "A", "marker:3"),
        ("## A\n1) ```\n", "A", "marker:2"),
        ("## A\n* ```\n", "A", "marker:2"),
        ("## A\n+ ```\n", "A", "marker:2"),
        ("## A\n- ~~~\n", "A", "marker:2"),
        ("## A\n>```\n## B\n", "A", "marker:2"),
        ("## A\n-\t```\n", "A", "marker:2"),
        ("## A\n-```x\n## B\n", "A", "## A\n-```x"),
        ("## A\n- ```js``` inline\n## B\n", "A", "## A\n- ```js``` inline"),
    ]
    def reader_kind(r, t_):
        s, why = readme_section(r, t_)
        return s if why is None else "missing" if "has no heading" in why else "repeated" if "times outside" in why else \
            "marker:" + re.search(r"on line (\d+)", why).group(1) if "marker" in why else why
    if [reader_kind(r, t_) for r, t_, _ in reader_cases] != [want for *_, want in reader_cases]:
        die("the README reader's own cases fail")
    def from_venue_readme(title):
        s, why = readme_section(readme, title)
        if why: die(why)
        return s
    bp_readme = from_venue_readme("The binding profile")
    bp_what = {}
    for m in re.finditer(r"(?m)^\| (`[^|]+`) \| ([^|]+) \|$", bp_readme):
        for n in re.findall(r"`([^`]+)`", m.group(1)): bp_what[n] = m.group(2).strip()
    if set(bp_what) != {f"{BP}.md", f"{BP}.sha256", f"{BP}.sha256.tsr"} | {f"schema/{n}" for n in BP_SCHEMA}: die("the README's table for the binding profile names other files")
    def from_bp(md, s):
        if s not in md: die(f"the binding profile does not carry: {s[:60]}")
        return s
    def from_readme(s):
        if s not in bp_readme: die(f"the README's section on the binding profile does not carry: {s[:60]}")
        return s
    # the README's section on the buyer gate, a slice of its own: its table's rows and its words, used as written (checked here)
    gate_readme = from_venue_readme("The buyer gate")
    gate_what = {m.group(1): m.group(2).strip() for m in re.finditer(r"(?m)^\| `([^`|]+)` \| (.+) \|$", gate_readme)}
    gate_rows = {
        f"{GATE}.sha256":       "The SHA-256 of `schema/tdls-gate.py` and of each file in `schema/gate-vectors/`",
        f"{GATE}.sha256.tsr":   "The RFC 3161 time-stamp token over the SHA-256 of that list",
        "schema/tdls-gate.py":  "The buyer gate, version 0.1.0",
        "schema/gate-vectors/": "The test cases: tokens, root certificates, declarations, license reading files and a hash manifest, with `vectors.json`, which lists each case and the answer expected",
    }
    if list(gate_what.items()) != list(gate_rows.items()): die("the README's table for the buyer gate differs from the four rows written here")
    def from_gate(s):
        if s not in gate_readme: die(f"the README's section on the buyer gate does not carry: {s[:60]}")
        return s
    # 2 (lettered 2026-12-07): the README's section "License", from its heading to the next: its heading, and its one
    # sentence on the buyer gate's files, used as written where it opens a paragraph of that section (checked here)
    lic_readme = from_venue_readme("License")
    lic_heading = lic_readme.split("\n", 1)[0].removeprefix("## ")
    gate_license = "The buyer gate's files under `schema/` are under the same MIT License, which covers the author's own work in them."
    if "<!--" in lic_readme or not re.search(r"\n\n" + re.escape(gate_license) + r"(?= |\n)", lic_readme): die(f"the README's section \"License\" does not open a paragraph with: {gate_license[:60]}")
    # his letters of 2026-12-10 and 2026-12-11: the README's section on validator 0.3.2, whole and in its order, its table of files
    # with a SHA-256 column, one sentence of the site's own (class "venue-clone", approved 2026-12-11), and, by "With its license
    # sentence", the README's heading "License" with its one sentence on the file
    v032_readme = from_venue_readme("The validator, version 0.3.2")
    v032_rows = {
        f"{V032}.sha256":           "The SHA-256 of `schema/validate-0.3.2.py`",
        f"{V032}.sha256.tsr":       "The RFC 3161 time-stamp token over the SHA-256 of that list",
        "schema/validate-0.3.2.py": "The validator, version 0.3.2",
    }
    v032_what = {m.group(1): m.group(2).strip() for m in re.finditer(r"(?m)^\| `([^`|]+)` \| (.+) \|$", v032_readme)}
    if list(v032_what.items()) != list(v032_rows.items()): die("the README's table for validator 0.3.2 differs from the three rows written here")
    v032_license = "`schema/validate-0.3.2.py` is under the same MIT License, which covers the author's own work in it."
    if not re.search(r"\n\n" + re.escape(v032_license) + r"(?= |\n)", lic_readme): die(f"the README's section \"License\" does not open a paragraph with: {v032_license[:60]}")

    md_bytes = (out / SRC).read_bytes(); h = sha(md_bytes)
    md = md_bytes.decode("utf-8")
    fm, fm_text, secs = sections(md)
    part0 = next(t for i, *_, t in secs if i == "part-0")
    conflict = re.search(r"(?m)^\*\*Conflict disclosure\.\*\* .+$", part0).group(0)
    CONFLICT_TEXT = conflict.replace("**", "")
    one_author = re.search(r"(?m)^This document is one author's work\. .+$", part0)
    if not one_author: die("Part 0 has no sentence on whose work this is")
    ONE_AUTHOR = one_author.group(0)
    SITE_NAME = (fm["title_display"], f"{fm['short_name']} {V}")
    # the footer's values, each read from its file (his letters of 2026-12-08)
    titles = {i: t for i, k, n, t, _ in secs}
    if "questionnaire" not in titles["part-4"].lower() or "scoring" not in titles["part-5"].lower(): die("Part 4 is not the questionnaire or Part 5 is not the scoring sheet")
    qnums = [int(n) for n in re.findall(r"(?m)^\| (\d+) \|", next(t for i, *_, t in secs if i == "part-4"))]
    if qnums != list(range(1, len(qnums) + 1)): die("Part 4's questions are not numbered 1 to n")
    pdf_d, pdf_t, pdf_tsa = token(out / "TDLS-AI-v0.1.tsr")
    src_d, src_t, src_tsa = token(out / "TDLS-AI-v0.1.md.tsr")
    if not pdf_d == src_d == fm["date"] or pdf_tsa != src_tsa: die("the two tokens differ in date or signer, or their date is not the front matter's")
    xw_name = max((n for n in SCHEMA_FILES if re.fullmatch(r"crosswalk-\d+\.\d+\.\d+\.json", n)), key=lambda n: tuple(map(int, n[10:-5].split("."))))
    xw = json.loads((out / SCHEMA_DIR / xw_name).read_text())
    if xw["crosswalk_version"] != xw_name[10:-5]: die(f"{xw_name} names another version inside")
    if not xw["direction"].startswith("outside field into Annex A"): die("the crosswalk does not map from the outside field into Annex A")
    cro = [s for s in xw["specifications"] if s["publisher"].startswith("MLCommons") and s["title"].startswith("Croissant")]
    if len(cro) != 1: die("the crosswalk does not name MLCommons Croissant once")
    bp_ver = re.search(r"(?m)^Version (\d+\.\d+) \(v(\d+\.\d+)\), ", (out / f"{BP}.md").read_text())
    if not bp_ver or bp_ver.group(1) != bp_ver.group(2) or f"/v{bp_ver.group(1)}/" not in BP_PATH: die("the profile's version line does not match its address")
    try:
        p3_early = subprocess.run(["pdftotext", "-raw", "-f", "3", "-l", "3", str(a.venue / "TDLS-AI-v0.1.pdf"), "-"], capture_output=True, check=True).stdout.decode("utf-8")
    except (OSError, subprocess.CalledProcessError): die("pdftotext (poppler) is needed to read page 3 of the sealed PDF")
    if " ".join(NEXT_TXT.split()) not in " ".join(p3_early.split()): die("page 3 of the sealed PDF does not carry the next assessment as the build has it")
    nxt = re.fullmatch(r"The (first quarterly assessment of training-data diligence) is published by (\d{4}-\d\d-\d\d);.*", NEXT_TXT)
    if not nxt: die("the next assessment's sentence is not in the expected form")
    # the stop's cases (DR-5): two days on each side of the date and the date itself
    d0 = datetime.date.fromisoformat(nxt.group(2))
    if [assessment_open(d0 + datetime.timedelta(days=k), d0) for k in (-2, -1, 0, 1, 2)] != [True, True, True, False, False]:
        die("the build stop's own cases fail")
    today = datetime.datetime.now(datetime.timezone.utc).date()
    if not assessment_open(today, datetime.date.fromisoformat(nxt.group(2))):
        die(f"the date in UTC is {today}, after {nxt.group(2)}, the date by which the footer's masthead line and its Next issue row say the "
            "first quarterly assessment is published. The colophon's entry 04 is sealed and stays; give those two footer lines new words, "
            "lettered, from a source of their own in place of NEXT_TXT, then build")
    draft = re.fullmatch(r"Version \d+\.\d+ \((v\d+\.\d+)\), (.+)", fm["version"])
    if not draft or draft.group(1) != V: die("the front matter's version is not in the expected form")
    cc, mit = "Creative Commons Attribution 4.0 International", "MIT License"
    if fm["license"].count(cc) != 1 or fm["license"].count(mit) != 1: die("the front matter's license does not name CC BY 4.0 and MIT once each")
    FOOT.update(short=e(fm["short_name"]), serial=e(fm["serial"]), draft=e(draft.group(2)), date=fm["date"], sealed=pdf_d,
                line=e(fm["subtitle"].rstrip(".")) + ".", title=e(fm["title_display"]), author=e(fm["author"]), sha=h,
                questions=len(qnums), profile=bp_ver.group(1), tsa=e(pdf_tsa), pdf_t=pdf_t, src_t=src_t,
                schema=re.search(r"/schema/(\d+\.\d+\.\d+)/", sid_in_schema).group(1),
                # "Door 2 to 0.3.2" (lettered 2026-12-13): door 2 names the newest sealed validator the schema page serves
                validator=re.search(r'(?m)^TOOL_VERSION = "([0-9.]+)"$', (out / SCHEMA_DIR / "validate-0.3.2.py").read_text()).group(1),
                crosswalk=xw["crosswalk_version"], specs=NUMBER[len(xw["specifications"])],
                croissant=re.fullmatch(r"Version (\d+\.\d+)", cro[0]["stage"]).group(1),
                mb=f'{(out / "TDLS-AI-v0.1.pdf").stat().st_size / 1e6:.1f}',
                next_what=nxt.group(1)[:1].upper() + nxt.group(1)[1:], next=nxt.group(2),
                license=e(fm["license"]), cc=cc, mit=mit)

    # 2. assets
    (out / "assets").mkdir()
    shutil.copytree(here / "assets" / "fonts", out / "assets" / "fonts")
    names = {}
    for n in ("site.css", "hero.js"):                             # content-hashed names: a cached old file can never meet new HTML
        b = (here / "assets" / n).read_bytes(); stem, ext = n.rsplit(".", 1)
        names[n] = f"{stem}.{sha(b)[:10]}.{ext}"
        (out / "assets" / names[n]).write_bytes(b)
    shutil.copytree(here / "assets" / "device", out / "assets" / "device")
    shutil.copytree(here / "assets" / "icons", out / "assets" / "icons")
    shutil.copy(here / "assets" / "icons" / "favicon.ico", out / "favicon.ico")     # the address browsers ask for unprompted
    shutil.copytree(here / "assets" / "security", out / "assets" / "security")
    shutil.copy(here / "assets" / "apple-touch-icon.png", out / "assets" / "apple-touch-icon.png")
    # the preview card under a content-hashed name, so a network that cached the old card fetches the new one
    og = (here / "assets" / "og.png").read_bytes(); og_name = f"og.{sha(og)[:10]}.png"
    (out / "assets" / og_name).write_bytes(og); OG = f"{SITE}/assets/{og_name}"
    (out / "assets" / "og.png").write_bytes(og)                # the old address serves the new card too
    sri = lambda b: "sha384-" + __import__("base64").b64encode(hashlib.sha384(b).digest()).decode()
    CSS_LINK = f'<link rel="stylesheet" href="/assets/{names["site.css"]}" integrity="{sri((out / "assets" / names["site.css"]).read_bytes())}">'
    HERO_SCRIPT = f'<script src="/assets/{names["hero.js"]}" integrity="{sri((out / "assets" / names["hero.js"]).read_bytes())}" defer></script>'
    for k in KEYWORDS:
        if k.lower() not in md.lower(): die(f"the keyword {k!r} is not in the sealed text")
    (out / "assets" / "mark.svg").write_text(mark_svg(h))

    # 3. the section pages and their Markdown copies
    order = [s[0] for s in secs]
    want_order = [f"part-{i}" for i in range(4)] + [f"r{i}" for i in range(1, 13)] + \
                 [f"part-{i}" for i in range(4, 8)] + ["annex-a", "annex-b", "annex-c"]
    if order != want_order: die("unexpected section order: " + ", ".join(order))
    toc = []
    for k, (sid, kind, num, t, text) in enumerate(secs):
        (out / V / sid).mkdir(parents=True)
        (out / V / f"{sid}.md").write_bytes(text.encode("utf-8"))
        shift = -2 if kind == "R" else -1
        frag = pandoc(text, "html5", shift)
        frag = re.sub(r'(<col)\s+style="[^"]*"', r"\1", frag)       # column widths the stylesheet overrides; no inline style
        frag = heading_ids(frag, sid)
        frag = dress_tables(frag, sid)
        frag = link_refs(frag, sid)
        frag = dress_guidance(frag)
        if sid == "part-0": frag = anchor_disclosure(frag)
        if sid == "part-5": frag = instrument(frag)
        if kind == "R": frag = requirement_layout(frag, num)
        if sid == "part-4": part4_frag = frag
        prev = secs[k - 1] if k else None
        nxt = secs[k + 1] if k + 1 < len(secs) else None
        pn = '<nav class="pn" aria-label="Sections">'
        if prev: pn += f'<a class="prev" href="/{V}/{prev[0]}/">Previous: {e(nav_title(prev[1], prev[2], prev[3]))}</a>'
        if nxt: pn += f'<a class="next" href="/{V}/{nxt[0]}/">Next: {e(nav_title(nxt[1], nxt[2], nxt[3]))}</a>'
        pn += "</nav>"
        addr = f"{SITE}/{V}/{sid}/"
        body = f"""<p class="kicker">{kick(cite(kind, num))}</p>
<div class="sealed" data-section="{sid}" data-source-sha256="{h}">
{frag}</div>
<dl class="record">
<dt>Cite as</dt><dd>{e(cite(kind, num))}</dd>
<dt>Address</dt><dd><a href="{addr}">{addr}</a></dd>
<dt>Links</dt><dd>The links on requirement, Part, Annex and question numbers are added by this site; the words of the sealed text are unchanged.</dd>
<dt>This section as sealed</dt><dd><a href="/{V}/{sid}.md">/{V}/{sid}.md</a>, its bytes in the sealed source <a href="/{SRC}">{SRC}</a>, SHA-256 <span class="hash">{h}</span></dd>
{SHEET_ROW if sid == "part-5" else ""}</dl>
{pn}"""
        title = f"{nav_title(kind, num, t)} · {fm['short_name']} {V}"
        lead = first_sentence(text)
        if sid == "annex-c": lead = "The terms it defines: " + ", ".join(n for n, _ in glossary(text)) + "."
        desc = f"{cite(kind, num)}: {t}." + (f" {lead}" if lead else " The Data Licensing Standard for AI, version 0.1, sealed 2026-11-24.")
        sec = {"@type": "CreativeWork", "@id": addr + "#section", "name": nav_title(kind, num, t), "alternateName": cite(kind, num),
               "url": addr, "position": k + 1, "isPartOf": {"@id": STD_ID}, "author": {"@id": PERSON_ID}, "license": PART7, "inLanguage": "en",
               "encoding": {"@type": "MediaObject", "contentUrl": f"{SITE}/{V}/{sid}.md", "encodingFormat": "text/markdown", "sha256": sha(text.encode("utf-8"))}}
        graph = ld_page(addr, title, desc, about=addr + "#section", crumbs=[("Home", SITE + "/"), ("Contents", f"{SITE}/{V}/"), (nav_title(kind, num, t), addr)])
        graph += [sec, ld_standard(fm), ld_person(fm)]
        if sid == "annex-c":
            terms = glossary(text)
            if len(terms) < 10: die("Annex C's glossary was not read")
            graph.append({"@type": "DefinedTermSet", "@id": addr + "#glossary", "name": f"{cite(kind, num)}: {t}", "url": addr,
                          "hasDefinedTerm": [{"@type": "DefinedTerm", "name": n, "description": d, "inDefinedTermSet": {"@id": addr + "#glossary"}} for n, d in terms]})
        (out / V / sid / "index.html").write_text(page(title=title, desc=desc, path=f"/{V}/{sid}/", body=body,
                                                        current=f"/{V}/{sid}/" if sid in ("part-4", "part-5") else None,
                                                        wide=sid in ("part-4", "part-5", "annex-a"), req=kind == "R", fm=fm, ld=graph, md=f"/{V}/{sid}.md"))
        toc.append((sid, kind, num, t))

    # 4. the word check: every page's sealed block against its section
    for sid, kind, num, t, text in secs:
        page_html = (out / V / sid / "index.html").read_text()
        blk = re.search(r'<div class="sealed"[^>]*>(.*)</div>\s*<dl class="record">', page_html, re.S).group(1)
        got = words(re.sub(r"<[^>]+>", " ", blk))
        plain = re.sub(r"(?m)^\s*(?:\d\.  |\d\d\. |-   )", "", pandoc(text, "plain"))   # list markers are drawn by the HTML list
        want = words(plain)
        if got != want:
            i = next((n for n, (x, y) in enumerate(zip(got, want)) if x != y), min(len(got), len(want)))
            die(f"{sid}: the page's sealed block differs from the source at word {i}: {got[i:i+6]} against {want[i:i+6]}")
    if b"".join((out / V / f"{s[0]}.md").read_bytes() for s in secs) != md_bytes[len(fm_text.encode()):]:
        die("the Markdown copies do not give back the sealed source")

    # 5. contents, home, schema, verify, 404
    def toc_html():
        rows = []
        for sid, kind, num, t in toc:
            rows.append(f'<li><a href="/{V}/{sid}/"><em>{e(label(kind, num))}</em><span>{e(t)}</span></a></li>')
        return f'<ul class="toc">{"".join(rows)}</ul>'
    version_line = f'{e(fm["version"])} · {e(fm["date"])} · {e(fm["author"])}'
    # the binding profile's title line, as written in the profile
    bp_bytes = (out / f"{BP}.md").read_bytes(); bp_md = bp_bytes.decode("utf-8")
    bp_head = re.match(r"# (TDLS-AI Binding Profile v1\.0)\n\n(Version 1\.0 \(v1\.0\)), (\d{4}-\d\d-\d\d)\. ([^.]+)\. (A companion to The Data Licensing Standard for AI \(TDLS-AI\) v0\.1\.) ", bp_md)
    if not bp_head or bp_head.group(4) != fm["author"]: die("the binding profile's title and first line are not as expected")
    bp_title, bp_date, bp_companion = bp_head.group(1), bp_head.group(3), bp_head.group(5)
    if bp_date != CHANGED: die(f"the binding profile is dated {bp_date}")
    # the one line on the home page and on the contents page that links the profile (lettered 2026-12-04)
    companion = f'<ul class="toc companion"><li><a href="{BP_PATH}"><em>Companion</em><span>{e(bp_title)}</span></a></li></ul>'
    contents = f"""<p class="kicker">{kick(fm["short_name"] + " " + V)} · Contents</p>
<h1>Contents</h1>
<p>Each Part, Requirement and Annex of the sealed text has its own page and a Markdown copy. {e(fm["short_name"])} {V} R8 is at <a href="/{V}/r8/">/{V}/r8/</a>; question 10 of Part 4 is at <a href="/{V}/part-4/#q10">/{V}/part-4/#q10</a>.</p>
{toc_html()}
<p class="note">{version_line}. The whole source: <a href="/{SRC}">{SRC}</a>. The PDF: <a href="/TDLS-AI-v0.1.pdf">TDLS-AI-v0.1.pdf</a>, 83 pages.</p>
{companion}"""
    cdesc = "The Parts, Requirements and Annexes of The Data Licensing Standard for AI, version 0.1, each at its own address."
    (out / V / "index.html").write_text(page(title=f"Contents · {fm['short_name']} {V}", desc=cdesc,
                                             path=f"/{V}/", body=contents, current=f"/{V}/", fm=fm,
                                             ld=ld_page(f"{SITE}/{V}/", f"Contents · {fm['short_name']} {V}", cdesc, typ="CollectionPage", crumbs=[("Home", SITE + "/"), ("Contents", f"{SITE}/{V}/")], modified=CHANGED) + [ld_standard(fm), ld_person(fm)]))

    # the home page: the cover, as a page. The plate and the black band carry the cover's words (the sealed PDF, page 1,
    # checked below), the front matter's fields and Part 4's sealed rows, with the site's links and the switch; the
    # device in motion is assets/hero.js.
    qrows = []
    for n in (1, 18, 23):
        m = re.search(rf'<tr id="q{n}"[^>]*>(.*?)</tr>', part4_frag, re.S)
        if not m: die(f"Part 4 has no row q{n}")
        r = re.sub(rf'(<td data-label="No\.">){n}(</td>)', rf'\g<1><a href="/{V}/part-4/#q{n}">{n}</a>\g<2>', m.group(1), count=1)
        if f"#q{n}" not in r: die(f"Part 4's row q{n} has no number cell")
        qrows.append(f"<tr>{r}</tr>")
    nq = len(re.findall(r'<tr id="q\d+"', part4_frag))
    if nq != 25: die(f"Part 4 has {nq} numbered rows, not 25")
    qhead = re.search(r"<thead>.*?</thead>", part4_frag, re.S).group(0)
    schema_json = json.loads((out / SCHEMA_DIR / "tdls-ai-vendor-declaration.schema.json").read_text())
    req = schema_json["required"]
    excerpt = ('{\n  "$schema": "' + schema_json["$schema"] + '",\n  "$id": "' + SCHEMA_ID + '",\n  "required": ['
               + ", ".join(f'"{x}"' for x in req[:5]) + ",\n    " + ", ".join(f'"{x}"' for x in req[5:11]) + ",\n    "
               + ", ".join(f'"{x}"' for x in req[11:16]) + ",\n    " + ", ".join(f'"{x}"' for x in req[16:]) + "],\n"
               '  "de_identification": { "claimed": true, "tier": "measured", "attacker_assumed": "...", "method": "...",\n'
               '    "measured_on": { "...": "..." }, "residual": "...", "measurement_record_hash": "..." }\n}')
    for k in ("claimed", "tier", "attacker_assumed", "method", "measured_on", "residual", "measurement_record_hash"):
        if k not in schema_json["properties"]["de_identification"]["properties"]: die(f"the cover's excerpt names de_identification.{k}, which the schema lacks")
    try:
        cover = subprocess.run(["pdftotext", "-l", "1", str(a.venue / "TDLS-AI-v0.1.pdf"), "-"], capture_output=True, check=True).stdout.decode("utf-8")
    except (OSError, subprocess.CalledProcessError): die("pdftotext (poppler) is needed to check the cover's words")
    flat = lambda t: " ".join(t.split())
    for w in ["A BUYER'S REQUIREMENT", "OPEN · CC BY 4.0 TEXT · MIT SCHEMA", f"SOURCE SHA-256 {h[:16]}", fm["serial"],
              "EMBED THE DECLARATION; EVERY TOOL THAT READS IT READS THE SAME FIELDS", excerpt,
              "validate: python3 validate.py tdls-ai-vendor-declaration.schema.json example-declaration.json · MIT",
              fm["author"], fm["credentials"], fm["capacity_cover"], f"{V} · {fm['date']} · FIRST ASSESSMENT BY 2027-02-14",
              "REPOSITORY AND SEAL TOKENS AT RELEASE"]:
        if flat(w) not in flat(cover): die(f"the cover does not carry: {w[:60]}")
    home = f"""<section class="plate" data-hero>
<div class="plate-top">
<div><p class="serial">{e(fm["serial"])}</p><p class="srchash">SOURCE SHA-256 {h[:16]}</p></div>
<div class="plate-right">
<div class="switch" role="group" aria-label="What the engraved device does" data-switch hidden><span>DATA</span><button type="button" data-mode="in" aria-pressed="true" title="Blocks stream into the device's sides">IN</button><button type="button" data-mode="out" aria-pressed="false" title="Blocks break off and fly toward the viewer">OUT</button><button type="button" data-mode="dust" aria-pressed="false" title="The engraving turns to dust where the pointer passes">DUST</button><button type="button" data-mode="matrix" aria-pressed="false" title="The whole device as a field of dust" disabled>MATRIX</button></div>
<p class="lic">OPEN · CC BY 4.0 TEXT · MIT SCHEMA</p>
</div>
</div>
<p class="req">A BUYER'S REQUIREMENT</p>
<div class="stage" data-stage role="img" aria-label="The engraved device of the cover, a carved neoclassical anthropomorphic mascaron sculpted in high relief; the device's two sides break into blocks.">
<div class="tilt" data-tilt><img class="fill" data-fallback src="/assets/device/plate.webp" alt="" width="805" height="552" fetchpriority="high" decoding="async"><canvas class="pad" data-dust aria-hidden="true"></canvas></div>
<canvas class="pad" data-matrix aria-hidden="true"></canvas>
<canvas class="wide" data-stream aria-hidden="true"></canvas>
</div>
<h1>{e(fm["title_display"])}</h1>
<p class="sub">{e(fm["subtitle"])}</p>
<p class="scope">{e(fm["scope_line"])}</p>
<p class="meta">{version_line}</p>
<div class="tiers">
<div><b>D</b><span>Declared</span><p>The vendor states it, in the schema's fields, with a named person and a date.</p></div>
<div><b>M</b><span>Measured</span><p>A measurement backs it, made by the vendor or verified by the buyer.</p></div>
<div><b>A</b><span>Attested</span><p>An independent party attests the measurement and signs it.</p></div>
</div>
<p class="note">The tiers as the document defines them, with their conditions: <a href="/{V}/part-3/">Part 3</a>.</p>
<div class="actions">
<a class="btn primary" href="/{V}/">Read the standard</a>
<a class="btn" href="/{V}/part-4/">The vendor questionnaire</a>
<a class="btn" href="/{V}/part-5/">The scoring sheet</a>
<a class="btn pdf" href="/TDLS-AI-v0.1.pdf">The PDF, 83 pages</a>
</div>
</section>
<section class="band" id="declaration">
<p class="action">Attach Part 4 to every request for proposal; keep Part 5 where the buyer's counsel directs.</p>
<p class="lab" id="decl-lab">EMBED THE DECLARATION; EVERY TOOL THAT READS IT READS THE SAME FIELDS</p>
<div class="code" tabindex="0" role="region" aria-labelledby="decl-lab"><pre>{e(excerpt)}</pre></div>
<p class="val"><a href="/schema/">validate: python3 validate.py tdls-ai-vendor-declaration.schema.json example-declaration.json · MIT</a></p>
<hr>
<div class="author">
<span class="mk" aria-hidden="true"></span>
<div class="who"><p class="name"><a href="/colophon/#about-the-author">{e(fm["author"])}</a></p><p class="cred">{e(fm["credentials"])}</p></div>
<div class="cap"><p>{e(fm["capacity_cover"])}</p><p class="ser">{e(fm["serial"])}</p></div>
</div>
<div class="foot"><a href="/TDLS-AI-v0.1.pdf#page=3">{V} · {e(fm["date"])} · FIRST ASSESSMENT BY 2027-02-14</a><a href="/verify/">REPOSITORY AND SEAL TOKENS AT RELEASE</a></div>
</section>
<section class="more" id="contents">
<p class="kicker">The text, section by section</p>
<h2>Contents</h2>
<p class="note">Each Part, Requirement and Annex has its own page, at /{V}/&lt;id&gt;/, with a Markdown copy of its sealed text.</p>
{toc_html()}
{companion}
</section>
<section class="more" id="questions">
<p class="kicker">Three of the 25 questions · Part 4</p>
<h2><a href="/{V}/part-4/">The vendor questionnaire</a></h2>
<div class="tbl qs"><table>{qhead}<tbody>{"".join(qrows)}</tbody></table></div>
</section>
<section class="more" id="cite">
<h2>Cite as</h2>
<p>{inline_md(re.search(r"(?m)^\*\*Citation\.\*\* (.+)$", next(t for i, *_, t in secs if i == "part-7")).group(1))}</p>
<h2>This edition</h2>
<p>{e(re.search(r"(?m)^\*\*Version\.\*\* (v0\.1, 2026-11-24, public draft for adoption\. It supersedes the edition sealed on 2026-11-16\.)", next(t for i, *_, t in secs if i == "part-7")).group(1))} That edition's source has the SHA-256 <span class="hash">{V0_SHA}</span>, and it is archived at <a href="{V0_ARCHIVE}">{V0_ARCHIVE.replace("https://", "")}</a>.</p>
</section>"""
    if "Attach Part 4 to every request for proposal; keep Part 5 where the buyer's counsel directs." not in home:
        die("home action line")
    htitle, hdesc = f"{fm['title_display']} ({fm['short_name']}) {V}", f"{fm['subtitle']}. {fm['scope_line']}"
    parts = [{"@type": "CreativeWork", "@id": f"{SITE}/{V}/{sid}/#section", "name": nav_title(kind, num, t), "url": f"{SITE}/{V}/{sid}/", "position": i + 1}
             for i, (sid, kind, num, t) in enumerate(toc)]
    hgraph = ld_page(SITE + "/", htitle, hdesc, modified=CHANGED) + [ld_standard(fm, full=True, parts=parts, h=h), ld_person(fm, full=True)]
    (out / "index.html").write_text(page(title=htitle, desc=hdesc, path="/", body=home, home=True, fm=fm, ld=hgraph))
    # "Make it true" (lettered 2026-12-07; item 6 of 2026-12-08): the build reads each line of the home page's cover from the built
    # page, the plate and the black band, and finds it on the sealed PDF's page 1, case aside, as the cover sets the tier names in
    # capitals. It leaves out the site's own note and the four buttons, and the switch, which is the device's control, each once
    # and with its own words. The version line is not printed on page 1; by his letter of 2026-12-13 ("Front matter for that
    # line") it must equal the sealed Markdown's front matter: its version, date and author.
    built_home = (out / "index.html").read_text()
    cover_seg = built_home[built_home.index('<section class="plate"'):built_home.index('<section class="more" id="contents">')]
    meta_line = re.findall(r'<p class="meta">(.*?)</p>', cover_seg, re.S)
    # the parts left out are left out once each, with their own words, so no other text can pass as one of them; the rule's own
    # cases (DR-5): none and two copies fail, one passes
    once = lambda found: len(found) == 1
    if [once(x) for x in ([], ["a"], ["a", "b"])] != [False, True, False]: die("the cover check's own cases fail")
    left_out = {"note": (r'<p class="note">(.*?)</p>', ["The tiers as the document defines them, with their conditions: Part 3."]),
                "four buttons": (r'<div class="actions">(.*?)</div>', ["Read the standard", "The vendor questionnaire", "The scoring sheet", "The PDF, 83 pages"]),
                "switch": (r'<div class="switch"[^>]*>(.*?)</div>', ["DATA", "IN", "OUT", "DUST", "MATRIX"])}
    for lo_part, (lo_pat, lo_want) in left_out.items():
        lo_found = re.findall(lo_pat, cover_seg, re.S)
        if not once(lo_found): die(f"the home page's cover has {len(lo_found)} parts in the place of its {lo_part}, not one")
        lo_pieces = [flat(html.unescape(re.sub(r"<[^>]+>", "", x))) for x in re.findall(r"<(?:a|button|span)\b[^>]*>(.*?)</(?:a|button|span)>", lo_found[0], re.S)] \
            if lo_part != "note" else [flat(html.unescape(re.sub(r"<[^>]+>", "", lo_found[0])))]
        lo_rest = flat(html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<(a|button|span)\b[^>]*>.*?</\1>", "", lo_found[0], flags=re.S)))) if lo_part != "note" else ""
        if lo_pieces != lo_want or lo_rest: die(f"the home page's cover differs from the build in its {lo_part}: {' / '.join(lo_pieces)[:80]}")
    cover_seg = re.sub(r'<div class="actions">.*?</div>|<p class="note">.*?</p>|<div class="switch".*?</div>|<p class="meta">.*?</p>', "", cover_seg, flags=re.S)
    cover_lines = [flat(html.unescape(re.sub(r"<[^>]+>", "", x))) for _, x in re.findall(r"<(p|h1|pre|span|b|a)\b[^>]*>(.*?)</\1>", cover_seg, re.S)]
    cover_lines = [x for x in cover_lines if x]
    # every character of the cover's text is in one of the lines read here, so no text stands outside them
    if re.sub(r"\s+", "", html.unescape(re.sub(r"<[^>]+>", "", cover_seg))) != re.sub(r"\s+", "", "".join(cover_lines)):
        die("the home page's cover holds text outside the lines this check reads")
    # each line equals a run of whole lines of page 1, case aside
    def on_page(line, lines):
        line = line.casefold()
        for i in range(len(lines)):
            run = lines[i]
            for j in range(i + 1, len(lines) + 1):
                if run == line: return True
                if len(run) >= len(line) or j == len(lines): break
                run += " " + lines[j]
        return False
    COVER_LINES = 26
    count_ok = lambda n: n == COVER_LINES
    # the check's own cases (DR-5), on both sides: a whole line, a run of two, a run that ends on the last line pass; the start of a
    # line, a run with one word more, a line split differently fail; and the count of lines passes at 26 alone
    pg = ["ab cd", "ef", "gh ij", "kl"]
    if [on_page(x, pg) for x in ("ab cd", "AB CD ef", "gh ij kl", "ab", "ab cd ef x", "cd ef")] != [True, True, True, False, False, False] \
       or [count_ok(n) for n in (COVER_LINES - 1, COVER_LINES, COVER_LINES + 1)] != [False, True, False]:
        die("the cover check's own cases fail")
    page1 = [flat(x).casefold() for x in cover.split("\n") if flat(x)]
    off_cover = [x for x in cover_lines if not on_page(x, page1)]
    if not count_ok(len(cover_lines)): die(f"the home page's cover has {len(cover_lines)} lines, not the {COVER_LINES} this check was written for")
    if off_cover: die(f"the sealed PDF's page 1 does not carry the home page's line: {off_cover[0][:60]}")
    if not once(meta_line) or flat(html.unescape(re.sub(r"<[^>]+>", "", meta_line[0]))) != " · ".join(fm[k] for k in ("version", "date", "author")):
        die("the home page's version line is not the sealed front matter's version, date and author")

    # the README's descriptions, as written; the profile's files link to the profile, and each of them carries its value in the profile's list
    def what(n):
        return re.sub(r"\bthe profile\b", f'<a href="{BP_PATH}">the profile</a>', inline_md(bp_what[f"schema/{n}"]), count=1)
    decl4 = [n for n in BP_SCHEMA if n.startswith("example-declaration-")]
    sfiles = [("tdls-ai-vendor-declaration.schema.json", e("The vendor declaration schema (JSON Schema 2020-12), version 0.3.0")),
              ("example-declaration.json", e("An example declaration")),
              ("validate.py", what("validate.py")),
              ("crosswalk-0.3.0.json", e("The crosswalk of Annex A, machine-readable")),
              ("crosswalk-0.3.1.json", what("crosswalk-0.3.1.json")),
              ("example-license-reading.json", what("example-license-reading.json")),
              ("example-croissant.json", what("example-croissant.json"))] + \
             [(n, what(n) if i == 0 else None) for i, n in enumerate(decl4)] + \
             [("LICENSE", e("The MIT License of the schema, the example, the validator and the crosswalk file"))]
    for n in BP_SCHEMA:
        if sha((out / SCHEMA_DIR / n).read_bytes()) != BP_SUMS[f"schema/{n}"]: die(f"schema/{n}: not the value in the profile's list")
    def srow(n, d):
        hx = BP_SUMS.get(f"schema/{n}") or sha((out / SCHEMA_DIR / n).read_bytes())
        cell = "" if d is None else f'<td data-label="What it is"{f" rowspan={chr(34)}{len(decl4)}{chr(34)}" if n == decl4[0] else ""}>{d}</td>'
        grp = "" if n not in decl4 else f' class="grp{" first" if n == decl4[0] else " last" if n == decl4[-1] else ""}"'
        return f'<tr{grp}><td data-label="File"><a href="/{SCHEMA_DIR}/{n}">{n}</a></td>{cell}<td data-label="SHA-256" class="hash">{hx}</td></tr>'
    rows = "".join(srow(n, d) for n, d in sfiles)
    read_license = from_readme(".venv/bin/python validate.py read-license example-license-reading.json --declaration example-declaration.json")
    rl_says = from_readme("It prints which blocks of the declaration are populated for each warranty in the buyer's file, each answer it marks with `[pin]`, and, where it marks none, the Specifications Pin with the declaration's SHA-256 filled in. Scoring is the buyer's. A buyer writes its own input file from the rows of `license_forms` in `schema/crosswalk-0.3.1.json`. The command exits 0 when every check it runs passes, 1 when any fails, and 2 when an input is of the wrong kind or the form check cannot run.")
    # K (lettered 2026-12-04): the README's paragraph on requesting a time-stamp token over a declaration, its two commands and the two sentences after them
    tsq_lead = from_readme("To request an RFC 3161 time-stamp token over a declaration, put the address of a time-stamp authority in place of URL:")
    tsq_cmds = from_readme("openssl ts -query -data declaration.json -sha256 -cert -out declaration.tsq\n"
                           'curl -sS -H "Content-Type: application/timestamp-query" --data-binary @declaration.tsq URL -o declaration.tsr')
    tsq_says = from_readme("Name the token file with `--tsr declaration.tsr`. The command then says whether the content type of a time-stamp token and the declaration's SHA-256 digest are present in the file; `openssl ts -verify` checks the token's structure and signature.")
    croissant_lead = from_readme("To turn a dataset description in the form of the MLCommons Croissant Format Specification, Version 1.1, into a partial declaration:")
    bridge = from_readme(".venv/bin/python validate.py bridge-croissant example-croissant.json")
    bc_says = from_readme("It prints the partial declaration on standard output and, on standard error, each unwritten Annex A block, marked missing or partial. The result is partial and unsigned.")
    rl_head = from_readme("Read a license against a declaration")
    schema_pg = f"""<p class="kicker">{kick(fm["short_name"] + " " + V)} · Annex A</p>
<h1>The vendor declaration schema, 0.3.0</h1>
<p>The schema answers at the address in its <code>$id</code>, byte for byte as published at the venue:</p>
<p class="hash"><a href="/{SCHEMA_DIR}/tdls-ai-vendor-declaration.schema.json">{SCHEMA_ID}</a></p>
<div class="tbl files"><table><thead><tr><th>File</th><th>What it is</th><th>SHA-256</th></tr></thead><tbody>{rows}</tbody></table></div>
<p>The validator published with v0.1 remains at the venue, <a href="{VENUE}/blob/{VENUE_COMMIT}/schema/validate.py">commit {VENUE_COMMIT[:7]}</a>.</p>
<p>The SHA-256 values of <code>validate.py</code> 0.3.1, <code>crosswalk-0.3.1.json</code> and the six example files published with <a href="{BP_PATH}">the binding profile</a> are the values in its list, <a href="{BP_PATH}#seal">time-stamped under RFC 3161</a>.</p>
<p id="validate">The text that defines the fields is <a href="/{V}/annex-a/">Annex A</a>. To validate a declaration, from a folder holding these files:</p>
<pre><code>python3 -m venv .venv</code></pre>
<pre><code>.venv/bin/pip install jsonschema rfc3339-validator</code></pre>
<pre><code>.venv/bin/python validate.py tdls-ai-vendor-declaration.schema.json example-declaration.json</code></pre>
<p>The last command prints <code>valid: example-declaration.json conforms to TDLS-AI Vendor Declaration (The Data Licensing Standard for AI, v0.1) ({SCHEMA_ID})</code>. A declaration that validates has the right fields; validation scores nothing.</p>
<h2 id="read-license">{e(rl_head)}</h2>
<p>After the install commands above:</p>
<pre><code>{e(read_license)}</code></pre>
<p>{inline_md(rl_says)}</p>
<p id="time-stamp-token">{e(tsq_lead)}</p>
<pre><code>{e(tsq_cmds)}</code></pre>
<p>{inline_md(tsq_says)}</p>
<p id="bridge-croissant">{e(croissant_lead)}</p>
<pre><code>{e(bridge)}</code></pre>
<p>{e(bc_says)}</p>"""
    # 1 (lettered 2026-12-06): the buyer gate. The README's section "The buyer gate" is set here whole and in its order through
    # "Limits": each sentence, table cell, list item and command is written as the README has it, and G stops the build where
    # the README differs. The README's table takes this page's form for a table of files, with a SHA-256 column: the program
    # carries its line in the gate's list, the list and the token their own values, and the folder of test cases, which stays
    # at the venue, a link to the venue commit. One sentence is the site's own (class "venue-clone"): it says where the
    # commands that need the folder of test cases run. The words "Verify the seal" link to /verify/, which names that root.
    # 2 (lettered 2026-12-07): the section ends with the README's own heading "License", set as a subheading after "Limits", and
    # under it the one sentence of the README's section "License" on the buyer gate's files. That section's other sentences
    # stay at the venue.
    G = from_gate
    gate_blocks = [
        ("h2", G("The buyer gate")),
        ("p", G("`schema/tdls-gate.py`, version 0.1.0, is a program a buyer runs before buying or ingesting data. It checks a vendor's declaration against the buyer's own files: the declaration's form under schema 0.3.0, the buyer's rules from a license reading file, the delivery's hash manifest, and the RFC 3161 time-stamp tokens over the declaration and over the manifest. It runs on the Python standard library, with nothing to install. It opens no network connection and starts no other program. It needs Python 3.11 or later, and was tested with Python 3.11, 3.12 and 3.13.")),
        ("files", None),
        ("clone", None),
        ("h3", G("Verify the gate's seal")),
        ("p", G("Check the files against the list:")),
        ("cmd", G("sha256sum -c TDLS-AI-Gate-0.1.0.sha256")),
        ("p", G("It prints one line ending in `OK` for each file.")),
        ("verify", G("Verify the token against the list, with the root certificate named under \"Verify the seal\":")),
        ("cmd", G("openssl ts -verify -data TDLS-AI-Gate-0.1.0.sha256 -in TDLS-AI-Gate-0.1.0.sha256.tsr -CAfile /etc/ssl/certs/DigiCert_Trusted_Root_G4.pem")),
        ("p", G("It prints `Verification: OK`, after a line on standard error that names OpenSSL's configuration file.")),
        ("p", G("To read the token's time (the line `Time stamp:`):")),
        ("cmd", G("openssl ts -reply -in TDLS-AI-Gate-0.1.0.sha256.tsr -text")),
        ("h3", G("Check a declaration")),
        ("p", G("In `schema/`:")),
        ("cmd", G("python3 tdls-gate.py check --declaration example-declaration.json --reading example-license-reading.json")),
        ("p", G("It prints a line with its version and the schema's, then one line for each check it runs, beginning `passes` or `fails`, with the places where the declaration does not meet the schema listed under that check. Then it prints any notices, the count of checks run and failed, and the SHA-256 of the license reading file and of the declaration. The command exits 0 when every check it runs passes, 1 when any fails, and 2 when an input is of the wrong kind or a check cannot run.")),
        ("p", G("The flags:")),
        ("ul", G("- `--declaration FILE`, the vendor's declaration. Required.\n"
                  "- `--reading FILE`, the buyer's license reading file, in the form `read-license` reads. Its `pin` object may also carry `declaration_tsr_sha256`, the SHA-256 of the token over the declaration; `read-license` 0.3.1 reads the same file and passes over that key.\n"
                  "- `--declaration-tsr FILE`, the RFC 3161 time-stamp token over the declaration.\n"
                  "- `--manifest FILE`, the delivery's hash manifest, hashed with the algorithm the declaration names in `delivery.hash_algorithm`.\n"
                  "- `--manifest-tsr FILE`, the RFC 3161 time-stamp token over the manifest hash (R1).\n"
                  "- `--root FILE`, up to 16 root certificates in PEM, the form `openssl ts -verify -CAfile` reads. With it, the gate also checks each token's signature, its signing-certificate attribute, and a path of certificates from the token's signer to a root in this file. Without it, the gate checks that a token is granted and compares its imprint, and it checks nothing about who issued the token; those checks are left for `openssl ts -verify`.\n"
                  "- `--as-of DATE`, a date such as 2026-12-08. Where the declaration's `expires_at` has passed by that date, the gate prints a notice. The schema says of that date that it \"sets no end to the vendor's statement about the delivery this declaration accompanies\", so the notice changes no count and no exit code. The gate reads no clock.\n"
                  "- `--schema FILE`, the schema file. The gate runs only when the file's SHA-256 is that of schema 0.3.0 as published here.")),
        ("p", G("The gate prints no mark on a vendor or a dataset.")),
        ("p", G("With `--root`, these are the checks of a token and the clauses they rest on:")),
        ("ul", G("- The response and the token, read by their templates: RFC 3161, section 2.4.2; RFC 5652, sections 5.1 to 5.3.\n"
                  "- The content-type and message-digest attributes and the signature: RFC 5652, sections 5.4, 5.6, 11.1 and 11.2; RFC 8017, section 8.2.2; RFC 6090, sections 5.4.3 and 7.2.\n"
                  "- The signing-certificate attribute, which names the signer's certificate first: RFC 2634 and RFC 5035, section 5.4; RFC 5816.\n"
                  "- The path to a root, each certificate valid at the token's time, each issuer allowed to sign certificates within its path length: RFC 5280, sections 4.2.1.3, 4.2.1.9 and 6.1.\n"
                  "- The signer's certificate names time-stamping as its one purpose, in an extension marked critical: RFC 3161, section 2.3.")),
        ("h3", G("Serve the gate to an agent")),
        ("cmd", G("python3 tdls-gate.py serve --dir FOLDER")),
        ("p", G("It runs a Model Context Protocol server over stdio, for protocol versions 2026-07-28 and 2025-11-25. The server offers one tool, `check_declaration`, which runs the checks of `check` on files inside FOLDER, named by paths relative to it. It opens each folder on the way to a file without following a link. On a system whose `os.open` takes no folder handle, it compares each file's real path with the folder's before it opens the file, and a link changed between the two is not caught. It reads only regular files of a fixed size or less, and no file with more than one hard link. Its answers hold no free text from a vendor's file: a value from that file appears in an answer only where the schema lists the values it may take, such as a tier or a hash algorithm.")),
        ("h3", G("Run the test cases")),
        ("p", G("In `schema/`:")),
        ("cmd", G("python3 tdls-gate.py selftest")),
        ("p", G("It prints `selftest: 238 cases run; failed: 0` and exits 0. For each token case, `vectors.json` also records the answer of `openssl ts -verify` (OpenSSL 3.0.13), run at the token's own time when the cases were made. No token case is accepted by the gate and refused by OpenSSL.")),
        ("h3", G("Limits")),
        ("ul", G("- The gate checks no certificate for revocation.\n"
                  "- It reads signatures in RSASSA-PKCS1-v1_5 (RFC 8017) and in ECDSA on the curves P-256 and P-384, each with SHA-256, SHA-384 or SHA-512. Each of these gives exit 2:\n"
                  "  - another algorithm, or a signature algorithm whose hash differs from the signer's digest;\n"
                  "  - an RSA key with a modulus that is even, under 2048 or over 16384 bits, a public exponent that is even, under 65537 or over 64 bits, or an exponent not under the modulus;\n"
                  "  - a critical extension it does not read, or a key identifier marked critical;\n"
                  "  - name constraints, policy constraints, policy mappings, an inhibit any policy extension, IP address or autonomous system extensions, a proxy certificate extension or a certificate type extension (2.16.840.1.113730.1.1);\n"
                  "  - a token dated before 1970, extensions in a token, a revocation list carried in a token, more than 32 certificates in a token, two certificates in a token with the signer's serial number, a signer named by its key identifier, or a millisecond or microsecond count outside 1 to 999;\n"
                  "  - a policy qualifier other than a CPS pointer or a user notice, or one that does not fit its template in RFC 5280, section 4.2.1.4;\n"
                  "  - a certificate on the path, or a root, whose name differs only in case, spaces or string type from the name it must match;\n"
                  "  - two roots in the root file that fit one certificate;\n"
                  "  - a root file with any PEM block other than a certificate, or with an empty line inside a block, or a root that is not self-signed or whose own signature algorithm is not one the gate reads.\n"
                  "- It reads each token, and each certificate the token carries, in DER, and it compares names byte for byte, so a name in the TSA field, the signer's identifier or the signing-certificate attribute that differs only in case, spaces or string type fails its check. It requires the content-type attribute of RFC 5652, section 11.1, to name the content of a time-stamp token. It builds one path as `openssl ts -verify` in OpenSSL 3.0.13 does when run at the token's time: at each step a root that fits, or else, of the certificates the token carries whose name and key identifiers fit, the first valid at the token's time or else the one valid longest, and it refuses the token when that certificate's key does not verify. A self-signed certificate ends the path only where it is itself in the root file. It counts a certificate valid at the token's time when that time is at or after its notBefore and before its notAfter, as OpenSSL 3.0.13 counts it. It refuses or cannot check some tokens that `openssl ts -verify` accepts.\n"
                  "- A manifest hashed with blake3 gives exit 2, because the Python standard library does not compute that hash.\n"
                  "- Where the buyer's file lists no-gap requirements, a gap answer under a path longer than 1,024 characters gives exit 2.\n"
                  "- A declaration near the 8 MiB limit can take about 30 seconds to check, and the output lists every check, so a declaration holding very many gap answers gives a long output.")),
        ("h3", lic_heading),
        ("p", gate_license),
    ]
    def gate_row(n):
        if n == "schema/gate-vectors/": href, hx = f"{VENUE}/tree/{GATE_COMMIT}/schema/gate-vectors", None
        elif n.startswith("schema/"): href, hx = f"/{SCHEMA_DIR}/{n.removeprefix('schema/')}", GATE_SUMS[n]
        else: href, hx = f"/{n}", sha((out / n).read_bytes())
        return (f'<tr><td data-label="File"><a href="{href}">{n}</a></td><td data-label="What it is">{inline_md(gate_what[n])}</td>'
                + (f'<td data-label="SHA-256" class="hash">{hx}</td>' if hx else "<td></td>") + "</tr>")
    gate_seal_h, gate_tests_h = G("Verify the gate's seal"), G("Run the test cases")
    # 6 (lettered 2026-12-07): each subheading of the gate's section carries an id, so a subsection can be linked
    gate_ids = {"Verify the gate's seal": "gate-seal", "Check a declaration": "gate-check", "Serve the gate to an agent": "gate-serve",
                "Run the test cases": "gate-tests", "Limits": "gate-limits", "License": "gate-license"}
    if len(set(gate_ids.values())) != len(gate_ids) or not {s for k, s in gate_blocks if k == "h3"} <= set(gate_ids): die("a subheading of the buyer gate's section has no id of its own written for it")
    gate_html = {
        "h2": lambda s: f"<h2>{e(s)}</h2>", "h3": lambda s: f'<h3 id="{gate_ids[s]}">{e(s)}</h3>', "p": lambda s: f"<p>{inline_md(s)}</p>",
        "cmd": lambda s: f"<pre><code>{e(s)}</code></pre>", "ul": lambda s: pandoc(s, "html5").strip(),
        "verify": lambda s: "<p>" + e(s).replace("&quot;Verify the seal&quot;", '&quot;<a href="/verify/">Verify the seal</a>&quot;') + "</p>",
        "files": lambda s: ('<div class="tbl files"><table><thead><tr><th>File</th><th>What it is</th><th>SHA-256</th></tr></thead><tbody>'
                            + "".join(gate_row(n) for n in gate_what) + "</tbody></table></div>"),
        "clone": lambda s: ('<p class="venue-clone">The list names 255 files, 254 of them under <code>schema/gate-vectors/</code> at the venue, so the commands under '
                            f'&quot;{e(gate_seal_h)}&quot; and &quot;{e(gate_tests_h)}&quot; run in a clone of the venue at <a href="{VENUE}/tree/{GATE_COMMIT}">commit {GATE_COMMIT[:7]}</a>.</p>'),
    }
    gate_pg = '<section id="buyer-gate">\n' + "\n".join(gate_html[k](s) for k, s in gate_blocks) + "\n</section>"
    if gate_pg.count('&quot;<a href="/verify/">Verify the seal</a>&quot;') != 1: die("the buyer gate's section does not link the words \"Verify the seal\" once")
    # the section's words are the words of the README's gate section, then the heading "License" and its one sentence on the
    # gate's files, in their order, with the site's one sentence and the SHA-256 column added
    gate_own = r'<p class="venue-clone">.*?</p>|<th>SHA-256</th>|<td data-label="SHA-256" class="hash">[0-9a-f]{64}</td>'
    if len(re.findall(gate_own, gate_pg)) != 5 or words(re.sub(r"<[^>]+>", " ", re.sub(gate_own, " ", gate_pg))) != words(gate_readme) + words(lic_heading) + words(gate_license):
        die("the schema page's section on the buyer gate differs from the words of the README's section")
    schema_pg += "\n" + gate_pg
    # validator 0.3.2's section: the README's blocks, each set as the gate's are; its two tables take the page's form for a
    # table, the table of files with a SHA-256 column, followed by the site's one sentence; the words "Validate a declaration"
    # link to the install commands on this page
    v032_blocks, fence = [], None
    for chunk in re.split(r"\n[ \t]*\n", v032_readme.strip("\n")):
        first = chunk.split("\n", 1)[0]
        kind = ("h2" if first.startswith("## ") else "h3" if first.startswith("### ") else "cmd" if first.startswith("```")
                else "ul" if first.startswith("- ") else "table" if first.startswith("|") else "p")
        v032_blocks.append((kind, chunk))
    if [k for k, _ in v032_blocks] != ["h2", "p", "ul", "p", "table", "p", "table", "h3", "cmd", "p", "cmd", "p", "h3", "p", "cmd"]:
        die("the README's section on validator 0.3.2 does not have the blocks written for it here")
    v032_ids = {"Verify the validator's seal": "validator-seal", "Run it": "validator-run", "License": "validator-license"}
    if len(set(v032_ids.values())) != len(v032_ids) or not {s.removeprefix("### ") for k, s in v032_blocks if k == "h3"} <= set(v032_ids): die("a subheading of the validator 0.3.2 section has no id of its own written for it")
    def v032_table(s):
        head, _, *rows = [[c.strip() for c in l.strip().strip("|").split("|")] for l in s.strip().split("\n")]
        if head == ["File", "What it is"]:
            def row(n):
                href, hx = (f"/{SCHEMA_DIR}/{n.removeprefix('schema/')}", SCHEMA_FILES[n.removeprefix("schema/")]) if n.startswith("schema/") else (f"/{n}", sha((out / n).read_bytes()))
                return (f'<tr><td data-label="File"><a href="{href}">{n}</a></td><td data-label="What it is">{inline_md(v032_what[n])}</td>'
                        f'<td data-label="SHA-256" class="hash">{hx}</td></tr>')
            return ('<div class="tbl files"><table><thead><tr><th>File</th><th>What it is</th><th>SHA-256</th></tr></thead><tbody>'
                    + "".join(row(n) for n in v032_what) + "</tbody></table></div>\n"
                    + '<p class="venue-clone">The list names the file by its path at the venue, <code>schema/validate-0.3.2.py</code>, so the commands under '
                    f'&quot;Verify the validator&#x27;s seal&quot; run in a clone of the venue at <a href="{VENUE}/tree/{V032_COMMIT}">commit {V032_COMMIT[:7]}</a>.</p>')
        return ('<div class="tbl"><table><thead><tr>' + "".join(f"<th>{inline_md(c)}</th>" for c in head) + "</tr></thead><tbody>"
                + "".join("<tr>" + "".join(f'<td data-label="{e(h_)}">{inline_md(c)}</td>' for h_, c in zip(head, r)) + "</tr>" for r in rows)
                + "</tbody></table></div>")
    v032_html = {
        "h2": lambda s: f'<h2>{e(s.removeprefix("## "))}</h2>', "h3": lambda s: f'<h3 id="{v032_ids[s.removeprefix("### ")]}">{e(s.removeprefix("### "))}</h3>',
        "p": lambda s: "<p>" + inline_md(s).replace('"Validate a declaration"', '&quot;Validate a declaration&quot;').replace('&quot;Validate a declaration&quot;', '&quot;<a href="#validate">Validate a declaration</a>&quot;') + "</p>",
        "ul": lambda s: pandoc(s, "html5").strip(), "table": v032_table,
        "cmd": lambda s: "<pre><code>" + e(s.strip().removeprefix("```").removesuffix("```").strip("\n")) + "</code></pre>",
    }
    v032_pg = ('<section id="validator-0-3-2">\n' + "\n".join(v032_html[k](s) for k, s in v032_blocks)
               + f'\n<h3 id="{v032_ids[lic_heading]}">{e(lic_heading)}</h3>\n<p>{inline_md(v032_license)}</p>\n</section>')
    if v032_pg.count('&quot;<a href="#validate">Validate a declaration</a>&quot;') != 1: die("validator 0.3.2's section does not link the words \"Validate a declaration\" once")
    v032_own = r'<p class="venue-clone">.*?</p>|<th>SHA-256</th>|<td data-label="SHA-256" class="hash">[0-9a-f]{64}</td>'
    if len(re.findall(v032_own, v032_pg)) != 5 or words(re.sub(r"<[^>]+>", " ", re.sub(v032_own, " ", v032_pg))) != words(v032_readme) + words(lic_heading) + words(v032_license):
        die("the schema page's section on validator 0.3.2 differs from the words of the README's section")
    schema_pg += "\n" + v032_pg
    schema_pg += f"""
<section id="tools">
<h2>Tools</h2>
<p>Data Raisonné {TOOLS["Data Raisonné"][1]} checks a vendor declaration with the text of <code>validate.py</code> published with {V}, at venue commit {VENUE_COMMIT[:7]}, and, for a declaration that validates, fills in the rows of Part&nbsp;5 that the declaration's own fields make not applicable and leaves every other row for the buyer to score. Its source is on <a href="https://github.com/AndrewDelaurierWeeks/dataraisonne/tree/v{TOOLS["Data Raisonné"][1]}">GitHub</a>, its package on <a href="https://pypi.org/project/dataraisonne/{TOOLS["Data Raisonné"][1]}/">PyPI</a>.</p>
<p>Data Touchstone {TOOLS["Data Touchstone"][1]} is a test set for tools that check a vendor declaration under {V} or list the rows of Part&nbsp;5 it makes not applicable. Its source is on <a href="https://github.com/AndrewDelaurierWeeks/datatouchstone/tree/v{TOOLS["Data Touchstone"][1]}">GitHub</a>, its package on <a href="https://pypi.org/project/datatouchstone/{TOOLS["Data Touchstone"][1]}/">PyPI</a>.</p>
</section>"""
    # R (lettered 2026-12-05): each line of a command block of the schema page is its own span, so each command can hang, on
    # paper and, since the letter of 2026-12-07, on screen
    def cmd_lines(m):
        lines = m.group(1).split("\n")
        return '<pre class="cmd"><code>' + "".join(f'<span class="ln">{l}{chr(10) if i < len(lines) - 1 else ""}</span>' for i, l in enumerate(lines)) + "</code></pre>"
    schema_pg, n_cmd = re.subn(r"<pre><code>(.*?)</code></pre>", cmd_lines, schema_pg, flags=re.S)
    if n_cmd != 15 or schema_pg.count('<span class="ln">') != 17: die("the schema page no longer has fifteen command blocks holding seventeen commands")
    (out / "schema").mkdir(exist_ok=True)
    # 4 (lettered 2026-12-06): a paragraph of the schema page of up to 300 characters carries the class "short", and on paper it
    # stays whole. With orphans and widows of 2, Chromium still splits a paragraph of three lines two and one; a paragraph of
    # up to 300 characters may set in three lines on Letter or A4, and a longer one sets in four or more, which the rule of 2
    # splits with two lines or more on each side. The print rules of this page hang on the id read-license.
    def short_p(m):
        if len(html.unescape(re.sub(r"<[^>]+>", "", m.group(2)))) > 300: return m.group(0)
        return "<p" + (m.group(1).replace('class="', 'class="short ', 1) if 'class="' in m.group(1) else ' class="short"' + m.group(1)) + ">" + m.group(2) + "</p>"
    if schema_pg.count('<h2 id="read-license">') != 1: die("the schema page lost the id its print rules hang on")
    schema_pg = re.sub(r"<p((?: [a-z]+=\"[^\"]*\")*)>(.*?)</p>", short_p, schema_pg, flags=re.S)
    sdesc = "The machine-readable vendor declaration of The Data Licensing Standard for AI, version 0.1: schema 0.3.0, example, validator, crosswalk and the buyer gate 0.1.0."
    for p in ("schema", SCHEMA_DIR):
        stitle = f"The vendor declaration schema 0.3.0 · {fm['short_name']} {V}"
        sg = ld_page(f"{SITE}/schema/", stitle, sdesc, about=SCHEMA_ID, crumbs=[("Home", SITE + "/"), ("Schema", f"{SITE}/schema/")], modified=SCHEMA_CHANGED)
        sg += [{"@type": "MediaObject", "@id": SCHEMA_ID, "name": schema_json.get("title", "The vendor declaration schema"), "url": SCHEMA_ID,
                "contentUrl": SCHEMA_ID, "version": "0.3.0", "encodingFormat": "application/schema+json", "license": PART7, "isPartOf": {"@id": STD_ID},
                "author": {"@id": PERSON_ID}, "sha256": sha((out / SCHEMA_DIR / "tdls-ai-vendor-declaration.schema.json").read_bytes())},
               ld_standard(fm), ld_person(fm)]
        # "Footer to the record site desk" (lettered 2026-12-13): the footer names the venue commit where the newest files this page
        # serves were released, validator 0.3.2 at 13909fb; the gate's files of e2a2cca are in that commit too
        (out / p / "index.html").write_text(page(title=stitle, desc=sdesc, path="/schema/", body=schema_pg, current="/schema/", wide=True, fm=fm, ld=sg,
                                                 venue_commit=V032_COMMIT))

    vfiles = [("TDLS-AI-v0.1.pdf", "The document, 83 pages"), ("TDLS-AI-v0.1.md", "The Markdown source of the document's text"),
              ("TDLS-AI-v0.1.sha256", "The SHA-256 of the PDF and of the source text"),
              ("TDLS-AI-v0.1.tsr", "The RFC 3161 time-stamp token over the SHA-256 of the PDF"),
              ("TDLS-AI-v0.1.md.tsr", "The RFC 3161 time-stamp token over the SHA-256 of the source text")]
    vrows = "".join(f'<tr><td data-label="File"><a href="/{n}">{n}</a></td><td data-label="What it is">{e(d)}</td><td data-label="SHA-256" class="hash">{sha((out / n).read_bytes())}</td></tr>' for n, d in vfiles)
    dl = "".join(f"<pre><code>curl -O {SITE}/{n}</code></pre>" for n, _ in vfiles)
    verify = f"""<p class="kicker">{kick(fm["short_name"] + " " + V)} · The seal</p>
<h1>Verify the seal</h1>
<p>The two tokens were issued by DigiCert's time-stamp authority, signing certificate DigiCert SHA256 RSA4096 Timestamp Responder 2026 1, policy 2.16.840.1.114412.7.1, on 2026-11-24, at 19:19:59 UTC for the PDF and at 19:21:04 UTC for the source text.</p>
<div class="tbl files"><table><thead><tr><th>File</th><th>What it is</th><th>SHA-256 of the file served here</th></tr></thead><tbody>{vrows}</tbody></table></div>
<p>Download the five files into one folder:</p>
{dl}
<p>Check both files against <code>TDLS-AI-v0.1.sha256</code>:</p>
<pre><code>sha256sum -c TDLS-AI-v0.1.sha256</code></pre>
<p>It prints <code>TDLS-AI-v0.1.pdf: OK</code> and <code>TDLS-AI-v0.1.md: OK</code>.</p>
<p>Verify each token against its file. The root certificate is the self-signed DigiCert Trusted Root G4, SHA-256 fingerprint <span class="hash">55:2F:7B:DC:F1:A7:AF:9E:6C:E6:72:01:7F:4F:12:AB:F7:72:40:C7:8E:76:1A:C2:03:D1:D9:D2:0A:C8:99:88</span>. On Debian and Ubuntu the system store holds it at the path shown:</p>
<pre><code>openssl ts -verify -data TDLS-AI-v0.1.pdf -in TDLS-AI-v0.1.tsr -CAfile /etc/ssl/certs/DigiCert_Trusted_Root_G4.pem</code></pre>
<pre><code>openssl ts -verify -data TDLS-AI-v0.1.md -in TDLS-AI-v0.1.md.tsr -CAfile /etc/ssl/certs/DigiCert_Trusted_Root_G4.pem</code></pre>
<p>Each command prints <code>Verification: OK</code>, after a line on standard error that names OpenSSL's configuration file. On another system, use a PEM file of this root certificate in place of that path; the venue's README says how to check its fingerprint and how to read each token's time.</p>
<p><a href="/security-elements/">The security elements, and what each one does</a>: page 4 of the sealed PDF, word for word.</p>
<p>The same files, with the same SHA-256 values, are published at the venue: <a href="{VENUE}">{VENUE.replace("https://", "")}</a>, commit <span class="hash">{VENUE_COMMIT}</span>.</p>"""
    (out / "verify").mkdir()
    vtitle, vdesc = f"Verify the seal · {fm['short_name']} {V}", "Check the SHA-256 values and the RFC 3161 time-stamp tokens of The Data Licensing Standard for AI, version 0.1."
    if f"on {FOOT['date']}, at {FOOT['pdf_t']} UTC for the PDF and at {FOOT['src_t']} UTC for the source text" not in verify or f"by {FOOT['tsa']}'s time-stamp authority" not in verify:
        die("the verify page's token times or issuer differ from the tokens")
    (out / "verify" / "index.html").write_text(page(title=vtitle, desc=vdesc, path="/verify/", body=verify, current="/verify/", wide=True, fm=fm,
                                                    ld=ld_page(f"{SITE}/verify/", vtitle, vdesc, crumbs=[("Home", SITE + "/"), ("Verify the seal", f"{SITE}/verify/")]) + [ld_standard(fm), ld_person(fm)]))

    # the binding profile (lettered 2026-12-04): a page built from TDLS-AI-Binding-Profile-v1.0.md, its words checked against the
    # file, with the profile's list, its token and the two verify commands of the venue README's section "The binding profile"
    bp_url = SITE + BP_PATH
    bp_frag = pandoc(bp_md, "html5")
    bp_frag = re.sub(r'(<col)\s+style="[^"]*"', r"\1", bp_frag)
    bp_frag = dress_tables(bp_frag, "binding-profile")
    # 2 (lettered 2026-12-06): the nine tables of section 5 carry a class, and the stylesheet sets their first column at weight 600
    s5a, s5b = bp_frag.index('<h2 id="mappings">'), bp_frag.index('<h2 id="machine-readable-form">')
    s5, n_s5 = re.subn(r'<div class="tbl">', '<div class="tbl s5">', bp_frag[s5a:s5b])
    if n_s5 != 9: die("section 5 of the profile no longer holds nine tables")
    bp_frag = bp_frag[:s5a] + s5 + bp_frag[s5b:]
    # P (lettered 2026-12-04): in section 5's opening prose, "Question 14" and each question number in the ranges link to Part 4
    m5 = re.search(r'(<h2 id="mappings">[^<]*</h2>\s*<p>)(.*?)(</p>)', bp_frag, re.S)
    if not m5 or "<" in m5.group(2) or re.findall(r"\d+", m5.group(2)) != ["15", "24", "15", "17", "18", "19", "20", "21", "24", "14"]:
        die("section 5 no longer opens with the paragraph on questions 14 to 24")
    bp_frag = bp_frag[:m5.start(2)] + re.sub(r"Question 14|\b(\d+)\b", lambda q: f'<a href="/{V}/part-4/#q{q.group(1) or 14}">{q.group(0)}</a>', m5.group(2)) + bp_frag[m5.end(2):]
    bp_frag = link_refs(bp_frag, "binding-profile")
    # H (lettered 2026-12-04): in the tables of section 5, each question number links to its row of Part 4
    def q_cell(m):
        if "<" in m.group(2) or not bp_frag.index('<h2 id="mappings">') < m.start() < bp_frag.index('<h2 id="machine-readable-form">'): die("a Questions cell outside section 5, or one that carries markup")
        nums = re.findall(r"\d+", m.group(2))
        if any(not 1 <= int(x) <= 25 for x in nums): die(f"a Questions cell names a number Part 4 lacks: {m.group(2)}")
        return m.group(1) + re.sub(r"\d+", lambda q: f'<a href="/{V}/part-4/#q{q.group(0)}">{q.group(0)}</a>', m.group(2)) + m.group(3)
    bp_frag, n_qcells = re.subn(r'(<td[^>]*data-label="Questions"[^>]*>)(.*?)(</td>)', q_cell, bp_frag, flags=re.S)
    if not n_qcells: die("the profile's tables have no Questions column")
    bp_lead = "This profile gives one way to reference the vendor's signed declaration inside the signed paper, by hash, in the specification term or added-terms slot that counsel selects."
    if bp_lead not in bp_md: die("the binding profile no longer carries its lead sentence")
    # D (lettered 2026-12-04): the Pin's block carries a class, so the stylesheet can select it whole on one click
    bp_frag, n_pin = re.subn(r'(<h2 id="the-specifications-pin">[^<]*</h2>\s*<pre class="text)(">)', r"\1 pin\2", bp_frag)
    if n_pin != 1: die("the profile's section 4 does not open with the Pin's block")
    # 3 (lettered 2026-12-06): one line between the heading of section 4 and the Pin says how the Pin selects. The line is the
    # site's own and stays outside the Pin's block; the word check below reads its words against the same sentence written there, and takes it out by its class before it compares.
    PIN_CUE = "One click or one long press selects the whole Pin."
    bp_frag, n_cue = re.subn(r'(<h2 id="the-specifications-pin">[^<]*</h2>\s*)(<pre class="text pin">)', rf'\1<p class="pincue">{PIN_CUE}</p>\n\2', bp_frag)
    if n_cue != 1: die("the cue line found no place between the heading of section 4 and the Pin")
    bp_desc = f"{bp_title}, {bp_date}. {bp_companion} {bp_lead}"
    # E (lettered 2026-12-04): each "Placement in the form." paragraph has an address, placement-5-1 and placement-5-2
    place = "<p><strong>Placement in the form.</strong>"
    cut = [bp_frag.index(f'<h3 id="{i}">') for i in ("tagged-license", "fisd-alternative-data-council-form", "custom-enterprise-agreements")]
    if bp_frag.count(place) != 2 or not cut[0] < bp_frag.index(place) < cut[1] < bp_frag.rindex(place) < cut[2]: die("the profile's placement paragraphs are not one in 5.1 and one in 5.2")
    bp_frag = bp_frag.replace(place, '<p id="placement-5-1"><strong>Placement in the form.</strong>', 1).replace(place, '<p id="placement-5-2"><strong>Placement in the form.</strong>', 1)
    bp_files = [f"{BP}.md", f"{BP}.sha256", f"{BP}.sha256.tsr"] + [f"schema/{n}" for n in BP_SCHEMA]
    bp_href = lambda n: f"/{SCHEMA_DIR}/{n.removeprefix('schema/')}" if n.startswith("schema/") else f"/{n}"
    bp_decl4 = [f"schema/{n}" for n in BP_SCHEMA if n.startswith("example-declaration-")]
    # C (lettered 2026-12-04): one row of in-page links above the sealed block, each link the words of a heading on the page
    def bp_heading(hid, want):
        m = re.search(rf'<h[23] id="{hid}">(.*?)</h[23]>', bp_frag, re.S)
        if not m or html.unescape(m.group(1)) != want: die(f"the profile has no heading {want!r} at #{hid}")
        return f'<a href="#{hid}">{m.group(1)}</a>'
    bp_links = "".join(bp_heading(i, w) for i, w in [
        ("the-specifications-pin", "4. The Specifications Pin"), ("tagged-license", "5.1 Tagged license"),
        ("fisd-alternative-data-council-form", "5.2 FISD Alternative Data Council form"),
        ("custom-enterprise-agreements", "5.3 Custom enterprise agreements"), ("machine-readable-form", "6. Machine-readable form")])
    def bp_row(n):
        hx = BP_SUMS.get(n) or sha((out / n).read_bytes())
        if n in bp_decl4 and n != bp_decl4[0]: cell = ""
        else: cell = f'<td data-label="What it is"{f" rowspan={chr(34)}{len(bp_decl4)}{chr(34)}" if n == bp_decl4[0] else ""}>{inline_md(bp_what[n])}</td>'
        grp = "" if n not in bp_decl4 else f' class="grp{" first" if n == bp_decl4[0] else " last" if n == bp_decl4[-1] else ""}"'
        return f'<tr{grp}><td data-label="File"><a href="{bp_href(n)}">{n}</a></td>{cell}<td data-label="SHA-256 of the file served here" class="hash">{hx}</td></tr>'
    # I (lettered 2026-12-04): the eleven download commands as one block of eleven lines that selects whole, so one paste fetches
    # every file; each line is its own span, so a command that wraps on screen hangs under its first line
    bp_dl = '<pre class="all"><code>' + "".join(f"<span>curl -O {SITE}/{n}\n</span>" if not n.startswith("schema/") else
                                                f"<span>curl --create-dirs -o {n} {SITE}{bp_href(n)}\n</span>" for n in bp_files) + "</code></pre>"
    if bp_dl.count("\n") != 11 or bp_dl.count("<span>curl ") != 11: die("the download block is not eleven lines")
    seal_h = from_readme("Verify the profile's seal")
    chk_lead, chk_cmd, chk_says = (from_readme("Check the files against the list:"), from_readme(f"sha256sum -c {BP}.sha256"),
                                   from_readme("It prints one line ending in `OK` for each file."))
    ts_lead = from_readme('Verify the token against the list, with the root certificate named under "Verify the seal":')
    ts_cmd = from_readme(f"openssl ts -verify -data {BP}.sha256 -in {BP}.sha256.tsr -CAfile /etc/ssl/certs/DigiCert_Trusted_Root_G4.pem")
    ts_says = from_readme("It prints `Verification: OK`, after a line on standard error that names OpenSSL's configuration file.")
    if "A companion to The Data Licensing Standard for AI (TDLS-AI) v0.1." != bp_companion: die("the profile's companion line changed")
    bp_body = f"""<p class="kicker">{kick("A companion to " + fm["short_name"] + " " + V)}</p>
<nav class="bplinks" aria-label="Sections">{bp_links}<a href="#seal">{e(seal_h)}</a></nav>
<div class="sealed bp" data-document="{BP}" data-source-sha256="{sha(bp_bytes)}">
{bp_frag}</div>
<section class="bpseal" id="seal">
<h2>{e(seal_h)}</h2>
<div class="tbl files"><table><thead><tr><th>File</th><th>What it is</th><th>SHA-256 of the file served here</th></tr></thead><tbody>{"".join(bp_row(n) for n in bp_files)}</tbody></table></div>
<p>Download the eleven files into one folder. The list names nine of them, eight under <code>schema/</code>, and these commands put each file in place:</p>
{bp_dl}
<p>{e(chk_lead)}</p>
<pre><code>{e(chk_cmd)}</code></pre>
<p>{inline_md(chk_says)}</p>
<p>{e(ts_lead).replace("&quot;Verify the seal&quot;", '&quot;<a href="/verify/">Verify the seal</a>&quot;')}</p>
<pre><code>{e(ts_cmd)}</code></pre>
<p>{inline_md(ts_says)}</p>
<p>The same files, with the same SHA-256 values, are published at the venue: <a href="{VENUE}">{VENUE.replace("https://", "")}</a>, commit <span class="hash">{PROFILE_COMMIT}</span>.</p>
</section>
<dl class="record">
<dt>Address</dt><dd><a href="{bp_url}">{bp_url}</a></dd>
<dt>Links</dt><dd>The links on requirement, Part, Annex and question numbers, and on screen the line above the Pin, are added by this site; the words of the sealed text are unchanged.</dd>
<dt>The profile as sealed</dt><dd><a href="/{BP}.md">/{BP}.md</a>, SHA-256 <span class="hash">{sha(bp_bytes)}</span></dd>
</dl>"""
    bp_block = re.search(r'<div class="sealed bp"[^>]*>(.*?)</div>\n<section class="bpseal"', bp_body, re.S).group(1)
    if re.findall(r'<p class="pincue">(.*?)</p>', bp_block, re.S) != ["One click or one long press selects the whole Pin."]: die("the sealed block does not hold the one cue line with its own words alone")
    got = words(re.sub(r"<[^>]+>", " ", re.sub(r'<p class="pincue">.*?</p>', "", bp_block, count=1, flags=re.S)))
    want = words(re.sub(r"(?m)^\s*(?:\d\.  |\d\d\. |-   )", "", pandoc(bp_md, "plain")))
    if got != want:
        i = next((n for n, (x, y) in enumerate(zip(got, want)) if x != y), min(len(got), len(want)))
        die(f"the binding profile's page differs from the file at word {i}: {got[i:i+6]} against {want[i:i+6]}")
    bp_node = {"@type": "CreativeWork", "@id": bp_url + "#profile", "name": bp_title, "url": bp_url, "version": "1.0", "datePublished": bp_date,
               "author": {"@id": PERSON_ID}, "isBasedOn": {"@id": STD_ID}, "inLanguage": "en", "license": "https://creativecommons.org/licenses/by/4.0/",
               "encoding": {"@type": "MediaObject", "contentUrl": f"{SITE}/{BP}.md", "encodingFormat": "text/markdown", "sha256": sha(bp_bytes)}}
    (out / BP_PATH.strip("/")).mkdir(parents=True)
    (out / BP_PATH.strip("/") / "index.html").write_text(page(
        title=bp_title, desc=bp_desc, path=BP_PATH, current=BP_PATH, body=bp_body, wide=True, fm=fm, md=f"/{BP}.md", md_title="The profile as sealed",
        venue_commit=PROFILE_COMMIT, verify_href="#seal", license_html=e(from_bp(bp_md, "Text under Creative Commons Attribution 4.0 International. The Specifications Pin may be copied into any agreement without attribution.")),
        license_rel=False, source_alt=False,     # G (lettered 2026-12-04) left the footer's paragraph on the standard off this page; since his letters of 2026-12-08 no footer carries it
        ld=ld_page(bp_url, bp_title, bp_desc, about=bp_url + "#profile", crumbs=[("Home", SITE + "/"), (bp_title, bp_url)], modified=BP_CHANGED) + [bp_node, ld_standard(fm), ld_person(fm)]))
    # M (lettered 2026-12-04): the profile page and the schema page (both copies) carry the print spans
    for f in (out / BP_PATH.strip("/") / "index.html", out / "schema" / "index.html", out / SCHEMA_DIR / "index.html"):
        f.write_text(nobreak(f.read_text()))
    # 3 (lettered 2026-12-07): in a command of the schema page, a run of 20 to 48 characters carries its length as a class (n20
    # to n48). On screen a run stays on one line, and one rule of the stylesheet for each length lets a run break where its
    # block is narrower than the run and its hang, so a line breaks at a space where it can. The screen rules are checked here
    # as they are written, the hang of two characters among them, and their widths against the stylesheet's own sizes: a
    # character of IBM Plex Mono at its own size is 0.6 em wide, and the body's letter-spacing applies to it. A run under 20
    # characters fits every block of 170 px or more. Each word of a command is one run, or plain text with no question mark
    # inside it, since a browser may break a line after one.
    MONO_EM = 0.6
    css_text = (out / "assets" / names["site.css"]).read_text()
    # his rule of 2026-12-11: no italic text anywhere the desk builds for him; the stylesheet and the tool that draws the link
    # card set nothing in italic, in any case or spacing, and the elements a browser sets in italic by default stand upright
    italic = re.compile(r"font(?:-style)?\s*:[^;}]*\b(?:italic|oblique)\b", re.I)
    if italic.search(css_text):
        die("the stylesheet sets text in italic, against his rule of 2026-12-11")
    if "em,i,cite,dfn,var,address{font-style:normal}" not in css_text:
        die("the stylesheet no longer sets em, i, cite, dfn, var and address upright, against his rule of 2026-12-11")
    if italic.search((here / "tools" / "make-images.js").read_text()) or re.search(r"\bitalic\b", (here / "tools" / "make-images.js").read_text(), re.I):
        die("the tool that draws the link card sets text in italic, against his rule of 2026-12-11")
    m_pre = re.search(r"(?m)^pre\{font:400 ([\d.]+)px/", css_text)
    m_body = re.search(r"(?m)^body\{[^}]*font:400 ([\d.]+)px/[^}]*letter-spacing:(-?[\d.]+)em", css_text)
    if not m_pre or not m_body: die("the stylesheet no longer states the sizes that the rules for a command's runs follow from")
    run_ch = MONO_EM * float(m_pre.group(1)) + float(m_body.group(2)) * float(m_body.group(1))
    run_hang = 2 * MONO_EM * float(m_pre.group(1))
    run_rules = ("@media screen{pre.cmd{white-space:pre-wrap;container-type:inline-size}pre.cmd code{overflow-wrap:anywhere;line-height:inherit}"
                 "pre.cmd span.ln{display:block;padding-left:2ch;text-indent:-2ch}pre.cmd .nb{white-space:nowrap}\n"
                 + "".join(f"@container (width < {n * run_ch + run_hang:.3f}px){{pre.cmd .n{n}{{white-space:pre-wrap}}}}" for n in range(20, 49)) + "}\n")
    if run_rules not in css_text: die("the stylesheet's screen rules for the commands are not the ones this build's sizes give")
    def run_length(m):
        n = len(html.unescape(m.group(1)))
        if n > 48: die(f"a run of {n} characters in a command of the schema page is longer than the stylesheet's rules reach")
        return f'<span class="nb n{n}">{m.group(1)}</span>' if n >= 20 else m.group(0)
    def cmd_runs(b):
        for line in re.findall(r'<span class="ln">(.*?)</span>(?=<span class="ln">|</code>)', b.group(0), re.S):
            plain = re.sub(r'(?<!\S)<span class="nb">[^<\s]*</span>(?!\S)', "", line)
            if "<" in plain or re.search(r"\S\?\S", plain): die("a command of the schema page holds a word that the rules for its runs do not weigh")
        return re.sub(r'<span class="nb">([^<]*)</span>', run_length, b.group(0))
    for f in (out / "schema" / "index.html", out / SCHEMA_DIR / "index.html"):
        doc, n_cmd_pre = re.subn(r'<pre class="cmd">.*?</pre>', cmd_runs, f.read_text(), flags=re.S)
        if not n_cmd_pre: die("the schema page has no command block to carry the lengths of its runs")
        f.write_text(doc)

    # F (lettered 2026-12-04): /binding-profile/ sends the reader on to the versioned address without script: a refresh in the
    # head, the versioned address as the canonical link, and the profile's title as a plain link. The versioned address is the one cited.
    (out / "binding-profile" / "index.html").write_text(f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{csp(False)}">
<meta name="referrer" content="no-referrer">
<meta http-equiv="refresh" content="0; url={BP_PATH}">
<title>{e(bp_title)}</title>
<link rel="canonical" href="{bp_url}">
{CSS_LINK}
</head>
<body>
<main id="main">
<p><a href="{BP_PATH}">{e(bp_title)}</a></p>
</main>
</body>
</html>
""")

    # the colophon, as printed on page 3 of the sealed PDF (checked word for word below)
    lic1, lic2 = fm["license"].split(". ", 1)
    colophon = [("this-edition", "01", "This edition"), ("about-the-author", "02", "About the author"), ("seal", "03", "Seal"),
                ("next-assessment", "04", "Next assessment"), ("cite-as", "05", "Cite as")]
    seal_txt = "At publication, the SHA-256 of the published PDF and the SHA-256 of the Markdown source are time-stamped under RFC 3161. The tokens, both hashes and the verification command are published beside this document. A reader verifies the seal without trusting the author."
    next_txt = NEXT_TXT
    cite_txt = "Weeks, A. D. (2026). The Data Licensing Standard for AI (TDLS-AI) v0.1. Sealed on the date in the published time-stamp token. The schema (Annex A) is cited by its $id and version."
    hash_txt = "The build script reads the parameters of the engraved elements on the cover and of the band and thread from this hash; a changed text changes them."
    try:
        p3 = subprocess.run(["pdftotext", "-raw", "-f", "3", "-l", "3", str(a.venue / "TDLS-AI-v0.1.pdf"), "-"], capture_output=True, check=True).stdout.decode("utf-8")
    except (OSError, subprocess.CalledProcessError): die("pdftotext (poppler) is needed to check the colophon's words")
    for w in ["Colophon", "THIS EDITION", f"VERSION {V}", f"PUBLISHED {fm['date']}", f"SERIAL {fm['serial']}", f"LICENSE {fm['license']}",
              f"SOURCE SHA-256 {h}", hash_txt, "ABOUT THE AUTHOR", fm["author"], fm["credentials_full"], fm["capacity"],
              "SEAL", seal_txt, "NEXT ASSESSMENT", next_txt, "CITE AS", cite_txt]:
        if flat(w) not in flat(p3): die(f"the colophon does not carry: {w[:60]}")
    sec_h = lambda sid, n, t: f'<section class="colo" id="{sid}"><p class="num">{n}</p><h2>{t}</h2>'
    colo = f"""<p class="kicker">{kick(fm["short_name"] + " " + V)} · Colophon</p>
<h1>Colophon</h1>
<p class="note">As printed on page 3 of <a href="/TDLS-AI-v0.1.pdf#page=3">the sealed PDF</a>. The link in entry 03 is added by this site; the words are as printed. Page 4: <a href="/security-elements/">the security elements, and what each one does</a>.</p>
{sec_h(*colophon[0])}
<dl class="kv"><dt>Version</dt><dd>{V}</dd><dt>Published</dt><dd>{e(fm["date"])}</dd><dt>Serial</dt><dd>{e(fm["serial"])}</dd>
<dt>License</dt><dd>{e(lic1)}.<br>{e(lic2)}</dd><dt>Source SHA-256</dt><dd class="hash">{h}</dd></dl>
<p>{e(hash_txt)}</p></section>
{sec_h(*colophon[1])}
<p class="name">{e(fm["author"])}</p>
<p>{e(fm["credentials_full"])}</p>
<p>{e(fm["capacity"])}</p></section>
{sec_h(*colophon[2])}
<p>{e(seal_txt).replace("published beside this document", '<a href="/verify/">published beside this document</a>')}</p></section>
{sec_h(*colophon[3])}
<p>{e(next_txt).replace("by 2027-02-14", "<strong>by 2027-02-14</strong>")}</p></section>
{sec_h(*colophon[4])}
<p>{e(cite_txt)}</p></section>"""
    got = words(re.sub(r"<[^>]+>", " ", colo[colo.index('<section class="colo"'):]).lower())
    seg = flat(p3)[flat(p3).index("01 THIS EDITION"):]
    seg = seg[:seg.index(cite_txt) + len(cite_txt)]
    if got != words(seg.lower()): die("the colophon page's words differ from page 3 of the sealed PDF")
    (out / "colophon").mkdir()
    ctitle = f"Colophon · {fm['short_name']} {V}"
    cdesc2 = f"The colophon of {fm['title_display']} ({fm['short_name']}) {V}: this edition, about the author, the seal, the next assessment, and how to cite it."
    (out / "colophon" / "index.html").write_text(page(title=ctitle, desc=cdesc2, path="/colophon/", body=colo, current="/colophon/", fm=fm,
                                                      ld=ld_page(f"{SITE}/colophon/", ctitle, cdesc2, typ="AboutPage", about=PERSON_ID,
                                                                 crumbs=[("Home", SITE + "/"), ("Colophon", f"{SITE}/colophon/")]) + [ld_standard(fm), ld_person(fm, full=True)]))

    # page 4 of the sealed PDF, the security elements (his letter of 2026-11-25), set as printed and checked word for word
    try:
        p4 = subprocess.run(["pdftotext", "-raw", "-f", "4", "-l", "4", str(a.venue / "TDLS-AI-v0.1.pdf"), "-"], capture_output=True, check=True).stdout.decode("utf-8")
    except (OSError, subprocess.CalledProcessError): die("pdftotext (poppler) is needed to check page 4's words")
    p4 = "\n".join(l for l in p4.splitlines() if l.split() and not set(l.split()) <= {"AI", "ML", "EVAL"})   # the border's own words
    P4 = [("look", "Look", "at the engraving", [("device", "The engraved device on the cover"), ("face", "The face of the engraved device, enlarged")],
           [("Engraved device.", "The engraved device on the cover and Plate I is drawn by the build script, created by the author, of a carved neoclassical anthropomorphic mascaron sculpted in high relief; its line angle, hatch angles and dash period are read from the source hash, so the same text always produces the same engraving and a changed text changes it. Look for the fine hatch lines across the face."),
            ("Dissolve.", "On the cover, the device's two sides break into blocks placed by a generator seeded from the same hash. Look at either side of the device to see them.")]),
          ("magnify", "Magnify", "the microprint", [("microprint", "The microprint border, enlarged"), ("thread", "The thread, enlarged")],
           [("Thread.", "The thread at the edge of the body pages carries the first sixteen characters of the source hash as microtext. Under magnification it reads TDLS-AI v0.1 and those sixteen characters."),
            ("Border.", "The margins of the colophon carry the words AI, ML and EVAL in capitals 0.76 mm high, in rows of whole words inside a 0.4 mm rule. The border is drawn without the hash and is the same for any text.")]),
          ("compare", "Compare", "the hash", [("mark", "The square mark on the cover"), ("band", "The band at the head of a body page")],
           [("Hash marks.", "The band at the head of the body pages and the square mark on the cover are drawn from the source hash by the build script."),
            ("Source hash.", "The source hash on page 3 is the SHA-256 of the Markdown source published beside this document; its first sixteen characters appear again in the thread and at the foot of every body page. Compute the SHA-256 of the source and compare.")]),
          ("verify", "Verify", "the seal", None,
           [("Time-stamp tokens.", "The tokens are issued under RFC 3161, by the authority named beside them, over both hashes at publication. A reader can verify the seal with the published tokens and the authority's certificate, on trust in that authority."),
            ("Panel.", "The panel shows the source hash and the serial of this edition. The listings in Annex A, the running lines, and parts of the cover, Plate I, the colophon and the back page are set outside the source; the PDF's hash covers them.")])]
    p4_kick, p4_h1 = "THE SECURITY ELEMENTS, AND WHAT EACH ONE DOES", "Look, Magnify, Compare, Verify"
    p4_lead = "A reader checks this edition in four steps. Looking at the engraving and magnifying the microprint show that a copy carries the elements described here; comparing the hash and verifying the seal confirm the text and its date."
    def icon(key):      # each step icon at one scale, as on page 4, where each one's box is 46 points wide
        w, h = (int.from_bytes((here / "assets" / "security" / f"icon-{key}.png").read_bytes()[i:i + 4], "big") for i in (16, 20))
        return f'<img src="/assets/security/icon-{key}.png" alt="" class="ic" width="{round(w * 86 / 369)}" height="{round(h * 86 / 369)}">'
    def quad(key, step, what, figs, paras):
        fig = ("".join(f'<img src="/assets/security/{n}.{"png" if n in ("mark", "thread") else "webp"}" alt="{e(alt)}" class="f-{n}" loading="lazy" decoding="async">' for n, alt in figs)
               if figs else f'<div class="panel"><p>SOURCE SHA-256 · SEALED AT PUBLICATION</p><p class="hx">{h[:32]}<br>{h[32:]}</p><p>{e(fm["serial"])}</p></div>')
        return (f'<section class="q" id="{key}"><div class="qh">{icon(key)}<h2>{step} <span>{what}</span></h2></div>'
                f'<div class="figs">{fig}</div>' + "".join(f"<p><strong>{e(b)}</strong> {e(t)}</p>" for b, t in paras) + "</section>")
    p4_body = (f'<p class="p4k">{p4_kick}</p><h1>{p4_h1}</h1><p class="p4l">{e(p4_lead)}</p>'
               f'<div class="grid">{"".join(quad(*q) for q in P4)}</div>')
    if words(re.sub(r"<[^>]+>", " ", p4_body).lower()) != words(flat(p4).lower()): die("the security elements page's words differ from page 4 of the sealed PDF")
    sec4 = f"""<p class="kicker">{kick(fm["short_name"] + " " + V)} · Security elements</p>
<p class="note">From page 4 of <a href="/TDLS-AI-v0.1.pdf#page=4">the sealed PDF</a>. The words are as printed.</p>
<div class="mpf"><div class="mpi p4">{p4_body}</div></div>"""
    (out / "security-elements").mkdir()
    stitle = f"The security elements, and what each one does · {fm['short_name']} {V}"
    (out / "security-elements" / "index.html").write_text(page(title=stitle, desc=p4_lead, path="/security-elements/", body=sec4, current="/security-elements/", wide=True, fm=fm,
                                                               ld=ld_page(f"{SITE}/security-elements/", stitle, p4_lead,
                                                                          crumbs=[("Home", SITE + "/"), ("The security elements", f"{SITE}/security-elements/")]) + [ld_standard(fm), ld_person(fm)]))

    nf = f"""<p class="kicker">404</p>
<h1>Nothing is published at this address</h1>
<p>The text of {e(fm["short_name"])} {V} is at <a href="/{V}/">/{V}/</a>, a page for each Part, Requirement and Annex.</p>
{toc_html()}"""
    (out / "404.html").write_text(page(title=f"Not found · {fm['short_name']} {V}", desc="Nothing is published at this address.",
                                       path="/404.html", body=nf, fm=fm, robots="noindex, follow"))

    # 8. his score sheet, a page of its own (his letter of 2026-12-14; see SHEET_FILE), linked from Part 5 alone (see SHEET_ROW)
    try: sheet_src = (here.parent / SHEET_FILE).read_bytes()     # SHEET_FILE and SHEET_DATA are paths from the repository's top
    except OSError as x: die(f"{SHEET_FILE} could not be read ({x.strerror}); his letter C keeps the sheet's folder at the repository's top")
    if sha(sheet_src) != SHEET_SHA: die(f"{SHEET_FILE} is not the file he named (SHA-256 {SHEET_SHA})")
    s_body, s_css, s_js, _ = cut_sheet(sheet_src.decode("utf-8").replace("\r\n", "\n"), *sheet_data(here))     # his file's line ends are CRLF
    # what the sheet quotes from the sealed text, checked against the part it quotes, bold marks aside and whitespace flattened,
    # whole and in order, so that nothing is changed, added or dropped: its lead, Part 5's first paragraph; the four paragraphs at
    # its foot, Part 5's four paragraphs below its table, in their order; the first three cards of its tier key, the three tier
    # definitions of Part 3, in their order; the fourth card, the three sentences of Part 5's "Scoring." paragraph that open with
    # "None = 0", "R4 and R10" and "An assertion"; in its script, each requirement's name as Part 5's table gives it, its tier
    # lines as its section's "Tiers." paragraph, its second tier lines as its section's "Tiers for ..." paragraph, a rule for N/A
    # exactly on the requirements Part 5 lets be N/A, each as Part 5 gives it; and the two quotations of Part 5 in its memos,
    # each sentence a whole sentence of Part 5
    q_flat = lambda s_: " ".join(html.unescape(re.sub(r"<[^>]+>", "", s_)).replace("**", "").split())
    q_text = {sid: t_ for sid, *_, t_ in secs}
    def q_blocks(sid):
        """A section's paragraphs and list items, each flattened, list marks left out."""
        res = []
        for blk in re.split(r"\n\s*\n", q_text[sid]):
            for item in re.split(r"\n(?=\s*(?:[-*+]|\d+\.)\s)", blk):
                item = re.sub(r"^\s*(?:[-*+]|\d+\.)\s+", "", item)
                if item.strip(): res.append(q_flat(item))
        return res
    q_sentences = lambda text: [x for x in re.split(r"(?<=[.)])\s+(?=[A-Z\"])", text) if x]
    q_pool = {sid: {x for b_ in q_blocks(sid) for x in q_sentences(b_)} for sid in q_text}
    q_sent = lambda text, sid: all(x in q_pool[sid] for x in q_sentences(q_flat(text)))
    p5 = q_blocks("part-5")
    p5_foot = [next(b_ for b_ in p5 if b_.startswith(k)) for k in ("Scoring.", "Suggested thresholds.", "What the sheet is for.", "From The Data Licensing Standard for AI")]
    p5_lead = p5[1]
    p3_cards = [next(b_ for b_ in q_blocks("part-3") if b_.startswith(k)) for k in ("Declared (D):", "Measured (M):", "Independently attested (A):")]
    p5_card = [next(x for x in q_sentences(p5_foot[0]) if x.startswith(k)) for k in ("None = 0", "R4 and R10", "An assertion")]
    p5_na = set(re.findall(r"\bR(\d+) when\b", q_flat(q_text["part-5"])))
    q_na = lambda n, rule: bool(re.fullmatch(r"N/A (when .+)\.", rule)) and re.search(
        rf"\bR{n} {re.escape(re.fullmatch(r'N/A (when .+)\.', rule).group(1))}[,.;]", q_flat(q_text["part-5"])) is not None
    q_tiers = lambda n, label, lines: f"{label}. {lines}" in q_blocks(f"r{n}")
    r4_when = re.search(r"\bR4 (when [^,.;]+)[,.;]", q_flat(q_text["part-5"])).group(1)     # R4's condition for N/A, in Part 5's words
    exactly = lambda n, found: len(found) == n
    # the rules' own cases (DR-5), each on both sides: a count one less, equal and one more; the foot in order passes, two of its
    # paragraphs swapped, one replaced by another of Part 5's, or one with a word changed stops; R2's tier lines pass, with a
    # sentence dropped or a word changed stop; the fourth card passes, with a sentence dropped stops; a rule for N/A passes for its
    # requirement and stops for another; a sentence of Part 5 passes, the same cut short, with a word changed or taken from Part 6
    # stops
    r2_tiers = next(b_ for b_ in q_blocks("r2") if b_.startswith("Tiers. ")).removeprefix("Tiers. ")
    p6_sent = next(iter(sorted(q_pool["part-6"])))
    cap = p5_card[2]
    if ([exactly(4, ["x"] * k) for k in (3, 4, 5)] != [False, True, False]
            or [x == p5_foot for x in (list(p5_foot), [p5_foot[1], p5_foot[0]] + p5_foot[2:], p5_foot[:2] + [p5_lead] + p5_foot[3:],
                                        p5_foot[:2] + [p5_foot[2].replace("diligence", "audit")] + p5_foot[3:])] != [True, False, False, False]
            or [q_tiers(2, "Tiers", x) for x in (r2_tiers, r2_tiers.split(" M: ")[0], r2_tiers.replace("sampled", "checked"))] != [True, False, False]
            or [q_sentences(x) == p5_card for x in (" ".join(p5_card), " ".join(p5_card[:2]))] != [True, False]
            or [q_na(4, f"N/A {r4_when}."), q_na(5, f"N/A {r4_when}.")] != [True, False]
            or [q_sent(x, "part-5") for x in (cap, cap[:72], cap.replace("withdraws", "retracts"), p6_sent)] != [True, False, False, False]):
        die("the score sheet's quotation checks' own cases fail")
    s_lead = re.findall(r'<p class="lead">(.*?)</p>', s_body, re.S)
    s_ref = next((m for m in re.finditer(r"<section\b[^>]*>(.*?)</section>", s_body, re.S)    # the section that holds Part 5's foot
                  if all(k in q_flat(m.group(1)) for k in ("Suggested thresholds.", "What the sheet is for."))), None)
    s_foot = re.findall(r"<p[^>]*>(.*?)</p>", s_ref.group(1), re.S) if s_ref else []
    s_cards = re.findall(r'<div class="leg-card[^"]*">.*?<p>(.*?)</p></div>', s_body, re.S)
    s_req_src = re.search(r"\nconst REQ = \[(.*?)\n\];", s_js, re.S)
    s_req = re.split(r'\n  \{ id: "R', s_req_src.group(1))[1:] if s_req_src else []
    s_memo = re.findall(r'Part 5: "([^"]+)"', s_js)
    for what, found, n in (("lead", s_lead, 1), ("paragraphs at its foot", s_foot, 4), ("cards of its tier key", s_cards, 4),
                           ("requirements in its script", s_req, 12), ("quotations of Part 5 in its memos", s_memo, 2)):
        if not exactly(n, found): die(f"the score sheet has not {n} {what}")
    if q_flat(s_lead[0]) != p5_lead: die("the score sheet's lead is not Part 5's first paragraph")
    if [q_flat(x) for x in s_foot] != p5_foot: die("the paragraphs at the score sheet's foot are not Part 5's four below its table, in order")
    if [q_flat(x) for x in s_cards[:3]] != p3_cards: die("the first three cards of the score sheet's tier key are not Part 3's tier definitions, in order")
    if q_sentences(q_flat(s_cards[3])) != p5_card: die("the fourth card of the score sheet's tier key is not the three sentences of Part 5 it quotes")
    s_na = set()
    for obj in s_req:
        n = re.match(r'(\d+)"', obj).group(1)
        fld = {k: v.replace('\\"', '"') for k, v in re.findall(r'(\w+): "((?:[^"\\]|\\.)*)"', obj)}
        row = re.search(rf"^\| R{n} ([^|]+?) \|", q_text["part-5"], re.M)
        if not row or fld.get("name") != row.group(1): die(f"the score sheet names R{n} otherwise than Part 5's table")
        if not q_tiers(n, "Tiers", fld.get("tiers", "")): die(f"the score sheet's tier lines of R{n} are not R{n}'s \"Tiers.\" paragraph")
        if ("second" in fld) != ("secondTiers" in fld) or ("secondTiers" in fld and not q_tiers(n, f"Tiers for {fld['second']}", fld["secondTiers"])):
            die(f"the score sheet's second tier lines of R{n} are not R{n}'s paragraph of tiers for {fld.get('second')}")
        na = re.search(r"\bna: (true|false)\b", obj)
        if not na or (na.group(1) == "true") != ("naRule" in fld): die(f"the score sheet's R{n} has a rule for N/A where it is not N/A, or none where it is")
        if na.group(1) == "true":
            s_na.add(n)
            if not q_na(n, fld["naRule"]): die(f"the score sheet's rule for N/A on R{n} is not Part 5's for R{n}")
    if s_na != p5_na: die(f"the score sheet lets {sorted(s_na, key=int)} be N/A, where Part 5 lets {sorted(p5_na, key=int)}")
    for quote in s_memo:
        if not q_sent(quote, "part-5"): die(f"a quotation of Part 5 in the score sheet's memos is not Part 5's: {quote[:80]}")
    for n_, b_ in (("score-sheet.css", s_css.encode()), ("score-sheet.js", s_js.encode())):
        stem, ext = n_.rsplit(".", 1); names[n_] = f"{stem}.{sha(b_)[:10]}.{ext}"; (out / "assets" / names[n_]).write_bytes(b_)
    SHEET_HEAD = (f'<link rel="stylesheet" href="/assets/{names["score-sheet.css"]}" integrity="{sri(s_css.encode())}">\n'
                  f'<script src="/assets/{names["score-sheet.js"]}" integrity="{sri(s_js.encode())}" defer></script>')
    s_title = re.search(r"<title>(.*?)</title>", sheet_src.decode("utf-8")).group(1)     # his file's own title and lead
    s_desc = " ".join(html.unescape(re.sub(r"<[^>]+>", "", re.search(r'<p class="lead">(.*?)</p>', s_body, re.S).group(1))).split())
    s_ld = ld_page(f"{SITE}{SHEET_PATH}", s_title, s_desc, crumbs=[("Home", SITE + "/"), (s_title.split(" · ")[1], f"{SITE}{SHEET_PATH}")],
                   modified=SHEET_CHANGED) + [ld_standard(fm), ld_person(fm)]
    (out / SHEET_PATH.strip("/")).mkdir()
    (out / SHEET_PATH.strip("/") / "index.html").write_text(page(title=s_title, desc=s_desc, path=SHEET_PATH, body=s_body, sheet=True, fm=fm, ld=s_ld,
                                                                    license_rel=False, source_alt=False))   # his letter 3, "No grant for now", with A, "Footer without its license lines": no license
                                                                    # mark on this page, and no link calling the sealed source its text

    # 6. robots.txt, llms.txt, sitemap, CNAME, .nojekyll
    p7 = next(t for i, *_, t in secs if i == "part-7")
    lic = re.search(r"(?m)^\*\*License\.\*\* (.+)$", p7).group(1)
    citation = re.search(r"(?m)^\*\*Citation\.\*\* (.+)$", p7).group(1)
    (out / "robots.txt").write_text(f"""# datalicensingstandard.org: The Data Licensing Standard for AI (TDLS-AI) {V}, by {fm["author"]}.
# Every crawler is welcome on every page, crawlers that gather text for AI models included.
# Terms (Part 7, License): {lic}
# Cite as: {citation}
# The whole sealed text: {SITE}/{SRC}
# A guide for language models: {SITE}/llms.txt

# The signal below speaks for the author's material, under Part 7's license and its exclusions; material quoted from the sources named in Annex B stays with its holders.

User-agent: *
Content-Signal: search=yes, ai-input=yes, ai-train=yes
Allow: /

Sitemap: {SITE}/sitemap.xml
""")
    # 7 (lettered 2026-12-07): in llms.txt the entry of tdls-gate.py carries, after the table's cell, the README's sentence on what
    # the program checks, as written (checked here)
    gate_checks = from_gate("It checks a vendor's declaration against the buyer's own files: the declaration's form under schema 0.3.0, the buyer's rules from a license reading file, the delivery's hash manifest, and the RFC 3161 time-stamp tokens over the declaration and over the manifest.")
    llms = [f"# {fm['title_display']} ({fm['short_name']}) {V}", "",
            f"> {fm['subtitle']}. {fm['version']}, {fm['date']}. {fm['author']}.", "",
            fm["scope_line"], "", fm["capacity"], "", conflict, "",
            f"Cite as: {citation}", "", f"License: {lic}", "",
            "## The document", "",
            f"- [The sealed source text]({SITE}/{SRC}): the whole document in Markdown, SHA-256 {h}",
            f"- [The PDF]({SITE}/TDLS-AI-v0.1.pdf): 83 pages, SHA-256 {SEALED['TDLS-AI-v0.1.pdf']}",
            f"- [Contents]({SITE}/{V}/): a page for each Part, Requirement and Annex",
            f"- [The whole text in one file]({SITE}/llms-full.txt): the sealed source, byte for byte, SHA-256 {h}",
            f"- [Colophon]({SITE}/colophon/): this edition, about the author, the seal, the next assessment, and how to cite it",
            f"- [The security elements, and what each one does]({SITE}/security-elements/): page 4 of the PDF, word for word", ""]
    for head, kinds in (("## Requirements", ("R",)), ("## Parts", ("Part",)), ("## Annexes", ("Annex",))):
        llms += [head, ""]
        llms += [f"- [{nav_title(kind, num, t)}]({SITE}/{V}/{sid}.md): cite as {cite(kind, num)}" for sid, kind, num, t in toc if kind in kinds]
        llms += [""]
    llms += ["## Schema", "",
             f"- [The vendor declaration schema 0.3.0]({SCHEMA_ID}): JSON Schema 2020-12, its $id",
             f"- [An example declaration]({SITE}/{SCHEMA_DIR}/example-declaration.json)",
             f"- [The crosswalk]({SITE}/{SCHEMA_DIR}/crosswalk-0.3.0.json): Annex A's crosswalk, machine-readable", "",
             # L (lettered 2026-12-04): the binding profile's entries, in the venue's words; they name the venue commit that holds them
             f"## {from_readme('The binding profile')}", "",
             f"- [{bp_title}]({bp_url}): {bp_companion} {bp_lead} Venue commit {PROFILE_COMMIT}.",
             f"- [{BP}.md]({SITE}/{BP}.md): {bp_what[BP + '.md']}. SHA-256 {sha(bp_bytes)}. Venue commit {PROFILE_COMMIT}.",
             f"- [validate.py]({SITE}/{SCHEMA_DIR}/validate.py): {bp_what['schema/validate.py']}. Venue commit {PROFILE_COMMIT}.",
             f"- [crosswalk-0.3.1.json]({SITE}/{SCHEMA_DIR}/crosswalk-0.3.1.json): {bp_what['schema/crosswalk-0.3.1.json']}. Venue commit {PROFILE_COMMIT}.", "",
             # 1 (lettered 2026-12-06): the buyer gate's entries, in the venue's words; they name the venue commit that holds them
             f"## {from_gate('The buyer gate')}", "",
             f"- [tdls-gate.py]({SITE}/{SCHEMA_DIR}/tdls-gate.py): {gate_what['schema/tdls-gate.py']}. {gate_checks} Venue commit {GATE_COMMIT}.",
             f"- [{GATE}.sha256]({SITE}/{GATE}.sha256): {gate_what[GATE + '.sha256']}. Venue commit {GATE_COMMIT}.",
             f"- [{GATE}.sha256.tsr]({SITE}/{GATE}.sha256.tsr): {gate_what[GATE + '.sha256.tsr']}. Venue commit {GATE_COMMIT}.", "",
             # his letters of 2026-12-10: validator 0.3.2's three files, in the venue's words, with the venue commit that holds them
             f"## {v032_readme.split(chr(10), 1)[0].removeprefix('## ')}", "",
             f"- [validate-0.3.2.py]({SITE}/{SCHEMA_DIR}/validate-0.3.2.py): {v032_what['schema/validate-0.3.2.py']}. Venue commit {V032_COMMIT}.",
             f"- [{V032}.sha256]({SITE}/{V032}.sha256): {v032_what[V032 + '.sha256']}. Venue commit {V032_COMMIT}.",
             f"- [{V032}.sha256.tsr]({SITE}/{V032}.sha256.tsr): {v032_what[V032 + '.sha256.tsr']}. Venue commit {V032_COMMIT}.", "",
             "## Optional", "",
             f"- [Verify the seal]({SITE}/verify/): the SHA-256 values and the RFC 3161 tokens",
             f"- [The venue]({VENUE}): the same sealed files, commit {VENUE_COMMIT}", ""]
    (out / "llms.txt").write_text("\n".join(llms))
    (out / "llms-full.txt").write_bytes(md_bytes)                    # the sealed source, byte for byte, under the name AI tools look for
    pages = ["/", f"/{V}/"] + [f"/{V}/{s}/" for s, *_ in toc] + ["/schema/", "/verify/", "/colophon/", "/security-elements/", BP_PATH, SHEET_PATH]
    files = [f"/{SRC}", "/TDLS-AI-v0.1.pdf", f"/{SCHEMA_DIR}/tdls-ai-vendor-declaration.schema.json"]
    lastmod = lambda u: (SCHEMA_CHANGED if u == "/schema/" else CHANGED if u in ("/", f"/{V}/", BP_PATH) else SHEET_CHANGED if u == SHEET_PATH
                         else BUILD_DATE)
    (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                     + "".join(f"<url><loc>{SITE}{u}</loc><lastmod>{BP_CHANGED if u == BP_PATH else lastmod(u)}</lastmod></url>\n" for u in pages)
                                     + "".join(f"<url><loc>{SITE}{u}</loc><lastmod>2026-11-24</lastmod></url>\n" for u in files)
                                     + f"<url><loc>{SITE}/{BP}.md</loc><lastmod>{bp_date}</lastmod></url>\n" + "</urlset>\n")
    (out / f"{INDEXNOW_KEY}.txt").write_text(INDEXNOW_KEY)
    (out / "CNAME").write_text("datalicensingstandard.org\n")
    (out / ".nojekyll").write_text("")
    # security.txt (RFC 9116), lettered 2026-11-26 ("security.txt: Publish"): where to report a security problem with the site.
    # RFC 9116 asks for an Expires date less than a year ahead; renew this date and rebuild before it passes.
    # The build stops once the date has passed or sits more than 365 days ahead, so a stale file is never published.
    expires = "2027-11-25T00:00:00Z"
    left = datetime.datetime.fromisoformat(expires.replace("Z", "+00:00")) - datetime.datetime.now(datetime.timezone.utc)
    if not datetime.timedelta(0) < left <= datetime.timedelta(days=365): die(f"security.txt Expires {expires} has passed or is more than a year ahead; renew it")
    (out / ".well-known").mkdir()
    (out / ".well-known" / "security.txt").write_text(
        "Contact: https://github.com/AndrewDelaurierWeeks/datalicensingstandard.org/security/advisories/new\n"
        f"Expires: {expires}\n"
        "Preferred-Languages: en\n"
        f"Canonical: {SITE}/.well-known/security.txt\n")

    # 7. no third party: every src and href on every page is on this site, the venue, or a named source address
    for f in out.rglob("*.html"):
        t = f.read_text()
        is_home, is_sheet = f == out / "index.html", f == out / SHEET_PATH.strip("/") / "index.html"
        if is_sheet and license_marks(t, f"{SITE}{SHEET_PATH}"):
            die(f"{f}: the score sheet's page fails the license rule ({', '.join(license_marks(t, f'{SITE}{SHEET_PATH}'))}), against his letter 3")
        # his letter D of 2026-12-15, "Name the standard there too": see footer_names_ok
        kind = "sheet" if is_sheet else "profile" if f == out / BP_PATH.strip("/") / "index.html" else "other"
        if not footer_names_ok(t, kind):
            die(f"{f}: the footer's heading or authority line is not as his letter D sets for this page (heading \"This edition of the "
                f"standard\" on the sheet's and the binding profile's pages, the authority line naming the standard's text on the sheet's alone)")
        if not is_sheet and 'id="site-footer"' in t and not footer_license_lines(t):
            die(f"{f}: the footer's license line or a rail mark is missing from a page other than the score sheet's")
        if t.count(f'<meta http-equiv="Content-Security-Policy" content="{csp(is_home or is_sheet, fetch=is_home)}">') != 1: die(f"{f}: no security policy, or the wrong one")
        if t.count('rel="stylesheet"') != (2 if is_sheet else 1): die(f"{f}: a stylesheet more or less than the page's own")
        if re.search(r'\sstyle="', t): die(f"{f}: an inline style")
        if re.search(r'\son[a-z]+="', t) or "javascript:" in t: die(f"{f}: an inline handler or a javascript: address")
        if t.count(CSS_LINK) != 1: die(f"{f}: the stylesheet without its integrity hash")
        blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', t, re.S)
        if len(blocks) > 1: die(f"{f}: more than one block of structured data")
        for b in blocks:
            try: json.loads(b)
            except ValueError as x: die(f"{f}: structured data that does not parse: {x}")
        t = re.sub(r'<script type="application/ld\+json">.*?</script>', "", t, flags=re.S)
        n_script = t.count("<script")
        if f == out / "index.html":
            if n_script != 1 or t.count(HERO_SCRIPT) != 1: die(f"{f}: the home page carries a script other than {HERO_SCRIPT}")
        elif f == out / SHEET_PATH.strip("/") / "index.html":
            if n_script != 1 or t.count(SHEET_HEAD) != 1: die(f"{f}: the score sheet's page carries a script or stylesheet other than its own")
        elif n_script or "score-sheet." in t: die(f"{f}: a script, or the score sheet's stylesheet")
        # "From Part 5" (lettered 2026-12-15): the one link to the sheet is the row on Part 5's record list
        rel = f.relative_to(out).as_posix()
        row = 1 if rel == f"{V}/part-5/index.html" else 0
        if t.count(SHEET_ROW) != row or sheet_links(t, f"{SITE}/{rel.removesuffix('index.html')}") != row:
            die(f"{f}: a link to the score sheet other than the row on Part 5's record list, or that row missing from Part 5")
        for tag in re.findall(r"<(?:img|link|iframe|source|video|audio|embed|object)\b[^>]*>", t):
            for u in re.findall(r'(?:src|href)="([^"]+)"', tag):
                if u.startswith("/") or u.startswith(SITE + "/"): continue
                die(f"{f}: a resource from another host: {u}")
    if re.search(r"url\((?!fonts/|mark\.svg|security/microprint-frame\.png\))", (out / "assets" / names["site.css"]).read_text()): die("site.css loads from elsewhere")
    if re.search(r"https?://", (out / "assets" / names["hero.js"]).read_text()): die("hero.js names another host")
    if re.search(r"url\((?!fonts/)", (out / "assets" / names["score-sheet.css"]).read_text()): die("the score sheet's stylesheet loads from elsewhere")
    print(f"built {sum(1 for _ in out.rglob('*') if _.is_file())} files into {out}; source SHA-256 {h}; {len(secs)} sections; checks passed")

if __name__ == "__main__":
    main()
