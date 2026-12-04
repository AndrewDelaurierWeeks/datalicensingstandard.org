# TDLS-AI Binding Profile v1.0

Version 1.0 (v1.0), 2026-12-04. Andrew Delaurier Weeks. A companion to The Data Licensing Standard for AI (TDLS-AI) v0.1. Later versions carry a change log here.

Written in a personal capacity; not on behalf of, or reviewed by, any employer. Reading it forms no engagement and no professional relationship. This profile belongs to a procurement standard. It contains no legal advice. What any clause means in law is for the parties' counsel. The author's interests are stated in Part 0 of the standard.

Text under Creative Commons Attribution 4.0 International. The Specifications Pin may be copied into any agreement without attribution.

## 1. What this profile does

A vendor answers the 25 questions of Part 4 before a license is signed. A license form may state that the signed paper is the whole agreement. This profile gives one way to reference the vendor's signed declaration inside the signed paper, by hash, in the specification term or added-terms slot that counsel selects.

The profile names five clause roles, gives one form of words, and then maps license forms to the roles.

## 2. The five clause roles

| Role | What the clause does |
|---|---|
| Specification term | Defines the written description of the dataset |
| Conformity warranty | The licensor warrants that the dataset conforms to that description |
| Added-terms slot | An exhibit, schedule, order form or parameter where the parties add terms |
| Merger clause | States that the signed paper is the entire agreement and supersedes prior understandings |
| Audit clause | States who may inspect whose records |

## 3. The pattern

1. The vendor completes a declaration under `tdls-ai-vendor-declaration.schema.json` (version 0.3.0), and the person named in question 14 signs it.
2. The SHA-256 of the declaration file is computed. An RFC 3161 time-stamp token may be requested over that hash. The Pin records the SHA-256 hex digest of that token file (DER-encoded, `.tsr`), or `none` where no token was requested, as on a short evaluation trial. The token over the delivery manifest hash that question 2 asks for is a separate file: R5 lists it in the evidence package at D, and R1 has it verified at M.
3. The Specifications Pin of section 4 is written into the specification term or the added-terms slot of the license.
4. Each party keeps the declaration file. Anyone who holds the file can recompute the hash and compare it with the Pin.

For a feed, each delivery carries its own declaration (R7), and a Pin names one declaration.

## 4. The Specifications Pin

```text
Dataset Specifications include Licensor's signed TDLS-AI v0.1 Declaration (tdls-ai-vendor-declaration.schema.json version 0.3.0, SHA-256: [64-HEX-HASH], RFC 3161 Token SHA-256: [64-HEX-HASH-OR-NONE], Declaration Address: [ADDRESS-OR-PACKAGE]) and the evidence records listed in the delivery hash manifest it identifies, together supplying the answers and evidence records TDLS-AI v0.1 Part 3 names for [REQUIREMENT-TIERS], with complete answers and no entry of unknown, not measured, not checked, not-measured, not-done, not-stated or none-stated, and no entry to the same effect, on [NO-GAP-REQUIREMENTS]; where any requirement in [REQUIREMENT-TIERS] specifies tier A, the attestation meets the conditions of TDLS-AI v0.1 R4 (from a party independent of Licensor, of any de-identification or redaction provider in the transaction, and of any broker or marketplace that sells or lists the data, under a fee fixed before the result was known that does not depend on the finding, the sale or the price). Each grant, license parameter and warranty in the Agreement applies in full alongside the Declaration; an entry of unknown, not measured, not checked, not-measured, not-done, not-stated or none-stated, or any entry to the same effect, or any residual or relationship stated in the Declaration, leaves every grant, license parameter and warranty in the Agreement unreduced.
```

The parties fill each bracket.

- `[ADDRESS-OR-PACKAGE]` is the vendor's address or the delivered package where the declaration file is found.
- The evidence records are separate files. The declaration identifies the hash manifest by its hash, and the hash manifest lists every delivered file with its hash. The schema also has hash fields for the R3 measurement record and some other records.
- `[REQUIREMENT-TIERS]` lists requirement and tier pairs, such as R1:M, R2:D, R3:M, R5:D, R10:met, R11:M. A pair records what the vendor supplies. On the general tier lines of R1, R5, R6 and R11, tier M is verification by the buyer, so a pair at M on one of those requirements means that the vendor supplies what that verification needs.
- `[NO-GAP-REQUIREMENTS]` lists the requirements on which the Pin excludes gap answers, such as R1 and R2, or `none`.

Where a form names its parties or its description differently, the form's own defined terms take the place of Licensor, Agreement and Dataset Specifications.

## 5. Mappings

Questions 15 to 24 apply by delivery form: synthetic data (15 to 17), data made to order by a contracted workforce (18), sensor records (19 and 20) and RL environments (21 to 24). Question 14 names the accountable person, their role and the date for the whole declaration.

Each form is mapped by one rule. A row places a warranty, parameter or clause beside the requirements that ask for evidence on the same subject, with questions that carry them. The last table of each form lists every requirement that no row above it carries, under the requirement's title in the standard. For each of those, a search of the form's text on the date opened found no clause on the requirement's subject, and the questions listed are all the questions that carry the requirement.

### 5.1 Tagged license

**Brickroad Programmable Data License Agreement, Version 2.0.** File opened 2026-12-03, 17 pages, SHA-256 `373e9fe2d84c088d06e7ed11080b10135d09783adaf56a746bb5e7099967fff4`.

| Role | Clause |
|---|---|
| Specification term | 1.22 |
| Conformity warranty | 9.2(ii) |
| Added-terms slot | 3.1(y), set in Exhibit A |
| Merger clause | 12.4 |
| Audit clause | 3.1(s): the licensor's right over the licensee, off unless tagged |

| Warranty | Subject | Requirements | Questions |
|---|---|---|---|
| 9.2(i) | Rights, consents and lawful basis | R2 | 3, 4, 25; 16, 18, 20, 22 by delivery form |
| 9.2(ii) | Conformity to the Specifications | R1, R5 | 2, 7, 25; 19, 21 by delivery form |
| 9.2(iii) | No malicious code | none | none |
| 9.2(iv) | Lawful creation, gathering and provision | R1, R2 | 1, 3, 25; 15, 16, 18, 19, 20, 21, 22 by delivery form |
| 9.2(v) | No misrepresentation in acquiring the data | R1 | 1 |
| 9.2(vi) | No health, financial-institution or otherwise restricted information | R3, R6, R11 | 5, 8, 13, 25; 17, 20, 22 by delivery form |
| 9.2(vii) | Information the licensee needs for its own compliance | R5 | 7 |

| Parameter or clause | Subject | Requirements | Questions |
|---|---|---|---|
| 3.1(d), 12.1 | License term; existing uses continue after termination | R7 | 9 |
| 3.1(q) | AI training | R2 | 3, 25; 16, 18, 20, 22 by delivery form |
| 3.1(r) | Synthetic dataset: a category set by the share made by synthetic means | R1 | 15 by delivery form |
| 3.1(v) | Error threshold, 10 percent unless tagged | none | none |
| 3.1(s) | Audit right of the licensor | none | none |

Parameter 3.1(r) places the dataset in a category by the share of it made by synthetic means, which is the last part of question 15. This standard sets no requirement on error rates.

| Requirement carried by no row above | Requirements | Questions |
|---|---|---|
| Independence of any attestation offered | R4 | 6 |
| Evaluation data and contamination | R8 | 10; 17, 23 by delivery form |
| Deletion and downstream propagation | R9 | 11, 25 |
| Disclosure of relationships | R10 | 6, 12; 18 by delivery form |
| Hosted environments | R12 | 24 by delivery form |

**Placement in the form.** Clause 1.22 defines Specifications as the dataset's written specifications or description. Clause 9.2(ii) states a warranty that the Dataset conforms to the Specifications. Clause 3.1(y) provides for Additional License Parameters, set in Exhibit A, and states that they control where they conflict with the other License Parameters. Clause 12.4 states that the Agreement, with Exhibit A, is the entire understanding between the parties regarding the Dataset and that it supersedes prior understandings regarding it. Clauses 2.1 and 3.1 state that the Licensor sets the License Parameters and that the tags it selected are set out in Exhibit A. In this mapping, the Pin is written in Exhibit A under 3.1(y) and names Dataset Specifications (1.22). What effect those clauses have on a transaction is for the parties' counsel.

### 5.2 FISD Alternative Data Council form

**Trial Data License and Mutual Non-Disclosure Agreement.** Listed by the council as Trial Agreement with MNDA, June 2021. File opened 2026-12-03, SHA-256 `03ffc9e7ab92fa986f0096064d5b1225d8eaa7285488b6ac29c945c7a13673a0`. The parties are Customer and Vendor. The word processor numbers the clauses, so they are cited here by heading.

| Role | Clause, by heading |
|---|---|
| Specification term | Definitions, Data: the data described in the Order Form at Appendix I. Order Form, Data Description. Exhibit A of Appendix I, Data Schema |
| Conformity warranty | None found |
| Added-terms slot | The Order Form at Appendix I |
| Merger clause | Entire Agreement: the Agreement with its Appendices |
| Audit clause | None found. Under Representations and Warranties the Vendor gives notice of a planned change of sources or methods and cooperates with the Customer's requests to confirm it |

| Vendor representation | Subject | Requirements | Questions |
|---|---|---|---|
| Rights and permissions | Legal rights and permissions | R2 | 3 |
| Lawful creation, gathering and provision | Compliance with law, privacy law named | R1, R2 | 1, 3, 4 |
| Restricted information | Commercially reasonable steps against material nonpublic and personally identifiable information | R3, R6, R11 | 5, 8, 13 |
| Third-party providers | Reasonable inquiry into third-party provider practices | R1 | 1 |
| Change notice | Notice of a planned change of sources or methods | R7 | 9 |

| Clause or Order Form entry | Subject | Requirements | Questions |
|---|---|---|---|
| Agreement Duration; Order Form, Evaluation Period | Duration of the agreement and of the evaluation | R7 | 9 |

| Requirement carried by no row above | Requirements | Questions |
|---|---|---|
| Independence of any attestation offered | R4 | 6 |
| The evidence package | R5 | 7; 21 by delivery form |
| Evaluation data and contamination | R8 | 10; 17, 23 by delivery form |
| Deletion and downstream propagation | R9 | 11, 25 |
| Disclosure of relationships | R10 | 6, 12; 18 by delivery form |
| Hosted environments | R12 | 24 by delivery form |

**Placement in the form.** In this mapping, the Pin enters in the Order Form's Data Description at Appendix I. The text states that the Agreement controls over the Order Form unless the Order Form expressly states that it modifies the Agreement. The Entire Agreement clause states that the Agreement with its Appendices supersedes prior discussions and understandings between the parties on the subject matter. In the form, Evaluation means the Customer's trial of the Data. R8 concerns data intended for the evaluation of models. What effect those clauses have on a transaction is for the parties' counsel.

### 5.3 Custom enterprise agreements

| Role | Usual heading |
|---|---|
| Specification term | Definitions: Specifications, Documentation or Data Description |
| Conformity warranty | Representations and warranties |
| Added-terms slot | Order form, schedule or statement of work |
| Merger clause | Entire agreement |
| Audit clause | Audit or records |

Where the agreement ranks its documents in an order of precedence, counsel selects the document with that order in view.

## 6. Machine-readable form

`crosswalk-0.3.1.json` carries the mappings of section 5 under `license_forms`.

`license-reading.json` is the buyer's input file. It names the license form, the clauses and parameters invoked, the buyer's requirement and tier pairs and no-gap list for the Pin, the declaration's hash and address where the buyer records them, and each party to the transaction that holds one of five roles: `vendor`, `de_identification_provider`, `redaction_provider`, `broker`, `marketplace`.

`python3 validate.py read-license license-reading.json --declaration declaration.json --tsr token.tsr` checks the declaration's form against `tdls-ai-vendor-declaration.schema.json` (version 0.3.0) and reports which blocks of the declaration are populated. It marks with `[pin]` these answers of the declaration, which contradict the Pin as the buyer's file would fill it: an unsigned or nonconforming declaration, a recorded hash that is another file's, a pair whose block is empty, a pair at tier A, or the pair R4:met, with no attestation offered or with a failing condition of R4, a pair on R3 above the vendor's stated tier, a pair on R5 with an element of the package marked false, and each entry that is, or begins with, unknown, not measured, not checked, not-measured, not-done, not-stated or none-stated under a requirement on the buyer's no-gap list. An entry to the same effect in other words, such as "to be determined", is left for the buyer to read. Where a line is marked, the tool withholds the filled Pin. With `--tsr` it says whether the content type of a time-stamp token and the declaration's SHA-256 digest are present in the token file. The token's structure and signature are left for `openssl ts -verify`.

Where `attestation.offered` is true, and `attestation.attester` equals the name of a party in the buyer's file, or `attestation.fee_fixed_before_result` is false, or `attestation.fee_depends_on_finding_sale_or_price` is true, the tool prints this line:

```text
R4: a condition of R4 fails on the inputs listed below; the buyer scores R4.
```

Each input the line rests on follows it. Where the buyer's pairs name tier A, or name R4:met, the tool marks each such pair with `[pin]` and withholds the filled Pin. Where the buyer's file names no such pair, the R4 line carries no mark. The tool leaves `attestation.attester_relationships` and `attestation.prior_engagements` for the buyer to read.

Where no line is marked, the tool prints the Pin with the declaration's SHA-256 filled in, with the token file's SHA-256 where both token checks pass, or `none` where no token file is given, and with the buyer's pairs, no-gap list and address where the buyer's file gives them.

## 7. Limits

The mappings are the author's reading on the date each form was opened. No publisher named here developed, reviewed, approved or endorsed this profile. Clause numbers and headings identify clauses. Each clause is described in this profile's own words, and no passage of a form is reproduced. A mapping says nothing about any party that uses a form. Scoring is the buyer's, under Part 5.
