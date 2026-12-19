# Working on Stasis

## Setup

You need [uv](https://docs.astral.sh/uv/) and [Pandoc](https://pandoc.org/installing.html).

    git clone https://github.com/czep/stasis.git
    cd stasis
    uv sync                 # creates .venv with stasis installed in editable mode, plus dev tools

Then:

    uv run stasis -v        # run your working copy
    uv run pytest           # run the tests
    uv run ruff check src tests
    uv run ruff format src tests

If you prefer not to use uv, plain pip works too:

    python3 -m venv .venv && source .venv/bin/activate
    pip install -e . pytest ruff

## Using your working copy on a real site

To make a site always use your local checkout, give the site a small `pyproject.toml`:

```toml
[project]
name = "my-site"
version = "0"
requires-python = ">=3.10"
dependencies = ["stasis-ssg"]

[tool.uv]
package = false

[tool.uv.sources]
stasis-ssg = { path = "../stasis", editable = true }
```

Then run `uv run stasis build` (or `serve`, `deploy`) from the site directory. Code changes in `../stasis` take effect immediately.

## Tests

- `tests/golden/bootstrap-prod/` is the expected `stasis build --target=prod` output of the starter site. The test comparing against it only runs with the Pandoc version recorded in `tests/golden/bootstrap-prod.pandoc-version`, because Pandoc's HTML can differ between versions. If you change the output on purpose, review the diff, then regenerate it:

      cd "$(mktemp -d)" && stasis init && stasis build --target=prod
      rm _pub/.stasis-build.json
      rm -rf <repo>/tests/golden/bootstrap-prod && cp -R _pub <repo>/tests/golden/bootstrap-prod
      pandoc --version | head -1 > <repo>/tests/golden/bootstrap-prod.pandoc-version

- Tests that need Pandoc are skipped if it is not installed.

## Releasing

Releases are published to PyPI by GitHub Actions (`.github/workflows/release.yml`) using [Trusted Publishing](https://docs.pypi.org/trusted-publishers/), so no API token is needed.

One-time setup: in the PyPI project settings for `stasis-ssg`, add a GitHub trusted publisher with owner `czep`, repository `stasis`, workflow `release.yml`, environment `pypi`. Do the same on test.pypi.org with environment `testpypi`. In the GitHub repository settings, create the `pypi` and `testpypi` environments (optionally requiring your approval).

For each release:

1. Update `__version__` in `src/stasis/__init__.py` and move the "unreleased" notes in `CHANGELOG.md` under the new version.
2. Commit, then tag and push:

       git tag v0.2.0
       git push origin main v0.2.0

3. The workflow checks that the tag matches the version, builds the sdist and wheel, publishes to TestPyPI and then PyPI, and creates a GitHub release.

To check a build locally first: `uv build`, then inspect `dist/`.
