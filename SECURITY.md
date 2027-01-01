# Security and data handling

The public release is designed for offline analysis. It contains no Codex adapter that can invoke a signed-in CLI. The schedule exporter and scorer need no credentials. No secret belongs in CI. The workflow verifies public statistics and packages with read-only repository access and disabled credential persistence.

## Before sharing

* Start from the reviewed source ZIP. Use only the directory containing this file. The parent workspace may hold private evidence and account-related working data.
* Run `python -B -m study.preflight --clean-tree` in a clean extraction. It checks the inventory, unexpected files and links, common credential and profile patterns, independently pinned data files, exact HTML regeneration and script hashes. The release builders allow only the listed statistical inputs and report names. Binary response archives, PDFs and raw logs are excluded. A checksum cannot authenticate its publisher.
* Manually review changed code, text and generated outputs. A detector cannot recognize every private detail, credential or excerpt. Do not add raw answers, quotes from the runs, per-case model decisions, diagnostic logs, uploaded prompts, personal records, keys, profiles, model weights or private response-derived fixtures. Never refresh hashes to bypass a warning.
* Keep new runs and journals outside the source tree. Treat responses as untrusted data. The optional local client communicates with a loopback model service. A local service can log or forward requests. Trust the service before using it, bind it to loopback and use fictional data.

The tools provide advice. A verified comparison is conditional on the supplied objectives and terms. Check consequential decisions with the responsible human and the authoritative records. Do not let generated text authorize purchases, messages or other actions.

## Reporting an issue

Use a private security report to the repository maintainer with the affected version, file and fictional reproduction. Never include live credentials, private replies or personal data. If a credential is exposed, revoke or rotate it with the issuer, review activity, contain the release and assess history, forks, downloads, caches and deployed copies. Removing a current file alone may leave older copies accessible. See [GitHub’s removal guidance](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository).
