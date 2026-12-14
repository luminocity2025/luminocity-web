#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Static-site builder for luminocity-web.

Everything under src/ is a source of truth:

    src/*.html, src/invite/, src/assets/   the hand-written site
    src/legal/terms-and-privacy.docx       the legal text, exported from Word
    src/CNAME                              optional; custom domain for Pages

The build copies the site to _site/ and *generates* two pages into it:

    _site/terms.html      rendered from the .docx
    _site/privacy.html    rendered from the .docx

Why: the .docx is the authority on the legal wording. A hand-written
terms.html is a transcript of it, and a transcript drifts the first time the
document is revised and someone forgets to retype it. Rendering the pages on
every build means the published text cannot disagree with the signed-off one.

The two generated pages borrow their nav and footer from an existing
hand-written page (CHROME_SOURCE) rather than carrying their own copy, so a
change to the site's nav reaches them automatically.

Stdlib only, no dependencies -- run `python3 build.py`.
"""

from __future__ import annotations

import html
import json
import re
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
OUT = ROOT / "_site"

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

# The page whose <nav> and <footer> the generated pages reuse.
CHROME_SOURCE = "support.html"

# The .docx holds both documents, split at its Title paragraphs, in this order.
LEGAL_PAGES = [
    {"file": "terms.html", "heading": "Terms of Service",
     "description": "The Terms of Service for the LuminoCity app."},
    {"file": "privacy.html", "heading": "Privacy Policy",
     "description": "How the LuminoCity app collects, uses and shares personal information."},
]


# ──────────────────────────────────────────────────────────────────────
# .docx reading
# ──────────────────────────────────────────────────────────────────────

def paragraph_runs(para):
    """[[text, bold], ...] for one paragraph, merging runs of equal weight."""
    out: list = []
    for run in para.findall(W + "r"):
        rpr = run.find(W + "rPr")
        bold = rpr is not None and rpr.find(W + "b") is not None
        text = "".join(t.text or "" for t in run.findall(W + "t"))
        if not text:
            continue
        if out and out[-1][1] == bold:
            out[-1][0] += text
        else:
            out.append([text, bold])
    return out


def paragraph_style(para):
    ppr = para.find(W + "pPr")
    if ppr is None:
        return ""
    style = ppr.find(W + "pStyle")
    return (style.get(W + "val") or "") if style is not None else ""


def inline_html(runs):
    """Runs to HTML, keeping the document's bold exactly where Word put it."""
    return "".join(
        "<strong>%s</strong>" % html.escape(text) if bold else html.escape(text)
        for text, bold in runs
    )


def read_legal_docx(path):
    """Split one .docx into a list of documents, one per Title paragraph."""
    with zipfile.ZipFile(path) as zf:
        document_xml = zf.read("word/document.xml")
    body = ET.fromstring(document_xml).find(W + "body")

    docs: list = []
    for para in body.findall(W + "p"):
        style = paragraph_style(para)
        runs = paragraph_runs(para)
        text = "".join(t for t, _ in runs).strip()

        if style == "Title":
            docs.append({"title": text, "updated": "", "blocks": []})
            continue
        if not docs or not text:
            continue

        if style.lower().startswith("heading"):
            docs[-1]["blocks"].append(("h", text))
        elif text.lower().startswith("last updated"):
            docs[-1]["updated"] = text
        else:
            docs[-1]["blocks"].append(("p", inline_html(runs)))

    return docs


# ──────────────────────────────────────────────────────────────────────
# rendering
# ──────────────────────────────────────────────────────────────────────

def extract_chrome(page_html):
    """Pull the shared <nav> and <footer> out of a hand-written page."""
    chrome = {}
    for tag, pattern in (
        ("nav", r'<nav class="wrap">.*?</nav>'),
        ("footer", r"<footer>.*?</footer>"),
    ):
        found = re.findall(pattern, page_html, re.S)
        if len(found) != 1:
            raise SystemExit(
                "build: expected exactly one <%s> in src/%s, found %d -- the "
                "generated legal pages take their chrome from there"
                % (tag, CHROME_SOURCE, len(found))
            )
        chrome[tag] = found[0]
    return chrome


def render_legal(doc, meta, chrome):
    body = []
    for kind, value in doc["blocks"]:
        if kind == "h":
            # Section numbers are load-bearing: the text cross-references
            # them ("as described in Section 8"), so they are kept, and each
            # heading gets an id so those references can be linked to.
            numbered = re.match(r"(\d+)\.\s*(.*)", value)
            if numbered:
                body.append(
                    '  <h2 id="section-%s">%s. %s</h2>'
                    % (numbered.group(1), numbered.group(1), html.escape(numbered.group(2)))
                )
            else:
                body.append("  <h2>%s</h2>" % html.escape(value))
        else:
            body.append("  <p>%s</p>" % value)

    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{heading} — LuminoCity</title>
<meta name="description" content="{description}">
<link rel="icon" href="assets/favicon.png">
<link rel="stylesheet" href="assets/site.css">
</head>
<body>

{nav}

<div class="docwrap">
  <h1>{heading}</h1>
  <p class="updated">{updated}</p>

{body}
</div>

{footer}

</body>
</html>
""".format(
        heading=html.escape(meta["heading"]),
        description=html.escape(meta["description"]),
        updated=html.escape(doc["updated"]),
        body="\n".join(body),
        nav=chrome["nav"],
        footer=chrome["footer"],
    )


# ──────────────────────────────────────────────────────────────────────
# app links
# ──────────────────────────────────────────────────────────────────────

def check_app_links():
    """
    Fail the build if the Universal Link / App Link association files did
    not survive into _site, or still carry a placeholder.

    These two files are what make https://luminocityapp.com/add-friend/<user>
    open the app instead of this website. They fail *silently* -- iOS and
    Android just quietly stop intercepting the link and the visitor gets
    404.html instead -- so nothing surfaces a mistake here except someone
    noticing that invite QR codes feel broken. Hence a build-time check.

    `.well-known` starts with a dot, which is exactly the kind of path a
    copy step or a host grows a habit of skipping, so presence is worth
    asserting rather than assuming.
    """
    well_known = OUT / ".well-known"

    aasa = well_known / "apple-app-site-association"
    if not aasa.exists():
        raise SystemExit(
            "build: _site/.well-known/apple-app-site-association is missing -- "
            "iOS universal links will not work. It should have been copied "
            "from src/.well-known/."
        )

    try:
        parsed = json.loads(aasa.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit("build: apple-app-site-association is not valid JSON: %s" % exc)

    app_ids = [
        app_id
        for detail in parsed.get("applinks", {}).get("details", [])
        for app_id in detail.get("appIDs", [])
    ]
    if not app_ids:
        raise SystemExit("build: apple-app-site-association lists no appIDs")
    for app_id in app_ids:
        # The Team ID prefix is the half that cannot be guessed from the
        # repo, so it is the half most likely to ship unfilled.
        if "__" in app_id or not re.match(r"^[A-Z0-9]{10}\.", app_id):
            raise SystemExit(
                "build: appID %r does not start with a 10-character Apple Team "
                "ID -- check src/.well-known/apple-app-site-association" % app_id
            )

    links = well_known / "assetlinks.json"
    if not links.exists():
        raise SystemExit(
            "build: _site/.well-known/assetlinks.json is missing -- Android "
            "App Links will not work."
        )

    try:
        statements = json.loads(links.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise SystemExit("build: assetlinks.json is not valid JSON: %s" % exc)

    fingerprints = [
        fp
        for statement in statements
        for fp in statement.get("target", {}).get("sha256_cert_fingerprints", [])
    ]
    if not fingerprints:
        raise SystemExit("build: assetlinks.json lists no sha256_cert_fingerprints")
    for fingerprint in fingerprints:
        # Digital Asset Links only accepts SHA-256. A SHA-1 pasted here --
        # easy to do, since the Play Console page shows both, and the Google
        # Maps key restriction wants the SHA-1 -- fails verification with no
        # error anywhere.
        if len(fingerprint.split(":")) != 32:
            raise SystemExit(
                "build: %r is not a SHA-256 fingerprint (expected 32 colon-"
                "separated bytes, got %d). Digital Asset Links rejects SHA-1."
                % (fingerprint, len(fingerprint.split(":")))
            )

    print("  %-26s %d appID(s), %d Android fingerprint(s)"
          % ("_site/.well-known", len(app_ids), len(fingerprints)))


# ──────────────────────────────────────────────────────────────────────

def main():
    docx = sorted(SRC.glob("legal/*.docx"))
    if len(docx) != 1:
        raise SystemExit("build: expected exactly one src/legal/*.docx, found %d" % len(docx))

    docs = read_legal_docx(docx[0])
    if len(docs) != len(LEGAL_PAGES):
        raise SystemExit(
            "build: %s holds %d titled documents, expected %d (%s)"
            % (docx[0].name, len(docs), len(LEGAL_PAGES),
               ", ".join(p["heading"] for p in LEGAL_PAGES))
        )

    for meta in LEGAL_PAGES:
        if (SRC / meta["file"]).exists():
            raise SystemExit(
                "build: src/%s exists, but that page is generated from %s -- "
                "edit the .docx instead, and delete the stray file"
                % (meta["file"], docx[0].name)
            )

    if OUT.exists():
        shutil.rmtree(OUT)

    # The whole site, minus the legal sources, which are inputs not output.
    shutil.copytree(SRC, OUT, ignore=shutil.ignore_patterns("legal", "CNAME"))
    for path in sorted(OUT.rglob("*")):
        if path.is_file():
            print("  %-26s copied" % path.relative_to(ROOT))

    chrome = extract_chrome((SRC / CHROME_SOURCE).read_text(encoding="utf-8"))

    for i, meta in enumerate(LEGAL_PAGES):
        page = OUT / meta["file"]
        page.write_text(render_legal(docs[i], meta, chrome), encoding="utf-8")
        print("  %-26s generated from %s (%s)"
              % (page.relative_to(ROOT), docx[0].name, docs[i]["updated"]))

    # Pages serves the output as-is.
    (OUT / ".nojekyll").write_text("", encoding="utf-8")

    # The custom domain. GitHub's Pages UI commits CNAME to the repo ROOT
    # when a domain is set, so that is the canonical place for it -- the
    # domain stays editable from the GitHub UI with no code change. The
    # deploy needs it inside the artifact, so copy it through. src/CNAME
    # wins if someone would rather keep it with the other sources.
    cname = SRC / "CNAME"
    if not cname.exists():
        cname = ROOT / "CNAME"
    if cname.exists():
        shutil.copy2(cname, OUT / "CNAME")
        print("  %-26s %s" % ("_site/CNAME", cname.read_text().strip()))
    else:
        print("  note: no CNAME found; the site will serve at *.github.io")

    check_app_links()

    print("built %s" % OUT.relative_to(ROOT))


if __name__ == "__main__":
    sys.exit(main())
