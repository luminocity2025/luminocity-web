# luminocity-web

The public website for the **LuminoCity** app — marketing pages, support,
and the app's legal documents.

| Page | |
|---|---|
| `index.html` | Landing page |
| `support.html` | Support / FAQ |
| `guidelines.html` | Community Guidelines |
| `delete-account.html` | Account deletion, as required by the App Store |
| `invite/` | Friend-invite redirect to the app stores |
| `terms.html` | Terms of Service — **generated**, see below |
| `privacy.html` | Privacy Policy — **generated**, see below |

## Why there is a build step

`terms.html` and `privacy.html` are not hand-written. They are rendered from
`src/legal/terms-and-privacy.docx`, which is the authority on the legal
wording. A hand-written legal page is a *transcript* of that document, and a
transcript drifts the first time the document is revised and nobody retypes
it. Generating the pages means the published text cannot disagree with the
signed-off one.

The two generated pages also borrow their `<nav>` and `<footer>` from
`src/support.html` instead of carrying their own copy, so a change to the
site nav reaches them automatically.

Everything else is ordinary hand-written HTML and is copied through
unchanged.

## Layout

```
src/index.html, support.html, ...   the hand-written site
src/invite/, src/assets/            ditto
src/legal/terms-and-privacy.docx    exported verbatim from Word — do not edit here
src/CNAME                           optional; custom domain (see below)
build.py                            stdlib-only static builder
notes/                              research notes, not published
_site/                              build output, gitignored
```

## Building

```bash
python3 build.py                        # writes _site/
python3 -m http.server -d _site 8000    # then open http://localhost:8000/
```

No dependencies — Python 3.9+ standard library only. Every push to `main`
runs the same build in `.github/workflows/pages.yml` and deploys `_site/` to
GitHub Pages, so generated output is never committed.

## Making changes

| To change | Edit |
|---|---|
| Legal wording | `src/legal/terms-and-privacy.docx`, then rebuild |
| Any other page | that page under `src/` |
| Site nav or footer | `src/support.html` — the generated pages follow it |
| Styling | `src/assets/site.css` |

The build fails loudly rather than publishing a half-right page. It checks
that there is exactly one `.docx`, that it still splits into the two expected
titled documents, that `src/` does not contain a stray hand-written
`terms.html` or `privacy.html` shadowing the generated ones, and that the
chrome source still has exactly one `<nav>` and one `<footer>`.

Section numbers in the legal pages are load-bearing — the text cross-references
them ("as described in Section 8") — so they are preserved, and each heading
carries an `id` like `#section-8`.

## Custom domain

Put the bare hostname in `src/CNAME` (one line, no scheme), commit, and point
DNS at GitHub Pages. The build copies it to `_site/CNAME`, which is what the
Pages deployment reads.

## History

This started as the `luminocity/` subdirectory of
[`nvioli/nvioli.github.io`](https://github.com/nvioli/nvioli.github.io) and was
split out with its commit history intact.
