"""ESP-154: only explicit Portuguese blocks; unknown words warn; vendor/ is skipped."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import test_english_gate as gate_tests
import test_graphify_hook as graph_tests

SOURCE = graph_tests.ROOT / "hooks/scripts/english_code.py"
SPEC = importlib.util.spec_from_file_location("esp154_policy", SOURCE)
policy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(policy)


def change(path, source):
    return {
        "path": path,
        "content": source,
        "added_lines": set(range(1, source.count("\n") + 2)),
        "path_changed": False,
    }


class PortugueseClassificationTests(unittest.TestCase):
    def analyze(self, source, path="app/order_service.php"):
        return policy.analyze_changes([change(path, source)])

    def assert_blocked(self, source, token, path="app/order_service.php"):
        report = self.analyze(source, path)
        self.assertTrue(any(f"'{token}'" in item for item in report.blocking), report)
        self.assertTrue(all("looks Portuguese" in item for item in report.blocking), report)

    def test_ca1_portuguese_verb_in_method_blocks(self):
        self.assert_blocked("<?php class OrderService { public function calcularTotal() { return 1; } }\n", "calcular")

    def test_ca1_legacy_contract_still_blocks_through_validate_changes(self):
        diagnostics = policy.validate_changes([change("orders.py", "def calcularTotal():\n    return 1\n")])
        self.assertTrue(any("'calcular'" in item for item in diagnostics), diagnostics)

    def test_ca2_accented_and_listed_portuguese_block(self):
        self.assert_blocked("<?php $transferências = [];\n", "transferências")
        self.assert_blocked("<?php $quantidade_itens = 1;\n", "quantidade")
        self.assert_blocked("<?php $quantidade_itens = 1;\n", "itens")

    def test_ca2_unaccented_words_without_list_entry_block_by_suffix(self):
        for token in ("configuracao", "configuracoes", "cidade", "validade", "pagamento", "contagem", "rapidamente"):
            with self.subTest(token=token):
                self.assertEqual(policy.classify_token(token, policy.load_vocabulary()),
                                 policy.TokenLanguage.PORTUGUESE)

    def test_ca2_every_closed_suffix_is_covered(self):
        vocabulary = policy.load_vocabulary()
        for suffix in policy.PORTUGUESE_SUFFIXES:
            with self.subTest(suffix=suffix):
                self.assertEqual(policy.classify_token("zq" + suffix, vocabulary), policy.TokenLanguage.PORTUGUESE)

    def test_suffix_rule_never_overrides_english_words(self):
        vocabulary = policy.load_vocabulary()
        for token in ("payment", "management", "city", "image", "quickly", "garage", "moment"):
            with self.subTest(token=token):
                self.assertEqual(policy.classify_token(token, vocabulary), policy.TokenLanguage.ENGLISH)

    def test_ca3_framework_names_pass_with_warning(self):
        report = self.analyze("<?php class ListProductTransferHistoricals { public function bulkToggleable() { return 1; } }\n")
        self.assertEqual(report.blocking, [])
        joined = "\n".join(report.warnings)
        self.assertIn("'historicals'", joined)
        self.assertIn("'toggleable'", joined)
        self.assertIn("(warning)", joined)

    def test_ca4_english_identifier_has_no_warning(self):
        report = self.analyze("<?php class OrderService { public function calculateTotal() { return 1; } }\n")
        self.assertEqual(report, policy.LanguageReport(blocking=[], warnings=[]))

    def test_ca5_words_shared_by_both_languages_have_no_warning(self):
        report = self.analyze("def total_real_final(status):\n    return status\n", "orders.py")
        self.assertEqual(report, policy.LanguageReport(blocking=[], warnings=[]))

    def test_ca6_unparseable_file_still_blocks(self):
        for path, source in (("app/broken.php", "<?php function ( {\n"),
                             ("app/orders.rb", "def total; end\n")):
            with self.subTest(path=path):
                with self.assertRaises(policy.LanguageCheckError):
                    self.analyze(source, path)

    def test_ca6_invalid_technical_terms_file_still_blocks(self):
        with tempfile.TemporaryDirectory() as directory:
            terms = Path(directory) / "technical_terms.json"
            terms.write_text("{not json", encoding="utf-8")
            with patch.object(policy, "TECHNICAL_TERMS_FILE", terms):
                with self.assertRaises(policy.LanguageCheckError):
                    self.analyze("def calculate_total():\n    return 1\n", "orders.py")

    def test_ca7_registered_technical_term_has_no_warning(self):
        with tempfile.TemporaryDirectory() as directory:
            terms = Path(directory) / "technical_terms.json"
            terms.write_text(json.dumps({"terms": ["historicals"]}), encoding="utf-8")
            with patch.object(policy, "TECHNICAL_TERMS_FILE", terms):
                report = self.analyze("<?php class ListProductTransferHistoricals {}\n")
        self.assertEqual(report, policy.LanguageReport(blocking=[], warnings=[]))

    def test_ca8_vendor_segments_are_skipped(self):
        source = "<?php function calcularTotal() { return 1; }\n"
        for path in ("vendor/acme/lib.php", "Modules/Sales/vendor/acme/lib.php", "vendor\\acme\\lib.php"):
            with self.subTest(path=path):
                self.assertTrue(policy.is_excluded_path(path))
                report = policy.analyze_changes([dict(change(path, source), path_changed=True)])
                self.assertEqual(report, policy.LanguageReport(blocking=[], warnings=[]))

    def test_ca8_vendor_lookalike_paths_are_analyzed(self):
        source = "<?php function calcularTotal() { return 1; }\n"
        for path in ("vendors/acme/lib.php", "app/myvendor/lib.php", "app/vendor.php", "app/vendor_tools/lib.php"):
            with self.subTest(path=path):
                self.assertFalse(policy.is_excluded_path(path))
                self.assertTrue(self.analyze(source, path).blocking)


class PortugueseListIntegrityTests(unittest.TestCase):
    def load_list(self, text):
        with tempfile.TemporaryDirectory() as directory:
            listing = Path(directory) / "pt_BR_common.txt"
            listing.write_text(text, encoding="utf-8")
            with patch.object(policy, "PORTUGUESE_DICTIONARY", listing):
                return policy.load_portuguese_words(policy.load_english_words())

    def test_entry_also_in_english_is_refused(self):
        with self.assertRaises(policy.LanguageCheckError):
            self.load_list("calcular\ntotal\n")

    def test_entry_also_in_technical_words_is_refused(self):
        with self.assertRaises(policy.LanguageCheckError):
            self.load_list("calcular\nurllib\n")

    def test_invalid_or_duplicate_entries_are_refused(self):
        for text in ("Calcular\n", "transferência\n", "calcular\ncalcular\n"):
            with self.subTest(text=text):
                with self.assertRaises(policy.LanguageCheckError):
                    self.load_list(text)

    def test_missing_list_blocks_analysis(self):
        with patch.object(policy, "PORTUGUESE_DICTIONARY", Path("/nonexistent/pt_BR_common.txt")):
            policy._PORTUGUESE_WORDS_CACHE.clear()
            with self.assertRaises(policy.LanguageCheckError):
                policy.analyze_changes([change("orders.py", "def calculate_total():\n    return 1\n")])

    def test_bundled_list_loads_without_overlap(self):
        words = policy.load_portuguese_words(policy.load_english_words())
        self.assertGreaterEqual(len(words), 150)


class Ca9TransferSelectionFixtureTests(unittest.TestCase):
    """Reduced fixture from the TES-M01 diff (renew-it fix/tes-m01-transfer-selection-prod)."""

    FIXTURE = """<?php
class ListProductTransferHistoricals extends ListRecords
{
    public function approveSelected(): void
    {
        $this->unmountAction();
        $code = sprintf('%s-%s', 'transfer', uniqid());
        $table->bulkToggleable();
        $titles = ['Erro ao aprovar algumas transferências' => 1];
    }
}
"""

    def test_only_portuguese_array_key_blocks_and_rest_warns(self):
        report = policy.analyze_changes([change("tests/Feature/TransferSelectionTest.php", self.FIXTURE)])
        blocked = "\n".join(report.blocking)
        # The PHP extractor treats array keys as identifiers (english_code.py array key branch), so the pt-BR key blocks.
        for token in ("erro", "ao", "aprovar", "algumas", "transferências"):
            self.assertIn(f"'{token}'", blocked)
        self.assertTrue(all(":9:" in item for item in report.blocking), report.blocking)
        warned = "\n".join(report.warnings)
        for token in ("historicals", "toggleable", "unmount"):
            self.assertIn(f"'{token}'", warned)
        self.assertNotIn("'sprintf'", blocked)
        self.assertNotIn("'unmount'", blocked)


class HookReportsWarningsTests(gate_tests.EnglishGateTests.__bases__[0]):
    setUp = gate_tests.EnglishGateTests.setUp
    git = gate_tests.EnglishGateTests.git
    write = gate_tests.EnglishGateTests.write
    commit = gate_tests.EnglishGateTests.commit
    fake_run = gate_tests.EnglishGateTests.fake_run
    analyze = gate_tests.EnglishGateTests.analyze

    def record(self):
        return json.loads((self.root / "graphify-out/pr-check/prod/check.json").read_text())

    def test_unknown_words_pass_and_are_recorded_as_warnings(self):
        self.commit({"app/history.py": "def list_historicals():\n    return 1\n"})
        message = self.analyze()
        self.assertIn("Avisos de idioma (não bloqueiam)", message)
        record = self.record()
        self.assertEqual(record["language"]["result"], "passed")
        self.assertTrue(any("'historicals'" in item for item in record["language"]["warnings"]))

    def test_english_code_passes_with_empty_warning_list(self):
        self.commit({"app/orders.py": "def calculate_total():\n    return 1\n"})
        message = self.analyze()
        self.assertNotIn("Avisos de idioma", message)
        self.assertEqual(self.record()["language"]["warnings"], [])

    def test_portuguese_blocks_even_when_warnings_exist(self):
        self.commit({"app/orders.py": "def list_historicals():\n    return 1\n\ndef calcular_total():\n    return 1\n"})
        with self.assertRaises(self.hook.GateError) as denied:
            self.analyze()
        self.assertIn("'calcular'", str(denied.exception))
        self.assertNotIn("'historicals'", str(denied.exception))
        self.assertEqual(self.graphify_calls, 0)

    def test_vendor_files_are_not_analyzed_by_the_hook(self):
        self.commit({"vendor/acme/lib.py": "def calcular_total():\n    return 1\n",
                     "app/orders.py": "def calculate_total():\n    return 1\n"})
        self.analyze()
        self.assertNotIn("vendor/acme/lib.py", self.record()["language"]["checked"])

    def test_vendors_directory_is_still_blocked_by_the_hook(self):
        self.commit({"vendors/acme/lib.py": "def calcular_total():\n    return 1\n"})
        with self.assertRaises(self.hook.GateError):
            self.analyze()


if __name__ == "__main__":
    unittest.main()
