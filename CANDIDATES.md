# Candidate comparisons

Snapshot from the GitHub REST repository API on December 1, 2026, Beijing time. Maintenance is the last recorded repository push, which can include automation. Historical net star counts for 7 and 30 days were unavailable and are marked unknown.

## Selected: OpenTelemetry Collector schema upgrade checks

Collector v0.166.0, published November 25 in Beijing, introduced JSON Schema generation per distribution. The Collector's built-in `validate` command tests one effective configuration against one binary. Comparing saved schemas makes it possible to focus static PR review on problems introduced by a candidate distribution, while retaining earlier problems and excluding configured values from the report. The Contrib release notes document configuration churn, including the Prometheus exporter's transition to `translation_strategy`. Whether any particular behavior change appears in a schema depends on how the component models it. [v0.166.0 release](https://github.com/open-telemetry/opentelemetry-collector-releases/releases/tag/v0.166.0) · [Contrib release](https://github.com/open-telemetry/opentelemetry-collector-contrib/releases/tag/v0.166.0) · [Collector documentation](https://opentelemetry.io/docs/collector/configuration/)

| Repository | Relationship | Stars | 7d / 30d net | Created | Last push |
| --- | --- | ---: | --- | --- | --- |
| [open-telemetry/opentelemetry-collector](https://github.com/open-telemetry/opentelemetry-collector) | Closest alternative: runtime validation against one Collector binary | 7,824 | Unknown / Unknown | 2019-05-09 | 2026-12-01 |
| [open-telemetry/opentelemetry-collector-releases](https://github.com/open-telemetry/opentelemetry-collector-releases) | Adjacent: official release artifacts and schema generator | 528 | Unknown / Unknown | 2021-08-26 | 2026-12-01 |
| [open-telemetry/opentelemetry-collector-contrib](https://github.com/open-telemetry/opentelemetry-collector-contrib) | Adjacent: distribution components and component schemas | 5,076 | Unknown / Unknown | 2019-07-11 | 2026-12-01 |
| [open-telemetry/opentelemetry-operator](https://github.com/open-telemetry/opentelemetry-operator) | Adjacent: Kubernetes Collector deployment management | 1,778 | Unknown / Unknown | 2019-12-18 | 2026-12-01 |
| [open-telemetry/opentelemetry-configuration](https://github.com/open-telemetry/opentelemetry-configuration) | Adjacent: SDK declarative configuration schema definitions | 105 | Unknown / Unknown | 2023-04-18 | 2026-11-30 |

The reviewed tools provide schema generation, runtime checks or deployment management. No reviewed workflow focused on comparing new failures from two caller-supplied Collector schemas against one local config. Adoption demand for that workflow still needs direct user feedback.

## Deferred: PostgreSQL EXPLAIN plan diff

PostgreSQL 19 shipped November 19 with `pg_plan_advice`. Database engineers can use JSON plan comparisons to detect changes in an upgrade or index experiment. The core offline CLI workflow already exists in pgplan, and pganalyze provides a plan comparison UI. A future candidate needs a specific gap such as a tested upgrade-safety policy for a workload corpus. [PostgreSQL 19 release](https://www.postgresql.org/about/news/postgresql-19-released-3449/) · [pganalyze plan comparison](https://pganalyze.com/docs/explain/plan-comparison)

| Repository | Relationship | Stars | 7d / 30d net | Created | Last push |
| --- | --- | ---: | --- | --- | --- |
| [JacobArthurs/pgplan](https://github.com/JacobArthurs/pgplan) | Direct: offline structured EXPLAIN comparison CLI | 13 | Unknown / Unknown | 2026-02-01 | 2026-10-04 |
| [dalibo/pev2](https://github.com/dalibo/pev2) | Adjacent: EXPLAIN plan visualization | 3,621 | Unknown / Unknown | 2019-08-05 | 2026-11-20 |
| [pganalyze/collector](https://github.com/pganalyze/collector) | Adjacent: open-source collection for the pganalyze product | 410 | Unknown / Unknown | 2016-03-22 | 2026-12-01 |
| [postgres/postgres](https://github.com/postgres/postgres) | Adjacent: database and native planner | 23,020 | Unknown / Unknown | 2010-09-21 | 2026-12-01 |

## Deferred: Python lockfile PR review

uv 0.13.10 shipped November 24 UTC and added lock dependency-version validation and improved `--locked` diagnostics. Reviewers may want to see which selected environments or introducing dependencies changed between lockfiles. wheelgap already compares two lockfiles with target-platform flags and records wheel availability, so a new tool needs evidence for a narrower review workflow. [uv 0.13.10 release](https://github.com/astral-sh/uv/releases/tag/0.13.10) · [wheelgap diff](https://wheelgap.github.io/wheelgap/diff/)

| Repository | Relationship | Stars | 7d / 30d net | Created | Last push |
| --- | --- | ---: | --- | --- | --- |
| [wheelgap/wheelgap](https://github.com/wheelgap/wheelgap) | Direct overlap: target-platform diff between lockfiles | 13 | Unknown / Unknown | 2026-11-08 | 2026-12-01 |
| [astral-sh/uv](https://github.com/astral-sh/uv) | Adjacent: resolver, lockfile and native lock verification | 92,803 | Unknown / Unknown | 2023-10-02 | 2026-12-01 |
| [pypa/pip-audit](https://github.com/pypa/pip-audit) | Adjacent: security checks over dependency inputs | 1,418 | Unknown / Unknown | 2021-09-02 | 2026-11-30 |
| [python-poetry/poetry](https://github.com/python-poetry/poetry) | Adjacent: Python dependency manager with its own lock format | 34,316 | Unknown / Unknown | 2018-02-28 | 2026-11-23 |
| [astral-sh/uv-pre-commit](https://github.com/astral-sh/uv-pre-commit) | Adjacent: pre-commit integration for uv lock/export | 360 | Unknown / Unknown | 2024-03-22 | 2026-11-27 |
