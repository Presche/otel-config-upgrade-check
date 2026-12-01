from contextlib import redirect_stderr, redirect_stdout
import io
import json
from pathlib import Path
import tempfile
import unittest

from otel_upgrade.check import CollectorLoader, InputError, compare, json_object, main, validator_for
import yaml


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"


class CompareTests(unittest.TestCase):
    def test_distribution_fixture_reports_new_and_baseline_failures(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = main([
                "--before", str(FIXTURES / "before.schema.json"),
                "--after", str(FIXTURES / "after.schema.json"),
                "--config", str(FIXTURES / "collector.yaml"),
                "--json",
            ])
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out.getvalue()), {
            "introduced": [
                {"path": "/receivers/[key 1]", "rule": "additionalProperties"},
                {"path": "/receivers/[key 2]/protocols/grpc/legacy_token", "rule": "additionalProperties"},
            ],
            "preexisting": [
                {"path": "/receivers/[key 2]/protocols/grpc/endpoint", "rule": "type"},
            ],
            "resolved": [],
        })
        self.assertNotIn("EXAMPLE_VALUE_NEVER_PRINTED", out.getvalue())
        self.assertNotIn("private-collector-id", out.getvalue())

    def test_same_schema_exits_zero_even_with_a_preexisting_problem(self):
        out = io.StringIO()
        with redirect_stdout(out):
            code = main([
                "--before", str(FIXTURES / "before.schema.json"),
                "--after", str(FIXTURES / "before.schema.json"),
                "--config", str(FIXTURES / "collector.yaml"),
            ])
        self.assertEqual(code, 0)
        self.assertIn("0 introduced, 1 preexisting, 0 resolved", out.getvalue())

    def test_required_uses_the_missing_property_path(self):
        document = {"section": {}}
        before = {"properties": {"section": {"required": ["endpoint"]}}}
        after = {"properties": {"section": {"required": ["protocol"]}}}
        self.assertEqual(compare(document, before, after), {
            "introduced": [{"path": "/section/protocol", "rule": "required"}],
            "preexisting": [],
            "resolved": [{"path": "/section/endpoint", "rule": "required"}],
        })

    def test_unexpected_dynamic_map_keys_are_numbered_without_exposing_values(self):
        config = {"api_token-secret": "private-value", "unknown": False}
        before = {"properties": {"known": {}}}
        after = {**before, "additionalProperties": False}
        report = compare(config, before, after)
        self.assertEqual(report["introduced"], [
            {"path": "/[key 1]", "rule": "additionalProperties"},
            {"path": "/[key 2]", "rule": "additionalProperties"},
        ])

    def test_only_local_pointer_refs_are_supported(self):
        with self.assertRaisesRegex(InputError, "only embedded JSON Pointer"):
            validator_for({"properties": {"nested": {"$ref": "https://example.invalid/private.json"}}}, "schema")
        with self.assertRaisesRegex(InputError, "unresolved embedded"):
            validator_for({"$ref": "#/$defs/no_such_def"}, "schema")
        with self.assertRaisesRegex(InputError, "Draft 2020-12"):
            validator_for({"$schema": "https://json-schema.org/draft/2019-09/schema"}, "schema")
        with self.assertRaisesRegex(InputError, "dynamic schema references"):
            validator_for({"$dynamicRef": "#some_dynamic_anchor"}, "schema")

    def test_property_with_reference_like_name_does_not_trigger_resolution(self):
        schema = {"properties": {"$ref": {"type": "string"}}}
        self.assertFalse(compare({"$ref": "not-a-schema"}, schema, schema)["introduced"])

    def test_ambiguous_unions_remain_single_findings(self):
        schema = {"properties": {"thing": {"oneOf": [{"enum": ["schema-word"]}, {"type": "number"}]}}}
        report = compare({"thing": "configured-word"}, {}, schema)
        self.assertEqual(report["introduced"], [{"path": "/thing", "rule": "oneOf"}])

    def test_yaml_supports_defaults_and_does_not_treat_on_as_true(self):
        self.assertEqual(yaml.load("a: on\nb: true\nc: 2026-12-01\n", Loader=CollectorLoader),
                         {"a": "on", "b": True, "c": "2026-12-01"})
        self.assertEqual(yaml.load("a: {value: true}\nb: {<<: {value: true}, value: false}\n", Loader=CollectorLoader),
                         {"a": {"value": True}, "b": {"value": False}})

    def test_malformed_yaml_is_redacted_and_returns_two(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "input.yaml"
            path.write_text("a: [SENSITIVE_PALETTE\n", encoding="utf-8")
            err = io.StringIO()
            with redirect_stderr(err):
                code = main([
                    "--before", str(FIXTURES / "before.schema.json"),
                    "--after", str(FIXTURES / "after.schema.json"),
                    "--config", str(path),
                ])
        self.assertEqual(code, 2)
        self.assertNotIn("SENSITIVE_PALETTE", err.getvalue())
        self.assertIn("could not read or parse", err.getvalue())

    def test_duplicate_yaml_and_json_inputs_are_rejected(self):
        with self.assertRaisesRegex(InputError, "unique"):
            yaml.load("api_token: first\napi_token: later\n", Loader=CollectorLoader)
        with self.assertRaisesRegex(InputError, "unique"):
            json.loads('{"api_token":"first","api_token":"later"}', object_pairs_hook=json_object)


if __name__ == "__main__":
    unittest.main()
