# Job Ad Compare

[Compare a Canadian job ad](https://coolcode.ca/jobadcompare/) with direct Job Bank postings for the same occupation and pay period. You can paste a listing, choose your own filters or [browse national hourly profiles](https://coolcode.ca/jobadcompare/occupations/) without JavaScript.

<!-- coolcode:guide -->
Try the line cook example and check how many hourly ads in Halifax and BC’s Lower Mainland–Southwest flag weekends. Filter for weekends to see how the sample and median starting pay change.
<!-- /coolcode:guide -->

## Reading a comparison

In the August through November 2026 edition, 122 of 172 Halifax hourly cook records flag weekend work. In Lower Mainland–Southwest, 195 of 577 do. The median advertised minimum is $17.50 per hour in Halifax and $21.00 in Lower Mainland–Southwest. The $22–$25 example is fictional. Change either amount, use a single low amount or leave both blank.

- **Find details to review** reads English title phrases, an explicit NOC code, dollar amounts, nearby pay-period words, work type and shift or benefit keywords. It uses rules, so a bonus could be mistaken for base pay and “no weekends” still contains “weekends”. Review the extracted range, choose an occupation and confirm the regions yourself. Shifts are never selected automatically.
- A range overlaps the entered offer when they share at least one amount, including the endpoints. The “below” and “above” counts describe records entirely outside the offer. The two medians summarize low and high endpoints separately. Fixed amounts count on both sides. Medians average the two middle values on even samples. Displayed amounts round to cents.
- Use the sample and exclusions panel to account for missing or reversed pay, other pay periods and the optional shift filter. A shift rate counts only affirmative flags. Unmarked schedules are unknown. The dental, pension and telework flags have no positive entries in this edition, so the tool offers questions to ask instead of estimates.
- The report withholds pay and shift statistics for fewer than five matching records. This editorial rule does not guarantee representativeness. Take special care below 20. Direct Job Bank ads cover only a subset of employers. The results cannot measure actual earnings, job quality or a benefit entitlement.

## Source and data format

[Job Postings Advertised on Canada’s National Job Bank Website](https://open.canada.ca/data/en/dataset/ea639e28-c0fc-48bf-b5dd-b8899bd43072) is published by Employment and Social Development Canada. Contains information licensed under the [Open Government Licence – Canada](https://open.canada.ca/en/open-government-licence-canada). This independent project transforms English monthly files. Dates, official download addresses and input digests are in [scripts/config.json](scripts/config.json). The comparison page links each original file and shows its source revision date separately from the local preparation date.

The four files contain 224,232 posting-location records, including 88,608 direct entries across 488 five-digit NOC 2021 groups and 135,624 third-party entries. We exclude the latter because comparable shift fields are unavailable. Each direct posting-location counts once, independent of vacancies. Reposted jobs and additional locations can appear again. A regional label is accepted only in the matching province or territory. The 226 unknown or inconsistent locations remain in their provincial and national totals. Avoid summing overlapping areas. We retain unusable pay in the exclusions tally.

The checked-in [edition](web/edition.json) groups identical facts under each NOC. Each tuple consists of the zero-based edition index, place code, pay unit index, work type index, minimum and maximum in Canadian cents, shift bit mask and row count. A zero pay pair denotes unusable pay. Bit positions follow the shifts array starting at zero. The places table contains the readable name, province or territory and Wage Window region code. National, provincial and territorial comparisons include the economic regions within them. Search aliases use curated phrases and up to eight common public titles per occupation seen at least three times.

## Privacy and links

The app downloads one public edition. Pasted text stays in this tab and is erased on extraction. It makes no network request to interpret text. No input is saved to local storage. Clear resets the form. Printing includes the entered pay range. A downloaded CSV and copied filter link exclude the pasted text and amounts. The CoolCode counter records a tool open by public ID and receives no field values. Visiting a link sends the destination its public parameters.

For example, [compare Ontario and BC administrative assistants](https://coolcode.ca/jobadcompare/?noc=13110&region=ON&other=BC&unit=Hour#compare). Supported public keys are `noc`, `region`, `other`, `unit`, `month`, `work` and `shift`. Use values from the edition and YYYY-MM for the month. Wage Window receives the selected occupation and two geographic codes. Federal Competitions can open an illustrative IT-02 or AS-02 example. These federal classifications are separate systems and are not equivalent to a NOC code.

## Expand or customize

1. Edit [scripts/config.json](scripts/config.json). Add a search phrase to `aliases` under the five-digit NOC, or append a new complete English month to `editions` in chronological order. Keep earlier entries. Each needs the first-posting month, original CSV URL, revision date and lowercase SHA-256 digest. Verify the source first, download to a separate cache, and run `sha256sum /path/to/file.csv`. Keep the official filename. For new geographies map exact province and region labels to verified [Wage Window](https://coolcode.ca/wagewindow/) codes. Use null for known inconsistent regions. New occupations are read automatically.
2. Run `python3 scripts/collect.py --cache /path/to/cache`, or omit the cache for a clean download. Python reads the English UTF-16, tab-separated files, verifies checksums, headers, identifiers, source months and fields, and replaces the edition only after validation. Review changed labels and newly available benefit or telework flags before updating the parser, interface and tests. Check totals against the original files. Keep previous editions accessible in version control.
3. The `example` object sets the opening regions, occupation and pay in dollars. Keep its static heading and link in `web/index.html` aligned. The `profilesMinimum` threshold controls generated national hourly pages. Set it to at least five. Update the source period in `tool.json`, this guide, any changed examples and tests. Check the new data, link filters and profiles before release.
4. Build and test from the repository root. The default build needs Python’s standard library and no network. The browser test uses test-only Playwright.

```sh
node --test tests/*.test.mjs
python3 -m unittest discover -s tests -v
python3 scripts/build.py
python3 -m pip install -r tests/browser-requirements.txt
python3 -m playwright install chromium
python3 tests/browser_smoke.py
python3 -m http.server --directory dist 8000
```

5. Check desktop, phone and print views and a nested occupation page. Keep the final navigation pass after profile generation, with one shared search provider per public page. Commit source, data, tests and documentation together. Keep generated dist and browser-checks output out of Git. A successful main build publishes via GitHub Actions on Pages. Verify the public tool, an occupation page, sitemap and handoffs, then synchronize the hub record, guide and discovery checks through the [CoolCode lifecycle](https://github.com/jsdyer/jsdyer.github.io/blob/main/docs/tool-lifecycle.md). There is no automatic data collection.
