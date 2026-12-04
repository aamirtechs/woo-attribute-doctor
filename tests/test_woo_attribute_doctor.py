"""Tests for woo_attribute_doctor."""

import csv
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

import woo_attribute_doctor as wad

AS_OF = datetime(2026, 11, 29, tzinfo=timezone.utc)

HEADER = ("attribute_name,term,slug,product_count,visible,"
          "variation,scope,last_modified\n")


def row(attribute="Color", term="Red", slug="red", count="12",
        visible="yes", variation="no", scope="global",
        modified="2026-11-10"):
    """Build one CSV row with sane defaults."""
    return ",".join((attribute, term, slug, count, visible,
                     variation, scope, modified)) + "\n"


def make_term(**overrides):
    """Build one term dict with sane defaults."""
    term = {"attribute": "Color",
            "attribute_key": "color",
            "term": "Red",
            "term_key": "red",
            "slug": "red",
            "product_count": 12,
            "visible": True,
            "variation": False,
            "scope": "global",
            "last_modified": None,
            "line": 2}
    term.update(overrides)
    return term


def make_attribute(name="Color", terms=None):
    """Build one attribute dict with sane defaults."""
    return {"name": name,
            "terms": terms if terms is not None else [],
            "has_terms": terms is not None and len(terms) > 0}


def write_csv(text):
    """Write CSV text to a temp file and return its path."""
    handle = tempfile.NamedTemporaryFile(
        "w", suffix=".csv", delete=False, encoding="utf-8")
    handle.write(text)
    handle.close()
    return handle.name


def run_cli(*argv):
    """Run main() capturing stdout and stderr, return (code, out, err)."""
    buffer = io.StringIO()
    errors = io.StringIO()
    with redirect_stdout(buffer), redirect_stderr(errors):
        try:
            code = wad.main(list(argv))
        except SystemExit as exc:
            code = exc.code
    return code, buffer.getvalue(), errors.getvalue()


def findings_by_rule(findings):
    """Group findings by rule name."""
    grouped = {}
    for item in findings:
        grouped.setdefault(item.rule, []).append(item)
    return grouped


def parse_text(text, as_of=AS_OF):
    """Parse CSV text and return (terms, attributes, findings)."""
    path = write_csv(text)
    try:
        return wad.parse_csv(path, as_of)
    finally:
        os.unlink(path)


class TestParseTimestamp(unittest.TestCase):
    """Date parsing accepts the export formats and rejects junk."""

    def test_iso_date(self):
        parsed = wad.parse_timestamp("2026-11-10")
        self.assertEqual(parsed, datetime(2026, 11, 10,
                                          tzinfo=timezone.utc))

    def test_iso_datetime_with_z(self):
        parsed = wad.parse_timestamp("2026-11-10T08:30:00Z")
        self.assertEqual(parsed, datetime(2026, 11, 10, 8, 30,
                                          tzinfo=timezone.utc))

    def test_day_month_year(self):
        parsed = wad.parse_timestamp("10/11/2026")
        self.assertEqual(parsed, datetime(2026, 11, 10,
                                          tzinfo=timezone.utc))

    def test_empty_returns_none(self):
        self.assertIsNone(wad.parse_timestamp(""))
        self.assertIsNone(wad.parse_timestamp("   "))
        self.assertIsNone(wad.parse_timestamp(None))

    def test_junk_returns_none(self):
        self.assertIsNone(wad.parse_timestamp("not-a-date"))
        self.assertIsNone(wad.parse_timestamp("2026-13-40"))


class TestNormalizeName(unittest.TestCase):
    """Name normalization ignores case, separators, and plurals."""

    def test_case_insensitive(self):
        self.assertEqual(wad.normalize_name("Red"),
                         wad.normalize_name("RED"))

    def test_separators_ignored(self):
        self.assertEqual(wad.normalize_name("T-Shirt"),
                         wad.normalize_name("T Shirt"))
        self.assertEqual(wad.normalize_name("X_Large"),
                         wad.normalize_name("X Large"))

    def test_simple_plural(self):
        self.assertEqual(wad.normalize_name("Dresses"),
                         wad.normalize_name("Dress"))
        self.assertEqual(wad.normalize_name("Shoes"),
                         wad.normalize_name("Shoe"))

    def test_ies_plural(self):
        self.assertEqual(wad.normalize_name("Berries"),
                         wad.normalize_name("Berry"))

    def test_es_plural(self):
        self.assertEqual(wad.normalize_name("Boxes"),
                         wad.normalize_name("Box"))
        self.assertEqual(wad.normalize_name("Glasses"),
                         wad.normalize_name("Glass"))
        self.assertEqual(wad.normalize_name("Watches"),
                         wad.normalize_name("Watch"))

    def test_ss_not_stripped(self):
        self.assertEqual(wad.normalize_name("Glass"), "glass")
        self.assertNotEqual(wad.normalize_name("Glass"),
                            wad.normalize_name("Glas"))

    def test_different_names_stay_different(self):
        self.assertNotEqual(wad.normalize_name("Red"),
                            wad.normalize_name("Blue"))
        self.assertNotEqual(wad.normalize_name("Striped"),
                            wad.normalize_name("Stripe"))


class TestParseCount(unittest.TestCase):
    """Product count parsing accepts whole numbers only."""

    def test_plain_number(self):
        self.assertEqual(wad.parse_count("12"), (12, True))

    def test_zero(self):
        self.assertEqual(wad.parse_count("0"), (0, True))

    def test_thousands_comma(self):
        self.assertEqual(wad.parse_count("1,200"), (1200, True))

    def test_empty_is_missing_not_invalid(self):
        self.assertEqual(wad.parse_count(""), (None, True))
        self.assertEqual(wad.parse_count("   "), (None, True))

    def test_text_is_invalid(self):
        self.assertEqual(wad.parse_count("abc"), (None, False))

    def test_fraction_is_invalid(self):
        self.assertEqual(wad.parse_count("12.5"), (None, False))

    def test_negative_is_invalid(self):
        self.assertEqual(wad.parse_count("-2"), (None, False))


class TestParseFlag(unittest.TestCase):
    """Flag parsing accepts the yes/no spellings."""

    def test_true_spellings(self):
        for text in ("yes", "Yes", "YES", "y", "true", "True", "1"):
            self.assertEqual(wad.parse_flag(text), (True, True))

    def test_false_spellings(self):
        for text in ("no", "No", "n", "false", "False", "0"):
            self.assertEqual(wad.parse_flag(text), (False, True))

    def test_empty_is_missing_not_invalid(self):
        self.assertEqual(wad.parse_flag(""), (None, True))

    def test_junk_is_invalid(self):
        self.assertEqual(wad.parse_flag("maybe"), (None, False))
        self.assertEqual(wad.parse_flag("2"), (None, False))


class TestParseScope(unittest.TestCase):
    """Scope parsing accepts the global and per-product spellings."""

    def test_global_spellings(self):
        for text in ("global", "Global", "shared", "taxonomy"):
            self.assertEqual(wad.parse_scope(text), ("global", True))

    def test_per_product_spellings(self):
        for text in ("per-product", "per_product", "per product",
                     "product", "local"):
            self.assertEqual(wad.parse_scope(text),
                             ("per-product", True))

    def test_empty_is_missing_not_invalid(self):
        self.assertEqual(wad.parse_scope(""), (None, True))

    def test_junk_is_invalid(self):
        self.assertEqual(wad.parse_scope("bogus"), (None, False))


class TestParseCsv(unittest.TestCase):
    """CSV parsing handles headers, aliases, BOM, and bad rows."""

    def test_header_aliases(self):
        text = ("attribute,term_name,slug,products,is_visible,"
                "is_variation,is_global,modified\n"
                + row())
        terms, attributes, findings = parse_text(text)
        self.assertEqual(len(terms), 1)
        self.assertEqual(terms[0]["attribute"], "Color")
        self.assertEqual(terms[0]["term"], "Red")
        self.assertEqual(terms[0]["product_count"], 12)
        self.assertIs(terms[0]["visible"], True)
        self.assertIs(terms[0]["variation"], False)
        self.assertEqual(terms[0]["scope"], "global")
        self.assertEqual(findings, [])

    def test_bom_header(self):
        text = "\ufeff" + HEADER + row()
        terms, attributes, findings = parse_text(text)
        self.assertEqual(len(terms), 1)
        self.assertEqual(findings, [])

    def test_extra_columns_ignored(self):
        text = HEADER.rstrip("\n") + ",notes\n" + row().rstrip("\n") \
            + ",extra note\n"
        terms, attributes, findings = parse_text(text)
        self.assertEqual(len(terms), 1)
        self.assertEqual(findings, [])

    def test_blank_lines_skipped(self):
        text = HEADER + "\n" + row() + "\n"
        terms, attributes, findings = parse_text(text)
        self.assertEqual(len(terms), 1)
        self.assertEqual(findings, [])

    def test_missing_attribute_column(self):
        text = "term,slug,product_count\nRed,red,12\n"
        path = write_csv(text)
        try:
            with self.assertRaises(ValueError) as caught:
                wad.parse_csv(path, AS_OF)
        finally:
            os.unlink(path)
        self.assertIn("no attribute_name column", str(caught.exception))

    def test_missing_term_column(self):
        text = "attribute_name,slug,product_count\nColor,red,12\n"
        path = write_csv(text)
        try:
            with self.assertRaises(ValueError) as caught:
                wad.parse_csv(path, AS_OF)
        finally:
            os.unlink(path)
        self.assertIn("no term column", str(caught.exception))

    def test_empty_file(self):
        path = write_csv("")
        try:
            with self.assertRaises(ValueError) as caught:
                wad.parse_csv(path, AS_OF)
        finally:
            os.unlink(path)
        self.assertIn("empty", str(caught.exception))

    def test_unreadable_file(self):
        with self.assertRaises(ValueError) as caught:
            wad.parse_csv("/no/such/file.csv", AS_OF)
        self.assertIn("cannot read", str(caught.exception))

    def test_malformed_row(self):
        text = HEADER + row() + "Bad,Row,111\n"
        terms, attributes, findings = parse_text(text)
        self.assertEqual(len(terms), 1)
        grouped = findings_by_rule(findings)
        self.assertEqual(len(grouped["malformed-row"]), 1)
        self.assertEqual(grouped["malformed-row"][0].severity, "error")

    def test_missing_attribute(self):
        text = HEADER + row(attribute="")
        terms, attributes, findings = parse_text(text)
        self.assertEqual(len(terms), 0)
        grouped = findings_by_rule(findings)
        self.assertEqual(len(grouped["missing-attribute"]), 1)

    def test_empty_term_name(self):
        text = HEADER + row(term="")
        terms, attributes, findings = parse_text(text)
        self.assertEqual(len(terms), 0)
        grouped = findings_by_rule(findings)
        self.assertEqual(len(grouped["empty-term-name"]), 1)
        self.assertEqual(grouped["empty-term-name"][0].attribute,
                         "Color")

    def test_attribute_recorded_with_no_terms(self):
        text = HEADER + row(term="")
        terms, attributes, findings = parse_text(text)
        self.assertIn("color", attributes)
        self.assertFalse(attributes["color"]["has_terms"])

    def test_missing_product_count_warning(self):
        text = HEADER + row(count="")
        terms, attributes, findings = parse_text(text)
        self.assertIsNone(terms[0]["product_count"])
        grouped = findings_by_rule(findings)
        self.assertEqual(len(grouped["missing-product-count"]), 1)
        self.assertEqual(grouped["missing-product-count"][0].severity,
                         "warning")

    def test_missing_slug_warning(self):
        text = HEADER + row(slug="")
        terms, attributes, findings = parse_text(text)
        grouped = findings_by_rule(findings)
        self.assertEqual(len(grouped["missing-slug"]), 1)

    def test_missing_scope_warning(self):
        text = HEADER + row(scope="")
        terms, attributes, findings = parse_text(text)
        self.assertIsNone(terms[0]["scope"])
        grouped = findings_by_rule(findings)
        self.assertEqual(len(grouped["missing-scope"]), 1)


class TestDuplicateTerm(unittest.TestCase):
    """Duplicate terms are caught across case, separators, plurals."""

    def audit(self, text):
        terms, attributes, findings = parse_text(text)
        findings.extend(wad.audit(terms, attributes, AS_OF))
        return findings_by_rule(findings)

    def test_case_duplicate(self):
        text = HEADER + row() + row(term="red", slug="red-2")
        grouped = self.audit(text)
        self.assertEqual(len(grouped["duplicate-term"]), 1)
        self.assertEqual(grouped["duplicate-term"][0].severity, "error")

    def test_separator_duplicate(self):
        text = HEADER + row(term="X-Large", slug="x-large") \
            + row(term="X Large", slug="x-large-2")
        grouped = self.audit(text)
        self.assertEqual(len(grouped["duplicate-term"]), 1)

    def test_plural_duplicate(self):
        text = HEADER + row(term="Dress", slug="dress") \
            + row(term="Dresses", slug="dresses")
        grouped = self.audit(text)
        self.assertEqual(len(grouped["duplicate-term"]), 1)

    def test_same_term_other_attribute_is_fine(self):
        text = HEADER + row() + row(attribute="Size")
        grouped = self.audit(text)
        self.assertNotIn("duplicate-term", grouped)

    def test_distinct_terms_are_fine(self):
        text = HEADER + row() + row(term="Blue", slug="blue")
        grouped = self.audit(text)
        self.assertNotIn("duplicate-term", grouped)

    def test_three_way_duplicate_reports_two(self):
        text = HEADER + row() + row(term="red", slug="red-2") \
            + row(term="Reds", slug="reds")
        grouped = self.audit(text)
        self.assertEqual(len(grouped["duplicate-term"]), 2)


class TestInconsistentSlug(unittest.TestCase):
    """The same term with two slugs is flagged."""

    def test_inconsistent_slug(self):
        text = HEADER + row() + row(term="red", slug="red-2")
        terms, attributes, findings = parse_text(text)
        findings.extend(wad.audit(terms, attributes, AS_OF))
        grouped = findings_by_rule(findings)
        self.assertEqual(len(grouped["inconsistent-slug"]), 1)

    def test_same_slug_is_fine(self):
        text = HEADER + row() + row(term="red", slug="red")
        terms, attributes, findings = parse_text(text)
        findings.extend(wad.audit(terms, attributes, AS_OF))
        grouped = findings_by_rule(findings)
        self.assertNotIn("inconsistent-slug", grouped)


class TestDuplicateSlug(unittest.TestCase):
    """Two different terms sharing one slug is flagged."""

    def test_duplicate_slug(self):
        text = HEADER + row() \
            + row(term="Crimson", slug="red", count="2")
        terms, attributes, findings = parse_text(text)
        findings.extend(wad.audit(terms, attributes, AS_OF))
        grouped = findings_by_rule(findings)
        self.assertEqual(len(grouped["duplicate-slug"]), 1)

    def test_same_term_same_slug_is_not_duplicate_slug(self):
        text = HEADER + row() + row(term="red", slug="red")
        terms, attributes, findings = parse_text(text)
        findings.extend(wad.audit(terms, attributes, AS_OF))
        grouped = findings_by_rule(findings)
        self.assertNotIn("duplicate-slug", grouped)


class TestCountFindings(unittest.TestCase):
    """Empty, single-product, and below-minimum terms are flagged."""

    def audit(self, text, min_products=0):
        terms, attributes, findings = parse_text(text)
        findings.extend(wad.audit(terms, attributes, AS_OF,
                                  min_products=min_products))
        return findings_by_rule(findings)

    def test_empty_term(self):
        text = HEADER + row(count="0")
        grouped = self.audit(text)
        self.assertEqual(len(grouped["empty-term"]), 1)
        self.assertEqual(grouped["empty-term"][0].severity, "error")

    def test_single_product_term(self):
        text = HEADER + row(count="1")
        grouped = self.audit(text)
        self.assertEqual(len(grouped["single-product-term"]), 1)
        self.assertEqual(
            grouped["single-product-term"][0].severity, "warning")

    def test_missing_count_gets_no_count_finding(self):
        text = HEADER + row(count="")
        grouped = self.audit(text)
        self.assertNotIn("empty-term", grouped)
        self.assertNotIn("single-product-term", grouped)

    def test_invalid_count_gets_no_count_finding(self):
        text = HEADER + row(count="abc")
        grouped = self.audit(text)
        self.assertNotIn("empty-term", grouped)
        self.assertNotIn("single-product-term", grouped)

    def test_below_min_products(self):
        text = HEADER + row(count="3")
        grouped = self.audit(text, min_products=5)
        self.assertEqual(len(grouped["below-min-products"]), 1)

    def test_min_products_off_by_default(self):
        text = HEADER + row(count="3")
        grouped = self.audit(text)
        self.assertNotIn("below-min-products", grouped)

    def test_min_products_boundary(self):
        text = HEADER + row(count="5")
        grouped = self.audit(text, min_products=5)
        self.assertNotIn("below-min-products", grouped)

    def test_single_product_not_also_below_min(self):
        text = HEADER + row(count="1")
        grouped = self.audit(text, min_products=5)
        self.assertEqual(len(grouped["single-product-term"]), 1)
        self.assertNotIn("below-min-products", grouped)

    def test_at_most_one_count_finding(self):
        text = HEADER + row(count="0")
        grouped = self.audit(text, min_products=5)
        self.assertEqual(len(grouped["empty-term"]), 1)
        self.assertNotIn("below-min-products", grouped)


class TestAttributeFindings(unittest.TestCase):
    """Per-product attributes and attributes with no terms."""

    def test_per_product_attribute(self):
        text = HEADER + row(scope="per-product") \
            + row(term="Blue", slug="blue", scope="per-product")
        terms, attributes, findings = parse_text(text)
        findings.extend(wad.audit(terms, attributes, AS_OF))
        grouped = findings_by_rule(findings)
        self.assertEqual(len(grouped["per-product-attribute"]), 1)
        self.assertEqual(
            grouped["per-product-attribute"][0].severity, "warning")

    def test_global_attribute_is_fine(self):
        text = HEADER + row()
        terms, attributes, findings = parse_text(text)
        findings.extend(wad.audit(terms, attributes, AS_OF))
        grouped = findings_by_rule(findings)
        self.assertNotIn("per-product-attribute", grouped)

    def test_attribute_with_no_terms(self):
        text = HEADER + row(term="")
        terms, attributes, findings = parse_text(text)
        findings.extend(wad.audit(terms, attributes, AS_OF))
        grouped = findings_by_rule(findings)
        self.assertEqual(len(grouped["attribute-no-terms"]), 1)
        self.assertEqual(grouped["attribute-no-terms"][0].severity,
                         "error")

    def test_attribute_with_terms_is_fine(self):
        text = HEADER + row()
        terms, attributes, findings = parse_text(text)
        findings.extend(wad.audit(terms, attributes, AS_OF))
        grouped = findings_by_rule(findings)
        self.assertNotIn("attribute-no-terms", grouped)


class TestBadData(unittest.TestCase):
    """Invalid counts, flags, scopes, slugs, and dates are errors."""

    def test_invalid_product_count(self):
        text = HEADER + row(count="abc")
        terms, attributes, findings = parse_text(text)
        grouped = findings_by_rule(findings)
        self.assertEqual(len(grouped["invalid-product-count"]), 1)

    def test_negative_product_count(self):
        text = HEADER + row(count="-2")
        terms, attributes, findings = parse_text(text)
        grouped = findings_by_rule(findings)
        self.assertEqual(len(grouped["invalid-product-count"]), 1)

    def test_invalid_flag(self):
        text = HEADER + row(visible="maybe")
        terms, attributes, findings = parse_text(text)
        grouped = findings_by_rule(findings)
        self.assertEqual(len(grouped["invalid-flag"]), 1)

    def test_invalid_scope(self):
        text = HEADER + row(scope="bogus")
        terms, attributes, findings = parse_text(text)
        grouped = findings_by_rule(findings)
        self.assertEqual(len(grouped["invalid-scope"]), 1)

    def test_invalid_slug_uppercase(self):
        text = HEADER + row(slug="RED")
        terms, attributes, findings = parse_text(text)
        grouped = findings_by_rule(findings)
        self.assertEqual(len(grouped["invalid-slug"]), 1)

    def test_invalid_slug_underscore(self):
        text = HEADER + row(slug="x_large")
        terms, attributes, findings = parse_text(text)
        grouped = findings_by_rule(findings)
        self.assertEqual(len(grouped["invalid-slug"]), 1)

    def test_valid_slug_with_number(self):
        text = HEADER + row(slug="red-2")
        terms, attributes, findings = parse_text(text)
        grouped = findings_by_rule(findings)
        self.assertNotIn("invalid-slug", grouped)

    def test_invalid_date(self):
        text = HEADER + row(modified="not-a-date")
        terms, attributes, findings = parse_text(text)
        grouped = findings_by_rule(findings)
        self.assertEqual(len(grouped["invalid-date"]), 1)


class TestDateFindings(unittest.TestCase):
    """Stale and future last modified dates are flagged."""

    def audit(self, text):
        terms, attributes, findings = parse_text(text)
        findings.extend(wad.audit(terms, attributes, AS_OF))
        return findings_by_rule(findings)

    def test_stale_term(self):
        text = HEADER + row(modified="2024-03-15")
        grouped = self.audit(text)
        self.assertEqual(len(grouped["stale-term"]), 1)
        self.assertEqual(grouped["stale-term"][0].severity, "warning")

    def test_exactly_one_year_is_not_stale(self):
        text = HEADER + row(modified="2025-11-29")
        grouped = self.audit(text)
        self.assertNotIn("stale-term", grouped)

    def test_one_year_and_a_day_is_stale(self):
        text = HEADER + row(modified="2025-11-28")
        grouped = self.audit(text)
        self.assertEqual(len(grouped["stale-term"]), 1)

    def test_future_date(self):
        text = HEADER + row(modified="2027-01-15")
        grouped = self.audit(text)
        self.assertEqual(len(grouped["future-date"]), 1)
        self.assertEqual(grouped["future-date"][0].severity, "error")

    def test_recent_date_is_fine(self):
        text = HEADER + row(modified="2026-11-10")
        grouped = self.audit(text)
        self.assertNotIn("stale-term", grouped)
        self.assertNotIn("future-date", grouped)

    def test_no_modified_column_is_fine(self):
        text = ("attribute_name,term,slug,product_count,visible,"
                "variation,scope\n"
                + row().rsplit(",", 1)[0] + "\n")
        grouped = self.audit(text)
        self.assertNotIn("stale-term", grouped)
        self.assertNotIn("future-date", grouped)


class TestSummarize(unittest.TestCase):
    """Summary counts and per-attribute rows add up."""

    def test_summary_counts(self):
        text = HEADER + row() + row(term="Blue", slug="blue",
                                    count="0") \
            + row(attribute="Size", term="Small", slug="small",
                  count="1")
        terms, attributes, findings = parse_text(text)
        findings.extend(wad.audit(terms, attributes, AS_OF))
        summary = wad.summarize(terms, attributes, findings)
        self.assertEqual(summary["attributes"], 2)
        self.assertEqual(summary["terms"], 3)
        self.assertEqual(summary["findings"], 2)
        self.assertEqual(summary["errors"], 1)
        self.assertEqual(summary["warnings"], 1)
        self.assertEqual(summary["empty_terms"], 1)
        self.assertEqual(summary["single_product_terms"], 1)
        self.assertEqual(summary["total_products"], 13)

    def test_per_attribute_row(self):
        terms = [make_term(),
                 make_term(term="Blue", term_key="blue",
                           slug="blue", product_count=0, line=3)]
        attribute = make_attribute(terms=terms)
        attribute["has_terms"] = True
        summary = wad.summarize(terms, {"color": attribute}, [])
        row = summary["per_attribute"][0]
        self.assertEqual(row["attribute"], "Color")
        self.assertEqual(row["scope"], "global")
        self.assertEqual(row["terms"], 2)
        self.assertEqual(row["products"], 12)
        self.assertEqual(row["empty_terms"], 1)
        self.assertEqual(row["single_product_terms"], 0)

    def test_per_attribute_row_scope(self):
        term = make_term(scope="per-product")
        attribute = make_attribute(terms=[term])
        attribute["has_terms"] = True
        summary = wad.summarize([term], {"color": attribute}, [])
        self.assertEqual(summary["per_attribute"][0]["scope"],
                         "per-product")


class TestRender(unittest.TestCase):
    """Text and JSON output carry the summary and the table."""

    def test_text_output(self):
        path = write_csv(HEADER + row())
        try:
            code, out, err = run_cli(path, "--as-of", "2026-11-29")
        finally:
            os.unlink(path)
        self.assertEqual(code, 0)
        self.assertIn("Attributes: 1, terms: 1, findings: 0", out)
        self.assertIn("Per-attribute term table:", out)
        self.assertIn("All attributes clean.", out)

    def test_json_output(self):
        path = write_csv(HEADER + row(count="0"))
        try:
            code, out, err = run_cli(path, "--as-of", "2026-11-29",
                                     "--json")
        finally:
            os.unlink(path)
        self.assertEqual(code, 0)
        report = json.loads(out)
        self.assertEqual(report["attributes"], 1)
        self.assertEqual(report["terms"], 1)
        self.assertEqual(report["errors"], 1)
        self.assertEqual(report["empty_terms"], 1)
        self.assertEqual(len(report["findings"]), 1)
        self.assertEqual(report["findings"][0]["rule"], "empty-term")
        self.assertEqual(len(report["per_attribute"]), 1)


class TestCli(unittest.TestCase):
    """Exit codes, --out, and argument errors behave."""

    def test_suggest_merges_rejects_input_as_output(self):
        original = HEADER + row()
        path = write_csv(original)
        try:
            code, _, err = run_cli(path, "--suggest-merges", path)
            self.assertEqual(code, 2)
            self.assertIn("separate output file", err)
            with open(path, encoding="utf-8") as handle:
                self.assertEqual(handle.read(), original)
        finally:
            os.unlink(path)

    def test_check_fails_on_errors(self):
        path = write_csv(HEADER + row(count="0"))
        try:
            code, out, err = run_cli(path, "--as-of", "2026-11-29",
                                     "--check")
        finally:
            os.unlink(path)
        self.assertEqual(code, 1)

    def test_check_passes_on_warnings_only(self):
        path = write_csv(HEADER + row(count="1"))
        try:
            code, out, err = run_cli(path, "--as-of", "2026-11-29",
                                     "--check")
        finally:
            os.unlink(path)
        self.assertEqual(code, 0)

    def test_strict_fails_on_warnings(self):
        path = write_csv(HEADER + row(count="1"))
        try:
            code, out, err = run_cli(path, "--as-of", "2026-11-29",
                                     "--check", "--strict")
        finally:
            os.unlink(path)
        self.assertEqual(code, 1)

    def test_most_empty_terms_line_for_sample_and_clean_exports(self):
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        for name in ("sample.csv", "clean.csv"):
            with self.subTest(name=name):
                path = os.path.join(base, "examples", name)
                code, out, err = run_cli(path, "--as-of", "2026-11-29")
                self.assertEqual((code, err), (0, ""))
                if name == "sample.csv":
                    self.assertIn("Most empty terms: Color (1 empty term)", out)
                else:
                    self.assertNotIn("Most empty terms:", out)

    def test_most_empty_terms_breaks_ties_by_attribute_name(self):
        path = write_csv(HEADER + row(attribute="Material", count="0")
                         + row(attribute="Color", count="0"))
        try:
            code, out, err = run_cli(path, "--as-of", "2026-11-29")
        finally:
            os.unlink(path)
        self.assertEqual((code, err), (0, ""))
        self.assertIn("Most empty terms: Color (1 empty term)", out)

    def test_check_passes_on_clean(self):
        path = write_csv(HEADER + row())
        try:
            code, out, err = run_cli(path, "--as-of", "2026-11-29",
                                     "--check")
        finally:
            os.unlink(path)
        self.assertEqual(code, 0)

    def test_top_attributes_rank_the_sample_findings(self):
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        sample = os.path.join(base, "examples", "sample.csv")
        code, out, err = run_cli(sample, "--as-of", "2026-11-29")
        self.assertEqual((code, err), (0, ""))
        title = "Attributes with the most findings:"
        self.assertLess(out.index("Per-attribute term table:"), out.index(title))
        rows = out.split(title, 1)[1].strip().splitlines()[1:]
        self.assertEqual([line.split()[:2] for line in rows],
                         [["Color", "6"], ["Pattern", "4"], ["Finish", "3"]])
        self.assertEqual(rows[0].split(), ["Color", "6", "5", "1"])

    def test_top_attributes_use_one_name_and_skip_row_errors(self):
        path = write_csv(HEADER + row(attribute="Color", count="0")
                         + row(attribute="COLORS", term="Blue", slug="blue",
                               count="1")
                         + row(attribute="row 5", term="White", slug="white")
                         + "broken\n")
        try:
            code, out, err = run_cli(path, "--as-of", "2026-11-29")
        finally:
            os.unlink(path)
        self.assertEqual((code, err), (0, ""))
        self.assertIn("malformed-row", out)
        rows = out.split("Attributes with the most findings:", 1)[1]
        self.assertEqual([line.split() for line in rows.strip().splitlines()[1:]],
                         [["Color", "2", "1", "1"]])

    def test_out_writes_file(self):
        source = write_csv(HEADER + row())
        target = tempfile.NamedTemporaryFile(
            "w", suffix=".txt", delete=False).name
        try:
            code, out, err = run_cli(source, "--as-of", "2026-11-29",
                                     "--out", target)
            self.assertEqual(code, 0)
            self.assertEqual(out, "")
            with open(target, encoding="utf-8") as handle:
                self.assertIn("All attributes clean.",
                              handle.read())
        finally:
            os.unlink(source)
            os.unlink(target)

    def test_missing_file_exits_2(self):
        code, out, err = run_cli("/no/such/file.csv")
        self.assertEqual(code, 2)
        self.assertIn("cannot read", err)

    def test_bad_as_of_exits_2(self):
        path = write_csv(HEADER + row())
        try:
            code, out, err = run_cli(path, "--as-of", "not-a-date")
        finally:
            os.unlink(path)
        self.assertEqual(code, 2)
        self.assertIn("not a readable date", err)

    def test_bad_min_products_exits_2(self):
        path = write_csv(HEADER + row())
        try:
            code, out, err = run_cli(path, "--min-products", "abc")
        finally:
            os.unlink(path)
        self.assertEqual(code, 2)

    def test_negative_min_products_exits_2(self):
        path = write_csv(HEADER + row())
        try:
            code, out, err = run_cli(path, "--min-products", "-1")
        finally:
            os.unlink(path)
        self.assertEqual(code, 2)

    def test_min_products_flag(self):
        path = write_csv(HEADER + row(count="3"))
        try:
            code, out, err = run_cli(path, "--as-of", "2026-11-29",
                                     "--min-products", "5")
        finally:
            os.unlink(path)
        self.assertEqual(code, 0)
        self.assertIn("below-min-products", out)


class TestExampleFiles(unittest.TestCase):
    """The shipped example files behave as the README promises."""

    def examples(self, name):
        base = os.path.dirname(os.path.dirname(
            os.path.abspath(__file__)))
        return os.path.join(base, "examples", name)

    def test_suggest_merges_exports_sample_groups(self):
        sample = self.examples("sample.csv")
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "merges.csv")
            baseline = run_cli(sample, "--json", "--as-of", "2026-11-29")
            actual = run_cli(sample, "--json", "--as-of", "2026-11-29",
                             "--suggest-merges", path)
            self.assertEqual(actual, baseline)
            with open(path, encoding="utf-8", newline="") as handle:
                self.assertEqual(list(csv.reader(handle)), [
                    ["attribute", "canonical_term", "duplicate_terms", "slugs_to_merge"],
                    ["Color", "Red", "red", "RED"],
                    ["Size", "X-Large", "X Large", "x_large"],
                    ["Pattern", "Polka Dot", "Polka Dots", "polka-dots"],
                    ["Occasion", "Dress", "Dresses", "dresses"],
                ])

    def test_sample_counts(self):
        code, out, err = run_cli(self.examples("sample.csv"),
                                 "--as-of", "2026-11-29")
        self.assertEqual(code, 0)
        self.assertIn("Attributes: 11, terms: 35, findings: 30, "
                      "errors: 23, warnings: 7", out)
        self.assertIn("Total products: 200", out)
        self.assertIn("Duplicate terms: 4, empty terms: 2, "
                      "inconsistent slugs: 4, per-product "
                      "attributes: 1, single-product terms: 3, "
                      "attributes with no terms: 1", out)

    def test_sample_min_products(self):
        code, out, err = run_cli(self.examples("sample.csv"),
                                 "--as-of", "2026-11-29",
                                 "--min-products", "5")
        self.assertEqual(code, 0)
        self.assertIn("findings: 41, errors: 23, warnings: 18", out)

    def test_clean_is_clean_at_default_now(self):
        code, out, err = run_cli(self.examples("clean.csv"),
                                 "--check")
        self.assertEqual(code, 0)
        self.assertIn("findings: 0, errors: 0, warnings: 0", out)

    def test_warnings_only_passes_check_fails_strict(self):
        code, out, err = run_cli(self.examples("warnings-only.csv"),
                                 "--check")
        self.assertEqual(code, 0)
        self.assertIn("findings: 3, errors: 0, warnings: 3", out)
        code, out, err = run_cli(self.examples("warnings-only.csv"),
                                 "--check", "--strict")
        self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
