"""Build a static Pages ZIP using only the public report and aggregate data."""

import argparse
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
import zipfile

from .bundle import PAGES, PUBLIC_DATA
from .html_policy import verify
from .preflight import scan
from .run import ROOT


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.links = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if "src" in a or tag in {"iframe", "embed", "object", "base", "link"}:
            raise ValueError("Unexpected embedded resource")
        if "id" in a:
            if a["id"] in self.ids:
                raise ValueError("Duplicate HTML identifier")
            self.ids.add(a["id"])
        if "href" in a:
            self.links.append(a["href"])


def site(files):
    out = {key: files[key] for key in PUBLIC_DATA}
    out.update(
        {
            ".nojekyll": b"",
            "LICENSE.txt": files["LICENSE"],
            "NOTICE.txt": files["NOTICE"],
            "THIRD_PARTY_NOTICES.txt": files["THIRD_PARTY_NOTICES.md"],
        }
    )
    pages = {}
    for key in sorted(PAGES):
        name = key.split("/")[1]
        html = files[key].decode("utf8").replace('href="../results/', 'href="results/')
        if name != "licenses.html":
            verify(html)
        reader = Links()
        reader.feed(html)
        reader.close()
        pages[name] = reader
        out[name] = html.encode("utf8")
    for name, reader in pages.items():
        for url in reader.links:
            ref = urlsplit(url)
            if ref.scheme == "https":
                continue
            target = ref.path or name
            if (
                ref.scheme
                or ref.netloc
                or target not in out
                or (ref.fragment and (target not in pages or ref.fragment not in pages[target].ids))
            ):
                raise ValueError("Unresolved link in " + name)
    return out


def build(path):
    if path.resolve().is_relative_to(ROOT) or path.suffix != ".zip":
        raise ValueError("Choose a new ZIP outside this tree")
    entries = site(scan())
    with zipfile.ZipFile(path, "x") as z:
        for key, data in sorted(entries.items()):
            info = zipfile.ZipInfo(key, (2027, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(path) as z:
        if z.namelist() != sorted(entries) or any(z.read(k) != v for k, v in entries.items()):
            raise ValueError("Pages read-back mismatch")
    print(len(entries), "public site files verified. No deployment.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, required=True)
    build(ap.parse_args().out)
