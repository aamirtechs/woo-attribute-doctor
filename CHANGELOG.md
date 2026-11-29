# Changelog

## 1.0.0 - 2026-11-29

Initial release.

* WooCommerce product attribute audit over an attributes
  CSV export: duplicate terms (same name ignoring case,
  separators, and plurals), terms with inconsistent slugs
  for the same name, two different terms sharing one slug,
  empty terms with no products, attributes defined per
  product instead of shared globally, attributes with no
  terms at all, terms used on exactly one product, stale
  terms not modified in over a year, and terms whose last
  modified date is in the future.
* A per-attribute term table with scope, term count,
  total products, empty terms, and single-product terms,
  plus summary counts for duplicate terms, empty terms,
  inconsistent slugs, per-product attributes,
  single-product terms, and attributes with no terms.
* Term names compare ignoring case, separators, and
  plurals, so Red, red, Reds, T-Shirt, and T Shirt all
  count as the same term. Names ending in ss are left
  alone, so Glass does not become Glas.
* Data quality checks: malformed rows, missing attribute
  names, rows with an attribute but no term, invalid or
  missing product counts, invalid visible and variation
  flags, invalid or missing scopes and slugs, and invalid
  last modified dates.
* --min-products flags terms used on more than one but
  fewer than the given number of products, so thin terms
  are flagged even when they are not single-product terms.
  At most one count finding is reported per term.
* Last modified dates are compared against --as-of
  (default now); a date exactly one year old passes, and
  a date one day older is stale. The last modified column
  is optional, and the date checks only run when it is
  present.
* Defensive date parsing (ISO 8601 with or without a
  timezone, plus common day/month/year forms); a bad row
  is reported as a finding and never crashes the run.
  UTF-8 BOM headers and extra columns handled.
* Findings carry an attribute, a rule name, a severity
  (error or warning), and a message; errors and warnings
  are counted in the summary.
* Text and --json output, --out file output, --as-of and
  --min-products thresholds, and a --check CI gate that
  exits 1 on errors (and on warnings with --strict).
* Zero dependencies, Python 3.9 or newer.
