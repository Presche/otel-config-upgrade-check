# OpenTelemetry Collector Config Upgrade Check

Find configuration errors introduced by switching Collector schemas. Give the tool your YAML or JSON configuration, the baseline JSON Schema and the candidate JSON Schema. It reports newly introduced, preexisting and resolved findings by path and rule. The CLI works offline without a Collector binary or a telemetry connection.

## Run the example

Requires Python 3.11 or later.

```sh
python -m pip install .
otel-config-upgrade-check --before fixtures/before.schema.json --after fixtures/after.schema.json --config fixtures/collector.yaml --json
```

The synthetic example introduces two findings and retains one baseline finding. It exits `1`. Use `python -m otel_upgrade.check` to run from the source checkout if you already have the dependencies.

| Exit | Meaning |
| --- | --- |
| 0 | The candidate introduces no new findings |
| 1 | The candidate introduces at least one finding |
| 2 | An input could not be read or validated |

Findings are matched by the full instance path and JSON Schema rule before redaction. Schema-declared field names are visible. Dynamic map keys such as component aliases appear as `[key N]`, their one-based position among keys sorted lexicographically in that mapping. The report excludes configuration values, raw validation messages and syntax snippets.

## Use real Collector schemas

OpenTelemetry Collector releases added per-distribution schema generation in [v0.166.0](https://github.com/open-telemetry/opentelemetry-collector-releases/releases/tag/v0.166.0). The upstream workflow uploads temporary artifacts. You can generate those schemas from the tagged release source in a shell with Git, Go, Make and network access to the upstream modules. [Upstream generator change](https://github.com/open-telemetry/opentelemetry-collector-releases/pull/1757)

```sh
git clone --branch v0.166.0 --depth 1 https://github.com/open-telemetry/opentelemetry-collector-releases.git
cd opentelemetry-collector-releases
make config-schema DISTRIBUTIONS=otelcol-contrib
make config-schema DISTRIBUTIONS=otelcol
```

The outputs are `distributions/otelcol-contrib/_build/config.schema.json` and `distributions/otelcol/_build/config.schema.json`. Use them as `--before` and `--after` to assess a move from Contrib to Core at the same version. For a version upgrade, load two archived or newly generated schemas for the same distribution. No earlier aggregate artifact is assumed here.

### Reproduce the official component smoke test

This example was run with the published OTLP receiver schemas at tags v0.165.0 and v0.166.0. The config is a receiver configuration fragment because these component schemas describe that fragment.

```sh
curl -fsSLo otlp-before.json https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector/v0.165.0/receiver/otlpreceiver/config.schema.json
curl -fsSLo otlp-after.json https://raw.githubusercontent.com/open-telemetry/opentelemetry-collector/v0.166.0/receiver/otlpreceiver/config.schema.json
printf '%s\n' '{"protocols":{"grpc":{"listener_middleware":{"id":false}}}}' > receiver.json
otel-config-upgrade-check --before otlp-before.json --after otlp-after.json --config receiver.json --json
```

The new schema rejects the type at `/protocols/grpc/listener_middleware/id` and the CLI exits `1`. The versioned distribution wiring is covered by synthetic fixtures.

## Schema and config coverage

The tool validates Draft 2020-12 using Python's `jsonschema` implementation. It accepts embedded JSON Pointer references like `#/$defs/name`. It disallows external and anchor-only references, dynamic references and nested resource IDs or dialect changes. Supply trusted schemas since the validator evaluates their regular expressions. `format` is treated as an annotation.

Supply a local, merged configuration with string keys. Files ending in `.yaml` or `.yml` use a safe YAML loader with JSON-style booleans. Other files use the JSON parser. The tool does not resolve Collector providers, substitute environment variables or start telemetry pipelines. It cannot detect changes that the upstream schema does not express. For example, the v0.166.0 distribution schema skeleton leaves the `service` subsection unconstrained. Run the target Collector's own `validate` command for runtime and pipeline verification.

Run local tests with `python -m unittest discover -s tests -v`. See [candidate comparisons](CANDIDATES.md) for the research and GitHub baselines.
