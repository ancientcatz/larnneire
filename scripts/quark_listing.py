"""List public Quark share metadata. No cookies, account operations or file transfer."""
import json
import re
import sys
from urllib.parse import urlencode
from urllib.request import Request, urlopen

BASE = "https://drive-pc.quark.cn/1/clouddrive/share/sharepage/"


def request(method, query, body=None):
    url = BASE + method + "?" + urlencode({"pr": "ucpro", "fr": "pc", **query})
    req = Request(url, data=None if body is None else json.dumps(body).encode(),
                  headers={"Referer": "https://pan.quark.cn/", "Content-Type": "application/json"})
    with urlopen(req, timeout=30) as response:
        result = json.load(response)
    if result.get("code") != 0:
        raise ValueError("share unavailable")
    return result["data"]


def listing(share):
    token = request("token", {}, {"pwd_id": share, "passcode": ""})["stoken"]
    folders = [("0", [])]
    seen = set()
    while folders:
        folder, path = folders.pop()
        for page in range(1, 101):
            entries = request("detail", {"pwd_id": share, "pdir_fid": folder,
                                         "_page": page, "_size": 50, "stoken": token})["list"]
            for entry in entries:
                if entry["fid"] in seen or len(seen) >= 10000:
                    raise ValueError("unexpected pagination or share size")
                seen.add(entry["fid"])
                name = path + [entry["file_name"]]
                if entry["dir"]:
                    folders.append((entry["fid"], name))
                else:
                    yield {"path": name, "bytes": entry["size"]}
            if len(entries) < 50:
                break
        else:
            raise ValueError("pagination limit")


if __name__ == "__main__":
    if len(sys.argv) != 2 or not re.fullmatch("[a-zA-Z0-9]+", sys.argv[1]):
        sys.exit("usage: python3 scripts/quark_listing.py PUBLIC_SHARE_ID")
    try:
        print(json.dumps(list(listing(sys.argv[1])), ensure_ascii=False))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit(f"Anonymous listing unavailable ({type(exc).__name__})")
