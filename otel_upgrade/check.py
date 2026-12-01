import argparse
from collections.abc import Mapping
from dataclasses import dataclass
import json
import math
from pathlib import Path
import re
import sys
from urllib.parse import unquote

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError
from referencing import Registry
import yaml


DIALECT = "https://json-schema.org/draft/2020-12/schema"
STABLE_KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_.-]{0,79}$")
ARRAY_SCHEMA_KEYS = ("allOf", "anyOf", "oneOf", "prefixItems")
MAP_SCHEMA_KEYS = ("$defs", "properties", "patternProperties", "dependentSchemas")
SINGLE_SCHEMA_KEYS = (
    "additionalProperties", "contains", "if", "then", "else", "items", "not",
    "propertyNames", "unevaluatedItems", "unevaluatedProperties", "contentSchema",
)
MAX_BYTES = 128 * 1024 * 1024
MAX_NODES = 1_000_000
MAX_DEPTH = 240


class InputError(Exception):
    """An input problem that is safe to show without revealing file contents."""


class CollectorLoader(yaml.SafeLoader):
    """Safe YAML loader with JSON-like booleans and unique mapping keys."""

    def construct_mapping(self, node, deep=False):
        # Process YAML merge keys with the loader's precedence model. Duplicate
        # directly declared keys remain errors, while a local key can override a merge.
        declared = set()
        for key_node, _ in node.value:
            if key_node.tag == "tag:yaml.org,2002:merge":
                continue
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, str) or key in declared:
                raise InputError("YAML mapping keys must be unique strings")
            declared.add(key)
        return super().construct_mapping(node, deep=deep)


CollectorLoader.yaml_implicit_resolvers = {
    prefix: [(tag, pattern) for tag, pattern in rules
             if tag not in {"tag:yaml.org,2002:bool", "tag:yaml.org,2002:timestamp"}]
    for prefix, rules in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
CollectorLoader.add_implicit_resolver(
    "tag:yaml.org,2002:bool", re.compile(r"^(true|false)$", re.IGNORECASE), list("tTfF"),
)


def json_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise InputError("JSON mapping keys must be unique")
        value[key] = item
    return value


def verify_json_tree(value):
    # Bound YAML alias expansion and recursion before handing values to the validator.
    active = set()
    seen = 0

    def visit(item, level):
        nonlocal seen
        seen += 1
        if seen > MAX_NODES or level > MAX_DEPTH:
            raise InputError("document exceeds the validation size limit")
        if isinstance(item, (dict, list)):
            identity = id(item)
            if identity in active:
                raise InputError("recursive YAML aliases are unsupported")
            active.add(identity)
            if isinstance(item, dict) and any(not isinstance(key, str) for key in item):
                raise InputError("mapping keys must be strings")
            for child in (item.values() if isinstance(item, dict) else item):
                visit(child, level + 1)
            active.remove(identity)
        elif isinstance(item, float) and not math.isfinite(item):
            raise InputError("non-finite numbers are unsupported")
        elif item is not None and not isinstance(item, (bool, int, float, str)):
            raise InputError("document must contain JSON-compatible values")

    visit(value, 0)


def read_document(path, role, *, allow_yaml=False):
    try:
        with Path(path).open("rb") as stream:
            data = stream.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise InputError("document exceeds the file size limit")
        encoded = data.decode("utf-8-sig")
        if allow_yaml and Path(path).suffix.lower() in {".yaml", ".yml"}:
            value = yaml.load(encoded, Loader=CollectorLoader)
        else:
            value = json.loads(encoded, object_pairs_hook=json_object)
        verify_json_tree(value)
        return value
    except InputError as error:
        raise InputError(f"{role}: {error}") from None
    except (OSError, ValueError, RecursionError, yaml.YAMLError):
        # Parser exceptions can contain raw values and source lines.
        raise InputError(f"{role}: could not read or parse the document") from None


def schema_nodes(schema):
    if not isinstance(schema, dict):
        return
    yield schema
    for key in MAP_SCHEMA_KEYS:
        for child in schema.get(key, {}).values():
            yield from schema_nodes(child)
    for key in ARRAY_SCHEMA_KEYS:
        for child in schema.get(key, []):
            yield from schema_nodes(child)
    for key in SINGLE_SCHEMA_KEYS:
        yield from schema_nodes(schema.get(key))


def resolve_pointer(document, reference):
    anchor = unquote(reference[1:])
    node = document
    if not anchor:
        return node
    if not anchor.startswith("/"):
        raise InputError("only embedded JSON Pointer schema references are supported")
    try:
        for part in anchor[1:].split("/"):
            if re.search(r"~(?![01])", part):
                raise InputError("malformed embedded schema reference")
            part = part.replace("~1", "/").replace("~0", "~")
            if isinstance(node, list):
                if not re.fullmatch("0|[1-9][0-9]*", part):
                    raise InputError("invalid array index in schema reference")
                node = node[int(part)]
            else:
                node = node[part]
    except (KeyError, IndexError, TypeError, ValueError):
        raise InputError("unresolved embedded schema reference") from None
    if not isinstance(node, (dict, bool)):
        raise InputError("embedded schema reference does not point to a schema")
    return node


def validator_for(schema, role):
    try:
        if isinstance(schema, dict) and "$schema" in schema and schema["$schema"] not in (DIALECT, DIALECT + "#"):
            raise InputError("expected JSON Schema Draft 2020-12")
        Draft202012Validator.check_schema(schema)
        for node in schema_nodes(schema):
            if node is not schema and ("$id" in node or "$schema" in node):
                raise InputError("nested schema resource IDs and dialects are unsupported")
            if "$dynamicRef" in node:
                raise InputError("dynamic schema references are unsupported")
            if "$ref" in node:
                ref = node["$ref"]
                if not ref.startswith("#"):
                    raise InputError("only embedded JSON Pointer schema references are supported")
                resolve_pointer(schema, ref)
        # Empty registry has no external retriever.
        return Draft202012Validator(schema, registry=Registry())
    except InputError as error:
        raise InputError(f"{role}: {error}") from None
    except (SchemaError, RecursionError, TypeError):
        raise InputError(f"{role}: malformed Draft 2020-12 schema") from None


@dataclass(frozen=True)
class Finding:
    code: str
    path: tuple


def explain_validation(error):
    path = tuple(error.absolute_path)
    kind = error.validator
    schema = error.schema
    if kind == "anyOf":
        # Upstream's component entries use anyOf(component schema, null).
        options = error.validator_value
        non_null = [index for index, child in enumerate(options) if child != {"type": "null"}]
        if len(options) == 2 and len(non_null) == 1:
            informative = [child for child in error.context
                           if child.schema_path and child.schema_path[0] == non_null[0]]
            if informative:
                for child in informative:
                    yield from explain_validation(child)
                return
    if kind == "required":
        for key in error.validator_value:
            if key not in error.instance:
                yield Finding("required", (*path, key))
        return
    if kind == "additionalProperties" and error.validator_value is False:
        properties = schema.get("properties", {})
        patterns = schema.get("patternProperties", {})
        for key in error.instance:
            if key not in properties and not any(re.search(pattern, key) for pattern in patterns):
                yield Finding("additionalProperties", (*path, key))
        return
    yield Finding(kind if isinstance(kind, str) else "invalid", path)


def collect_findings(validator, document):
    try:
        return {
            finding for error in validator.iter_errors(document)
            for finding in explain_validation(error)
        }
    except Exception:
        # Error messages from libraries can contain the supplied schema and instance.
        raise InputError("could not validate against a supplied schema") from None


def safe_field_names(*schemas):
    fields = set()
    for schema in schemas:
        for node in schema_nodes(schema):
            for key in (*node.get("properties", {}), *node.get("required", [])):
                if STABLE_KEY.fullmatch(key):
                    fields.add(key)
    return fields


def redact_path(path, config, safe_fields, key_positions):
    parts = []
    node = config
    for part in path:
        if isinstance(part, int):
            shown = str(part)
        elif part in safe_fields:
            shown = part
        elif isinstance(node, dict) and part in node:
            positions = key_positions.get(id(node))
            if positions is None:
                positions = {key: index for index, key in enumerate(sorted(node), start=1)}
                key_positions[id(node)] = positions
            shown = f"[key {positions[part]}]"
        else:
            shown = "[key]"
        parts.append(shown.replace("~", "~0").replace("/", "~1"))

        if isinstance(node, dict):
            node = node.get(part)
        elif isinstance(node, list) and isinstance(part, int) and 0 <= part < len(node):
            node = node[part]
        else:
            node = None
    return "".join("/" + part for part in parts)


def compare(config, before, after):
    old = collect_findings(validator_for(before, "before schema"), config)
    new = collect_findings(validator_for(after, "after schema"), config)
    fields = safe_field_names(before, after)
    key_positions = {}

    def summarize(findings):
        entries = [
            {"path": redact_path(item.path, config, fields, key_positions), "rule": item.code}
            for item in findings
        ]
        return sorted(entries, key=lambda entry: (entry["path"], entry["rule"]))

    return {
        "introduced": summarize(new - old),
        "preexisting": summarize(new & old),
        "resolved": summarize(old - new),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Check for newly failing fields between two local OTel Collector schemas.",
    )
    parser.add_argument("--before", required=True, help="local baseline Draft 2020-12 JSON Schema")
    parser.add_argument("--after", required=True, help="local candidate Draft 2020-12 JSON Schema")
    parser.add_argument("--config", required=True, help="local configuration file in JSON or YAML")
    parser.add_argument("--json", action="store_true", help="write a machine-readable report")
    args = parser.parse_args(argv)
    try:
        config = read_document(args.config, "config", allow_yaml=True)
        if not isinstance(config, Mapping):
            raise InputError("config: expected a mapping at the top level")
        before = read_document(args.before, "before schema")
        after = read_document(args.after, "after schema")
        report = compare(config, before, after)
    except InputError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for category, entries in report.items():
            for item in entries:
                path = item["path"] or "(root)"
                print(f"{category}: {path} [{item['rule']}]")
        print(
            f"{len(report['introduced'])} introduced, "
            f"{len(report['preexisting'])} preexisting, {len(report['resolved'])} resolved"
        )
    return 1 if report["introduced"] else 0


if __name__ == "__main__":
    sys.exit(main())
