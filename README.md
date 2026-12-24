# Art by Priti

An online gallery of Priti Ghatlia's paintings, at [artbypriti.com](https://artbypriti.com/). It is a
static site built with [Hugo](https://gohugo.io/) and a vendored copy of the
[Gallery theme](https://github.com/nicokaiser/hugo-theme-gallery/), hosted on GitHub Pages.

## Run it

You need Git, `make`, `curl` and Python 3.10 or later. `make` downloads the Hugo version named in
`.hugo-version`, so there is no Hugo to install.

```bash
git clone git@github.com:vivekanandba/artbypriti.git
cd artbypriti
make setup     # git hooks, once per clone
make serve     # http://localhost:1313, drafts included
```

`make` on its own lists every other target.

## Add or edit a painting

```bash
make new SLUG=my-painting
```

That creates `content/my-painting/`. Put the photograph in it, then fill in `index.md`: the title,
description, dimensions and category. Every painting is one directory directly under `content/`, and
its `categories` field decides which category page lists it.

Use the artist's own words and measurements. Where one is missing, leave it empty: the checks warn
about it, and [docs/artist-requests.md](docs/artist-requests.md) keeps the open questions.

## Check a change

```bash
python3 -m pip install -r requirements-dev.txt   # once
make check       # unit tests, specs, front matter, strict build, checks on the built site
make visual      # browser tests and screenshots (needs Docker)
```

The pre-push hook runs these, and so does every pull request. A change to the templates, styles,
scripts or workflows also needs a short spec under [specs/](specs/). Changes to `content/`, `docs/`
and this file do not. [tests/README.md](tests/README.md) explains each check.

## Deployment

Merging to `main` builds the site, checks it, publishes it, and then confirms that artbypriti.com is
serving that build. See [docs/deployment.md](docs/deployment.md).

## Older material

The WordPress site this replaced is no longer in the working tree. It is still in history, at the
`legacy-archive` tag: see [docs/legacy-archive.md](docs/legacy-archive.md).

## License

The code is under the [MIT License](LICENSE). The paintings, photographs and the artist's text are
not: they are copyright Priti Ghatlia, all rights reserved.
