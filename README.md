# woo-attribute-doctor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/aamirtechs/woo-attribute-doctor/blob/main/LICENSE) [![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/aamirtechs/woo-attribute-doctor/issues)

A zero-dependency Python CLI that audits a WooCommerce
product attributes CSV export for the mess that builds up
in a real store catalog: duplicate terms (the same name
ignoring case, separators, and plurals), terms with
inconsistent slugs for the same name, empty terms with no
products, attributes defined per product instead of shared
globally, attributes with no terms at all, terms used on
exactly one product, stale terms that have not been
touched in over a year, and bad data such as malformed
rows, invalid counts, flags, scopes, slugs, and dates. It
also prints a per-attribute term table, so a store owner
can see which attributes carry the catalog and which ones
are dead weight.

WooCommerce stores grow attributes organically: a new term
typed slightly differently on every product, a per-product
attribute created instead of a shared one, a term left
behind when its last product is deleted. WooCommerce
itself never flags any of this, and the admin screens show
one term at a time, so the duplicates stay hidden until a
customer filters by Color and sees Red, red, and Reds as
three separate choices. This tool audits the whole export
offline, before the catalog is cleaned up or migrated.

## Install

Requires Python 3.9 or newer. No dependencies beyond the
standard library.

```bash
pip install woo-attribute-doctor
```

Or run it straight from the source checkout:

```bash
python3 woo_attribute_doctor.py examples/sample.csv
```

## Input format

A CSV export with a header row, one row per term.
Columns used: `attribute_name` (or `attribute`, `name`),
`term` (or `term_name`), `slug`, `product_count` (or
`products`, `count`), `visible` (or `is_visible`),
`variation` (or `is_variation`, `used_for_variations`),
`scope` (or `is_global`, `scope_type`), and the optional
`last_modified` (or `modified`, `updated`,
`last_updated`). Extra columns are ignored, so a full
export works as-is. A UTF-8 BOM header is handled. Only
`attribute_name` and `term` are required; the other
columns are optional, and the checks that need a missing
column are skipped.

`visible` and `variation` accept `yes`, `y`, `true`, `1`
for true and `no`, `n`, `false`, `0` for false.
`scope` accepts `global`, `shared`, or `taxonomy` for a
shared global attribute, and `per-product`,
`per_product`, `per product`, `product`, or `local` for a
per-product attribute. A `slug` must be lowercase letters
and digits joined by single hyphens (`red`, `x-large`,
`polka-dot`). Dates accept ISO 8601 with or without a
timezone (`2026-11-10`, `2026-11-10 08:00`,
`2026-11-10T08:00:00Z`), plus day/month/year and
month/day/year forms. Ambiguous dates use day/month/year: `10/11/2026`
means 10 November 2026. Use `YYYY-MM-DD` to avoid ambiguity.
A date with no timezone is read as UTC.

```csv
attribute_name,term,slug,product_count,visible,variation,scope,last_modified
Color,Red,red,12,yes,no,global,2026-11-10
Color,Blue,blue,8,yes,no,global,2026-11-12
Color,red,RED,5,yes,no,global,2026-11-14
Size,X-Large,x-large,4,yes,yes,global,2026-11-15
Material,Cotton,cotton,6,yes,no,per-product,2026-11-10
Season,,,5,yes,no,global,2026-11-10
```

An empty `product_count` means no count was recorded, and
the term is left out of the product totals. An empty
`slug` means the term has no URL slug. An empty `scope`
is treated as global. A term whose `last_modified` is
more than 365 days before the `--as-of` date is stale. A
term whose `last_modified` is after the `--as-of` date
cannot be right.

## What it checks

Errors, the ones that mean duplicated, dead, or badly
recorded data:

* `duplicate-term`: the same term name twice in one
  attribute, ignoring case, separators, and plurals, so
  Red, red, Reds, T-Shirt, and T Shirt all count as the
  same term. A name ending in ss is left alone, so Glass
  does not become Glas.
* `inconsistent-slug`: the same term name with different
  slugs in one attribute, so the two spellings point at
  different URLs.
* `duplicate-slug`: two different terms sharing one slug
  in one attribute, so two different terms share one URL
  slug.
* `empty-term`: a term used on no products, so it is dead
  weight in the catalog.
* `attribute-no-terms`: an attribute with no terms at
  all, so it adds nothing to the catalog.
* `empty-term-name`: a row with an attribute but no term,
  so it defines no term.
* `missing-attribute`: a row with an empty attribute
  name, so it cannot be assigned to an attribute. The row
  is skipped.
* `malformed-row`: a row with the wrong number of fields.
  The row is skipped and reported, never a crash.
* `invalid-product-count`: a product count that is not a
  valid non-negative whole number. The term is left out
  of the product totals.
* `invalid-flag`: a visible or variation value that is
  not a yes or no value.
* `invalid-scope`: a scope that is not global or
  per-product.
* `invalid-slug`: a slug that is not a lowercase
  hyphenated slug.
* `invalid-date`: a last modified date that matches no
  known format. The row is still audited on the fields
  that did parse.
* `future-date`: a last modified date after the `--as-of`
  date, so the date cannot be right.

Warnings, patterns worth investigating:

* `single-product-term`: a term used on exactly one
  product, so it may not be worth a shared term.
* `below-min-products`: with `--min-products` above 1, a
  term used on more than one but fewer than that many
  products. At most one count finding is reported per
  term, so a term with no products is an `empty-term`
  error, a term on one product is a `single-product-term`
  warning, and only then does this rule apply.
* `per-product-attribute`: an attribute defined per
  product instead of shared globally, so the same terms
  are recreated on every product. Reported once per
  attribute if any of its terms is per-product, even when
  other terms in the same attribute are global.
* `stale-term`: a term last modified at least 366 full
  days before `--as-of`. Exactly 365 days does not trigger
  this warning. The check uses elapsed days, not calendar years.
* `missing-product-count`: a product count left empty, so
  the term was left out of the product totals. A count
  that is present but invalid is an `invalid-product-count`
  error instead, not this warning.
* `missing-slug`: a slug left empty, so the term has no
  URL slug.
* `missing-scope`: a scope left empty, so the term was
  treated as global.

The summary reports the total products across all terms,
plus the counts of duplicate terms, empty terms,
inconsistent slugs, per-product attributes,
single-product terms, and attributes with no terms. The
per-attribute term table shows scope, term count, total
products, empty terms, and single-product terms for every
attribute.
Product totals sum the counts per term; a product counted under several terms contributes more than once.

## Usage

```bash
python3 woo_attribute_doctor.py examples/sample.csv --as-of 2026-11-29
```

Captured output:

```
ERROR [invalid-slug] Color: slug 'RED' for term 'red' is not a lowercase hyphenated slug
ERROR [invalid-slug] Size: slug 'x_large' for term 'X Large' is not a lowercase hyphenated slug
WARNING [missing-product-count] Style: product_count is empty for term 'Retro', so the term was left out of the product totals
ERROR [invalid-product-count] Brand: product_count 'abc' for term 'Adidas' is not a valid non-negative whole number, so the term was left out of the product totals
WARNING [missing-slug] Brand: slug is empty for term 'Puma', so the term has no URL slug
ERROR [invalid-product-count] Fit: product_count '-2' for term 'Loose' is not a valid non-negative whole number, so the term was left out of the product totals
ERROR [invalid-flag] Pattern: visible 'maybe' for term 'Floral' is not a yes or no value
ERROR [empty-term-name] Season: the row has an attribute but no term, so it defines no term
ERROR [invalid-scope] Weight: scope 'bogus' for term 'Heavy' is not global or per-product
ERROR [invalid-date] Finish: last_modified 'not-a-date' for term 'Glossy' is not a readable date
ERROR [malformed-row] row 35: row has 5 fields but the header has 8, so the row was skipped
ERROR [missing-attribute] row 36: attribute_name is empty, so the row cannot be assigned to an attribute and was skipped
WARNING [per-product-attribute] Material: attribute is defined per product instead of shared globally, so the same terms are recreated on every product
ERROR [attribute-no-terms] Season: attribute has no terms at all, so it adds nothing to the catalog and should be removed
ERROR [duplicate-term] Color: term 'red' duplicates term 'Red' (same name ignoring case, separators, and plurals), so customers see the same choice twice
ERROR [inconsistent-slug] Color: term 'red' uses slug 'RED' but the same term already uses slug 'red', so the two spellings point at different URLs
ERROR [empty-term] Color: term 'Green' is used on no products, so it is dead weight in the catalog
WARNING [single-product-term] Color: term 'Yellow' is used on exactly one product, so it may not be worth a shared term
ERROR [duplicate-slug] Color: slug 'red' is already used by term 'Red', so two different terms share one URL slug
ERROR [duplicate-term] Size: term 'X Large' duplicates term 'X-Large' (same name ignoring case, separators, and plurals), so customers see the same choice twice
ERROR [inconsistent-slug] Size: term 'X Large' uses slug 'x_large' but the same term already uses slug 'x-large', so the two spellings point at different URLs
ERROR [empty-term] Material: term 'Polyester' is used on no products, so it is dead weight in the catalog
WARNING [single-product-term] Material: term 'Silk' is used on exactly one product, so it may not be worth a shared term
WARNING [single-product-term] Pattern: term 'Polka Dot' is used on exactly one product, so it may not be worth a shared term
WARNING [stale-term] Finish: term 'Matte' was last modified 2024-03-15, over a year before the as-of date 2026-11-29, so it may be abandoned
ERROR [future-date] Finish: last_modified 2027-01-15 for term 'Satin' is after the as-of date 2026-11-29, so the date cannot be right
ERROR [duplicate-term] Pattern: term 'Polka Dots' duplicates term 'Polka Dot' (same name ignoring case, separators, and plurals), so customers see the same choice twice
ERROR [inconsistent-slug] Pattern: term 'Polka Dots' uses slug 'polka-dots' but the same term already uses slug 'polka-dot', so the two spellings point at different URLs
ERROR [duplicate-term] Occasion: term 'Dresses' duplicates term 'Dress' (same name ignoring case, separators, and plurals), so customers see the same choice twice
ERROR [inconsistent-slug] Occasion: term 'Dresses' uses slug 'dresses' but the same term already uses slug 'dress', so the two spellings point at different URLs

Attributes: 11, terms: 35, findings: 30, errors: 23, warnings: 7
Total products: 200
Most empty terms: Color (1 empty term)
Duplicate terms: 4, empty terms: 2, inconsistent slugs: 4, per-product attributes: 1, single-product terms: 3, attributes with no terms: 1

Per-attribute term table:
attribute    scope       terms products empty single
Color        global          8       33     1      1
Size         global          5       59     0      0
Material     per-product     3        7     1      1
Style        global          3       16     0      0
Brand        global          3       36     0      0
Fit          global          3        8     0      0
Pattern      global          4        9     0      1
Season       global          0        0     0      0
Weight       global          1        3     0      0
Finish       global          3       19     0      0
Occasion     global          2       10     0      0

Attributes with the most findings:
attribute findings errors warnings
Color            6      5        1
Pattern          4      3        1
Finish           3      2        1
```

The sample has 38 rows; the malformed row 35 and the
row with no attribute name are skipped, and the Season
row defines no term, so 35 terms are audited across 11
attributes. The headline numbers are 30 findings, 23
errors, 7 warnings, and 200 total products. The duplicate
story is the real one: Color has Red, red, and Crimson
all fighting over the slug `red`; Size has X-Large and X
Large as two terms; Pattern has Polka Dot and Polka Dots;
Occasion has Dress and Dresses. Material is the only
per-product attribute, and Season is an attribute with no
terms at all. The worst attribute is Color with 6
findings.

Use it as a CI gate: `--check` exits 1 when any error is
found, and 0 otherwise. On the sample above it exits 1:

```bash
python3 woo_attribute_doctor.py examples/sample.csv --as-of 2026-11-29 --check
```

On `examples/clean.csv`, four clean attributes, it exits 0:

```bash
python3 woo_attribute_doctor.py examples/clean.csv --as-of 2026-11-29 --check
```

```
Attributes: 4, terms: 6, findings: 0, errors: 0, warnings: 0
Total products: 70
Duplicate terms: 0, empty terms: 0, inconsistent slugs: 0, per-product attributes: 0, single-product terms: 0, attributes with no terms: 0

Per-attribute term table:
attribute    scope       terms products empty single
Color        global          2       20     0      0
Size         global          2       35     0      0
Material     global          1        6     0      0
Style        global          1        9     0      0

All attributes clean.
```

With `--strict`, `--check` also fails on warnings.
`examples/warnings-only.csv` has one term used on a
single product, one per-product attribute, and one stale
term, so it passes `--check` (exit 0) and fails
`--check --strict` (exit 1). Setting `--min-products 5`
warns about terms used on 2 to 4 products without
removing them from the report or totals:

```bash
python3 woo_attribute_doctor.py examples/sample.csv --as-of 2026-11-29 --min-products 5 --check
```

That run leaves 41 findings and 18 warnings, with 11 new
`below-min-products` warnings for Purple, Orange, and
Crimson in Color, X-Large and X Large in Size, Regular in
Fit, Striped, Floral, and Polka Dots in Pattern, Heavy in
Weight, and Dresses in Occasion.

`--json` emits the summary, the per-attribute term table,
and the findings as JSON, and `--out` writes the report
to a file.

## Options

| Flag | Meaning |
| --- | --- |
| `--min-products` | Minimum products a term should be used on; terms used on more than one but fewer than this many products are flagged (default: 0, off) |
| `--as-of` | Date to compare last modified dates against, for example 2026-11-29 (default: now) |
| `--json` | Emit JSON instead of text |
| `--check` | Exit 1 if any error is found |
| `--strict` | With --check, also exit 1 on warnings |
| `--suggest-merges merges.csv` | Export duplicate groups, preserving the first spelling. Multiple alternate names or slugs in a group are separated by semicolons. |
| `--out` | Write the report to a file |

## Edge cases

* A row with too many or too few fields is a malformed-row
  error and is skipped; the rest of the file is still
  audited.
* A row with an empty attribute name is a
  missing-attribute error and is skipped. A row with an
  attribute but no term is an empty-term-name error, and
  the attribute is reported as having no terms if no other
  row defines one.
* Duplicate terms are matched within one attribute only:
  the same term name in two different attributes is fine.
  Inconsistent slugs and duplicate slugs are matched the
  same way.
* Write `--suggest-merges` to a separate file. It must not be the input CSV or the report file selected with `--out`.
* A bad date is an invalid-date error, and the row is
  still audited on the fields that did parse, so one bad
  date never hides the other problems on the term.
* A term with a missing or invalid product count gets no
  count finding, because the count is unknown. At most one
  count finding is reported per term.
* A term with no slug gets a missing-slug warning, not an
  invalid-slug error. A term with a present but invalid
  slug is an invalid-slug error.
* An empty `visible` or `variation` flag is treated as
  not recorded and gets no finding. An empty `scope` is
  treated as global with a missing-scope warning.
* A blank line in the file is skipped silently.
* `--as-of` makes runs reproducible: without it, the
  stale-term and future-date checks compare against the
  current time. The last modified column is optional, and
  without it those checks do not run.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

The suite covers date parsing, name normalization
across case, separators, and plurals, count, flag, and
scope parsing, header aliases and BOM handling, malformed
rows, missing attributes, empty term names, duplicate
terms, inconsistent and duplicate slugs, empty and
single-product terms, the minimum products flag, per
product attributes, attributes with no terms, invalid
counts, flags, scopes, slugs, and dates, stale and future
dates at and around the one-year boundary, summary counts
and per-attribute rows, text and JSON output, and
`--check` and `--strict` exit codes. If pytest is installed,
run the same suite with `python3 -m pytest -q`.

## License

MIT. See [LICENSE](LICENSE).
