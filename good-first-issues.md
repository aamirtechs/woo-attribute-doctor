# Good first issues

Seeded issues for new contributors. File each one on GitHub with
the `good first issue` and `help wanted` labels.

## 1. Add an attribute filter flag

Title: Let teams audit only one attribute

Description: A store with dozens of attributes does not always
want the whole catalog in one run. Add a --attribute flag that
only audits terms whose attribute name matches the given value
(case-insensitive), so a store owner can check one attribute at
a time. When the flag is absent, the current behavior stays:
every attribute is audited.

Difficulty: Easy

Acceptance criteria: with --attribute Color the sample file
audits 8 terms with 6 findings (5 errors, 1 warning: an
invalid slug, a duplicate term, an inconsistent slug, an
empty term, a single-product term, and a duplicate slug);
a test covers the filter and the case-insensitive match;
README documents the flag.

## 2. Add a worst-attributes table

Title: Show the attributes with the most findings

Description: After the per-attribute term table, print a short
table of the three attributes with the most findings
(attribute, findings, errors, warnings), so a store owner can
see at a glance which attributes need cleanup first. Ties
should break by attribute name.

Difficulty: Easy

Acceptance criteria: the table appears in text output with the
correct top three for the sample file (Color first with 6
findings, then Pattern with 4, then Finish with 3, breaking
the three-way tie at 3 with Material and Size by attribute
name); JSON output is unchanged; a test checks the table rows.

## 3. Report the attribute with the most empty terms in the summary

Title: Print the worst attribute for empty terms

Description: Add one line to the text summary naming the
attribute with the most empty terms (attribute name, empty
term count), so a store owner can act on the worst case
without reading every finding. When nothing is empty, the
line is omitted. When two attributes tie, name the first
one alphabetically.

Difficulty: Easy

Acceptance criteria: the line appears for the sample file
naming Color with 1 empty term (tied with Material, broken
alphabetically); it is absent for the clean file; JSON output
is unchanged; a test checks both cases.

## 4. Add a suggested-merges export

Title: Export a CSV of suggested term merges

Description: Add a --suggest-merges flag that writes a CSV
listing every duplicate-term group found (attribute,
canonical term, duplicate terms, slugs to merge), so a store
owner can hand the cleanup list to whoever fixes the catalog.
The canonical term is the first-seen spelling of the group.

Difficulty: Easy

Acceptance criteria: with --suggest-merges merges.csv the
sample file writes 4 groups (Color Red with red, Size X-Large
with X Large, Pattern Polka Dot with Polka Dots, Occasion
Dress with Dresses); the main report is unchanged; a test
checks the export rows.
