# Documentation

- **DOC1**: Pages live in `docs/*.md` and are built by Docusaurus from `website/` (`make docs-build`). Every page starts with front matter: `title`, a hand-written `description` of at most 160 characters, and `nav_order` (the sidebar position).
- **DOC2**: Links between pages use the page file name (`[Training](training.md)`). Links to files outside `docs/` use the full `https://github.com/psyb0t/market-range-forecaster/blob/main/<path>` URL (`tree/main/<path>` for a directory), because the site holds only `docs/`.
- **DOC3**: `docs/inputs.md` is generated from the training code, like the generated modules; do not edit it here.
- **DOC4**: `README.md` links to the site with full `https://psyb0t.github.io/market-range-forecaster/` URLs and keeps only summaries; each fact has one home in `docs/`. A change to a command, option, output field or error message updates its page in the same change.
- **DOC5**: `make docs-build` must pass (it fails on a broken link), and every command a page shows must run as written.
