"""Pin the one embedded script in each standalone report after final rendering."""

import base64
from hashlib import sha256
import re


def protect(page: str) -> str:
    if page.lower().count("<script") != 1 or page.lower().count("</script>") != 1:
        raise ValueError("Expected one inline script")
    prefix, sep, tail = page.partition("<script>")
    if not sep or 'http-equiv="Content-Security-Policy"' not in prefix:
        raise ValueError("Missing policy or unexpected script tag")
    script = tail.split("</script>", 1)[0].replace("\r\n", "\n").replace("\r", "\n")
    digest = base64.b64encode(sha256(script.encode("utf8")).digest()).decode("ascii")
    prefix, count = re.subn(
        r"script-src '(?:none|unsafe-inline|sha256-[A-Za-z0-9+/=]+)'",
        f"script-src 'sha256-{digest}'",
        prefix,
    )
    if count != 1:
        raise ValueError("Missing or repeated script policy")
    if 'name="referrer"' not in prefix:
        prefix = prefix.replace("<head>", '<head>\n<meta name="referrer" content="no-referrer">', 1)
    if "connect-src " not in prefix:
        prefix = prefix.replace("default-src 'none';", "default-src 'none'; connect-src 'none';", 1)
    return prefix + sep + tail


def verify(page: str) -> None:
    if protect(page) != page or "connect-src 'none'" not in page:
        raise ValueError("Stale script hash or incomplete offline policy")
