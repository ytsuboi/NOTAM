#!/usr/bin/env python3
"""JCAB SWIM AIPファイルダウンロードサービス（S2002）クライアント

AIP の PDF や空域の KML などを、SWIM にログインしたうえで WebDAV 経由で取得する。

使い方:
    export SWIM_USER='your@example.com'
    export SWIM_PASS='your-password'
    python swim_aip.py ls                              # 最上位の一覧
    python swim_aip.py ls '1_AIP(PDF)/20261126'        # フォルダの中身
    python swim_aip.py get '1_AIP(PDF)/20261126/ENR_20261201.pdf' -o ./aip
    python swim_aip.py kml Civil_training              # 現行 AIRAC の KML の属性一覧
    python swim_aip.py kml Civil_training --grep CK21  # 名前などで絞り込み
"""

import argparse
import datetime
import os
import re
import sys
import time
from urllib.parse import quote, unquote, urlsplit
from xml.etree import ElementTree as ET

import requests

from swim_dnotam import login

SERVICE_ID = "S2002"
DETAILS_URL = f"https://web.swim.mlit.go.jp/service/api/services/{SERVICE_ID}/details"
KML_DIR = "3_AIP(Shapefile, KML)"
XHR = {"X-Requested-With": "XMLHttpRequest"}
DAV_NS = {"d": "DAV:"}


class AipShare:
    """S2002 の Nextcloud 公開共有を WebDAV で読む。"""

    def __init__(self, s: requests.Session):
        self.s = s
        r = s.get(DETAILS_URL, headers=XHR, timeout=30)
        r.raise_for_status()
        url = (r.json().get("datas") or {}).get("serviceUniqueInfo", {}).get("serviceUrl")
        if not url:
            raise RuntimeError("AIP サービスの URL を取得できません（ログインまたは利用登録を確認）")
        # 例: https://web.swim.mlit.go.jp/f2afds/AIP.php/s/<token>
        m = re.match(r"(https://[^/]+/[^/]+)/[^/]+\.php/s/([^/?#]+)", url)
        if not m:
            raise RuntimeError(f"想定外のサービス URL: {url}")
        self.base, self.token = m.groups()
        s.get(url, timeout=30)          # 共有ページを一度開いておく（保険）
        self.dav = f"{self.base}/public.php/webdav/"

    def _req(self, method: str, path: str, **kw) -> requests.Response:
        url = self.dav + quote(path.strip("/"))
        headers = {**XHR, **kw.pop("headers", {})}
        for i in range(4):              # ときどき 503 が返るので数回やり直す
            r = self.s.request(method, url, auth=(self.token, ""),
                               headers=headers, timeout=300, **kw)
            if r.status_code != 503:
                break
            time.sleep(2 * (i + 1))
        r.raise_for_status()
        return r

    def ls(self, path: str = "") -> list[dict]:
        r = self._req("PROPFIND", path + "/", headers={"Depth": "1"})
        items = []
        for resp in ET.fromstring(r.content).findall("d:response", DAV_NS):
            href = unquote(urlsplit(resp.findtext("d:href", "", DAV_NS)).path)
            rel = href.split("/public.php/webdav/", 1)[1]
            prop = resp.find("d:propstat/d:prop", DAV_NS)
            is_dir = prop.find("d:resourcetype/d:collection", DAV_NS) is not None
            size = prop.findtext("d:getcontentlength", None, DAV_NS)
            items.append({
                "path": rel.rstrip("/"),
                "dir": is_dir,
                "size": int(size) if size else None,
                "modified": prop.findtext("d:getlastmodified", "", DAV_NS),
            })
        base = path.strip("/")
        return [i for i in items if i["path"] != base]   # 自分自身を除く

    def get(self, path: str) -> bytes:
        return self._req("GET", path).content


def current_airac(share: AipShare, root: str) -> str:
    """root 直下の YYYYMMDD フォルダのうち、今日（UTC）時点で有効な最新のもの。"""
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d")
    dates = sorted(i["path"].rsplit("/", 1)[-1] for i in share.ls(root) if i["dir"])
    dates = [d for d in dates if re.fullmatch(r"\d{8}", d)]
    valid = [d for d in dates if d <= today]
    if not valid:
        raise RuntimeError(f"{root} に有効な AIRAC フォルダがありません: {dates}")
    return valid[-1]


def kml_placemarks(data: bytes) -> list[dict]:
    """KML の各 Placemark の description（属性表）を dict にする。"""
    text = data.decode("utf-8")
    rows = []
    for pm in re.findall(r"<Placemark.*?</Placemark>", text, re.S):
        m = re.search(r"<!\[CDATA\[(.*?)\]\]>", pm, re.S)
        if not m:
            continue
        cells = [re.sub(r"<.*?>", "", c).strip()
                 for c in re.findall(r"<td>(.*?)</td>", m.group(1), re.S)]
        if not cells:
            continue
        # 先頭セルが見出し、以降は 項目名, 値 の繰り返し
        rows.append(dict(zip(cells[1::2], cells[2::2])))
    return rows


def human(n) -> str:
    if n is None:
        return "<dir>"
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f}{unit}" if unit == "B" else f"{n:.1f}{unit}"
        n /= 1024


def cmd_ls(share: AipShare, args) -> int:
    for i in share.ls(args.path):
        name = i["path"] + ("/" if i["dir"] else "")
        print(f"{human(i['size']):>9}  {i['modified']:<29}  {name}")
    return 0


def cmd_get(share: AipShare, args) -> int:
    os.makedirs(args.out, exist_ok=True)
    for p in args.paths:
        dest = os.path.join(args.out, p.rstrip("/").rsplit("/", 1)[-1])
        data = share.get(p)
        with open(dest, "wb") as f:
            f.write(data)
        print(f"{dest} ({human(len(data))})", file=sys.stderr)
    return 0


def cmd_kml(share: AipShare, args) -> int:
    airac = args.airac or current_airac(share, KML_DIR)
    folder = f"{KML_DIR}/{airac}/KML_{airac}"
    files = [i["path"] for i in share.ls(folder)
             if i["path"].endswith(".kml") and args.name.lower() in i["path"].lower()]
    if not files:
        print(f"{folder} に '{args.name}' を含む KML がありません", file=sys.stderr)
        return 1
    if len(files) > 1:
        print("複数の KML が該当します。名前を絞ってください:", file=sys.stderr)
        for f in files:
            print("  " + f.rsplit("/", 1)[-1], file=sys.stderr)
        return 1
    path = files[0]
    data = share.get(path)
    print(f"# {path}", file=sys.stderr)
    if args.save:
        os.makedirs(args.save, exist_ok=True)
        dest = os.path.join(args.save, path.rsplit("/", 1)[-1])
        with open(dest, "wb") as f:
            f.write(data)
        print(f"# 保存: {dest}", file=sys.stderr)

    rows = kml_placemarks(data)
    if args.grep:
        pat = re.compile(args.grep, re.I)
        rows = [r for r in rows if any(pat.search(v) for v in r.values())]
    if not rows:
        print("0 件", file=sys.stderr)
        return 0
    cols = list(rows[0].keys())
    print("\t".join(cols))
    for r in rows:
        print("\t".join(r.get(c, "") for c in cols))
    print(f"# {len(rows)} 件", file=sys.stderr)
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="SWIM AIPファイルダウンロードサービス")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("ls", help="フォルダの一覧")
    p.add_argument("path", nargs="?", default="", help="フォルダのパス（省略時は最上位）")
    p.set_defaults(func=cmd_ls)

    p = sub.add_parser("get", help="ファイルをダウンロード")
    p.add_argument("paths", nargs="+", help="ファイルのパス")
    p.add_argument("-o", "--out", default=".", help="保存先ディレクトリ（既定: カレント）")
    p.set_defaults(func=cmd_get)

    p = sub.add_parser("kml", help="空域 KML の属性を TSV で表示")
    p.add_argument("name", help="KML ファイル名の一部（例: Civil_training）")
    p.add_argument("--grep", help="いずれかの属性値に一致する行だけ表示（正規表現）")
    p.add_argument("--airac", help="AIRAC 日付 YYYYMMDD（省略時は現行）")
    p.add_argument("--save", metavar="DIR", help="KML ファイルを DIR にも保存")
    p.set_defaults(func=cmd_kml)

    args = ap.parse_args()

    user = os.environ.get("SWIM_USER")
    password = os.environ.get("SWIM_PASS")
    if not user or not password:
        print("環境変数 SWIM_USER / SWIM_PASS を設定してください", file=sys.stderr)
        return 1

    s = requests.Session()
    login(s, user, password)
    return args.func(AipShare(s), args)


if __name__ == "__main__":
    sys.exit(main())
