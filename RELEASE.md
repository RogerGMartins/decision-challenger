# Publishing the public edition

Release 0.2.1 uses [Apache-2.0](LICENSE) for software and reusable skills and [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) for original research material and aggregate statistics where rights apply. Preserve [NOTICE](NOTICE) and [third-party credits](THIRD_PARTY_NOTICES.md). The project uses a collective credit to avoid publishing personal details. Review the attribution, permissions and AI disclosure before making the repository public.

## Source boundary

Use the extracted **public source ZIP** as a fresh root, including `.github`, `.gitattributes` and `.gitignore`. Never initialize from a parent workspace or import prior private history. The former full research edition, raw evidence, historical browser data and original PDFs stay private. This edition uses a printable HTML report. No original responses or statements attributed to an individual model on a specific case belong in the public tree.

```sh
python -B -m study.preflight --clean-tree
python -B -m study.reproduce
python -B -m unittest discover -s tests -q
python -B -m study.bundle --out ../review-source.zip
python -B -m study.pages --out ../review-site.zip
```

These commands need Python 3.11 or later. Use new output paths. Check that every staged path is in `SHA256SUMS` or is the manifest itself. Inspect the staged diff and verify the Git author and email settings before committing. If using an existing remote, separately check its history, actions and deployment settings. Enable secret scanning and push protection where available. The workflow does not deploy. Confirm hosted tests after the first push and before tagging.

## Website and downloads

Extract the Pages ZIP contents, including `.nojekyll`, at the root of the publishing location. Open `index.html`. The bundle has a fixed list of HTML pages, public statistics and notices. Never deploy the parent tree or a private study archive. See [GitHub Pages publishing sources](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site).

To build the CLI use `python -m pip wheel --no-deps --wheel-dir ../wheels .` in a disposable source copy with a trusted package index. Build isolation may download setuptools. The wheel contains the CLI, skill text and software notices. The study is distributed with source. Each standalone skill archive should include its `SKILL.md`, `agents/openai.yaml`, `LICENSE` and `NOTICE`.

## Future updates

Keep the original measurements fixed. For a new study, set its scoring plan before inference and use separate private runs. Review a proposed statistical extract for raw text, per-response fields, small cells that identify individuals and unexpected metadata. Explicitly update the data allowlist, the independent pins in `study/preflight.py` and the release manifest only after review. Rebuild every artifact. Release hashes use SHA-256, two spaces, a relative path with forward slashes and LF. Review changes to the locked first-study protocol and implementation separately since they affect its design fingerprint.
