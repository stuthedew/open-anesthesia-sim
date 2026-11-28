---
id: PL-L46W
title: Obtain and read the Dräger Vapor 2000 sevoflurane specification and Kelly and Kong 2011's full text, which no route reached on 2026-10-17, and type their locators into the test that pins the sevoflurane and isoflurane vaporizer maxima
priority: P1
effort: S
status: ready
classes: defect, safety, test, docs
touches: tests/unit/test_parameters.py
deferred-from: v0.7.0 - safety, deferred on the terms of ROADMAP.md § 'Deferring to the next gate': not live, checked 2026-11-28: the stored vaporizer maxima, 8% sevoflurane and 5% isoflurane, match the Datex-Ohmeda Tec 5 manual (part 1105-0100-000, August 1999, pages 21 and 30)
added: 2026-10-17
payoff: every vaporizer maximum is pinned by a test whose comment names the page that states it, so none of the three repeats only the data file's own quotation of its source
verify: ! grep -q 'was not checked here' tests/unit/test_parameters.py && ! grep -q 'specification itself was not read' tests/unit/test_parameters.py
---

**Problem.** Obtain and read the Dräger Vapor 2000 sevoflurane specification and Kelly and Kong 2011's full text, which no route reached on 2026-10-17, and type their locators into the test that pins the sevoflurane and isoflurane vaporizer maxima

The reading needs the project owner. Neither document could be reached from
the container, so this item waits on the project owner adding them to the
private references corpus, or on a route that reaches them.

**Evidence.** `test_vaporizer_maximum_matches_its_cited_specification` in
`tests/unit/test_parameters.py` (`PL-FY35`) pins each agent's
`max_delivered_concentration_percent` beside its source. Only desflurane's
18% was read at its source, in the abstract of Johnston et al. 1994 (PMID
8067562). The other two pins rest on the agent files' own source entries:

- Sevoflurane's 8% cites a "Drager Vapor 2000 Sevoflurane vaporizer
  specification: calibrated concentration range 0.2-8%", at a distributor's
  page on zurichcorp.com. On 2026-10-17 the egress gateway refused that host
  and www.draeger.com at CONNECT. A web search named Dräger's own data sheet,
  "Vapor 2000 and D-Vapor" (document pi 102223), but a search summary is not a
  reading. Two readings in the corpus agree with 8%: the Workbook for Gas Man,
  printed page 82, and Hendrickx and De Wolf in Modern Anesthetics, page 171.
- Isoflurane's 5% cites Kelly JM, Kong K-L, Anaesthesia 2011;66(8):682-688
  (PMID 21749341). The source entry reads it as both studied vaporizers being
  calibrated 0-5%. The abstract names the Penlon Sigma Delta and the
  Datex-Ohmeda Isotec 5 but not their scale. The full text is not in PubMed
  Central, and the publisher answered 403 on 2026-10-17.

**Why it matters.** The maximum bounds the delivered-concentration control a
user turns. Two of the three pins repeat the data file's own quotation of
its source, and `.claude/rules/test-oracles.md` rule 3 says such a pin cannot
catch a value that was wrong when it was stored. Nothing suggests either value
is wrong; this is a gap in traceability, not a known error.

**Done when.** Both documents have been read, and each pin's comment names the
page, table or section that states the value, in place of the comments that
say the source was not read or not checked. If a source does not state the
stored value, that is a finding against the data file instead. Reading Dräger's
own data sheet may also show that `sevoflurane.json` should cite it rather
than a distributor's page; that change would add the data file to `touches`.

**Checked 2026-11-22** against `d4e8200`: still applies. `test_vaporizer_maximum_matches_its_cited_specification` in `tests/unit/test_parameters.py` still says "the specification itself was not read" and "was not checked here". One part of the premise has changed. On 2026-11-22 `www.draeger.com` answered 302 and `zurichcorp.com` answered 200, so the Dräger specification may now be read directly. `onlinelibrary.wiley.com` answered 403, so Kelly and Kong 2011 still needs the private corpus or the owner.

**Reclassified 2026-11-28.** From `test, docs` at P3 to `defect, safety, test, docs` at P1, under `PL-W0WC`'s rule that a known gap in expected test coverage is a defect. `.claude/rules/test-oracles.md` rule 3 asks for each stored clinical value to be tested against its source, and two of the three vaporizer maxima are tested only against the data files' own quotation of it. The maximum is the top of the dial a user turns, so a wrong one would be a wrong value on screen. It joined v0.7.0's frozen list on 2026-11-28 and is deferred, with the check below as the record that its hazard is not live.

**Checked 2026-11-28.** The stored maxima are 8% for sevoflurane and 5% for isoflurane. The Datex-Ohmeda Tec 5 Continuous Flow Vaporizer Operation and Maintenance Manual (part number 1105-0100-000, August 1999) was read at full text on 2026-11-28, from a distributor's copy at `https://cdn.shopify.com/s/files/1/0579/5374/7139/files/Tec5.pdf`. Page 21 draws the Isotec 5's output against dial settings from 0.2 to 5%, and section 10.3 on page 30 names a "5% Vaporizer" and an "8% Vaporizer (Sevotec)". The Isotec 5 is one of the two vaporizers that `isoflurane.json`'s source names. This manual may be a better source for both pins than the two documents this brief asks for, and choosing it would add the two data files to `touches`. Dräger's own data sheet, "Vapor 2000 and D-Vapor" (pi 102223), answered 403 on 2026-11-28.
