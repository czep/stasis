# Starter configuration file copied on init

### local directory setup
DIR_PUBLISH   = "_pub"
DIR_POSTS     = "posts"
DIR_PAGES     = "pages"
DIR_DRAFTS    = "drafts"
DIR_STATIC    = "static"
DIR_TEMPLATES = "templates"
CACHE_DIR     = ".stasis"     # build cache; safe to delete, add to .gitignore

### public-facing site metadata
SITE = {
    'title':        "Stasis",
    'description':  "A simple static site generator with deployment to S3/Cloudfront",
    'site_name':    "example.com",
    'author':       ("author", "/about/"),
    'author_name':  "Namely McNameworthy",
    'absolute_url': "https://example.com",
    'base_url':     "",
    'twitter':      "@example",
    'github':       "https://github.com/example",
    'links': [
        ("Home", "/"),
        ("About", "/about/"),
        ("Wikipedia", "https://en.wikipedia.org/wiki/Main_Page"),
        ("RSS Feed", "/feed.xml"),
        ("README", "/readme/")
    ],
    'recent_posts': 10,
    'maincss':      "/css/main.css",
    'rssfeed':      "feed.xml"
}

PANDOC_ARGS = "markdown+backtick_code_blocks+inline_code_attributes"
EXCERPT_SEPARATOR = "<!--excerpt-->"
TOPICS_URL_PREFACE = "topics"

### files in DIR_PUBLISH that the build did not produce are deleted, unless they match these patterns
KEEP_FILES = []

### pagination
POSTS_PER_PAGE = 10

### development server
SERVER_PORT = 9988

### deployment
AWS_PROFILE = "aws_profile_name"
S3_BUCKET = "s3_bucket_name"
S3_USE_GZIP = True
S3_GZIP_COMPRESSION = 9
S3_GZIP_FILES = [
    "*.html",
    "*.css",
    "*.js",
    "*.txt"
]
S3_GZIP_MINSIZE = 1024

### files matching these patterns are uploaded if new, but never updated or deleted on S3
IGNORE_ON_SERVER = [
    "legacy*",
    "contact.html",
]

### files matching these patterns will never be uploaded to S3
EXCLUDE_FROM_UPLOAD = [
    "*.DS_Store",
    "*.upload",
]

# Format for post urls: "/YYYY/MM/DD/slug/"
# args contains:
#   'date'        the post date (front matter `date`, else the filename's YYYY-MM-DD prefix)
#   'slug'        the filename without its YYYY-MM-DD- prefix
#   'meta'        the post's front matter as a dict
#   'input_path'  the pathlib.Path of the Markdown file
#   'kind'        "post"
def FN_POST_URL(args):
    d = args['date']
    return "/{}/{}/{}/{}/".format(d.strftime("%Y"), d.strftime("%m"), d.strftime("%d"), args['slug'])
