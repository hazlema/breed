"""Show GitHub release counts without downloading the assets being counted."""
import json
from urllib.request import urlopen

print("Release       Published      Checks   Linux   Windows")
page = 1
while True:
    with urlopen(f"https://api.github.com/repos/hazlema/moongen/releases?per_page=100&page={page}", timeout=10) as res:
        releases = json.load(res)
    for release in releases:
        if release["draft"] or release["prerelease"]:
            continue
        tag = release["tag_name"]
        prefix = f"MoonGen-{tag}-"
        counts = {a["name"]: a["download_count"] for a in release["assets"]}
        checks = counts.get("moongen-version.json", "-")
        linux = counts.get(prefix + "linux-x64.tar.xz", 0)
        windows = counts.get(prefix + "windows-x64.zip", 0)
        print(f"{tag:13} {release['published_at'][:10]}  {checks:9} {linux:7} {windows:9}")
    if len(releases) < 100:
        break
    page += 1
print("Counts include repeat downloads and bots. Checks count version files, not people.")
