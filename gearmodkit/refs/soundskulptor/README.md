# Sound Skulptor donor references

Curated, sourced reference set for every Sound Skulptor donor (fetched 2026-12-14 from soundskulptor.com; groupdiy.com not included: 403 to kit-fetch, thread 33492 scanned in browser, no MP573 measurements found).

| File | Content |
|---|---|
| FACTS.tsv | 106 numeric/design facts, each with original URL (post/page), locator, grade, status=UNVERIFIED |
| SPECS.tsv | manufacturer "Specs" tab of each product page (grade=spec) |
| URLS.tsv | 31 product pages, 258 skdocs PDFs (schematic, parts list, setup/test guide, manual), 573 forum topics, with sha256 of fetched bytes |
| FORUM_TOPICS.tsv | 573 topics, 25 boards, 3442 posts (id, board, posts, first date, JPK posts, title) |
| IMAGES.tsv + images/ | 11 staff (JPK) forum attachments: DC test-point board photos |
| scripts/ | re-fetch and rebuild (crawl_site.py, crawl_forum.py, parse_forum.py, specs.py, facts.py, build_refs.py) |

Rules: grade order spec > manual > staff-forum > user-forum (sanity only). Raw PDFs and forum HTML are NOT stored (81 MB, third-party copyright): re-fetch with scripts (check sha256 in URLS.tsv; the forum changes). Facts paraphrase or give short numbers only. Everything is UNVERIFIED until a human compares it with netlist or measurement. DC-point values read from pictures were transcribed by eye.

Use: a `gmk anchor` row needs a src_id in sources/manifest.tsv; take URL + locator from FACTS.tsv, grade `forum` (staff) or `service_manual`/`spec_ceiling` per kit rules. Candidate anchors needing node mapping first: MP573 A..L DC points (tp_v), TS500 TP1..TP7 AC levels, CP554 A..G.

Known gaps: the pictures for EQ573/EQ573-II DC points are 404 as guest; eq573-ii-usermanual-01.pdf and tg-usermanual-01.pdf are linked but missing (404); TS500 test-table cell order must be checked on the page.

## Rebuild corpus (posts.json is NOT in the repo: third-party text, kept outside the repo)
`python3 -I scripts/crawl_forum.py` (curl, soundskulptor.com is fetchable; ~600 topics) then `python3 -I scripts/parse_forum.py` -> posts.json (keys topic, board, msg, subject, author, date, text, images, attach). Output folder is set at the top of each script. Check counts: 573 topics / 3442 posts (FORUM_TOPICS.tsv).
## Work queue
`QUEUE_staff_numeric_posts.tsv`: 219 staff posts with numbers not yet in FACTS.tsv (14/12/2026); 57 `TODO` remaining (0 for `CP554`/`CP5176`/`EQ573`), 50 `DONE`, 83 `NO_DATA`, 28 `SKIMMED`, 1 `IMAGE_TODO`. FACTS.tsv now has 106 rows (SS001-SS106).
