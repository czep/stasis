# Changelog

## 0.2.0 (unreleased)

A modernization release. Existing sites build without changes; the only differences in output are the bug fixes listed below.

### Packaging and development
- Packaging moved to `pyproject.toml` with the hatchling backend and a `src/` layout. Editable installs (`pip install -e .`, `uv sync`) work again.
- Requires Python 3.10 or later. Works on Python 3.12+, where `distutils` no longer exists.
- Added a test suite, ruff, GitHub Actions CI, and tag-triggered releases to PyPI via Trusted Publishing.
- `python-dateutil` is no longer imported.

### Build
- The build is now done in phases: load all posts and pages, convert Markdown with Pandoc, render all templates, then write.
- Pandoc output is cached in `.stasis/cache.sqlite`, keyed by a hash of everything that affects it (text, Pandoc arguments and version, filters, link prefix). It replaces the pickled `post_store.db`.
- Every page is re-rendered on every build, and files are only written when their contents change.
- Files in the publish directory that the build did not produce are removed. New `KEEP_FILES` setting for exceptions.
- A `.stasis-build.json` manifest (target, drafts, version) is written to the publish directory. It is never uploaded to S3.
- Every setting now has a default, so a missing setting no longer crashes. A misspelled setting produces a warning.
- `stasis_config.py` is loaded as a real module, so functions in it can use other names defined in the file.
- Commands work from any subdirectory of a site.
- Errors (missing config, Pandoc failures, a failing `FN_POST_URL`) are reported with the file name instead of a traceback.
- `FN_POST_URL` also receives `args['date']`, `args['slug']` and `args['kind']`.
- `layout` in front matter is now optional and defaults to `post` or `page`. `topics` may be a YAML list.
- New template aliases: `post.excerpt`, `post.content`, `post.meta`, `site.url`. New `rfc822` filter.

### Fixed
- Pages were not rebuilt when a template changed, when a new post changed the sidebar or prev/next links, or when `FN_POST_URL` changed.
- A prod build after a dev build reused HTML with dev links (and vice versa).
- The RSS feed had relative links, empty descriptions, and invalid `pubDate` values.
- `fixlinks.lua` prepended the site url to anchors, `mailto:`, relative and empty links in prod builds. It now only prefixes root-relative links.
- Index pagination showed a dead "Next" link when the number of posts was a multiple of `POSTS_PER_PAGE`.
- Deleted posts stayed in the publish directory (and were deployed).
- Deploy sent the whole delete list once per file to be deleted, did not split deletes into batches of 1000, and ignored delete errors.
- Pandoc errors were silently ignored.
