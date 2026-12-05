#!/usr/bin/env python3
"""Generate the connected-work blocks and the hub section from tissue.json.

Usage:
  build.py check                     validate the map only
  build.py hub  <hub_readme>         rewrite the delimited hub section
  build.py repo <name> <readme>      rewrite the delimited block in one repo README
  build.py all  <root>               every non-frozen repo under <root>/<name>/README.md
Standard library only. Idempotent: running twice changes nothing.
"""
import json, re, sys, pathlib

HERE = pathlib.Path(__file__).resolve().parent
T = json.loads((HERE / "tissue.json").read_text(encoding="utf-8"))
OWNER = T["owner"]
START, END = "<!-- connected-work:start -->", "<!-- connected-work:end -->"
HSTART, HEND = "<!-- how-it-connects:start -->", "<!-- how-it-connects:end -->"
import os
FORBIDDEN = re.compile(os.environ.get("TISSUE_FORBIDDEN", "") + "|" + chr(0x2014), re.I) if os.environ.get("TISSUE_FORBIDDEN") else re.compile(chr(0x2014))


def url(name):
    return f"https://github.com/{OWNER}/{name}"


def link(name):
    return f"[{name}]({url(name)})"


def validate():
    errs = []
    repos, posts, career, clusters = T["repos"], T["posts"], T["career"], T["clusters"]
    for n, r in repos.items():
        if r["cluster"] not in clusters: errs.append(f"{n}: unknown cluster")
        for p in r["posts"]:
            if p not in posts: errs.append(f"{n}: unknown post {p}")
        for c in r["career"]:
            if c not in career: errs.append(f"{n}: unknown career {c}")
    for a, b, why in T["edges"]:
        for x in (a, b):
            if x not in repos: errs.append(f"edge {a}-{b}: unknown repo {x}")
    for n in T["frozen"] + T["proprietary"]:
        if n not in repos: errs.append(f"unknown frozen/proprietary {n}")
    blob = json.dumps(T, ensure_ascii=False)
    for m in FORBIDDEN.finditer(blob):
        errs.append(f"forbidden term in map: {m.group(0)!r}")
    return errs


def neighbours(name):
    out = []
    for a, b, why in T["edges"]:
        if a == name: out.append((b, why))
        elif b == name: out.append((a, why))
    return out


def repo_block(name):
    r = T["repos"][name]
    c = T["clusters"][r["cluster"]]
    L = [START, "## Connected work", "",
         f"Part of **{c['title']}** in the AndMaverick body of work. {c['line']}", ""]
    if r["posts"]:
        L.append("**Read:**")
        L.append("")
        for p in r["posts"]:
            po = T["posts"][p]
            L.append(f"- [{po['title']}]({po['url']})")
        L.append("")
    nb = neighbours(name)
    if nb:
        L.append("**Next to this:**")
        L.append("")
        for n, why in nb:
            L.append(f"- {link(n)}. {why}")
        L.append("")
    if r["career"]:
        titles = ", ".join(T["career"][c]["title"].lower() for c in r["career"])
        L.append(f"**The problem area behind it:** {titles}. Built independently, with no employer or client material.")
        L.append("")
    L.append(f"[The whole map]({T['hub_anchor']})")
    L.append(END)
    return "\n".join(L)


def hub_section():
    R, C = T["repos"], T["clusters"]
    L = [HSTART, "## How it connects", "",
         "The repositories, the essays and the career underneath them are one body of work. "
         "A cost problem leads to a trust problem, a trust problem leads to an engine, an engine leads to a border. "
         "Each repository links to its neighbours and to the essay that argues for it. This map is generated from "
         "[one file](connected/tissue.json).", "",
         "### By problem", "",
         "| Cluster | What it covers | Repositories |", "|---|---|---|"]
    for cid, c in C.items():
        names = [n for n, r in R.items() if r["cluster"] == cid]
        L.append(f"| **{c['title']}** | {c['line']} | " + ", ".join(link(n) for n in names) + " |")
    L += ["", "### Essay to code", "", "| Read | Run |", "|---|---|"]
    for pid, po in T["posts"].items():
        names = [n for n, r in R.items() if pid in r["posts"]]
        L.append(f"| [{po['title']}]({po['url']}) | " + ", ".join(link(n) for n in names) + " |")
    L += ["", "### Career to code", "",
          "The problem areas I have worked in, and the repositories that take the same problems on. "
          "The code is my own, written independently. None of it contains employer or client material.", "",
          "| Thread | Where | Repositories |", "|---|---|---|"]
    for kid, k in T["career"].items():
        names = [n for n, r in R.items() if kid in r["career"]]
        L.append(f"| **{k['title']}.** {k['line']} | {k['where']} | " + ", ".join(link(n) for n in names) + " |")
    L += ["", HEND]
    return "\n".join(L)


def inject(text, block, start, end, before_footer=False):
    if start in text:
        return re.sub(re.escape(start) + r".*?" + re.escape(end), lambda m: block, text, flags=re.S)
    text = text.rstrip("\n")
    if before_footer:
        paras = text.split("\n\n")
        if "calendly.com/andmaverick" in paras[-1]:
            return "\n\n".join(paras[:-1] + [block, paras[-1]]) + "\n"
    return text + "\n\n" + block + "\n"


def main(a):
    errs = validate()
    if errs:
        print("\n".join(errs)); return 1
    cmd = a[1] if len(a) > 1 else "check"
    if cmd == "check":
        print("ok", len(T["repos"]), "repos", len(T["edges"]), "edges"); return 0
    if cmd == "hub":
        p = pathlib.Path(a[2]); p.write_text(inject(p.read_text(encoding="utf-8"), hub_section(), HSTART, HEND), encoding="utf-8"); return 0
    if cmd == "repo":
        p = pathlib.Path(a[3]); p.write_text(inject(p.read_text(encoding="utf-8"), repo_block(a[2]), START, END, True), encoding="utf-8"); return 0
    if cmd == "all":
        for n in T["repos"]:
            if n in T["frozen"]: continue
            p = pathlib.Path(a[2]) / n / "README.md"
            p.write_text(inject(p.read_text(encoding="utf-8"), repo_block(n), START, END, True), encoding="utf-8")
        return 0
    print(__doc__); return 2

if __name__ == "__main__":
    sys.exit(main(sys.argv))
