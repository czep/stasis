# Stasis

A simple static site generator with deployment to S3/Cloudfront.

## Features

Stasis is a static website generator written in Python, using [Pandoc](https://pandoc.org/) to convert Markdown documents to html rendered with [Jinja2](https://jinja.palletsprojects.com/en/2.11.x/) templates, and optionally deploying to Amazon S3 and Cloudfront.

Stasis is designed to mimic the workflow offered by Jekyll and is mainly targeted at personal blogs. The feature set is quite basic, but this also makes the program easy to understand and extend to fit your needs.

* Conversion of Markdown posts to html, with Pandoc extensions available at your discretion.
* Workflow similar to Jekyll:  init, clean, build, serve, deploy.
* Easy to use templates with Jinja2.
* A basic development server for previewing the site locally.
* Index pages with pagination.
* Static or "flat" pages, also written in Markdown and rendered to a specified url (eg. about, contact, 404).
* A sidebar with links, recent posts, and topics.
* Topic pages.
* RSS feed generation.
* Deployment to S3 with dry-run, ignore on server, exclude from upload, and Cloudfront invalidation.
* Static file pass-through for CSS, Javascript, media, and legacy content.
* Purely static html output.

For more detail and background, please see my blog post about [why I wrote Stasis](https://czep.net/20/stasis.html).


## Install

First, [install Pandoc](https://pandoc.org/installing.html) following the documentation for your system.

Stasis requires Python 3.10 or later. Install it from PyPI into a virtual environment, or as a standalone tool with [uv](https://docs.astral.sh/uv/) or pipx. Each of these creates a console script called `stasis`:

    uv tool install stasis-ssg      # or: pipx install stasis-ssg
    pip install stasis-ssg          # inside an activated virtual environment

Run `stasis -v` to verify that the install worked.

To work on Stasis itself, see [CONTRIBUTING.md](CONTRIBUTING.md).

## Use

After installation, create a new working directory in which to develop your site.  Make sure this is a new empty directory:

    mkdir ~/mysite && cd $_
    stasis init

The `init` command will create a basic starter site in the current directory.  The default setup will look like this:

    ├── _pub                # target location for building the site and staging for deployment
    ├── drafts              # optional drafts folder
    ├── pages               # static pages
    ├── posts               # markdown posts
    ├── .stasis             # build cache (created by `stasis build`, safe to delete)
    ├── stasis_config.py    # configuration options
    ├── static              # files to be copied directly to _pub
    └── templates           # Jinja2 templates

After initializing the site, the next steps are:

* Edit `stasis_config.py` to customize your site's metadata and other configuration options.
* Edit the templates to get the layout you want.
* Copy your CSS file to `static/css/main.css`.  Add any additional static files to the `static` directory.  These will be copied to `_pub` without being processed.
* Add static pages to the `pages` directory.
* Add posts to the `posts` directory.

These commands will help you build and deploy your site:

    stasis build
    stasis clean
    stasis build --target=prod
    stasis serve
    stasis deploy --dry-run
    CLOUDFRONT_ID=EXXXXXXXXXXXXX stasis deploy

### build

Running `stasis build` alone or with the development target `stasis build --target=dev` will generate the site with relative links.  Internal `<a>` and `<img>` tags will begin with `/`.  This makes it easier to navigate through the site when serving it locally.  Building with the production target `stasis build --target=prod` will prepend the site's baseurl defined in `stasis_config.py` to all links, making them absolute instead of relative.  This is likely what you will want to do before deployment to ensure that all of your links point to their respective canonical pages.

To build the site with drafts enabled, run:

    stasis build --drafts

Every build re-renders all pages, so changes to templates, the sidebar, or prev/next links always show up. The expensive Pandoc conversion is cached in `.stasis/cache.sqlite`, so only new or edited posts are converted again, and only files whose contents changed are rewritten. Files in `_pub` that the build did not produce (for example a post you deleted) are removed. To keep hand-placed files in `_pub`, list them in `KEEP_FILES`, though files you want published are better kept in `static`.

Commands can be run from any subdirectory of the site; Stasis looks for `stasis_config.py` in the current directory and its parents.

### clean

At any point if you want to do a fresh rebuild, run `stasis clean`. This will delete everything in `_pub` as well as the build cache in `.stasis` (and the `post_store.db` file used by Stasis 0.1.x).

### serve

Start a very simple web server to preview your site.  Unlike in Jekyll, there is not an option to serve the site with or without drafts.  The server will simply show you whatever has been built in the `_pub` directory.

### deploy

Before trying to deploy, change the `AWS_PROFILE` and `S3_BUCKET` config options.  I recommend creating a new profile that has S3 Read/Write permission as well as permission to invalidate your Cloudfront distribution.  Add this profile to your `~/.aws/credentials`.

The first time you try to deploy, please do so with the `--dry-run` argument to make sure the the results are what you expect.  Dry run will connect to your S3 bucket, compare local and remote files, and print an output containing three sections:

1. New files to upload to S3
2. Modified files to upload to S3
3. Old files to delete from S3

Examine the list before running without the dry-run option.  In `stasis_config.py`, there are two pattern lists that can help control what is and is not deployed: `IGNORE_ON_SERVER` specifies patterns that are protected on S3: a matching file is uploaded if it does not exist on S3 yet, but an existing one is never modified or deleted.  Use this for any legacy content that you want to manage manually.  `EXCLUDE_FROM_UPLOAD` specifies patterns that will not be uploaded to S3 from your local filesystem.

Always build with `--target=prod` and without `--drafts` before deploying.  An empty or wrong `_pub` will cause every unprotected file on S3 to be deleted, so it is strongly recommended to enable [versioning](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Versioning.html) on your bucket, which makes any deleted or overwritten file recoverable.

By default, stasis will compress most text files before uploading.  This can be toggled with the `S3_USE_GZIP` config option.  If True, for all files that meet the gzip criteria, a copy will be created with an extension of ".upload".  This is simply a gzipped copy of the original file and is only used during the deployment process.  However, you must keep the pattern `"*.upload"` in `EXCLUDE_FROM_UPLOAD` to prevent these files from also being uploaded.  The next `stasis build` removes them from `_pub`.

When ready to deploy, pass your cloudfront distribution ID as an environment variable:

    CLOUDFRONT_ID=EXXXXXXXXXXXXX stasis deploy

After deploying to S3, this will start a root-level wild-card invalidation `'/*'`.  If you do not want stasis to do the invalidation for you, or if you are not using Cloudfront at all, simply run:

    stasis deploy

This will deploy to S3 but will not attempt a Cloudfront invalidation.

## Upgrading from 0.1.x

Version 0.2 is compatible with existing sites: the commands, `stasis_config.py` settings, `FN_POST_URL`, front matter, and template variables are unchanged.  After upgrading:

* Add `.stasis` to your `.gitignore`.  The old `post_store.db` is no longer used and can be deleted (or run `stasis clean`).
* Leftover `*.upload` files and any other files in `_pub` that the build does not produce are removed on the next build.
* Your RSS feed starts working correctly: `site.url` (an alias for `absolute_url`), `post.excerpt` (an alias for `post.excerpt_html`), and `site.timestamp` (now printed in RFC 822 format) were missing or malformed in 0.1.x.
* In prod builds, only root-relative links (`/about/`) get the site url prepended.  0.1.x also prefixed anchors, `mailto:` and relative links, which broke them.

See [CHANGELOG.md](CHANGELOG.md) for the full list.



