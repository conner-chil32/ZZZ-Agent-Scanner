"""Print download counts for every GitHub release.

Usage: python tools/download_stats.py [owner/repo]

Set GITHUB_TOKEN to include draft releases or to raise the API rate limit.
"""

import json
import os
import sys
import urllib.error
import urllib.request

DEFAULT_REPO = "conner-chil32/ZZZ-Agent-Scanner"


def fetch_releases(repo):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "download-stats",
    }
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    releases = []
    page = 1
    while True:
        url = f"https://api.github.com/repos/{repo}/releases?per_page=100&page={page}"
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request, timeout=15) as response:
            batch = json.load(response)
        releases.extend(batch)
        if len(batch) < 100:
            return releases
        page += 1


def main():
    repo = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_REPO
    try:
        releases = fetch_releases(repo)
    except urllib.error.HTTPError as error:
        sys.exit(f"GitHub returned {error.code} {error.reason} for {repo}")
    except OSError as error:
        sys.exit(f"Could not reach GitHub: {error}")

    if not releases:
        print(f"{repo} has no releases.")
        return

    names = [asset["name"] for release in releases for asset in release["assets"]]
    width = max([len(name) for name in names] + [20])

    total = 0
    for release in releases:
        count = sum(asset["download_count"] for asset in release["assets"])
        total += count
        date = (release["published_at"] or "draft")[:10]
        print(f"{release['tag_name']} ({date})")
        for asset in release["assets"]:
            print(f"  {asset['name']:<{width}} {asset['download_count']:>8,}")
        print(f"  {'Release total':<{width}} {count:>8,}\n")
    print(f"{'All releases':<{width + 2}} {total:>8,}")


if __name__ == "__main__":
    main()
