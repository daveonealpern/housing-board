#!/usr/bin/env python3
"""Create the weekly market post as a DRAFT on the Colton Lee Communities Wix blog.

Reads website/posts/<date>.json (written by weekly_post.py), turns its blocks into
Wix rich content (Ricos), and calls Create Draft Post. Drafts are never published
here: David reviews and publishes each one in the Wix dashboard.

Skips a post that already has "wix_draft_id", so re-runs never make duplicates.

Environment:
  WIX_API_KEY    API key from the Wix API Keys Manager (GitHub secret), with
                 Wix Blog permission and access to the Colton Lee site.
  WIX_SITE_ID    Colton Lee Communities site (default below).
  WIX_MEMBER_ID  Author (default: the site owner's member, David Alpern).

Usage: python3 tools/website/publish_wix.py website/posts/2026-12-07.json [--dry-run]
"""
import json, os, re, sys, urllib.error, urllib.request

SITE_ID = os.environ.get("WIX_SITE_ID", "e97ba506-1a77-447b-ac61-f311bfa3f023").strip()
MEMBER_ID = os.environ.get("WIX_MEMBER_ID", "9eaa7a51-2738-4220-8be1-920a4c639432").strip()
API = "https://www.wixapis.com/blog/v3/draft-posts"
HEAD_BG, HEAD_FG = "#3D4F58", "#FAF8F5"      # CLC slate dark header row, warm white text

def text(t, deco=None):
    return {"type": "TEXT", "textData": {"text": t, "decorations": deco or []}}

def link(url):
    return {"type": "LINK", "linkData": {"link": {"url": url, "target": "BLANK"}}}

def runs(t, sources=None):
    """Plain text with [n] citation markers; markers link to the numbered source."""
    out, pos = [], 0
    for m in re.finditer(r"\[(\d+)\]", t):
        if m.start() > pos: out.append(text(t[pos:m.start()]))
        n = int(m.group(1)); url = (sources or {}).get(n)
        out.append(text(f"[{n}]", [link(url)] if url else []))
        pos = m.end()
    if pos < len(t): out.append(text(t[pos:]))
    return out or [text("")]

def para(nodes):
    return {"type": "PARAGRAPH", "nodes": nodes, "paragraphData": {"textStyle": {"textAlignment": "AUTO"}}}

SPACER = {"type": "PARAGRAPH"}

def heading(t, level):
    return {"type": "HEADING", "nodes": [text(t)], "headingData": {"level": level, "textStyle": {"textAlignment": "AUTO"}}}

def cell(t, head=False):
    style = {"verticalAlignment": "MIDDLE"}
    deco = []
    if head:
        style["backgroundColor"] = HEAD_BG
        deco = [{"type": "BOLD", "fontWeightValue": 700}, {"type": "COLOR", "colorData": {"foreground": HEAD_FG}}]
    return {"type": "TABLE_CELL", "tableCellData": {"cellStyle": style, "borderColors": {}},
            "nodes": [{"type": "PARAGRAPH", "nodes": [text(t or " ", deco)]}]}

def table(b):
    rows = [b["head"]] + b["rows"]
    n = len(b["head"])
    first = 40 if n >= 3 else 60
    ratio = [first] + [round((100 - first) / (n - 1))] * (n - 1)
    return {"type": "TABLE",
            "nodes": [{"type": "TABLE_ROW", "nodes": [cell(c, i == 0) for c in r]} for i, r in enumerate(rows)],
            "tableData": {"dimensions": {"colsWidthRatio": ratio, "colsMinWidth": [110] + [80] * (n - 1),
                                         "rowsHeight": [40] * len(rows)}}}

def to_ricos(post):
    # citation number -> source URL, from the Sources list (numbered in order)
    srcs = {}
    for b in post["blocks"]:
        if b["t"] == "ol":
            srcs = {i: it.get("url") for i, it in enumerate(b["items"], 1) if it.get("url")}
    nodes = []
    for b in post["blocks"]:
        t = b["t"]
        if t == "h2":
            nodes += [SPACER, heading(b["text"], 2), SPACER]
        elif t == "h3":
            nodes += [heading(b["text"], 3)]
        elif t == "p":
            if b.get("small"):
                nodes += [SPACER, para([text(b["text"], [{"type": "ITALIC", "italicData": True}])])]
            else:
                nodes += [para(runs(b["text"], srcs)), SPACER]
        elif t == "ul":
            nodes += [{"type": "BULLETED_LIST", "bulletedListData": {"indentation": 0},
                       "nodes": [{"type": "LIST_ITEM", "nodes": [para([text(i)])]} for i in b["items"]]}, SPACER]
        elif t == "ol":
            nodes += [{"type": "ORDERED_LIST", "orderedListData": {"indentation": 0},
                       "nodes": [{"type": "LIST_ITEM", "nodes": [para([text(i["text"], [link(i["url"])] if i.get("url") else [])])]}
                                 for i in b["items"]]}, SPACER]
        elif t == "table":
            nodes += [para([text(b["caption"], [{"type": "BOLD", "fontWeightValue": 700}])]), table(b), SPACER]
    while nodes and nodes[-1] is SPACER: nodes.pop()
    return {"nodes": nodes}

def audit(doc):
    """Ricos self-audit: TEXT only inside PARAGRAPH or HEADING, no newlines in text."""
    bad = []
    def walk(n, parent):
        if n.get("type") == "TEXT":
            if parent not in ("PARAGRAPH", "HEADING"): bad.append("TEXT under " + str(parent))
            if "\n" in n["textData"]["text"]: bad.append("newline in text")
        for c in n.get("nodes", []): walk(c, n.get("type"))
    for n in doc["nodes"]: walk(n, "ROOT")
    return bad

def create_draft(post):
    key = os.environ.get("WIX_API_KEY", "").strip()
    if not key: sys.exit("WIX_API_KEY is not set")
    rc = to_ricos(post)
    problems = audit(rc)
    if problems: sys.exit("Ricos audit failed: " + "; ".join(sorted(set(problems))))
    body = {"draftPost": {
        "title": post["title"][:200],
        "memberId": MEMBER_ID,
        "excerpt": post["excerpt"][:500],
        "seoSlug": post["slug"],
        "seoData": {"tags": [{"type": "title", "children": post["seo_title"]},
                             {"type": "meta", "props": {"name": "description", "content": post["seo_description"]}}]},
        "richContent": rc}}
    req = urllib.request.Request(API, data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": key, "wix-site-id": SITE_ID, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.load(r)["draftPost"]
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:800]
        sys.exit(f"Wix answered {e.code}: {detail}")

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args: sys.exit(__doc__)
    path = args[0]; post = json.load(open(path))
    if "--dry-run" in sys.argv:
        rc = to_ricos(post); print(json.dumps({"nodes": len(rc["nodes"]), "audit": audit(rc)})); return
    if post.get("wix_draft_id"):
        print(f"already a draft on Wix ({post['wix_draft_id']}); nothing to do"); return
    d = create_draft(post)
    post["wix_draft_id"] = d.get("id")
    post["wix_draft_url"] = (d.get("url") or {}).get("base", "") + (d.get("url") or {}).get("path", "") if isinstance(d.get("url"), dict) else d.get("url")
    open(path, "w").write(json.dumps(post, indent=1))
    print(f"draft created on Wix: {post['title']} ({post['wix_draft_id']})")

if __name__ == "__main__":
    main()
