# Private prospect updates

Keep raw files, generated SQL and identity data outside the repository. Run from the repository root.

The private CHL workflow runs at 10:17 UTC on main only when the repository variable PB_DATA_COLLECTION_AUTHORIZED is yes. Leave it unset until permission covers bulk collection, storage and refresh for all three leagues. Configure PB_PGHOST, PB_PGUSER, PB_PGPASSWORD and PB_PG_CA as Actions secrets for a dedicated importer using verified TLS. The public points tracker is a separate job. Check season IDs before a season change.

The staged RDS includes a team lookup. import-stage.R also accepts a separate CSV as its second argument. Each league imports transactionally. The importer records verified roster memberships separately from season totals. Traded players can appear under multiple teams. Missing or ambiguous totals stay blank on first import. Failed refreshes preserve existing rows and their timestamps.

Once international storage permission is confirmed, set PB_INTERNATIONAL_IMPORT_AUTHORIZED to yes for that command only. The script tracker-import.py reads a JSON array of flattened Wikidata statements on stdin. Include all birthdate claims and ranks for each entity. Fields are p (entity URI), name (English label), d (P569 time), precision (string), rank (URI), ep (P2481 string). Match the owned 2026–27 tracker by unique external ID and exact name. Review the generated SQL privately. It contains its own transaction. The importer skips ambiguous identifiers and incomplete dates. A previously imported Wikidata identity changing leagues aborts the transaction for review. Roster labels come from tracker/players_europe.json. This path supplies no season statistics.

Run node --test tests/directory.test.js and python tests/directory.py with Playwright and Chromium installed. Browser tests stub authentication and data.
