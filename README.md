# Parity

> **Environment Configuration Drift Detector** — stop "works on my machine" before deployment.

A zero-dependency CLI that compares two `.env` files and tells you exactly how an environment's configuration differs: missing keys, new keys, and changed values. Secret-looking values are never printed in plain text — they are replaced with a short SHA-256 fingerprint so you can tell "changed" from "unchanged" without exposing the secret.

## The problem it solves

`dev.env` has `PORT=8080`, production has `PORT=9090`. Someone removed `API_TIMEOUT` from staging but not dev. A required `DATABASE_URL` never made it into the deploy config. These small drifts cause classic "works locally, breaks in prod" incidents, and eyeballing two config files is unreliable. Parity makes drift an explicit, automatable check with a CI exit code.

## Install

```bash
pip install -e .
```

Requires Python 3.9+. No runtime dependencies.

## Usage

```bash
# Human-readable drift report
parity diff .env.example .env.production

# JSON for dashboards
parity diff dev.env prod.env --format json

# Enforce a required-key policy + fail CI on drift
parity diff dev.env prod.env --required required.txt --fail-on-drift
```

Exit codes:

| Code | Meaning |
|---|---|
| `0` | No error-severity drift (or gate not enabled) |
| `1` | Error-severity drift found **and** `--fail-on-drift` was set |
| `2` | Usage error / file not found |

## What it detects

| Code | Severity | Meaning |
|---|---|---|
| `KEY_REMOVED` | error | A baseline key is missing in the candidate |
| `VALUE_CHANGED` | error | A key's value differs between environments |
| `KEY_ADDED` | info | A new key appears in the candidate (usually additive) |
| `REQUIRED_KEY_MISSING` | error | A key listed in `--required` is absent |

## Parsing details

- Supports `KEY=value`, `export KEY=value`, quoted values, comments, and inline comments.
- Keys matching `pass|secret|token|key|cred|auth|pwd|private` (case-insensitive) are treated as sensitive: their values are shown as `<redacted sha256:xxxxxxxx>` in every output format.

## Roadmap

- [ ] YAML / JSON config support
- [ ] Diff a directory of `.env` files at once
- [ ] Merge mode to generate a corrected candidate file

## License

MIT — see [LICENSE](LICENSE).
