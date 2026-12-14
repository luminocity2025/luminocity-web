# luminocity-web

The public website for the **LuminoCity** app — marketing pages, support,
and the app's legal documents.

| Page | |
|---|---|
| `index.html` | Landing page |
| `support.html` | Support / FAQ |
| `guidelines.html` | Community Guidelines |
| `delete-account.html` | Account deletion, as required by the App Store |
| `404.html` | Not-found page, and the friend-invite store fallback — see below |
| `terms.html` | Terms of Service — **generated**, see below |
| `privacy.html` | Privacy Policy — **generated**, see below |
| `.well-known/` | Universal Link / App Link association files — see below |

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
src/404.html, src/assets/           ditto
src/.well-known/                    app-link association files (see below)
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

## Universal Links / App Links

`src/.well-known/` is what makes `https://luminocityapp.com/add-friend/<username>`
open the LuminoCity app instead of this website. The OS fetches those two
files from this domain to verify that the site and the app are controlled by
the same party. The matching app-side config lives in the `luminocity` repo:
`ios.associatedDomains` and `android.intentFilters` in `app.json`, and
`INVITE_LINK_HOST` in `lib/inviteLink.ts`. **Changing the domain or the path
means changing both repos.**

Only `/add-friend/*` is claimed, not the whole domain — otherwise the privacy
policy and support pages would open in the app instead of a browser.

`src/404.html` is the other half. A static host cannot serve a dynamic path,
but GitHub Pages returns `404.html` for any unmatched URL, so that page reads
the username out of `location.pathname` and offers the two app stores. The
HTTP status stays 404, which no visitor ever sees. It only renders the invite
variant for an exact `/add-friend/<single-segment>` match; every other
unmatched path gets an ordinary "page doesn't exist" and is deliberately
*not* bounced to an app store.

This page is reached **only** by visitors without the app. When the app is
installed, iOS and Android intercept the link before any HTTP request
happens.

### When the app is first uploaded to Google Play

`assetlinks.json` currently carries the **debug** keystore's SHA-256, which is
what makes App Links work in internal `preview` builds. Production ships
signed by Google's app-signing key instead, so its SHA-256 — from Play Console
→ Setup → App integrity → App signing — has to be **added to the array, not
substituted**, or deep links break in every internal build.

Note that page shows both a SHA-1 and a SHA-256. Digital Asset Links accepts
**only** the SHA-256; the SHA-1 from that same screen belongs on the Google
Maps API key restriction instead. `build.py` rejects a SHA-1 pasted here.

### Things that silently break this

The association files fail quietly — the OS just stops intercepting links and
visitors land on `404.html` — so `build.py` checks what it can at build time:
both files present in `_site`, no placeholder Team ID, and no SHA-1 where a
SHA-256 belongs.

What it cannot check is the serving layer:

- **No redirects.** Not `http`→`https`, not `www`→apex. A redirect is a hard
  failure.
- **`apple-app-site-association` has no file extension** and Apple wants it
  served as `application/json`. GitHub Pages sets content-type by extension
  and offers no way to override headers, so this is the one piece that may
  need Cloudflare in front of Pages with a Transform Rule.

Verify after any deploy that touches this:

```bash
curl -sSI https://luminocityapp.com/.well-known/apple-app-site-association
curl -sS  https://luminocityapp.com/.well-known/assetlinks.json | jq .
curl -sS  https://app-site-association.cdn-apple.com/a/v1/luminocityapp.com
```

The last one is Apple's own CDN cache — it shows what Apple actually fetched
and parsed, rather than what this host believes it served. Google hosts an
equivalent checker for the Android side at
https://developers.google.com/digital-asset-links/tools/generator

## Deployment, and the one setting it depends on

Pages **Source must be set to "GitHub Actions"** — Settings → Pages → Build
and deployment → Source.

This is not optional and it is not visible from the code. With the default
"Deploy from a branch", GitHub ignores the workflow entirely and runs its own
Jekyll build over the repo root. There is no `index.html` there (the site
lives in `src/`), so Jekyll falls back to rendering `README.md` and the
published site is this file. That is the symptom to recognise: a working
domain, valid TLS, and a page titled with the repo description.

With the source set correctly, every push to `main` runs
`.github/workflows/pages.yml`, which runs `build.py` and deploys `_site/`.

`build.py` writes `.nojekyll` into the output so Pages serves the files as
they are.

## Custom domain

The domain is `luminocityapp.com`, held in `CNAME` at the repo root, which is
where GitHub's Pages UI writes it when you set a custom domain. Leave it
there and keep managing the domain from the UI; the build copies it into
`_site/CNAME` so the deployment keeps it. (A `src/CNAME` takes precedence if
you would rather keep it with the other sources.)

DNS is the apex A records pointing at GitHub Pages
(185.199.108–111.153).

## History

This started as the `luminocity/` subdirectory of
[`nvioli/nvioli.github.io`](https://github.com/nvioli/nvioli.github.io) and was
split out with its commit history intact.
