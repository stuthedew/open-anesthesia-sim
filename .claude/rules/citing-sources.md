---
paths:
  - "/src/anesthesia_sim/data/**"
  - "/docs/MODEL.md"
  - "/docs/INTERFACE.md"
  - "/docs/VERIFICATION.md"
  - "/docs/PARAMETERS.md"
  - "/docs/references/**"
---

# Reaching a source, and recording which route you took

This file says how to reach a source from this environment, and what to record
once you have read it. `docs/PARAMETERS.md` § "Source hierarchy: what may be
cited as the authority for a value" decides a different question: whether a
source may be the authority for a stored value. Answer both.

## Direct HTTP reaches any host, and a publisher can still refuse

The owner sets the environment's network access, and `get_environment` returns
the setting. It is `Full`, which allows any domain (project owner, 2026-11-10,
ratified, over keeping the `Custom` allowlist, `PL-6VZF`).

**Commit nothing fetched from a third party**: no full text, no figure and no
screenshot of another party's page. `docs/references/README.md` §
"Redistribution" says which files this public repository may hold, and what an
extraction note may quote.

**Measure whether a host answers before saying that it does not.** Substitute
the hosts you need:

```sh
for h in doi.org api.crossref.org pubmed.ncbi.nlm.nih.gov www.nejm.org; do
  printf '%-28s %s\n' "$h" \
    "$(curl -sS -o /dev/null -w '%{http_code}' --max-time 15 "https://$h/" 2>&1 | tail -1)"
done
```

| What you see | What happened |
| --- | --- |
| `%{http_code}` is `000`, with `CONNECT tunnel failed, response 403` | The gateway refused, and the host was never contacted. |
| `HTTP/1.1 200 Connection Established`, then `HTTP/2 403` | The tunnel opened, and the **publisher** refused the client. |

Where the gateway refused, read the setting with `get_environment`, and read
the reason with `curl -sS "$HTTPS_PROXY/__agentproxy/status"`, under
`recentRelayFailures`. Then tell the owner, whose setting it is. Leave the
proxy, TLS verification and `HTTPS_PROXY` as they are.

Read a quotation or a value from the page itself with `curl`. `WebFetch`
returns a small model's summary of the page (`PL-B1BW`).

**A publisher's refusal, or a paywall, ends the direct route and not the
search for the source.** Try PubMed next, then the private reference corpus,
which holds full texts that publishers do not serve to a session. Where neither
holds the passage that a citation needs, § "When PubMed has no full text" below
says what to do.

**A sentence that says a host was refused carries its date**, because the
setting is outside the tree. `tools/doc_check.py` refuses one that does not
(`PL-CLW5`).

## The PubMed MCP server is that route

Read a record through the server, which returns the identifiers, the
bibliographic fields and the abstract as data. Use the direct page only to
check an identifier.

Its limits decide what a citation may claim:

- **Full text is PubMed Central only.** A paywalled article yields the abstract
  and no more, so claim nothing from it that needs the methods section.
- **It covers biomedical journals.** Where PubMed does not index a venue,
  record what could not be confirmed, such as a missing DOI, and never supply
  it from memory.
- **A record with no abstract and no full text ends the route.** The metadata
  then holds the literal string `[Abstract not available]` and no `pmc` entry
  under `identifiers`. Check for that pair rather than judging by the year.
  A record with an abstract and no `pmc` entry is the first limit instead.

## When PubMed has no full text

**Attach the private reference corpus**,
`stuthedew/open-anesthesia-sim-references`, which holds full texts that the
owner supplied (project owner, 2026-09-13, `PL-XJ5P`).

1. Attach it with `add_repo`: owner `stuthedew`, repo
   `open-anesthesia-sim-references`, access `read`.
2. Clone it outside the checkout, into the scratchpad directory your system
   prompt names: `git clone --depth 1
   https://github.com/stuthedew/open-anesthesia-sim-references
   "$SCRATCHPAD/open-anesthesia-sim-references"`. With no scratchpad, clone
   into `../open-anesthesia-sim-references`. A clone inside the checkout gets
   committed as a broken gitlink (`PL-548V`).
3. Read its `README.md` and its index file, INDEX.md. They list the holdings
   and route a topic to a book, a chapter and a printed page. Then search the extracted
   text with `grep -rn -i "<phrase>" text/`, which marks each printed page. A
   printed page number is not the PDF's page number in either book, and three
   of the papers are scans that this search cannot see.
4. Read a PDF with `pdftotext -layout FILE -`. Where `command -v pdftotext`
   finds nothing, run `apt-get update -qq && apt-get install -y -qq
   poppler-utils`. Render a page only for a figure, a flattened table, an exact
   quotation or a scan.
5. Write an extraction note in this repository for each source you read, so
   that no later session reads the same PDF again.
   `docs/references/README.md` says where the note goes and what it holds.

**A science question with no obvious paper behind it starts there too.** Two of
the holdings are whole books: *Modern Anesthetics* (Schüttler & Schwilden 2008)
and the *Workbook for Gas Man*. Neither is a measurement. The first is a tier 2
source and the second is tier 3, so use a chapter to find the measurement.

**Where the corpus does not hold the source, the route has ended.** Record the
gap in the item, and ask the project owner for the pages by number, because
they have institutional access. Keep the claim as it is until the source is
read: do not narrow it to fit what you could reach, and do not take a search
summary for a reading.

## A search result is not a source

Search for an identifier, then read the record through PubMed.

## Full text arrives with its subscripts flattened

The body comes back as plain prose, so `MAC_awake` reads as `MAC` and `ETCO2`
as `ETCO`. Take a number from that text, and check which symbol the number
belongs to against the abstract, the metadata, or `docs/VERIFICATION.md` §
"Symbols".

## Record the route and the depth, in the note itself

Every `sources` note you write or touch names **which route** you took (PubMed
metadata, PubMed full text, the source's own page, the private corpus, or a
document held in `docs/references/`), the date and the passages you read. The
entry's `read_depth` field gives **how much of the source you had**
(`READ_DEPTHS` in `core/parameters.py` defines its values). Without them, a reader cannot tell a
source that was read from one taken from a search summary. Use the data files'
own wording:

> Retrieved from PubMed (PMID 2001020) and verified against the abstract
> 2026-09-04.
