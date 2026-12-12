# luminocity-web

The public web presence for the **LuminoCity** app: the research prototype plus
the app's legal documents.

| URL | What it is |
|---|---|
| `/` | The LuminoCity research prototype |
| `/terms/` | Terms of Service |
| `/privacy/` | Privacy Policy |

## Why there is a build step

Two of the three inputs are *generated* artifacts, and hand-editing a generated
file means the edit is silently lost the next time it is re-exported:

- **`src/prototype.html`** is a self-contained bundle exported from Claude. Its
  loader does `document.documentElement.replaceWith(...)`, so the real page
  lives as a JSON string in a `__bundler/template` script tag — markup added to
  the file's visible wrapper is thrown away the moment the app mounts.
- **`src/legal/terms-and-privacy.docx`** is the legal text as signed off in
  Word. That document is the authority on the wording, not any HTML.

So `build.py` renders the legal pages *from the .docx* and injects the legal
footer *into the bundle's template* on every build. Nothing under `src/` is
ever edited to make the site work.

## Layout

```
src/prototype.html              exported verbatim from Claude — do not edit
src/legal/terms-and-privacy.docx  exported verbatim from Word — do not edit
src/static/legal.css            hand-written styles for the legal pages
src/CNAME                        optional; custom domain (see below)
build.py                         stdlib-only static builder
notes/                           research notes, not published
_site/                           build output, gitignored
```

## Building

```bash
python3 build.py        # writes _site/
python3 -m http.server -d _site 8000   # then open http://localhost:8000/
```

No dependencies — Python 3.9+ standard library only.

Every push to `main` runs the same build in
`.github/workflows/pages.yml` and deploys `_site/` to GitHub Pages, so the
generated output never needs to be committed.

## Making changes

| To change | Edit |
|---|---|
| Legal wording | `src/legal/terms-and-privacy.docx`, then rebuild |
| Legal page design | `src/static/legal.css`, or the template in `build.py` |
| The footer link in the prototype | `FOOTER` in `build.py` |
| The prototype itself | re-export it from Claude over `src/prototype.html` |

The build fails loudly rather than producing a half-right page: it checks that
there is exactly one `.docx`, that the document still splits into the two
expected titled sections, and that the bundle template still has exactly one
`</body></html>` to inject before. If a re-export changes the bundle's shape,
the error says so.

Links between pages are **relative**, so the site works both at a domain root
and under a `/<repo>/` project-pages path.

## Custom domain

Put the bare hostname in `src/CNAME` (one line, no scheme), commit, and point
DNS at GitHub Pages. The build copies it to `_site/CNAME`, which is what the
Pages deployment reads.

## History

This started as the `luminocity/` subdirectory of
[`nvioli/nvioli.github.io`](https://github.com/nvioli/nvioli.github.io) and was
split out with its commit history intact.
