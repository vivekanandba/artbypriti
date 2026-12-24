# Deployment

The site is published to GitHub Pages by `.github/workflows/hugo.yml`. It runs on every push to
`main`, and can be started by hand from the Actions tab.

1. **Build:** `make build` with the Hugo version in `.hugo-version`. Processed images are cached
   between runs.
2. **Check:** the built site goes through `scripts/check-output.py` and the browser suite. A failure
   here stops the deploy and leaves the live site as it was.
3. **Publish:** the same files are handed to GitHub Pages.
4. **Confirm:** `scripts/check-live.py` waits until artbypriti.com serves that commit, then checks
   its key pages, certificate, DNS and security policy.

`health.yml` repeats the live checks every Monday. A failed deploy or health run opens an issue.

## Going back to an earlier version

Revert the merge on a branch and merge that as usual. The revert is deployed like any other change.

## Domain

`static/CNAME` holds the domain. The build fails if it is missing, because GitHub Pages drops the
custom domain when a deploy arrives without it. The DNS records are:

| Type | Name | Value |
| --- | --- | --- |
| A | `@` | `185.199.108.153`, `185.199.109.153`, `185.199.110.153`, `185.199.111.153` |
| CNAME | `www` | `gadjoy.github.io` today; should be `vivekanandba.github.io` |

The `www` record names another GitHub account. It works, because GitHub goes by the domain rather than
the record, and visitors are redirected to artbypriti.com. GitHub's instructions are to name the
account that owns the site. Only whoever manages the DNS can change it.
