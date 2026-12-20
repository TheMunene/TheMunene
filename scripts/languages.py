"""Recount the languages in my commits from the last 12 months into data/languages.json.

Needs GITHUB_TOKEN with read access to the repositories to count, private ones included.
Prints totals only: workflow logs are public, so no repository name may reach them.
"""
import base64
import collections
import concurrent.futures
import datetime as dt
import json
import os
import pathlib
import re
import subprocess
import sys
import tempfile
import urllib.request

DATA = pathlib.Path(__file__).resolve().parent.parent / "data/languages.json"
LOGIN = "TheMunene"
AUTHORS = ["munenejosphat17@gmail.com", "123958161+TheMunene"]
TOKEN = os.environ["GITHUB_TOKEN"]

LANGUAGES = {
    "TypeScript": "ts tsx mts", "JavaScript": "js jsx mjs cjs", "Python": "py", "PHP": "php", "Vue": "vue", "CSS": "css scss",
    "HTML": "html", "C": "c h", "Shell": "sh", "SQL": "sql", "Swift": "swift", "Dart": "dart", "Ruby": "rb",
}
BY_EXT = {e: name for name, exts in LANGUAGES.items() for e in exts.split()}
ICONS = {"TypeScript": "typescript", "JavaScript": "javascript", "PHP": "php", "Python": "python", "Vue": "vuedotjs", "CSS": "css3", "SQL": "database", "Shell": "gnubash", "HTML": "html5", "Dart": "dart"}
SKIP = re.compile(
    r"(^|/)(node_modules|vendor|dist|build|out|release|\.next|\.nuxt|\.output|wp-includes|wp-admin|venv|\.venv|site-packages|components/ui|__pycache__)/"
    r"|\.min\.|\.d\.ts$|generated|_ide_helper", re.I)


def ask(query):
    req = urllib.request.Request("https://api.github.com/graphql", json.dumps({"query": query}).encode(),
                                 {"Authorization": "bearer " + TOKEN, "User-Agent": "profile-readme"})
    return json.load(urllib.request.urlopen(req, timeout=60)).get("data") or {}


def repositories(since):
    """Repositories changed in the period that hold at least one of my commits."""
    me = ask(f'{{user(login:"{LOGIN}"){{id contributionsCollection{{commitContributionsByRepository(maxRepositories:100){{repository{{nameWithOwner}}}}}}}}}}')["user"]
    found = {c["repository"]["nameWithOwner"] for c in me["contributionsCollection"]["commitContributionsByRepository"]}
    recent, cursor = [], "null"
    roles = "[OWNER,COLLABORATOR,ORGANIZATION_MEMBER]"
    while True:
        page = ask(f"{{viewer{{repositories(first:100,after:{cursor},affiliations:{roles},ownerAffiliations:{roles}){{pageInfo{{hasNextPage endCursor}} nodes{{nameWithOwner pushedAt}}}}}}}}")["viewer"]["repositories"]
        recent += [n["nameWithOwner"] for n in page["nodes"] if (n["pushedAt"] or "") >= since]
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = json.dumps(page["pageInfo"]["endCursor"])

    def mine(batch):
        parts = []
        for i, name in enumerate(batch):
            owner, repo = name.split("/")
            parts.append(f'r{i}:repository(owner:"{owner}",name:"{repo}"){{defaultBranchRef{{target{{...on Commit{{history(author:{{id:"{me["id"]}"}},since:"{since}T00:00:00Z"){{totalCount}}}}}}}}}}')
        got = ask("{" + " ".join(parts) + "}")
        for i, name in enumerate(batch):
            ref = (got.get(f"r{i}") or {}).get("defaultBranchRef")
            if ref and ref["target"].get("history", {}).get("totalCount"):
                yield name

    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for names in pool.map(lambda b: list(mine(b)), [recent[i:i + 20] for i in range(0, len(recent), 20)]):
            found.update(names)
    return sorted(found)


def commits(args):
    """Clone history without file contents, then list the files each of my commits touched."""
    name, folder, since = args
    auth = base64.b64encode(f"x-access-token:{TOKEN}".encode()).decode()
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "http.https://github.com/.extraheader",
           "GIT_CONFIG_VALUE_0": f"AUTHORIZATION: basic {auth}"}
    if subprocess.run(["git", "clone", "-q", "--bare", "--filter=blob:none", f"https://github.com/{name}.git", folder], env=env, capture_output=True).returncode:
        return None
    log = subprocess.run(["git", "-C", folder, "log", "--all", "--no-merges", "--no-renames", "--name-only", "--format=@%H %aI", *(f"--author={a}" for a in AUTHORS)],
                         env=env, capture_output=True, text=True, errors="replace").stdout
    found, files = {}, None
    for line in log.splitlines():
        head = re.fullmatch(r"@([0-9a-f]{40}) (\S+)", line)
        if head:
            files = found.setdefault(head[1], []) if head[2][:10] >= since else None
        elif line and files is not None:
            files.append(line)
    return found


def main():
    today = dt.datetime.now(dt.timezone.utc).date()
    since = (today - dt.timedelta(days=365)).isoformat()
    with tempfile.TemporaryDirectory() as tmp, concurrent.futures.ThreadPoolExecutor(8) as pool:
        results = list(pool.map(commits, [(n, f"{tmp}/{i}.git", since) for i, n in enumerate(repositories(since))]))
    if not results or None in results:
        sys.exit(f"{results.count(None)} of {len(results)} repositories could not be read; keeping the last count.")
    merged = {sha: files for r in results for sha, files in r.items()}
    share = collections.Counter()
    for files in merged.values():
        langs = collections.Counter(BY_EXT[e] for f in files if not SKIP.search(f) and (e := f.rsplit(".", 1)[-1].lower()) in BY_EXT)
        for name, n in langs.items():
            share[name] += n / langs.total()
    total = sum(share.values())
    top = [[n, round(100 * v / total, 1), ICONS[n]] for n, v in share.most_common() if n in ICONS][:7]
    top.append(["Other", round(100 - sum(v for _, v, _ in top), 1), "code"])
    DATA.write_text(json.dumps({"period": f"12 months to {today.strftime('%-d %B %Y')}", "commits": round(total), "share": top}, indent=1) + "\n")
    print(f"Counted {round(total)} code commits.")


if __name__ == "__main__":
    main()
