#!/usr/bin/env python3
"""
Write the image for a Google Business Profile post.

Reads blog/<slug>.html, asks the model for a short headline and three short
points taken from the article, and fills .github/post-images/_template.html.
The result, .github/post-images/<slug>.html, is turned into
assets/posts/<slug>.jpg by render_post_image.js.

Usage: python .github/scripts/gbp_image.py <slug>
"""

import html
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT / ".github" / "post-images" / "_template.html"
MODEL = os.environ.get("GBP_IMAGE_MODEL", os.environ.get("FACTCHECK_MODEL", "claude-sonnet-4-6"))

# What fits the 1200x900 layout at its type sizes.
LIMITS = {"eyebrow": 30, "headline": 36, "point": 56}  # the model is asked for less, to leave room
ASK = {"point": 46}

SYSTEM = f"""You write the text for a small branded image that goes with a Texas personal injury law firm's
Google Business Profile post about one of its blog articles. Lawyer advertising rules apply.

Return ONLY a JSON object:
{{"eyebrow": "...", "headline": "...", "emphasis": "...", "points": ["...", "...", "..."]}}

- eyebrow: the topic in 2 to 4 words, at most {LIMITS['eyebrow']} characters. Example: "Texas injury deadlines".
- headline + emphasis: one short sentence split in two. "emphasis" is its last 2 to 4 words, shown in gold italics,
  and ends with a period. Together at most {LIMITS['headline']} characters including the space between them.
  Example: headline "The clock is", emphasis "already running."
- points: exactly three, each 5 to 8 words and at most {ASK['point']} characters, no ending period.

Rules:
- Every statement must be something the article itself says. Add no facts, numbers, laws or deadlines of your own.
- No promises or predictions of results, no dollar amounts, no "best", "guaranteed", "win" or comparisons to other firms.
- Hedge the way the article does ("can", "may", "often") instead of stating absolutes.
- Plain words. No emoji, no hashtags, no quotation marks around the whole line, no firm name or phone number."""


def article_text(slug):
    doc = (ROOT / "blog" / f"{slug}.html").read_text(encoding="utf-8")
    start = doc.find("<h1")
    end = doc.find("<footer", start)
    body = re.sub(r"<(script|style)[\s\S]*?</\1>", " ", doc[start:end if end > 0 else None])
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", body)).split())[:14000]


def problems(data):
    found = []
    eyebrow, headline, emphasis = (str(data.get(k, "")).strip() for k in ("eyebrow", "headline", "emphasis"))
    points = [str(p).strip() for p in (data.get("points") or [])]
    if not eyebrow or len(eyebrow) > LIMITS["eyebrow"]:
        found.append(f"eyebrow must be 1 to {LIMITS['eyebrow']} characters")
    if not headline or not emphasis or len(headline) + 1 + len(emphasis) > LIMITS["headline"]:
        found.append(f"headline plus emphasis must be at most {LIMITS['headline']} characters")
    if len(points) != 3 or any(not p or len(p) > LIMITS["point"] for p in points):
        found.append(f"there must be exactly three points of at most {ASK['point']} characters each "
                     f"(yours were {', '.join(str(len(p)) for p in points) or 'missing'}); use fewer words")
    if re.search(r"\$\s?\d|guarantee|\bbest\b|\bwin\b|\bwins\b", " ".join([eyebrow, headline, emphasis] + points), re.I):
        found.append("no dollar amounts, guarantees, 'best' or 'win'")
    return found


def ask(slug):
    from anthropic import Anthropic

    client = Anthropic()
    messages = [{"role": "user", "content": "Article:\n" + article_text(slug)}]
    for _ in range(4):
        reply = client.messages.create(model=MODEL, max_tokens=600, system=SYSTEM, messages=messages)
        text = "".join(b.text for b in reply.content if getattr(b, "type", "") == "text")
        try:
            data = json.loads(text[text.find("{"): text.rfind("}") + 1])
        except ValueError:
            data = {}
        bad = problems(data)
        if not bad:
            return data
        print(f"[gbp-image] attempt rejected ({'; '.join(bad)}): {text[:500]!r}")
        messages += [{"role": "assistant", "content": text},
                     {"role": "user", "content": "Fix these and return the JSON again: " + "; ".join(bad)}]
    sys.exit("[gbp-image] The model did not return text that fits the image: " + "; ".join(bad))


def main():
    if len(sys.argv) != 2 or not re.fullmatch(r"[a-z0-9][a-z0-9-]*", sys.argv[1]):
        sys.exit(__doc__)
    slug = sys.argv[1]
    data = ask(slug)
    esc = lambda s: html.escape(str(s).strip(), quote=False)  # noqa: E731
    page = TEMPLATE.read_text(encoding="utf-8")
    for key, value in {
        "EYEBROW": data["eyebrow"], "HEADLINE": data["headline"], "EMPHASIS": data["emphasis"],
        "POINT1": data["points"][0], "POINT2": data["points"][1], "POINT3": data["points"][2],
    }.items():
        page = page.replace("{{" + key + "}}", esc(value))
    out = TEMPLATE.with_name(f"{slug}.html")
    out.write_text(page, encoding="utf-8")
    print(f"[gbp-image] {json.dumps(data, ensure_ascii=False)}")
    print(f"[gbp-image] wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
