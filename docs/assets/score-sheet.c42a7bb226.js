(() => {
"use strict";
/* F-1 to F-10 as recommended (his letter of 2026-12-11, "All as recommended") */

/* ═══════════════════════════════════════════════════════════════════════════
   1. CANONICAL TDLS-AI v0.1 SPECIFICATION & CRYPTOGRAPHIC PRIMITIVES
   ═══════════════════════════════════════════════════════════════════════════ */
const SRC = "e2a4c2f89cb919f0757333c8b96200dd389d23674a35e627c2e5e4cc4ae29ea1";
const KEY_STATE = "tdls-ai-v0.1-sovereign-ledger-active";
const KEY_VAULT = "tdls-ai-v0.1-sovereign-ledger-vault";
const KEY_PREFS = "tdls-ai-v0.1-sovereign-ledger-prefs";
const MAX_BYTES = 2000000;
const NR = "not recorded";

const REQ = [
  { id: "R1", name: "Provenance and custody", kind: "tier", na: false, unknown: true,
    second: "the sensor-record block",
    tiers: "D: the statement and the manifest. M: the manifest verified by the buyer against the delivery, and the time-stamp token verified. A: the manifest, token and provenance statement attested by an independent party. For an environment run for the buyer, M: the time-stamp token verified; the environment reports its build digest at the start of each run, and the buyer records that the digest reported equals the digest declared. The digest reported is the environment's own report.",
    secondTiers: "D: every required field declared, each measured field declared or marked \"not-measured\" (label agreement is left out where it was not measured), and each conditional field declared or marked \"not-present\" or \"not-done\". M: the measured fields (synchronization offset, dropped frames, gaps, episodes discarded, and label agreement where it was measured) backed by the vendor's measurement on a stated sample of episodes, or recomputed by the buyer from the timestamps delivered; the calibration files, where cameras were used, delivered and checked on a sample. A: the measured fields and the consent and de-identification records attested by an independent party on a sample it drew." },
  { id: "R2", name: "Rights and consent basis", kind: "tier", na: false, unknown: true,
    second: "contributor agreements",
    tiers: "D: the statements. M: the exclusion log produced from the vendor's system, with counts and dates. A: the statements and the log attested by an independent party who sampled the records.",
    secondTiers: "D: the agreement template, the count of contributors in the delivery and the count who signed it. M: the two counts produced from the vendor's system. A: the counts attested on a sample." },
  { id: "R3", name: "De-identification as a measurement", kind: "tier", na: true,
    naRule: "N/A when nothing is described as de-identified and none of its paragraphs on synthetic data, sensor records or RL environments applies.",
    tiers: "D: the declaration fields stated (attacker assumed, method, sample, date, person, residual), with \"not measured\" and \"unknown\" permitted. M: the measurement record attached, or the measurement verified by the buyer. A: the measurement reproduced or verified by an independent party on a sample that party drew." },
  { id: "R4", name: "Independence of attestation", kind: "met", na: true,
    naRule: "N/A when no attestation is offered.",
    tiers: "Met or not met. When no attestation is offered, R4 is not applicable and is excluded from the total. When an attestation is offered and is independent under the rule above, R4 is met. When it is offered and is not independent, R4 is not met and the attestation is disregarded, and the requirements it supported are scored on the vendor's own evidence." },
  { id: "R5", name: "Evidence package", kind: "tier", na: false,
    tiers: "D: the package complete. M: the package verified by the buyer (hashes recomputed, token verified, declaration validated against the schema). A: the package attested by an independent party. For an environment run for the buyer, M: the buyer recomputes the hashes of the files it received, verifies the token, validates the declaration against the schema and checks the reported build digest as in R1." },
  { id: "R6", name: "Health data", kind: "tier", na: true,
    naRule: "N/A when no component contains or is derived from health information.",
    tiers: "D: the method named and the documentation delivered. M: for an expert determination, its sample and results reproduced by the buyer; for safe harbor, identifier removal verified on a sample. A: the determination or the removal attested by an independent party. For data inside an environment run for the buyer, M: the vendor runs the check on a sample the buyer names and gives the buyer the record." },
  { id: "R7", name: "Term and re-measurement", kind: "tier", na: true,
    naRule: "N/A when the delivery is one-time and none of its sentences on RL environments or sensor records applies.",
    tiers: "D: the interval stated. M: a declaration per delivery with the change log. A: the interval and the per-delivery declarations attested." },
  { id: "R8", name: "Evaluation data", kind: "tier", na: true,
    naRule: "N/A when the delivery is not intended for evaluation and none of its paragraphs on synthetic data or RL environments applies.",
    tiers: "D: the statements. M: the overlap check attached. A: the distribution history and overlap check attested. For an RL environment sold or licensed for training, M: the signed offer or contract clause that states the exclusivity terms, attached, including terms of none. The statement of prior distribution is the vendor's own statement at D and at M, and R8 reaches A only when it is attested." },
  { id: "R9", name: "Deletion propagation", kind: "tier", na: false,
    tiers: "D: the procedure stated. M: the log produced from the vendor's system; a suppression log or receipt for each delivery, time-stamped under RFC 3161 and verifiable without the vendor or any party acting for it, is such a log. A: the procedure and log attested. The time stamp on a log evidences that the log's content existed in that form before the time stated, on trust in the authority that issued it; whether the content is accurate is a separate question, which the time stamp leaves open. Whoever issued a log or receipt, it is the vendor's evidence at M, and it reaches A only when an attester that meets R4 attests it." },
  { id: "R10", name: "Disclosure of relationships", kind: "met", na: false,
    tiers: "One tier: the disclosure is either complete and signed, or the vendor has not met R10." },
  { id: "R11", name: "Financial and payment data", kind: "tier", na: true,
    naRule: "N/A when no component contains or derives from any of its three classes and the search that supports that answer is recorded.",
    tiers: "D: the classes present named and the documents delivered. M: the absence of sensitive authentication data and the unreadability of PAN verified on a sample by the buyer (pattern search for PAN formats with a Luhn check, for track-data and verification-code field names, and for correlatable forms of the same PAN); the 6802 and 1681b bases checked against the agreements and certifications delivered. A: the verification attested by an independent party under R4. For data inside an environment run for the buyer, M: the vendor runs the search on a sample the buyer names and gives the buyer the record, and the 6802 and 1681b bases are checked as the general line states." },
  { id: "R12", name: "Hosted environments", kind: "tier", na: true,
    naRule: "N/A when the delivery contains no RL environment, or the buyer's agent runs only on systems the buyer controls and no trace or output leaves them.",
    tiers: "D: the statement. M: before the first run, the retention and deletion settings in force for the buyer's runs, exported from the system of each party that will hold the traces; after the first run, the record of what was kept and deleted for the buyer's own runs. No other customer's records are shown. A: the statement and the record attested by an independent party." }
];

const RANK = { none: 0, D: 1, M: 2, A: 3 };
const PTS  = { none: 0, D: 1, M: 2, A: 3, met: 3, notmet: 0 };
const SHOW = { none: "none", D: "D", M: "M", A: "A", met: "met", notmet: "not met", NA: "N/A", absent: "not in delivery" };
const UNSHOW = { "none": "none", "D": "D", "M": "M", "A": "A", "met": "met", "not met": "notmet", "N/A": "NA", "not in delivery": "absent" };
const THRESH = {
  training: "Suggested, for a purchase intended for training a released model",
  evaluation: "Suggested, for a purchase used in evaluation",
  own: "The buyer's own"
};

const EXAMPLE = {
  vendor: "Example vendor", delivery: "Example delivery, November 2026", declaration_id: "example-0001", manifest_hash: "",
  deid_claim: "no", thresholds: "training", thresholds_own: "", scored_by: "Data acquisition lead", date: "2026-11-25",
  reviewed_by: "", review_date: "", custody_ref: "",
  rows: {
    R1: { tier: "M", second_tier: "D", unknown: false, evidence: "yes", assertion: "no", note: "General line M; sensor-record block D. Calibration files not yet received." },
    R2: { tier: "D", second_tier: "absent", unknown: false, evidence: "yes", assertion: "no", note: "" },
    R3: { tier: "NA", evidence: "", assertion: "", note: "Nothing described as de-identified." },
    R4: { tier: "NA", evidence: "", assertion: "", note: "No attestation offered." },
    R5: { tier: "M", evidence: "yes", assertion: "no", note: "Hashes recomputed; token verified." },
    R6: { tier: "NA", evidence: "", assertion: "", note: "No health information in any component." },
    R7: { tier: "D", evidence: "yes", assertion: "no", note: "" },
    R8: { tier: "NA", evidence: "", assertion: "", note: "Not intended for evaluation." },
    R9: { tier: "D", evidence: "yes", assertion: "no", note: "" },
    R10: { tier: "met", evidence: "yes", assertion: "no", note: "" },
    R11: { tier: "NA", evidence: "", assertion: "", note: "Search recorded; none of the three classes." },
    R12: { tier: "D", evidence: "no", assertion: "yes", note: "Stated that traces are deleted after each run; no settings exported." }
  }
};

/* Pure-JS FIPS 180-4 SHA-256 (works identically offline and on file:// origins) */
const sha256Bytes = (() => {
  const isPrime = (n) => { for (let d = 2; d * d <= n; d++) if (n % d === 0) return false; return n > 1; };
  const H0 = [], K = [];
  for (let n = 2; K.length < 64; n++) {
    if (!isPrime(n)) continue;
    if (H0.length < 8) H0.push(((Math.sqrt(n) % 1) * 4294967296) >>> 0);
    K.push(((Math.cbrt(n) % 1) * 4294967296) >>> 0);
  }
  const rotr = (x, n) => (x >>> n) | (x << (32 - n));
  return (bytes) => {
    const len = bytes.length, bitLen = len * 8;
    const padLen = ((len + 9 + 63) >> 6) << 6;
    const m = new Uint8Array(padLen);
    m.set(bytes);
    m[len] = 0x80;
    const dv = new DataView(m.buffer);
    dv.setUint32(padLen - 8, Math.floor(bitLen / 4294967296), false);
    dv.setUint32(padLen - 4, bitLen >>> 0, false);
    let [a0, b0, c0, d0, e0, f0, g0, h0] = H0;
    const w = new Uint32Array(64);
    for (let i = 0; i < padLen; i += 64) {
      for (let t = 0; t < 16; t++) w[t] = dv.getUint32(i + t * 4, false);
      for (let t = 16; t < 64; t++) {
        const s0 = rotr(w[t - 15], 7) ^ rotr(w[t - 15], 18) ^ (w[t - 15] >>> 3);
        const s1 = rotr(w[t - 2], 17) ^ rotr(w[t - 2], 19) ^ (w[t - 2] >>> 10);
        w[t] = (w[t - 16] + s0 + w[t - 7] + s1) >>> 0;
      }
      let a = a0, b = b0, c = c0, d = d0, e = e0, f = f0, g = g0, h = h0;
      for (let t = 0; t < 64; t++) {
        const S1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
        const ch = (e & f) ^ (~e & g);
        const t1 = (h + S1 + ch + K[t] + w[t]) >>> 0;
        const S0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
        const maj = (a & b) ^ (a & c) ^ (b & c);
        const t2 = (S0 + maj) >>> 0;
        h = g; g = f; f = e; e = (d + t1) >>> 0; d = c; c = b; b = a; a = (t1 + t2) >>> 0;
      }
      a0 = (a0 + a) >>> 0; b0 = (b0 + b) >>> 0; c0 = (c0 + c) >>> 0; d0 = (d0 + d) >>> 0;
      e0 = (e0 + e) >>> 0; f0 = (f0 + f) >>> 0; g0 = (g0 + g) >>> 0; h0 = (h0 + h) >>> 0;
    }
    return [a0, b0, c0, d0, e0, f0, g0, h0].map((v) => v.toString(16).padStart(8, "0")).join("");
  };
})();
const sha256Str = (str) => sha256Bytes(new TextEncoder().encode(str));
const canonicalJSON = (v) => {
  if (v === null || typeof v !== "object") return JSON.stringify(v);
  if (Array.isArray(v)) return "[" + v.map(canonicalJSON).join(",") + "]";
  return "{" + Object.keys(v).sort().map((k) => JSON.stringify(k) + ":" + canonicalJSON(v[k])).join(",") + "}";
};

const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const el = (tag, attrs = {}, children = []) => {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") n.className = v;
    else if (k === "text") n.textContent = v;
    else if (v !== undefined && v !== null && v !== false) n.setAttribute(k, v === true ? "" : String(v));
  }
  for (const c of children) n.append(typeof c === "string" ? document.createTextNode(c) : c);
  return n;
};
const radioVal = (n) => { const e = $$(`input[name="${n}"]`).find((i) => i.checked); return e ? e.value : ""; };
const blank = () => ({
  vendor: "", delivery: "", declaration_id: "", manifest_hash: "", deid_claim: "",
  thresholds: "training", thresholds_own: "", scored_by: "", date: "",
  reviewed_by: "", review_date: "", custody_ref: "", rows: {}
});

/* ═══════════════════════════════════════════════════════════════════════════
   2. DECLARATIVE DOM CONSTRUCTION
   ═══════════════════════════════════════════════════════════════════════════ */
function buildUI() {
  const railNav = $("[data-rail-nav]");
  const ledger = $("[data-ledger]");

  for (const q of REQ) {
    railNav.append(el("li", {}, [
      el("a", { href: "#" + q.id, "data-nav": q.id }, [
        el("span", { class: "id", text: q.id }),
        el("span", { text: q.name }),
        el("span", { class: "wdot", title: "Integrity alert on this row" }),
        el("span", { class: "chip", "data-chip": q.id })
      ])
    ]));

    const opts = q.kind === "met"
      ? [
          { v: "met", b: "met", i: "Satisfied", em: "= 3", w2: true },
          { v: "notmet", b: "not met", i: "Failed", em: "= 0", w2: true },
          ...(q.na ? [{ v: "NA", b: "N/A", i: "Excluded", em: "excl.", w2: true }] : [])
        ]
      : [
          { v: "none", b: "none", i: "No tier", em: "= 0", w2: true },
          { v: "D", b: "D", i: "Declared", em: "= 1" },
          { v: "M", b: "M", i: "Measured", em: "= 2" },
          { v: "A", b: "A", i: "Attested", em: "= 3" },
          ...(q.na ? [{ v: "NA", b: "N/A", i: "Not applicable", em: "excl.", w2: true }] : [])
        ];

    const cardCountClass = opts.length === 4 ? "n4" : opts.length === 3 ? "n3" : opts.length === 2 ? "n2" : "";
    const cardsEl = el("span", { class: ("cards " + cardCountClass).trim(), role: "radiogroup", "aria-label": q.id + " tier reached" },
      opts.map((o) => el("label", { class: `o-${o.v}` + (o.w2 ? " w2" : "") }, [
        el("input", { type: "radio", name: q.id + "-tier", value: o.v }),
        el("span", {}, [
          el("span", { class: "tier-top" }, [el("b", { text: o.b }), el("em", { text: o.em })]),
          el("i", { text: o.i })
        ])
      ]))
    );

    const rulesEl = el("details", { class: "rules", open: true, "data-rule-box": "" }, [
      el("summary", { text: `Part 3 Tier Criteria · ${q.id}` }),
      el("div", { class: "rules-body" }, [
        el("p", { text: q.tiers }),
        ...(q.naRule ? [el("p", { class: "rules-na" }, [el("strong", { text: "Applicability: " }), q.naRule])] : [])
      ])
    ]);

    const moreEl = el("div", { class: "more" }, [
      el("div", { class: "field" }, [
        el("span", { class: "l", text: "Evidence present" }),
        el("span", { class: "seg box", role: "radiogroup", "aria-label": q.id + " evidence present" }, [
          el("label", { class: "o-yes" }, [el("input", { type: "radio", name: q.id + "-evidence", value: "yes" }), el("span", { text: "Yes" })]),
          el("label", { class: "o-no" }, [el("input", { type: "radio", name: q.id + "-evidence", value: "no" }), el("span", { text: "No" })])
        ])
      ]),
      el("div", { class: "field as" }, [
        el("span", { class: "l", text: "Assertion recorded" }),
        el("span", { class: "seg box", role: "radiogroup", "aria-label": q.id + " assertion recorded" }, [
          el("label", { class: "o-yes" }, [el("input", { type: "radio", name: q.id + "-assertion", value: "yes" }), el("span", { text: "Yes" })]),
          el("label", { class: "o-no" }, [el("input", { type: "radio", name: q.id + "-assertion", value: "no" }), el("span", { text: "No" })])
        ])
      ]),
      el("label", { class: "field" }, [
        el("span", { class: "l", text: "Notes & Evidence Rationale" }),
        el("textarea", { class: "note", name: q.id + "-note", rows: "1", "aria-label": q.id + " notes", placeholder: "Record evidence references, sample details, or rationale" })
      ])
    ]);

    const secEl = q.second ? el("div", { class: "sec-block" }, [
      el("details", { class: "rules", open: true, "data-rule-box": "" }, [
        el("summary", { text: `Secondary Tier Criteria · ${q.second}` }),
        el("div", { class: "rules-body" }, [el("p", { text: q.secondTiers })])
      ]),
      el("div", { class: "sec-bar" }, [
        el("span", { class: "l", text: `Tiers for ${q.second}` }),
        el("span", { class: "seg box", role: "radiogroup", "aria-label": `Tiers for ${q.second}` }, [
          { v: "absent", t: "Not in delivery" }, { v: "none", t: "None" }, { v: "D", t: "D" }, { v: "M", t: "M" }, { v: "A", t: "A" }
        ].map((o) => el("label", { class: "o-" + o.v }, [
          el("input", { type: "radio", name: q.id + "-second", value: o.v }),
          el("span", { text: o.t })
        ])))
      ])
    ]) : null;

    ledger.append(el("article", { class: "rq", id: q.id, "data-row": q.id, "aria-labelledby": "h-" + q.id }, [
      el("div", { class: "rq-head" }, [
        el("div", {}, [
          el("div", { class: "rq-id-row" }, [
            el("span", { class: "rq-id", text: q.id }),
            el("span", { class: "flag-badge flag-cap", "data-flag-cap": q.id, hidden: true, text: "Assertion Cap → 0" }),
            el("span", { class: "flag-badge flag-low", "data-flag-low": q.id, hidden: true }),
            el("span", { class: "flag-badge flag-lint", "data-flag-lint": q.id, hidden: true, text: "Check Alert" })
          ]),
          el("h2", { class: "rq-title", id: "h-" + q.id, text: q.name })
        ]),
        el("div", { class: "pt-box tnum" }, [
          el("b", { "data-o": q.id + "-pts" }),
          el("small", { text: "of 3" })
        ])
      ]),
      rulesEl,
      cardsEl,
      moreEl,
      el("div", { class: "meta-foot" }, [
        ...(q.unknown ? [el("label", { class: "chk unk" }, [
          el("input", { type: "checkbox", name: q.id + "-unknown" }),
          el("span", { text: 'Vendor gave an answer of "unknown" (fails suggested threshold)' })
        ])] : [el("span")]),
        el("span", { class: "why", "data-o": q.id + "-why" })
      ]),
      ...(secEl ? [secEl] : []),
      el("div", { class: "print-only print-row-summary", "data-print-row": q.id }),
      el("div", { class: "print-only print-row-notes", "data-print-note": q.id })
    ]));
  }
}

/* ═══════════════════════════════════════════════════════════════════════════
   3. STATE READ / WRITE & NORMATIVE PART 5 SCORING ENGINE
   ═══════════════════════════════════════════════════════════════════════════ */
const TEXT_KEYS = ["vendor", "delivery", "declaration_id", "manifest_hash", "thresholds_own", "scored_by", "date", "reviewed_by", "review_date", "custody_ref"];

function readState() {
  const s = blank();
  for (const k of TEXT_KEYS) { const e = $(`[name="${k}"]`); if (e) s[k] = e.value; }
  s.deid_claim = radioVal("deid_claim");
  s.thresholds = radioVal("thresholds") || "training";
  for (const q of REQ) {
    const u = $(`[name="${q.id}-unknown"]`), n = $(`[name="${q.id}-note"]`);
    const tier = radioVal(q.id + "-tier");
    s.rows[q.id] = {
      tier,
      evidence: tier === "NA" ? "" : radioVal(q.id + "-evidence"),
      assertion: tier === "NA" ? "" : radioVal(q.id + "-assertion"),
      note: n ? n.value : ""
    };
    if (q.second) s.rows[q.id].second_tier = radioVal(q.id + "-second");
    if (q.unknown) s.rows[q.id].unknown = !!(u && u.checked);
  }
  return s;
}

function writeState(s) {
  for (const k of TEXT_KEYS) { const e = $(`[name="${k}"]`); if (e) e.value = s[k] || ""; }
  const setR = (n, v) => $$(`input[name="${n}"]`).forEach((i) => { i.checked = i.value === v; });
  setR("deid_claim", s.deid_claim || "");
  setR("thresholds", s.thresholds || "training");
  for (const q of REQ) {
    const r = (s.rows || {})[q.id] || {};
    setR(q.id + "-tier", r.tier || "");
    setR(q.id + "-evidence", r.evidence || "");
    setR(q.id + "-assertion", r.assertion || "");
    if (q.second) setR(q.id + "-second", r.second_tier || "");
    const u = $(`[name="${q.id}-unknown"]`); if (u) u.checked = !!r.unknown;
    const n = $(`[name="${q.id}-note"]`); if (n) n.value = r.note || "";
  }
}

function scoreState(s) {
  const res = {};
  let total = 0, applicable = 0, assertions = 0, open = 0;
  for (const q of REQ) {
    const r = s.rows[q.id] || {};
    const o = { id: q.id, tier: r.tier || "", eff: "", points: null, status: "open", capped: false, lower: false, rank: 0, why: "" };
    res[q.id] = o;
    if (r.tier === "NA") { o.status = "na"; o.eff = "NA"; continue; }
    applicable++;
    if (!r.tier) { open++; continue; }
    if (q.second && !r.second_tier) { open++; o.why = "the line for " + q.second + " is not yet answered"; continue; }
    let eff = r.tier;
    if (q.second && r.second_tier in RANK && eff in RANK && RANK[r.second_tier] < RANK[eff]) eff = r.second_tier;
    o.eff = eff;
    o.lower = eff !== r.tier;
    o.capped = r.assertion === "yes";
    if (o.capped) assertions++;
    o.points = o.capped ? 0 : PTS[eff];
    o.rank = q.kind === "met" ? (eff === "met" && !o.capped ? 3 : 0) : (o.capped ? 0 : RANK[eff]);
    const reasons = [];
    if (o.capped) reasons.push("assertion recorded: capped at 0");
    if (o.lower) reasons.push(`scored at lower tier (${SHOW[eff]}) per ${q.second}`);
    o.why = reasons.join(" · ");
    o.status = "scored";
    total += o.points;
  }
  const maximum = 3 * applicable;
  const pct = maximum > 0 ? Math.round((total / maximum) * 100) : 0;
  return { res, total, maximum, pct, applicable, assertions, open, conds: evalConditions(s, res) };
}

function evalConditions(s, res) {
  if (s.thresholds === "own") return [];
  const at = (id, min) => { const o = res[id]; if (o.status === "open") return null; if (o.status === "na") return true; return o.rank >= min; };
  const all = (xs) => xs.includes(false) ? false : xs.includes(null) ? null : true;
  const C = [];
  C.push(["Every applicable requirement at D or better", all(REQ.filter((q) => q.kind === "tier").map((q) => at(q.id, 1)))]);
  C.push(['No answer of "unknown" on R1 or R2', s.rows.R1.unknown || s.rows.R2.unknown ? false : (res.R1.status === "open" || res.R2.status === "open" ? null : true)]);
  C.push(["R1 and R5 at M or better", all([at("R1", 2), at("R5", 2)])]);
  const claim = s.deid_claim, r3 = res.R3;
  C.push([
    claim === "yes" ? "R3 at M or better where a de-identification claim is made"
      : claim === "no" ? "R3 at D or better where it applies without one"
      : "R3 at M or better where a de-identification claim is made, and at D or better where it applies without one",
    r3.status === "na" ? claim !== "yes" : (r3.status === "open" || !claim ? null : at("R3", claim === "yes" ? 2 : 1))
  ]);
  C.push(["R4 met where it applies", at("R4", 3)]);
  C.push(["R10 met", at("R10", 3)]);
  C.push(["R11 at M or better where it applies", at("R11", 2)]);
  if (s.thresholds === "evaluation") C.push(["R8 at M or better", res.R8.status === "na" ? false : at("R8", 2)]);
  return C.map(([text, v]) => ({ text, status: v === true ? "met" : v === false ? "not met" : "open" }));
}

/* ═══════════════════════════════════════════════════════════════════════════
   4. FORENSIC CROSS-RULE INTEGRITY LINTER (NON-BLOCKING)
   ═══════════════════════════════════════════════════════════════════════════ */
function runLinter(s, x) {
  const alerts = [];
  const aRows = REQ.filter((q) => q.kind === "tier" && s.rows[q.id].tier === "A").map((q) => q.id);

  if (s.rows.R4.tier === "notmet" && aRows.length) {
    alerts.push({ row: "R4", sev: "critical", msg: `R4 is "not met" (non-independent attestation), yet ${aRows.join(", ")} ${aRows.length > 1 ? "are" : "is"} scored Tier A. Per Part 3, disregard the attestation and rescore on vendor evidence.` });
  }
  if (s.rows.R4.tier === "NA" && aRows.length) {
    alerts.push({ row: "R4", sev: "critical", msg: `R4 is marked N/A ("no attestation offered"), contradicting Tier A on ${aRows.join(", ")}.` });
  }
  if (s.deid_claim === "yes" && s.rows.R3.tier === "NA") {
    alerts.push({ row: "R3", sev: "critical", msg: `R3 cannot be N/A where a de-identification claim is made (Part 5's rule for R3).` });
  }
  for (const q of REQ) {
    const r = s.rows[q.id];
    if ((r.tier === "M" || r.tier === "A") && r.evidence === "no") {
      alerts.push({ row: q.id, sev: "critical", msg: `${q.id} is scored ${r.tier} (${r.tier === "M" ? "Measured" : "Attested"}), but "Evidence present" is marked No.` });
    }
    if (r.tier === "NA" && !r.note.trim()) {
      alerts.push({ row: q.id, sev: "warn", msg: `${q.id} is marked N/A with blank Notes. Part 5 requires recording the reason${q.id === "R11" ? " (and the supporting search for R11)" : ""}.` });
    }
  }
  const missingMeta = [];
  if (!s.vendor.trim()) missingMeta.push("the vendor");
  if (!s.delivery.trim()) missingMeta.push("the delivery");
  if (!s.scored_by.trim()) missingMeta.push("the scorer");
  if (!s.date.trim()) missingMeta.push("the score date");
  if (missingMeta.length && x.open < 12) {
    alerts.push({ row: "closing", sev: "warn", msg: `Fill in ${joinList(missingMeta)} before you file the record.` });
  }
  return alerts;
}

/* ═══════════════════════════════════════════════════════════════════════════
   5. CANONICAL EXPORT RECORD & CRYPTOGRAPHIC SEAL
   ═══════════════════════════════════════════════════════════════════════════ */
function buildRecord(s, x) {
  const core = {
    sheet: "The scoring sheet, TDLS-AI v0.1 Part 5",
    edition: "Omega · The Sovereign Ledger",
    source_sha256: SRC,
    vendor: s.vendor,
    delivery: s.delivery,
    declaration_id: s.declaration_id,
    manifest_hash: s.manifest_hash,
    de_identification_claim_made: s.deid_claim || null,
    requirements: REQ.map((q) => {
      const r = s.rows[q.id], o = x.res[q.id];
      const out = { requirement: q.id, name: q.name, tier_reached: r.tier ? SHOW[r.tier] : null };
      if (q.second) out.second_tier = { form: q.second, tier: r.second_tier ? SHOW[r.second_tier] : null };
      if (q.unknown) out.answer_of_unknown = !!r.unknown;
      Object.assign(out, {
        evidence_present: r.evidence || null,
        assertion_recorded: r.assertion || null,
        scored_tier: o.eff ? SHOW[o.eff] : null,
        points: o.points,
        notes: r.note
      });
      return out;
    }),
    total: x.total,
    maximum: x.maximum,
    applicable_requirements: x.applicable,
    thresholds_used: s.thresholds === "own"
      ? { kind: THRESH.own, text: s.thresholds_own }
      : { kind: THRESH[s.thresholds], conditions: x.conds },
    scored_by: s.scored_by,
    date: s.date,
    counsel_review: { reviewed_by: s.reviewed_by || null, review_date: s.review_date || null, custody_ref: s.custody_ref || null },
    attribution: "From The Data Licensing Standard for AI (TDLS-AI) v0.1 (Weeks, 2026), CC BY 4.0. The thresholds, and the judgment on any dataset, are the buyer's; the document contains no legal advice."
  };
  return Object.assign({}, core, { record_sha256: sha256Str(canonicalJSON(core)) });
}

/* ═══════════════════════════════════════════════════════════════════════════
   6. REACTIVE PAINT ENGINE (UI + RAIL + LINTER + PRINT MIRRORS + SEAL)
   ═══════════════════════════════════════════════════════════════════════════ */
let activeFilter = "all";
let lastComputedHash = "";

function updateHashMatchUI() {
  const badge = $("[data-hash-match]");
  if (!badge) return;
  if (!lastComputedHash) { badge.textContent = "Idle"; badge.className = "match-tag neutral"; return; }
  const declared = ($('[name="manifest_hash"]').value || "").trim().toLowerCase();
  if (!declared) { badge.textContent = "Computed"; badge.className = "match-tag neutral"; }
  else if (declared === lastComputedHash) { badge.textContent = "Exact Match"; badge.className = "match-tag ok"; }
  else { badge.textContent = "Mismatch"; badge.className = "match-tag bad"; }
}

function paint() {
  const s = readState();
  const x = scoreState(s);
  const alerts = runLinter(s, x);
  const rec = buildRecord(s, x);
  const alertRows = new Set(alerts.map((a) => a.row));

  const mh = s.manifest_hash.trim();
  const hint = $('[data-o="hash-hint"]');
  if (hint) {
    if (!mh) { hint.textContent = ""; hint.className = "hash-hint"; }
    else if (/^[0-9a-f]{64}$/i.test(mh)) { hint.textContent = "✓ Valid 64-hex SHA-256 format"; hint.className = "hash-hint ok"; }
    else { hint.textContent = `Format notice: ${mh.length} chars (SHA-256 expects 64 hex)`; hint.className = "hash-hint warn"; }
  }
  updateHashMatchUI();

  for (const q of REQ) {
    const r = s.rows[q.id], o = x.res[q.id];
    const row = $(`[data-row="${q.id}"]`);
    row.dataset.status = o.status;
    row.dataset.eff = o.eff || "";
    row.classList.toggle("is-capped", o.capped);
    row.classList.toggle("is-lower", o.lower);

    const hasIssue = o.capped || o.lower || o.eff === "none" || o.eff === "notmet" || (q.unknown && r.unknown) || alertRows.has(q.id);
    const showRow = activeFilter === "all"
      || (activeFilter === "issues" && hasIssue)
      || (activeFilter === "open" && o.status === "open")
      || (activeFilter === "applicable" && o.status !== "na")
      || (activeFilter === "na" && o.status === "na");
    row.classList.toggle("is-filtered-out", !showRow);

    $(`[data-o="${q.id}-pts"]`).textContent = o.points === null ? "" : String(o.points);
    $(`[data-o="${q.id}-why"]`).textContent = o.why;
    $(`[data-flag-cap="${q.id}"]`).hidden = !o.capped;
    const lowFlag = $(`[data-flag-low="${q.id}"]`);
    lowFlag.hidden = !o.lower;
    if (o.lower) lowFlag.textContent = `${SHOW[r.tier]} → ${SHOW[o.eff]}`;
    $(`[data-flag-lint="${q.id}"]`).hidden = !alertRows.has(q.id);

    for (const k of ["evidence", "assertion"]) {
      $$(`input[name="${q.id}-${k}"]`).forEach((i) => {
        i.disabled = o.status === "na";
        if (i.disabled) i.checked = false;
      });
    }
    const noteEl = $(`[name="${q.id}-note"]`);
    if (noteEl) {
      noteEl.placeholder = o.status === "na"
        ? (q.id === "R11" ? "Required: record the search confirming none of the three classes apply" : "Required: state the reason this requirement does not apply")
        : "Record evidence references, sample details, or rationale";
    }

    const chip = $(`[data-chip="${q.id}"]`);
    if (chip) {
      chip.dataset.eff = o.eff || "";
      chip.classList.toggle("is-capped", o.capped);
      chip.textContent = o.status === "na" ? "N/A" : o.status !== "scored" ? "·" : o.capped ? "CAP" : ({ none: "0", D: "D", M: "M", A: "A", met: "MET", notmet: "NO" })[o.eff];
    }
    const navA = $(`[data-nav="${q.id}"]`);
    if (navA) navA.classList.toggle("has-alert", alertRows.has(q.id));

    // Synchronized E-Discovery Print-Mirror DOM
    const pr = $(`[data-print-row="${q.id}"]`);
    if (pr) {
      const parts = [
        `Tier: ${r.tier ? SHOW[r.tier] : "[open]"}`,
        ...(q.second ? [`${q.second}: ${r.second_tier ? SHOW[r.second_tier] : "[open]"}`] : []),
        `Scored: ${o.status === "na" ? "N/A (excluded)" : o.status === "open" ? "Open" : `${o.capped ? "0 (CAPPED BY ASSERTION)" : SHOW[o.eff]} [${o.points}/3]`}`,
        ...(o.status !== "na" ? [`Evidence: ${r.evidence || "[open]"}`, `Assertion: ${r.assertion || "[open]"}`] : []),
        ...(q.unknown && r.unknown ? ['Unknown: YES'] : [])
      ];
      pr.textContent = parts.join("  |  ");
    }
    const pn = $(`[data-print-note="${q.id}"]`);
    if (pn) {
      pn.textContent = r.note.trim() ? `Notes: ${r.note.trim()}` : "";
      pn.hidden = !r.note.trim();
    }
  }

  const put = (k, v) => $$(`[data-o="${k}"]`).forEach((e) => { e.textContent = v; });
  put("total", x.total);
  put("maximum", x.maximum);
  put("applicable", x.applicable);
  put("assertions", x.assertions);
  put("open", x.open);
  put("seal-short", rec.record_sha256.slice(0, 12));
  put("seal-full", rec.record_sha256);

  const meter = $("[data-meter]");
  if (meter) meter.style.width = x.pct + "%";

  const notMet = x.conds.filter((c) => c.status === "not met").length;
  const pend = x.conds.filter((c) => c.status === "open").length;
  const verdict = s.thresholds === "own" ? "The buyer's own thresholds"
    : notMet ? `${notMet} of ${x.conds.length} conditions not met`
    : pend ? `${pend} of ${x.conds.length} conditions open`
    : `All ${x.conds.length} conditions met`;
  const vState = s.thresholds === "own" ? "own" : notMet ? "not" : pend ? "open" : "met";
  put("verdict", verdict);
  $$("[data-verdict]").forEach((e) => { e.dataset.verdict = vState; });
  $$("[data-own]").forEach((e) => { e.hidden = s.thresholds !== "own"; });

  const ulFull = $("[data-conds]");
  const ulMini = $("[data-mini-conds]");
  ulFull.textContent = "";
  ulMini.textContent = "";
  for (const c of x.conds) {
    const cls = "is-" + c.status.replace(" ", "-");
    ulFull.append(el("li", { class: "cond " + cls }, [
      el("span", { class: "cm", text: c.status }),
      el("span", { class: "ct", text: c.text })
    ]));
    ulMini.append(el("li", { class: cls }, [
      el("span", { class: "dot" }),
      el("span", { text: c.text })
    ]));
  }
  ulMini.hidden = x.conds.length === 0;

  const critCount = alerts.filter((a) => a.sev === "critical").length;
  const lintPill = $("[data-lint-pill]");
  lintPill.textContent = alerts.length === 0 ? "0 Integrity Alerts" : `${alerts.length} Integrity Alert${alerts.length > 1 ? "s" : ""}`;
  lintPill.className = "lint-pill" + (critCount ? " has-err" : alerts.length ? " has-warn" : "");
  const lintPanel = $("[data-lint-panel]");
  lintPanel.hidden = alerts.length === 0;
  lintPanel.classList.toggle("has-critical", critCount > 0);
  put("lint-summary", `${critCount} critical · ${alerts.length - critCount} advisory`);
  const lintList = $("[data-lint-list]");
  lintList.textContent = "";
  for (const a of alerts) {
    lintList.append(el("li", { class: a.sev === "warn" ? "sev-warn" : "" }, [
      el("a", { href: "#" + a.row, text: a.row === "closing" ? "[Sign-Off]" : `[${a.row}]` }),
      el("span", { text: a.msg })
    ]));
  }

  const pMeta = $("[data-print-meta]");
  if (pMeta) {
    pMeta.textContent = "";
    [
      ["Vendor", s.vendor || NR],
      ["Delivery", s.delivery || NR],
      ["Declaration ID", s.declaration_id || NR],
      ["Manifest Hash (SHA-256)", s.manifest_hash || NR],
      ["De-Identification Claim", s.deid_claim ? s.deid_claim.toUpperCase() : NR],
      ["Record SHA-256", rec.record_sha256.slice(0, 24) + "…"]
    ].forEach(([k, v]) => pMeta.append(el("div", {}, [el("strong", { text: k }), el("span", { text: v })])));
  }
  const pThresh = $("[data-print-thresh]");
  if (pThresh) {
    pThresh.textContent = THRESH[s.thresholds] + (s.thresholds === "own" && s.thresholds_own ? `: ${s.thresholds_own}` : "");
  }
  const pSign = $("[data-print-sign]");
  if (pSign) {
    pSign.textContent = "";
    [
      `Scored by: ${s.scored_by || NR}  |  Date: ${s.date || NR}`,
      `Reviewed by (Counsel): ${s.reviewed_by || NR}  |  Date: ${s.review_date || NR}`,
      `Custody / Matter Ref: ${s.custody_ref || NR}`
    ].forEach((line) => pSign.append(el("div", { text: line })));
  }

  $$("textarea.note, textarea.mono-in").forEach((t) => {
    t.style.height = "auto";
    t.style.height = Math.max(31, t.scrollHeight) + "px";
  });

  const live = $("[data-live]");
  const said = `Total ${x.total} of ${x.maximum}${x.open ? `, ${x.open} open` : ""}. ${verdict}.`;
  if (live && live.dataset.said !== said) {
    live.dataset.said = said;
    clearTimeout(live._t);
    live._t = setTimeout(() => { live.textContent = said; }, 500);
  }

  try { localStorage.setItem(KEY_STATE, JSON.stringify(s)); } catch (_) {}
  updateVaultBadge();
  return { s, x, alerts, rec };
}

/* ═══════════════════════════════════════════════════════════════════════════
   7. BIDIRECTIONAL IMPORTER (DATA RAISONNÉ CLI + SAVED SCORING SHEET JSON)
   ═══════════════════════════════════════════════════════════════════════════ */
function say(msg, tone = "") {
  const bar = $("[data-imp]");
  if (bar) { bar.textContent = msg; bar.className = "imp-bar" + (tone ? " is-" + tone : ""); }
  const live = $("[data-live]");
  if (live) { clearTimeout(live._t); live.textContent = msg; }
}

function isBlankSheet() {
  const s = readState();
  return TEXT_KEYS.every((k) => !s[k]) && !s.deid_claim && s.thresholds === "training"
    && REQ.every((q) => { const r = s.rows[q.id]; return !r.tier && !r.evidence && !r.assertion && !r.note && !r.second_tier && !r.unknown; });
}

const tooBig = (n) => `This file is ${n.toLocaleString("en-US")} bytes, and the sheet reads files up to 2,000,000 bytes. Enter this declaration on the sheet by hand from the output of dataraisonne score, or shorten the notes of a saved sheet and export it again. Nothing was changed.`;
const condCounts = (cs) => {
  const n = cs.length, met = cs.filter((c) => c.status === "met").length;
  const no = cs.filter((c) => c.status === "not met").length, op = cs.filter((c) => c.status === "open").length;
  return met === n ? `${met} of ${n} conditions met` : `${met} of ${n} met, ${no} not met, ${op} open`;
};
const joinList = (xs) => xs.length < 2 ? xs.join("") : xs.slice(0, -1).join(", ") + " and " + xs[xs.length - 1];

function importJSONText(text) {
  let d = null;
  const UNEDITED = " Import the unedited JSON from `dataraisonne score` or a previously exported TDLS-AI Scoring Sheet. Nothing was changed.";
  try { d = JSON.parse(text); } catch (_) { say("This file does not parse as valid JSON." + UNEDITED, "err"); return; }
  if (!d || typeof d !== "object" || Array.isArray(d)) { say("This file does not hold a JSON object." + UNEDITED, "err"); return; }

  // ROUTE A: Previously Exported TDLS-AI v0.1 Part 5 Scoring Sheet JSON (Sheet 3, Sheet 4, or Sheet Ω)
  if (typeof d.sheet === "string" && d.sheet.includes("TDLS-AI v0.1 Part 5") && Array.isArray(d.requirements)) {
    const byId = Object.create(null);
    for (const r of d.requirements) if (r && typeof r.requirement === "string") byId[r.requirement] = r;
    if (REQ.some((q) => !byId[q.id])) {
      say("Scoring sheet JSON is missing one or more requirements (R1 to R12). Nothing was changed.", "err");
      return;
    }
    // F-8: a row value that Part 5 does not allow is refused, by name, before anything changes
    const AGAIN = " Export the sheet again from the scoring sheet, unedited. Nothing was changed.";
    const unset = (v) => v === undefined || v === null || v === "";
    const refuse = (msg) => { say(msg + AGAIN, "err"); };
    const seen = new Set();
    for (const r of d.requirements) {
      if (r && typeof r.requirement === "string") {
        if (seen.has(r.requirement)) { refuse(`The file records ${r.requirement} more than once.`); return; }
        seen.add(r.requirement);
      }
    }
    for (const q of REQ) {
      const r = byId[q.id];
      const tiers = (q.kind === "met" ? ["met", "not met"] : ["none", "D", "M", "A"]).concat(q.na ? ["N/A"] : []);
      const t = r.tier_reached;
      if (!unset(t) && !tiers.includes(t)) { refuse(`The file records the tier of ${q.id} as ${JSON.stringify(t)}, which Part 5 does not allow for ${q.id}.`); return; }
      if (q.second && r.second_tier !== undefined && r.second_tier !== null) {
        if (typeof r.second_tier !== "object" || Array.isArray(r.second_tier)) { refuse(`The file records the line for ${q.second} on ${q.id} in a form the sheet does not write.`); return; }
        const st = r.second_tier.tier;
        if (!unset(st) && !["not in delivery", "none", "D", "M", "A"].includes(st)) { refuse(`The file records the tier of ${q.id} for ${q.second} as ${JSON.stringify(st)}, which Part 5 does not allow.`); return; }
      }
      for (const [k, label] of [["evidence_present", "Evidence present"], ["assertion_recorded", "Assertion recorded"]]) {
        const v = r[k];
        if (!unset(v) && v !== "yes" && v !== "no") { refuse(`The file records ${label} on ${q.id} as ${JSON.stringify(v)}, where Part 5 allows yes or no.`); return; }
        if (!unset(v) && t === "N/A") { refuse(`The file records ${label} on ${q.id} as ${JSON.stringify(v)} on a row marked N/A, where the sheet records neither.`); return; }
      }
      if (q.unknown && !unset(r.answer_of_unknown) && typeof r.answer_of_unknown !== "boolean") {
        refuse(`The file records the answer of "unknown" on ${q.id} as ${JSON.stringify(r.answer_of_unknown)}, where the sheet records true or false.`); return;
      }
    }
    const dc = d.de_identification_claim_made;
    if (!unset(dc) && dc !== "yes" && dc !== "no") { refuse(`The file records the de-identification claim as ${JSON.stringify(dc)}, where the sheet records yes or no.`); return; }
    const tu = d.thresholds_used;
    if (!tu || typeof tu !== "object" || !Object.values(THRESH).includes(tu.kind)) {
      const k = tu && typeof tu === "object" ? tu.kind : undefined;
      refuse(k === undefined ? "The file records no kind of thresholds used." : `The file records the thresholds used as ${JSON.stringify(k)}, which is none of the sheet's three.`); return;
    }
    let sealNote = " This record carries no SHA-256.", sealTone = "ok";
    if (typeof d.record_sha256 === "string") {
      const checkCopy = Object.assign({}, d);
      delete checkCopy.record_sha256;
      const recomputed = sha256Str(canonicalJSON(checkCopy));
      if (recomputed === d.record_sha256) {
        sealNote = " The record's SHA-256 matches its contents.";
      } else {
        sealNote = " The record's SHA-256 does not match its contents: the file was changed after export, or written by hand.";
        sealTone = "warn";
      }
    }
    const s = blank();
    s.vendor = typeof d.vendor === "string" ? d.vendor : "";
    s.delivery = typeof d.delivery === "string" ? d.delivery : "";
    s.declaration_id = typeof d.declaration_id === "string" ? d.declaration_id : "";
    s.manifest_hash = typeof d.manifest_hash === "string" ? d.manifest_hash : "";
    s.deid_claim = d.de_identification_claim_made === "yes" || d.de_identification_claim_made === "no" ? d.de_identification_claim_made : "";
    s.scored_by = typeof d.scored_by === "string" ? d.scored_by : "";
    s.date = typeof d.date === "string" ? d.date : "";
    if (d.counsel_review && typeof d.counsel_review === "object") {
      s.reviewed_by = d.counsel_review.reviewed_by || "";
      s.review_date = d.counsel_review.review_date || "";
      s.custody_ref = d.counsel_review.custody_ref || "";
    }
    const tk = d.thresholds_used && d.thresholds_used.kind;
    s.thresholds = tk === THRESH.evaluation ? "evaluation" : tk === THRESH.own ? "own" : "training";
    s.thresholds_own = s.thresholds === "own" && d.thresholds_used.text ? String(d.thresholds_used.text) : "";
    for (const q of REQ) {
      const r = byId[q.id];
      s.rows[q.id] = {
        tier: r.tier_reached ? (UNSHOW[r.tier_reached] || "") : "",
        evidence: r.evidence_present === "yes" || r.evidence_present === "no" ? r.evidence_present : "",
        assertion: r.assertion_recorded === "yes" || r.assertion_recorded === "no" ? r.assertion_recorded : "",
        note: typeof r.notes === "string" ? r.notes : ""
      };
      if (q.second) s.rows[q.id].second_tier = r.second_tier && r.second_tier.tier ? (UNSHOW[r.second_tier.tier] || "") : "";
      if (q.unknown) s.rows[q.id].unknown = !!r.answer_of_unknown;
    }
    writeState(s);
    paint();
    say(`Restored TDLS-AI Scoring Sheet for "${s.vendor || "Unnamed vendor"}".${sealNote}`, sealTone);
    return;
  }

  // ROUTE B: Data Raisonné CLI Output (`dataraisonne score --format json`)
  if (typeof d.tool !== "string" || !/^dataraisonne \d+\.\d+\.\d+$/.test(d.tool)) { say("Unrecognized JSON: neither a TDLS-AI Scoring Sheet nor Data Raisonné CLI output." + UNEDITED, "err"); return; }
  if (d.standard !== "TDLS-AI v0.1") { say("The standard field of this file is not TDLS-AI v0.1, the edition this sheet scores." + UNEDITED, "err"); return; }
  if (d.valid !== true) {
    if (d.valid === false && d.exit === 1) say("Data Raisonné found this declaration not valid and filled no sheet. Run `dataraisonne check` for each finding, then score it again. Nothing was changed.", "err");
    else if (d.valid === false && d.exit === 2) say("Data Raisonné could not read this declaration and checked nothing. Run `dataraisonne check` to see why. Nothing was changed.", "err");
    else say("The valid field of this file is not true." + UNEDITED, "err");
    return;
  }
  if (typeof d.declaration_sha256 !== "string" || !/^[0-9a-f]{64}$/.test(d.declaration_sha256)) { say("The declaration_sha256 field is not 64 lowercase hexadecimal characters." + UNEDITED, "err"); return; }
  const rows = Object.create(null), arr = Array.isArray(d.rows) ? d.rows : null;
  if (arr) for (const r of arr) if (r && typeof r === "object" && typeof r.requirement === "string" && !(r.requirement in rows)) rows[r.requirement] = r;
  if (!arr || arr.length !== REQ.length || Object.keys(rows).length !== REQ.length || REQ.some((q) => !rows[q.id])) { say("The rows field does not hold R1 to R12 once each." + UNEDITED, "err"); return; }

  const s = blank(), na = [], strs = (x) => Array.isArray(x) ? x.filter((y) => typeof y === "string" && y) : [];
  s.declaration_id = d.declaration_sha256;
  for (const q of REQ) {
    const r = rows[q.id];
    s.rows[q.id] = { tier: "", evidence: "", assertion: "", note: "" };
    if (q.second) s.rows[q.id].second_tier = "";
    if (q.unknown) s.rows[q.id].unknown = false;
    if (r.not_applicable === true && q.na) { s.rows[q.id].tier = "NA"; na.push(q.id); }
    s.rows[q.id].note = [...strs([r.reason, r.confirm]), ...strs(r.declared).map((x) => "Declared: " + x + "."), ...strs(r.notes)].join(" ");
  }
  if (rows.R3.not_applicable === true) s.deid_claim = "no";
  else if (strs(rows.R3.declared).includes("de_identification.claimed = true")) s.deid_claim = "yes";
  writeState(s);
  paint();
  say(`Filled from ${d.tool.replace("dataraisonne", "Data Raisonné")}, declaration SHA-256 ${d.declaration_sha256.slice(0, 16)}…: ${na.length ? "N/A on " + joinList(na) + " from vendor answers. " : "no row N/A. "}Every tier remains the buyer's to score.`, "ok");
}

/* ═══════════════════════════════════════════════════════════════════════════
   8. EXPORTERS (SEALED JSON + FORMULA-SAFE CSV)
   ═══════════════════════════════════════════════════════════════════════════ */
function downloadFile(name, text, type) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type }));
  a.download = name;
  document.body.append(a);
  a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 0);
}
const fileStem = (s) => {
  const v = (s.vendor || "vendor").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
  return `tdls-ai-v0.1-scoring-sheet-${v || "vendor"}-${s.date || "undated"}`;
};
const csvCell = (v) => {
  let x = String(v ?? "");
  if (/^[=+\-@\t\r]/.test(x)) x = "'" + x;
  return `"${x.replace(/"/g, '""')}"`;
};

function exportJSON() {
  const { s, rec } = paint();
  downloadFile(fileStem(s) + ".json", JSON.stringify(rec, null, 2) + "\n", "application/json");
  say(`Exported JSON (record SHA-256 ${rec.record_sha256.slice(0, 12)}), ready for Counsel reload or archival.`, "ok");
}

function exportCSV() {
  const { s, rec } = paint();
  const lines = [["requirement", "name", "tier_reached", "second_tier", "answer_of_unknown", "evidence_present", "assertion_recorded", "scored_tier", "points", "notes"].join(",")];
  for (const x of rec.requirements) {
    lines.push([x.requirement, x.name, x.tier_reached, x.second_tier ? `${x.second_tier.form}: ${x.second_tier.tier ?? ""}` : "", x.answer_of_unknown ?? "", x.evidence_present, x.assertion_recorded, x.scored_tier, x.points, x.notes].map(csvCell).join(","));
  }
  lines.push(["Total and maximum", "", "", "", "", "", "", "", `${rec.total} of ${rec.maximum}`, ""].map(csvCell).join(","));
  lines.push(["Thresholds used", rec.thresholds_used.kind, "", "", "", "", "", "", "", rec.thresholds_used.text || (rec.thresholds_used.conditions || []).map((c) => `${c.text}: ${c.status}`).join("; ")].map(csvCell).join(","));
  lines.push(["Scored by; date", `${rec.scored_by}; ${rec.date}`, "", "", "", "", "", "", "", `Counsel review: ${rec.counsel_review.reviewed_by || NR} (${rec.counsel_review.review_date || "date " + NR}) · Ref: ${rec.counsel_review.custody_ref || NR}`].map(csvCell).join(","));
  lines.push(["Record SHA-256", rec.record_sha256, "", "", "", "", "", "", "", ""].map(csvCell).join(","));
  lines.push(["Source SHA-256", rec.source_sha256, "", "", "", "", "", "", "", rec.attribution].map(csvCell).join(","));
  downloadFile(fileStem(s) + ".csv", "\ufeff" + lines.join("\r\n") + "\r\n", "text/csv;charset=utf-8");
  say("Exported formula-safe UTF-8 CSV.", "ok");
}

/* ═══════════════════════════════════════════════════════════════════════════
   9. MULTI-VENDOR PORTFOLIO VAULT & COMPARISON MATRIX
   ═══════════════════════════════════════════════════════════════════════════ */
function loadVault() {
  try { const v = JSON.parse(localStorage.getItem(KEY_VAULT) || "[]"); return Array.isArray(v) ? v : []; } catch (_) { return []; }
}
function saveVault(arr) {
  try { localStorage.setItem(KEY_VAULT, JSON.stringify(arr)); } catch (_) {}
  updateVaultBadge();
}
function updateVaultBadge() {
  const n = loadVault().length;
  $$('[data-o="vault-count"]').forEach((e) => { e.textContent = String(n); });
}
function upsertCurrentToVault() {
  const { s, x, rec } = paint();
  const id = (s.vendor.trim() || "Unnamed vendor") + " :: " + (s.delivery.trim() || "Undated delivery");
  const vault = loadVault();
  const entry = { id, saved_at: new Date().toISOString().slice(0, 10), state: s, total: x.total, maximum: x.maximum, pct: x.pct, assertions: x.assertions, open: x.open, seal: rec.record_sha256.slice(0, 12) };
  const idx = vault.findIndex((e) => e.id === id);
  if (idx >= 0) vault[idx] = entry; else vault.unshift(entry);
  saveVault(vault);
  say(`Saved "${s.vendor || "Unnamed vendor"}" to local comparison vault (${vault.length} total).`, "ok");
  if (!$('[data-modal="vault"]').hidden) renderVaultModal();
}
function seedDemoVault() {
  const vendorA = JSON.parse(JSON.stringify(EXAMPLE));
  vendorA.vendor = "Example vendor A";
  const passVendor = JSON.parse(JSON.stringify(EXAMPLE));
  passVendor.vendor = "Example vendor B";
  passVendor.declaration_id = "example-0002";
  passVendor.rows.R1 = { tier: "A", second_tier: "M", unknown: false, evidence: "yes", assertion: "no", note: "General attested; sensor offsets & calibration verified on 50-episode sample." };
  passVendor.rows.R2 = { tier: "M", second_tier: "M", unknown: false, evidence: "yes", assertion: "no", note: "Exclusion log & contributor agreement counts exported from system." };
  passVendor.rows.R4 = { tier: "met", evidence: "yes", assertion: "no", note: "Fixed-fee independent attester confirmed under R4." };
  passVendor.rows.R5 = { tier: "A", evidence: "yes", assertion: "no", note: "Manifest hashes and time-stamp token attested by an independent party." };
  passVendor.rows.R9 = { tier: "M", evidence: "yes", assertion: "no", note: "Time-stamped suppression log verified." };
  passVendor.rows.R12 = { tier: "M", evidence: "yes", assertion: "no", note: "Zero-retention environment settings exported pre-run." };

  const vault = loadVault();
  for (const st of [vendorA, passVendor]) {
    const sc = scoreState(st), rc = buildRecord(st, sc);
    const id = st.vendor + " :: " + st.delivery;
    const entry = { id, saved_at: st.date, state: st, total: sc.total, maximum: sc.maximum, pct: sc.pct, assertions: sc.assertions, open: sc.open, seal: rc.record_sha256.slice(0, 12) };
    const idx = vault.findIndex((e) => e.id === id);
    if (idx >= 0) vault[idx] = entry; else vault.push(entry);
  }
  saveVault(vault);
  renderVaultModal();
}
function renderVaultModal() {
  const body = $("[data-vault-body]");
  const vault = loadVault();
  body.textContent = "";
  if (!vault.length) {
    body.append(el("p", { class: "inl-js-1", text: 'No vendor deliveries saved in your browser vault yet. Click "Save / Update Current Vendor" to store the active scoring sheet, or click "Seed Demo Comparison" to preview a 2-vendor matrix.' }));
    return;
  }
  const tbl = el("table", { class: "vault-table" });
  tbl.append(el("thead", {}, [
    el("tr", {}, [
      el("th", { text: "Vendor & Delivery" }),
      el("th", { text: "Score" }),
      el("th", { text: "Thresholds" }),
      ...REQ.map((q) => el("th", { class: "inl-js-2", text: q.id })),
      el("th", { text: "Actions" })
    ])
  ]));
  const tbody = el("tbody");
  vault.forEach((entry, idx) => {
    const sc = scoreState(entry.state);
    const notMet = sc.conds.filter((c) => c.status === "not met").length;
    const pend = sc.conds.filter((c) => c.status === "open").length;
    const vTxt = entry.state.thresholds === "own" ? "The buyer's own" : condCounts(sc.conds);
    const vCls = entry.state.thresholds === "own" ? "vt-NA" : notMet ? "vt-0" : pend ? "vt-open" : "vt-M";

    const cells = REQ.map((q) => {
      const o = sc.res[q.id];
      const lbl = o.status === "na" ? "N/A" : o.status === "open" ? "·" : o.capped ? "CAP" : ({ none: "0", D: "D", M: "M", A: "A", met: "MET", notmet: "NO" })[o.eff];
      const cls = o.status === "na" ? "vt-NA" : o.status === "open" ? "vt-open" : o.capped ? "vt-0" : "vt-" + o.eff;
      return el("td", { class: "num" }, [el("span", { class: "vt-pill " + cls, text: lbl })]);
    });

    const loadBtn = el("button", { type: "button", class: "chip-btn", text: "Load" });
    loadBtn.addEventListener("click", () => {
      writeState(entry.state);
      paint();
      closeModals();
      say(`Loaded "${entry.state.vendor || "Unnamed vendor"}" from comparison vault.`, "ok");
    });
    const delBtn = el("button", { type: "button", class: "chip-btn", text: "×", title: "Remove from vault" });
    delBtn.addEventListener("click", () => {
      const v = loadVault(); v.splice(idx, 1); saveVault(v); renderVaultModal();
      const dels = $$('[data-vault-body] button[title="Remove from vault"]');
      (dels[Math.min(idx, dels.length - 1)] || $('[data-modal="vault"] [data-close-modal]')).focus();
    });

    tbody.append(el("tr", {}, [
      el("td", {}, [
        el("strong", { class: "inl-js-3", text: entry.state.vendor || "Unnamed vendor" }),
        el("span", { class: "inl-js-4", text: (entry.state.delivery || NR) + ` · Record SHA-256 ${entry.seal}` })
      ]),
      el("td", { class: "num tnum" }, [
        el("strong", { text: `${sc.total}/${sc.maximum}` }),
        el("div", { class: "inl-js-5", text: `${sc.assertions} cap` })
      ]),
      el("td", {}, [el("span", { class: "vt-pill vt-wide " + vCls, text: vTxt })]),
      ...cells,
      el("td", { class: "inl-js-6" }, [loadBtn, delBtn])
    ]));
  });
  tbl.append(tbody);
  body.append(tbl);
}

function exportVaultCSV() {
  const vault = loadVault();
  if (!vault.length) return;
  const header = ["Vendor", "Delivery", "Declaration ID", "Score", "Max", "Assertions", "Thresholds", ...REQ.map((q) => q.id), "Record SHA-256"];
  const lines = [header.map(csvCell).join(",")];
  for (const entry of vault) {
    const sc = scoreState(entry.state);
    const notMet = sc.conds.filter((c) => c.status === "not met").length;
    const pend = sc.conds.filter((c) => c.status === "open").length;
    const vTxt = entry.state.thresholds === "own" ? "The buyer's own" : condCounts(sc.conds);
    const rVals = REQ.map((q) => { const o = sc.res[q.id]; return o.status === "na" ? "N/A" : o.status === "open" ? "Open" : o.capped ? "0 (Assertion Cap)" : SHOW[o.eff]; });
    lines.push([entry.state.vendor, entry.state.delivery, entry.state.declaration_id, sc.total, sc.maximum, sc.assertions, vTxt, ...rVals, entry.seal].map(csvCell).join(","));
  }
  downloadFile(`tdls-ai-v0.1-vendor-comparison-${new Date().toISOString().slice(0, 10)}.csv`, "\ufeff" + lines.join("\r\n") + "\r\n", "text/csv;charset=utf-8");
}

/* ═══════════════════════════════════════════════════════════════════════════
   10. VENDOR CURE MEMO & EXECUTIVE COUNSEL BRIEF GENERATOR
   ═══════════════════════════════════════════════════════════════════════════ */
let activeMemoTab = "cure";

function generateMemo(kind) {
  const { s, x, alerts, rec } = paint();
  const vendor = s.vendor.trim() || "[Vendor Legal Name]";
  const delivery = s.delivery.trim() || "[Delivery Identifier]";
  const notMetConds = x.conds.filter((c) => c.status === "not met");
  const openConds = x.conds.filter((c) => c.status === "open");
  const cappedRows = REQ.filter((q) => x.res[q.id].capped);
  const lowerRows = REQ.filter((q) => x.res[q.id].lower);
  const unknownRows = REQ.filter((q) => q.unknown && s.rows[q.id].unknown);
  const openRows = REQ.filter((q) => x.res[q.id].status === "open");
  const failedBinary = REQ.filter((q) => x.res[q.id].eff === "notmet" || x.res[q.id].eff === "none");

  if (kind === "cure") {
    const out = [
      `# TDLS-AI v0.1 PART 5: ITEMS FOR THE VENDOR`,
      `Date: ${s.date || new Date().toISOString().slice(0, 10)}`,
      `Vendor: ${vendor}`,
      `Delivery: ${delivery}`,
      `Declaration ID: ${s.declaration_id || NR} | Manifest SHA-256: ${s.manifest_hash || NR}`,
      `Current Score: ${x.total} of ${x.maximum} (${x.assertions} assertion cap${x.assertions === 1 ? "" : "s"})`,
      `Threshold Profile: ${THRESH[s.thresholds]}${s.thresholds === "own" && s.thresholds_own ? ": " + s.thresholds_own : ""}`,
      `Record SHA-256: ${rec.record_sha256}`,
      ``,
      `Dear ${vendor} Data Licensing & Legal Team,`,
      ``,
      `We completed an intake review of the delivery above under The Data Licensing Standard for AI (TDLS-AI) v0.1 Part 5.${notMetConds.length || cappedRows.length || lowerRows.length || unknownRows.length || failedBinary.length || openRows.length ? " The sheet records the following items:" : ""}`,
      ``
    ];

    if (notMetConds.length) {
      out.push(`## 1. Unmet Threshold Conditions (${notMetConds.length})`);
      notMetConds.forEach((c, i) => out.push(`${i + 1}. [NOT MET] ${c.text}`));
      out.push(``);
    }

    if (cappedRows.length) {
      out.push(`## 2. Recorded Assertions Capped at 0 (${cappedRows.length})`);
      out.push(`Part 5: "An assertion recorded against any requirement caps that requirement at 0 until the vendor withdraws it or replaces it with a declared answer."`);
      cappedRows.forEach((q) => {
        const r = s.rows[q.id];
        out.push(`- **${q.id} (${q.name})**: Currently capped at 0 (tier reached: ${SHOW[r.tier] || NR}; evidence present: ${r.evidence || NR}).`);
        if (r.note.trim()) out.push(`  Reviewer Note: ${r.note.trim()}`);
      });
      out.push(``);
    }

    if (lowerRows.length) {
      out.push(`## 3. Secondary-Block Tier Downgrades (${lowerRows.length})`);
      lowerRows.forEach((q) => {
        const r = s.rows[q.id], o = x.res[q.id];
        out.push(`- **${q.id} (${q.name})**: General tier reached ${SHOW[r.tier]}, but ${q.second} reached only ${SHOW[r.second_tier]}, pulling effective score down to ${SHOW[o.eff]}.`);
        if (r.note.trim()) out.push(`  Reviewer Note: ${r.note.trim()}`);
      });
      out.push(``);
    }

    if (unknownRows.length) {
      out.push(`## 4. Answers of "Unknown" (${unknownRows.length})`);
      unknownRows.forEach((q) => out.push(`- **${q.id} (${q.name})**: Vendor answered "unknown". The suggested thresholds of Part 5 ask for no answer of "unknown" on R1 or R2.`));
      out.push(``);
    }

    if (failedBinary.length) {
      out.push(`## 5. Zero-Score / Unmet Requirements (${failedBinary.length})`);
      failedBinary.forEach((q) => {
        const r = s.rows[q.id];
        out.push(`- **${q.id} (${q.name})**: Scored ${SHOW[x.res[q.id].eff]} (0 pts).${r.note.trim() ? " Note: " + r.note.trim() : ""}`);
      });
      out.push(``);
    }

    if (openRows.length) {
      out.push(`## 6. Pending / Open Requirements (${openRows.length})`);
      openRows.forEach((q) => out.push(`- **${q.id} (${q.name})**: ${x.res[q.id].why || "Awaiting complete vendor response / verification."}`));
      out.push(``);
    }

    if (!notMetConds.length && !cappedRows.length && !lowerRows.length && !unknownRows.length && !failedBinary.length && !openRows.length) {
      out.push(`The sheet records no condition not met and no capped, lower, unknown, zero-scored or open requirement.`);
      out.push(``);
    } else {
      out.push(`## The Buyer's Terms`);
      out.push(`[State what the buyer asks of the vendor, and by when.]`);
      out.push(``);
    }
    out.push(`Prepared by: ${s.scored_by || "[Data Acquisition Lead]"}`);
    return out.join("\n");
  }

  // Summary for counsel
  const brief = [
    `# Summary for counsel · TDLS-AI v0.1`,
    s.thresholds === "own" ? `Thresholds used: The buyer's own` : `Suggested thresholds: ${condCounts(x.conds)}`,
    `Vendor / Delivery: ${vendor} · ${delivery}`,
    `Custody / Matter Ref: ${s.custody_ref || "[Assign Matter Reference]"}`,
    `Score: ${x.total} of ${x.maximum} | Applicable: ${x.applicable}/12 | Assertion Caps: ${x.assertions} | Open: ${x.open}`,
    `Threshold Basis: ${THRESH[s.thresholds]}${s.thresholds === "own" && s.thresholds_own ? " (" + s.thresholds_own + ")" : ""}`,
    ``,
    `## Key Risk & Evidence Summary`,
    ...REQ.filter((q) => x.res[q.id].status !== "na").map((q) => {
      const r = s.rows[q.id], o = x.res[q.id];
      const tag = o.status === "open" ? "OPEN" : o.capped ? "0 [CAPPED]" : `${SHOW[o.eff]} (${o.points}/3)`;
      return `- **${q.id} ${q.name}**: ${tag} | Evidence: ${r.evidence || NR} | Assertion: ${r.assertion || NR}${r.note.trim() ? ` | Note: ${r.note.trim()}` : ""}`;
    }),
    ``,
    `## Excluded Requirements (N/A: ${12 - x.applicable})`,
    ...(REQ.filter((q) => x.res[q.id].status === "na").map((q) => `- **${q.id} ${q.name}**: N/A: ${s.rows[q.id].note.trim() || "[MISSING RATIONALE]"}`) || ["None"]),
    ``,
    `## Checks of the buyer's entries (${alerts.length})`,
    ...(alerts.length ? alerts.map((a) => `- [${a.sev.toUpperCase()} · ${a.row}] ${a.msg}`) : ["- Zero internal consistency contradictions detected."]),
    ``,
    `## Sign-off and record`,
    `- Declaration ID: ${s.declaration_id || NR}`,
    `- Manifest SHA-256: ${s.manifest_hash || NR}`,
    `- Record SHA-256: ${rec.record_sha256}`,
    `- TDLS-AI v0.1 Source SHA-256: ${SRC}`,
    `- Scored by: ${s.scored_by || NR} (${s.date || "date " + NR})`,
    `- Reviewed by (Counsel): ${s.reviewed_by || "[Pending Counsel Countersignature]"} (${s.review_date || "date " + NR})`,
    ``,
    `Part 5: "The sheet records what a vendor supplied and how the buyer scored it under this document; what a completed sheet means in law is for the buyer's counsel and the court."`
  ];
  return brief.join("\n");
}

function renderMemoModal() {
  $$("[data-memo-tab]").forEach((b) => b.classList.toggle("active", b.dataset.memoTab === activeMemoTab));
  $("[data-memo-text]").value = generateMemo(activeMemoTab);
}

/* ═══════════════════════════════════════════════════════════════════════════
   11. OFFLINE SHA-256 FILE VERIFIER (R1 / R5)
   ═══════════════════════════════════════════════════════════════════════════ */
async function hashLocalFile(file) {
  if (!file) return;
  const lbl = $("[data-hash-label]");
  const out = $("[data-hash-computed]");
  lbl.textContent = `Hashing ${file.name} (${file.size.toLocaleString("en-US")} bytes)…`;
  try {
    const buf = await file.arrayBuffer();
    let hex = "";
    if (window.crypto && window.crypto.subtle) {
      const dig = await window.crypto.subtle.digest("SHA-256", buf);
      hex = [...new Uint8Array(dig)].map((b) => b.toString(16).padStart(2, "0")).join("");
    } else {
      if (buf.byteLength > 25000000) {
        out.textContent = "File exceeds 25 MB pure-JS fallback limit on non-HTTPS origin. Run sha256sum locally.";
        lbl.textContent = file.name;
        return;
      }
      hex = sha256Bytes(new Uint8Array(buf));
    }
    lastComputedHash = hex;
    out.textContent = hex;
    lbl.textContent = `${file.name} (${file.size.toLocaleString("en-US")} bytes)`;
    updateHashMatchUI();
  } catch (err) {
    out.textContent = "Could not read file locally.";
  }
}

/* ═══════════════════════════════════════════════════════════════════════════
   12. MODALS, VIEW MODES, SCROLL-SPY & EVENT WIRING
   ═══════════════════════════════════════════════════════════════════════════ */
let modalOpener = null;
function openModal(name) {
  const opener = document.activeElement;
  closeModals();
  const m = $(`[data-modal="${name}"]`);
  if (!m) return;
  if (name === "vault") renderVaultModal();
  if (name === "memo") renderMemoModal();
  m.hidden = false;
  modalOpener = opener && opener !== document.body ? opener : null;
  const first = m.querySelector("button, [href], input, textarea, select");
  if (first) first.focus();
}
function closeModals() {
  const wasOpen = $$("[data-modal]").some((m) => !m.hidden);
  $$("[data-modal]").forEach((m) => { m.hidden = true; });
  if (wasOpen && modalOpener && document.contains(modalOpener)) modalOpener.focus();
  if (wasOpen) modalOpener = null;
}

function setMode(mode) {
  const compact = mode === "compact";
  document.body.classList.toggle("mode-compact", compact);
  $$("[data-mode]").forEach((b) => b.classList.toggle("active", b.dataset.mode === mode));
  $$("[data-rule-box]").forEach((d) => { d.open = !compact; });
  try { localStorage.setItem(KEY_PREFS, JSON.stringify({ mode })); } catch (_) {}
}

function wireEvents() {
  document.addEventListener("input", paint);
  document.addEventListener("change", paint);

  const fileInput = $("[data-file]");
  fileInput.addEventListener("change", async () => {
    const f = fileInput.files && fileInput.files[0];
    fileInput.value = "";
    if (!f) return;
    if (f.size > MAX_BYTES) {
      say(tooBig(f.size), "err");
      return;
    }
    importJSONText(await f.text());
  });

  // Drag-and-drop JSON anywhere onto Masthead
  const dz = $("[data-dropzone]");
  let pendingDrop = null;
  ["dragenter", "dragover"].forEach((ev) => dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.add("drag-over"); }));
  ["dragleave", "drop"].forEach((ev) => dz.addEventListener(ev, (e) => { e.preventDefault(); dz.classList.remove("drag-over"); }));
  dz.addEventListener("drop", async (e) => {
    const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (!f) return;
    if (f.size > MAX_BYTES) { say(tooBig(f.size), "err"); return; }
    const text = await f.text();
    if (isBlankSheet()) { importJSONText(text); return; }
    // Letter 3 ("New sheet from the file"): on a filled sheet a drop takes the same second click as the Import button
    const ib = $('[data-act="import"]');
    $$("[data-armed]").forEach((x) => { clearTimeout(x._t); x.textContent = x.dataset.armed; delete x.dataset.armed; });
    pendingDrop = text;
    ib.dataset.armed = ib.textContent;
    ib.textContent = "Click again to replace";
    ib._t = setTimeout(() => { if (pendingDrop !== null) { pendingDrop = null; say(""); } if (ib.dataset.armed) { ib.textContent = ib.dataset.armed; delete ib.dataset.armed; } }, 4000);
    say("To replace this sheet with the dropped file, click Import again within 4 seconds. Nothing has changed yet.");
  });

  // Offline File Hash Verifier
  const hf = $("[data-hash-file]");
  const hdrop = $("[data-hash-drop]");
  hf.addEventListener("change", () => { if (hf.files && hf.files[0]) hashLocalFile(hf.files[0]); hf.value = ""; });
  ["dragenter", "dragover"].forEach((ev) => hdrop.addEventListener(ev, (e) => { e.preventDefault(); e.stopPropagation(); hdrop.classList.add("drag"); }));
  ["dragleave", "drop"].forEach((ev) => hdrop.addEventListener(ev, (e) => { e.preventDefault(); e.stopPropagation(); hdrop.classList.remove("drag"); }));
  hdrop.addEventListener("drop", (e) => { const f = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]; if (f) hashLocalFile(f); });

  // Button actions
  document.addEventListener("click", (e) => {
    const modeBtn = e.target.closest("[data-mode]");
    if (modeBtn) { setMode(modeBtn.dataset.mode); return; }

    const filterBtn = e.target.closest("[data-filter]");
    if (filterBtn) {
      activeFilter = filterBtn.dataset.filter;
      $$("[data-filter]").forEach((b) => b.classList.toggle("active", b === filterBtn));
      paint();
      return;
    }

    const tabBtn = e.target.closest("[data-memo-tab]");
    if (tabBtn) { activeMemoTab = tabBtn.dataset.memoTab; renderMemoModal(); return; }

    if (e.target.closest("[data-close-modal]") || e.target.matches("[data-modal]")) { closeModals(); return; }

    const b = e.target.closest("[data-act]");
    if (!b) return;
    const act = b.dataset.act;

    // 4-second double-click safety arming on Clear & non-blank Import
    if ((act === "clear" || (act === "import" && !isBlankSheet())) && !b.dataset.armed) {
      const imp = act === "import";
      if (pendingDrop !== null) { pendingDrop = null; say(""); }
      $$("[data-armed]").forEach((x) => { clearTimeout(x._t); x.textContent = x.dataset.armed; delete x.dataset.armed; });
      b.dataset.armed = b.textContent;
      b.textContent = imp ? "Click again to replace" : "Click again to clear";
      b._t = setTimeout(() => { if (b.dataset.armed) { b.textContent = b.dataset.armed; delete b.dataset.armed; } }, 4000);
      return;
    }
    const dropText = act === "import" && b.dataset.armed ? pendingDrop : null;
    if (pendingDrop !== null && dropText === null) say("");
    pendingDrop = null;
    $$("[data-armed]").forEach((x) => { clearTimeout(x._t); x.textContent = x.dataset.armed; delete x.dataset.armed; });

    if (act === "import" && dropText !== null) importJSONText(dropText);
    else if (act === "import") fileInput.click();
    else if (act === "json") exportJSON();
    else if (act === "csv") exportCSV();
    else if (act === "print") { paint(); window.print(); }
    else if (act === "clear") { writeState(blank()); paint(); say("Sheet cleared."); }
    else if (act === "vault-save") upsertCurrentToVault();
    else if (act === "vault-open") openModal("vault");
    else if (act === "vault-demo") seedDemoVault();
    else if (act === "vault-csv") exportVaultCSV();
    else if (act === "vault-clear") { saveVault([]); renderVaultModal(); }
    else if (act === "memo") openModal("memo");
    else if (act === "memo-copy") {
      const txt = $("[data-memo-text]").value;
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(txt).then(() => { $("[data-memo-status]").textContent = "Copied to clipboard."; });
      } else {
        $("[data-memo-text]").select(); document.execCommand("copy");
        $("[data-memo-status]").textContent = "Copied to clipboard.";
      }
    }
    else if (act === "memo-download") {
      const s = readState();
      downloadFile(`${fileStem(s)}-${activeMemoTab === "cure" ? "items-for-the-vendor" : "summary-for-counsel"}.md`, $("[data-memo-text]").value + "\n", "text/markdown;charset=utf-8");
    }
    else if (act === "toggle-verifier") {
      const v = $("[data-verifier]");
      v.hidden = !v.hidden;
    }
    else if (act === "hash-apply") {
      if (!lastComputedHash) return;
      $('[name="manifest_hash"]').value = lastComputedHash;
      paint();
      say("Applied locally computed SHA-256 to Manifest hash field.", "ok");
    }
    else if (act === "jump-lint") {
      const lp = $("[data-lint-panel]");
      if (!lp.hidden) lp.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { closeModals(); return; }
    if (e.key !== "Tab") return;
    const m = $$("[data-modal]").find((x) => !x.hidden);
    if (!m) return;
    const f = $$("button, [href], input, textarea, select", m).filter((x) => !x.disabled && x.offsetParent !== null);
    if (!f.length) return;
    const first = f[0], last = f[f.length - 1];
    if (!m.contains(document.activeElement)) { e.preventDefault(); first.focus(); }
    else if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  });

  // Scroll-spy for sticky navigation rail
  const links = new Map($$('[data-nav]').map((a) => [a.dataset.nav, a]));
  const io = new IntersectionObserver((entries) => {
    for (const en of entries) {
      if (en.isIntersecting) {
        links.forEach((a) => a.classList.remove("on"));
        const a = links.get(en.target.id);
        if (a) a.classList.add("on");
      }
    }
  }, { rootMargin: "-25% 0px -65% 0px" });
  $$(".rq").forEach((r) => io.observe(r));
}

/* ═══════════════════════════════════════════════════════════════════════════
   13. BOOTSTRAP
   ═══════════════════════════════════════════════════════════════════════════ */
buildUI();
let saved = null;
try { saved = JSON.parse(localStorage.getItem(KEY_STATE) || "null"); } catch (_) {}
writeState(saved && saved.rows ? saved : EXAMPLE);
try {
  const prefs = JSON.parse(localStorage.getItem(KEY_PREFS) || "null");
  if (prefs && prefs.mode === "compact") setMode("compact");
} catch (_) {}
wireEvents();
paint();

window.sheet = { REQ, readState, scoreState, runLinter, buildRecord, paint, importJSONText };
})();
