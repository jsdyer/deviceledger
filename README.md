# [Device Ledger](https://coolcode.ca/deviceledger/)

Find a Health Canada licence by number, listed company, licence name or exact device identifier. Compare active and archived entries.

<!-- coolcode:guide -->
Try an exact identifier from the label. Multiple licences can match. Compare the company and dates, and check Health Canada for current status and safety notices.
<!-- /coolcode:guide -->

Health Canada MDALL licence, company and identifier exports are checked daily. Verify the current entry at Health Canada.

Licence and company text stays in this tab. Exact identifier searches request one of 256 index files using the first byte of a hash. Never enter patient information.

## Expand or customize

Edit the controls and examples in web/index.html and the matching rules in web/model.mjs. Run `node --test tests/*.test.mjs`, `python -m unittest discover -s tests` and `python scripts/build.py`. Then run `python scripts/collect.py` to populate dist/data. The collector reads the official URLs in that script. It checks required fields before publication. The source date and check time have different meanings. Run `python tests/browser_smoke.py` with Playwright and Chromium installed. Push to main to publish through Pages. The Pages workflow can also be run manually.

[Health Canada MDALL](https://open.canada.ca/data/en/dataset/c801a084-210b-4cd2-8513-26a00b66eb6f), adapted under the Open Government Licence – Canada. The collector joins companies by company_id and identifiers by original_licence_no across unique licence numbers. An archived identifier can belong to a licence in the active file. The display labels both independently. Unmatched identifier rows are counted in the receipt. The first status date and end date are source fields. The two file names are retained even when their detailed status codes differ. This lookup does not infer a recall or a reason for archival.

Exact matching normalizes Unicode compatibility forms, trims the ends and uppercases. It keeps punctuation and internal whitespace. The browser requests the shard selected by the first SHA-256 byte, then compares full codes locally. This limits downloads. The shard request can narrow the possible codes. There is no patient lookup. The current and archived lists are refreshed together. This is a register lookup, with no reconstructed historical status between checks.
