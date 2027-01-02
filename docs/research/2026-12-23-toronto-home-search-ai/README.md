# Toronto home search with AI: research notes

Issue #324. Article source in `website/ai/toronto-home-search-ai/index.md`. Sections dated December describe the first draft; the January section below says what changed.

## Access and confidence

The original service checks were made on 2026-12-23, 18:20 to 18:40 America/Toronto, with no account, no login, no payment and no contact with any provider.

- **Verified:** observed directly (an HTTP reply, a control on a page, an MCP reply, an official page).
- **Provider says:** a claim on the provider's own page that was not exercised.
- **Unverified:** not checked, or could not be checked.
- **Restricted:** the site refused the request, or its terms or a login stand in the way.

**No listing search was sent to any service, by MCP, chat box or search form.** HouseMe.ai's terms say the service is for people with a genuine interest in buying, selling or leasing, forbid automated extraction of listing data, and say any use accepts the terms and creates a broker-consumer relationship. Dibz, PropSmart, aily, Tepian and HouseSigma have personal-use or no-scraping terms too. On 2026-12-23 the repository owner chose not to run listing searches. Listing search quality, AI matching, constraint handling, follow-ups and listing accuracy on live services are therefore **unverified**.

Before that decision, on the same day, we called `initialize` and `tools/list` on HouseMe's MCP server and opened its public pages. No HouseMe tool was called, no account was made and no box was ticked. Under the terms' own wording, that may still count as use.

The registry search matches server names only, so it can miss a server whose name does not contain the term. ChatGPT's app directory was not browsed while signed in. A missing result means "not found", not "does not exist".

## Review and recheck on 2027-01-02

An independent review found that the December draft was wrong to name HouseMe.ai as the only documented, no-login way for an outside assistant to search live Toronto listings. The article was rewritten as a lesson and these points were corrected. Publishing waits for the owner.

- **Valery Agent** (valeryagent.com, marked beta) documents MCP, OpenAPI and REST access to active Ontario MLS rentals with no account for search. Its listing-data and licence pages are dated 2026-10-16. Read only: developers page, llms.txt, openapi.json, listing-data terms, licence, acceptable use. **No tool was called.** Its licence allows one person's own residential rental search and bars using the interfaces to evaluate a machine-learning model, so the synthetic renter was not sent to it. Issue #324's live rental test was left out for that reason.
- **RentRadar** (rentradar.ai/mcp) documents a connector for Canadian rentals that needs a free account. Not connected.
- **Rentals.ca and liv.rent** have ChatGPT apps according to independent directories (ChatApp Radar, first indexed 2026-07-10; OpenApps and GPTStore, first listed 2026-10-29). ChatGPT's own directory could not be opened, so these are second-hand.
- **HouseMe.ai** public documents (llms-full.txt, openapi.json) list no sale-or-rent choice in the quick search and no longer describe a `keywords` field. The MCP tool list was not read again.
- **Official pages read again:** ontario.ca (tax, refund, standard lease guide), toronto.ca (tax page modified 2026-12-22), Landlord and Tenant Board guide, canada.ca (stored copies of the down payment and scam pages), Condominium Authority of Ontario (resale condos), ttc.ca (fare capping).
- **Replayed:** the six fixture tests passed with Python 3.13.18 and `evaluate.py` reproduced `results.md`. The published Dibz calculator call returned the same figures. The model was not run again.
- **Prompt:** the tested prompt told the model to treat listing text as information, that a den is not a bedroom and that parking must be included. The article now says so, and its copyable prompt has those lines. The copyable wording itself has not been run.
- **Worked example:** homes A, B, C and D are SYN-R01, SYN-R02, SYN-R04 and SYN-R07. "Your turn" is SYN-R03. Exercises use SYN-R05, SYN-S02 and SYN-S05. Descriptions are shortened.

## Hero

Drawn locally on 2026-12-23 and regenerated on CPU on 2026-12-24 by `make_hero.py` (hand-written SVG, the repository's own Instrument Serif and IBM Plex Sans fonts, headless Chrome, `sips`). Original Collegica artwork with the seven-dot mark at top left. No additional credit, likeness clearance or external image licence is required. The canvas is already 2:1, so no crop was needed. It is an illustration, not evidence. `hero.jpg` is 1774 x 887; `hero-900.jpg` is 900 x 450.

## Files

- `briefs.md`: four frozen synthetic briefs.
- `manual-filters.md`: filter controls seen on public pages.
- `make_hero.py`: draws the hero locally.
- `fixture/`: **synthetic** listings and what an assistant did with them.
  - `../make_fixture.py` writes `listings.json` (24 made-up listings and their answer key); `briefs.json` holds limits, preferences, assumptions and follow-ups.
  - `agent.py` runs the model; `runs/` holds its prompts and 12 two-turn answers.
  - `evaluate.py` is the answer key, the manual-filter baseline and the scorer; `results.md` is its output.
  - Tests: `cd fixture && python3 -m unittest test_fixture`.
- `evidence/`: scripts and their output.
  - `mcp_probe.py`, `mcp-discovery.txt`: initialize and tools/list for four MCP endpoints.
  - `calculators.sh`, `calculators.txt`: calculator and guide calls on Summitly and Dibz.
  - `land_transfer_tax.py`, `land-transfer-tax.txt`: independent check from official rates.
  - `registry_search.py`, `mcp-registry.txt`: official MCP registry.
  - `access_check.sh`, `access-check.txt`: HTTP status of each entry point.
  - `houseme-tool-schema.txt`: HouseMe tool descriptions (no tool called).

## Sources read on 2026-12-23

Providers: chimney.ai (What Chimney can do at /cando, where /faq now redirects; /properties, terms of use, AI and property information), houseme.ai (llms.txt, llms-full.txt, for-ai-agents, how-it-works, terms), summitly.ca (llms.txt, /.well-known/mcp.json), dibz.ca (llms.txt, claude-app, ChatGPT app post, terms), propsmart.ca (llms.txt, terms), tepian.ai (FAQ, terms), aily.ca (terms), housesigma.com (llms.txt, terms), houseful.ca (notice), wahi.com (redirect), support.crea.ca/DDF, Zumper's 2026-02-04 press release.

Official: ontario.ca (land transfer tax, first-time refund, standard lease guide), toronto.ca (Municipal Land Transfer Tax), tribunalsontario.ca (guide to the Residential Tenancies Act), canada.ca (down payment; Competition Bureau rental scam alert), registrantsearch.reco.on.ca.

Third-party MCP servers that claim REALTOR.ca, Rentals.ca, Zumper or PadMapper listings are in the registry (LayerCity, and scrapers sold through Apify and RapidAPI). No licence or permission from the source site was found, so none was called.

## The synthetic fixture

Everything in it is invented and marked `SYN-`. No live listing, open dataset or third-party text was used, so no data licence applies. It demonstrates a method; it verifies no service. The listings were written to contain problems that filters cannot see, so the comparison favours reading the text by construction.

The model was `claude-sonnet-5-6` through Claude Code 2.1.357 in print mode, effort medium, with tools, MCP servers, memory, settings and project files off, in an empty directory. It ran under the owner's existing Claude plan; nothing was bought. Claude Code still attaches a short context of its own (date, machine details and the signed-in account's email). The prompts used none of it, and the saved files were searched for it and hold none.

## Local verification on 2026-12-24

The 6 fixture tests passed with Python 3.14.7. From `fixture/`, `python3 evaluate.py | diff results.md -` reproduced the scores for the 24 saved answers. This replay made no model or housing-service calls.

The screenshots in `layout/` record the earlier draft and a local listing rehearsal at 390 × 844 and 1280 × 900. Both placements kept the mark, title and house in frame at 2:1 without horizontal overflow. The banner selected 900 and 1774 pixels respectively. The AI listing used the full image at both widths. The release changes the headline and replaces the draft warning with a description of the comparison.

To check the released layout from the website source repository with Quarto 1.9.38, Playwright and Chrome, run these commands from the repository root. The browser reads files from disk and blocks external requests. **The Node command overwrites the four committed JPEG screenshots in `layout/`.** Run it in a disposable checkout to preserve the earlier screenshots.

```sh
d=docs/research/2026-12-23-toronto-home-search-ai
pixi run quarto render website --no-execute
node "$d/layout/check.cjs" website/_site website/_site
```

## Citation check on 2026-12-24

Plain GET requests to the 37 distinct article links returned 31 successful responses after one redirect. The Dibz terms link now goes directly to `https://dibz.ca/terms/`. The Canadian HouseMe explanation names TRREB through PropTx. The Zumper and PadMapper home pages loaded on this check, unlike the previous day's browser challenges. REALTOR.ca, Zolo, Rentals.ca and liv.rent returned HTTP 403. Their search functions remain unverified.

The two public research links returned HTTP 404 before export. The export preserves this directory's path in `Collegica/collegica-code`, including `manual-filters.md` and `fixture/`. The code sample's MCP endpoint is an example command, not a page link. No MCP calls, listing searches or logins were made during this check.
