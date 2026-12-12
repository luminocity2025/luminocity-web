#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Static-site builder for luminocity-web.

Everything under src/ is a source of truth that is never hand-edited:

    src/prototype.html            the LuminoCity prototype, exported verbatim
                                  from Claude as a self-contained bundle
    src/legal/*.docx              the legal text, exported verbatim from Word
    src/static/                   hand-written CSS and assets
    src/CNAME                     optional; custom domain for GitHub Pages

The build writes _site/, which is what GitHub Pages serves:

    _site/index.html              prototype + an injected legal footer
    _site/terms/index.html        rendered from the .docx
    _site/privacy/index.html      rendered from the .docx
    _site/legal.css               copied from src/static/

Why a build step at all: both the prototype bundle and the legal text are
*generated* artifacts. Editing them by hand means the edit is lost the next
time either one is re-exported. So the footer link is injected at build time
and the legal pages are rendered from the Word document on every build.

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

# The two documents live in one .docx, split at its Title paragraphs, in order.
LEGAL_PAGES = [
    {"slug": "terms", "tab": "Terms", "heading": "Terms of Service"},
    {"slug": "privacy", "tab": "Privacy", "heading": "Privacy Policy"},
]

ORG = "LuminoCity Galactic, Inc."


# ──────────────────────────────────────────────────────────────────────
# .docx reading
# ──────────────────────────────────────────────────────────────────────

def paragraph_runs(para):
    """[[text, bold], ...] for one paragraph, merging runs of equal weight."""
    out: list[list] = []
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
        xml = zf.read("word/document.xml")
    body = ET.fromstring(xml).find(W + "body")

    docs: list[dict] = []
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
# legal pages
# ──────────────────────────────────────────────────────────────────────

def anchor_for(heading):
    numbered = re.match(r"(\d+)\.", heading)
    if numbered:
        return "section-%s" % numbered.group(1)
    return re.sub(r"[^a-z0-9]+", "-", heading.lower()).strip("-")


def render_legal(doc, meta, other):
    toc = "\n".join(
        '        <li><a href="#%s">%s</a></li>' % (anchor_for(h), html.escape(h))
        for kind, h in doc["blocks"] if kind == "h"
    )

    body = []
    for kind, value in doc["blocks"]:
        if kind == "h":
            numbered = re.match(r"(\d+)\.\s*(.*)", value)
            if numbered:
                body.append(
                    '      <h2 id="%s"><span class="num">%s</span>%s</h2>'
                    % (anchor_for(value), numbered.group(1), html.escape(numbered.group(2)))
                )
            else:
                body.append(
                    '      <h2 id="%s">%s</h2>' % (anchor_for(value), html.escape(value))
                )
        else:
            # A paragraph opening in bold is a run-in subhead in the source.
            klass = ' class="runin"' if value.startswith("<strong>") else ""
            body.append("      <p%s>%s</p>" % (klass, value))

    def tab(page):
        current = page["slug"] == meta["slug"]
        return '    <a href="../%s/"%s>%s</a>' % (
            page["slug"],
            ' class="cur" aria-current="page"' if current else "",
            html.escape(page["tab"]),
        )

    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{heading} — LuminoCity</title>
<meta name="description" content="The {heading} for the LuminoCity app, from {org}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Figtree:wght@400;500;600;700&display=swap">
<link rel="stylesheet" href="../legal.css">
</head>
<body>
<a class="skip" href="#doc">Skip to content</a>

<header class="top">
  <a class="brand" href="../">
    <span class="mark" aria-hidden="true"></span>
    <span>LuminoCity</span>
  </a>
  <nav class="tabs" aria-label="Legal documents">
{tabs}
  </nav>
</header>

<main id="doc">
  <div class="masthead">
    <p class="eyebrow">Legal</p>
    <h1>{heading}</h1>
    <p class="updated">{updated}</p>
  </div>

  <div class="layout">
    <aside class="toc" aria-label="On this page">
      <p class="toc-title">On this page</p>
      <ol>
{toc}
      </ol>
    </aside>

    <article class="prose">
{body}
    </article>
  </div>
</main>

<footer class="foot">
  <p>{org}</p>
  <p><a href="../{other_slug}/">{other_heading}</a> · <a href="../">Back to LuminoCity</a></p>
</footer>
</body>
</html>
""".format(
        heading=html.escape(meta["heading"]),
        updated=html.escape(doc["updated"]),
        tabs="\n".join(tab(p) for p in LEGAL_PAGES),
        toc=toc,
        body="\n".join(body),
        other_slug=other["slug"],
        other_heading=html.escape(other["heading"]),
        org=html.escape(ORG),
    )


# ──────────────────────────────────────────────────────────────────────
# prototype: inject the legal footer
# ──────────────────────────────────────────────────────────────────────

# Relative, not root-relative, so the site works both at a domain root and
# under a /<repo>/ project-pages path.
FOOTER = """
<style>
.lc-legal-bar{position:fixed;left:0;right:0;bottom:0;z-index:2147483000;display:flex;\
justify-content:center;align-items:center;gap:10px;height:30px;padding:0 16px;\
font:500 11px/1 'Figtree',system-ui,sans-serif;letter-spacing:.02em;\
color:rgba(237,233,226,.34);background:linear-gradient(to top,rgba(10,9,13,.92),rgba(10,9,13,0));\
pointer-events:none}
.lc-legal-bar a{pointer-events:auto;color:inherit;text-decoration:none;padding:4px 2px}
.lc-legal-bar a:hover,.lc-legal-bar a:focus-visible{color:#FFC93C;text-decoration:underline;\
text-underline-offset:2px}
.lc-legal-bar span{opacity:.5}
@media (max-width:560px){.lc-legal-bar{font-size:10px;height:26px}}
@media print{.lc-legal-bar{display:none}}
</style>
<footer class="lc-legal-bar">
<a href="terms/">Terms of Service</a><span aria-hidden="true">·</span>\
<a href="privacy/">Privacy Policy</a>
</footer>
"""

TEMPLATE_OPEN = '<script type="__bundler/template">'


def inject_legal_footer(bundle):
    """Add the footer to the bundle's inner document, at build time.

    The bundle ships the real page as a JSON string in a
    `__bundler/template` script tag and swaps it in with
    `document.documentElement.replaceWith(...)`, so markup added to the
    outer wrapper is discarded when the app mounts. The footer therefore
    goes into the template itself.
    """
    start = bundle.index(TEMPLATE_OPEN) + len(TEMPLATE_OPEN)
    end = bundle.index("</script>", start)

    template = json.loads(bundle[start:end])
    marker = "</body></html>"
    if template.count(marker) != 1:
        raise SystemExit(
            "build: expected exactly one %r in the bundle template, found %d"
            % (marker, template.count(marker))
        )
    template = template.replace(marker, FOOTER + marker)

    # `<\/` keeps a literal `</script>` in the payload from closing the
    # script tag early; it is valid JSON and parses back to `</`.
    encoded = json.dumps(template, ensure_ascii=False).replace("</", "<\\/")
    return bundle[:start] + encoded + bundle[end:]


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

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)

    for i, meta in enumerate(LEGAL_PAGES):
        page = OUT / meta["slug"] / "index.html"
        page.parent.mkdir(parents=True, exist_ok=True)
        page.write_text(render_legal(docs[i], meta, LEGAL_PAGES[1 - i]), encoding="utf-8")
        print("  %-24s %s" % (page.relative_to(ROOT), docs[i]["updated"]))

    bundle = (SRC / "prototype.html").read_text(encoding="utf-8")
    (OUT / "index.html").write_text(inject_legal_footer(bundle), encoding="utf-8")
    print("  %-24s prototype + legal footer" % "_site/index.html")

    for asset in sorted((SRC / "static").iterdir()):
        if asset.is_file():
            shutil.copy2(asset, OUT / asset.name)
            print("  %-24s copied" % ("_site/" + asset.name))

    # Pages serves the output as-is; no Jekyll pass over the bundle.
    (OUT / ".nojekyll").write_text("", encoding="utf-8")

    cname = SRC / "CNAME"
    if cname.exists():
        shutil.copy2(cname, OUT / "CNAME")
        print("  %-24s %s" % ("_site/CNAME", cname.read_text().strip()))

    print("built %s" % OUT.relative_to(ROOT))


if __name__ == "__main__":
    sys.exit(main())
