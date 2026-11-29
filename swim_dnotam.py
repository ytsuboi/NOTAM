#!/usr/bin/env python3
"""JCAB SWIM デジタルノータム取得クライアント

使い方:
    export SWIM_USER='your@example.com'
    export SWIM_PASS='your-password'
    python swim_dnotam.py PARA            # キーワード検索
    python swim_dnotam.py --fir RJJJ      # FIR で絞り込み
    python swim_dnotam.py --location RJTT # 空港で絞り込み
    python swim_dnotam.py PARA --json     # 生JSONを出力
"""

import argparse
import json
import os
import re
import sys

import requests

PORTAL = "https://web.swim.mlit.go.jp"
LOGIN_URL = "https://top.swim.mlit.go.jp/swim/api/login"
BROWSE_URL = f"{PORTAL}/f2dnrq/browse/FUV201"
SEARCH_URL = f"{PORTAL}/f2dnrq/web/FUV201/USV001"

# レスポンス各要素に混ざるラッパー由来のフィールド（常に null / 空）
NOISE = {"msgHeader", "ctrlInfo", "ctrlHeader", "xmlBody",
         "result", "msgList", "userId"}


def login(s: requests.Session, user: str, password: str) -> None:
    r = s.post(
        LOGIN_URL,
        json={"userId": user, "password": password},
        headers={"Origin": PORTAL, "Referer": f"{PORTAL}/"},
        timeout=30,
    )
    r.raise_for_status()
    body = r.json()
    if body.get("statusCode") != 0:
        raise RuntimeError(f"SWIM login failed: {body.get('message')}")
    if "MSMSI" not in s.cookies:
        raise RuntimeError("SWIM login: session cookie not set")
    # 検索画面を一度開いてアプリ側セッションを初期化（保険）
    s.get(BROWSE_URL, timeout=30)


def search(s: requests.Session, **cond) -> list[dict]:
    payload = {
        "msgHeader": {"jnlInfo": {"jnlRegistFlag": 0}, "tsusuInfo": {}},
        "ctrlInfo": {}, "ctrlHeader": {},
        "nof": "", "fir": "", "location": "", "notamCode": "",
        "series": "", "notamNr": "", "uuid": "",
        "scopeAerodrome": "0", "scopeEnroute": "0", "scopeWarning": "0",
        "lower": "", "upper": "",
        "keyword": "", "keywordAndOr": "0",   # "0"=AND
        "displayValidAll": 0,
        "validDatetimeFromDate": "", "validDatetimeFromTime": "",
        "validDatetimeToDate": "", "validDatetimeToTime": "",
        "numberOfDisplay": 0, "searchFlg": 0,
    }
    payload.update(cond)
    r = s.post(
        SEARCH_URL,
        json=payload,
        headers={"Origin": PORTAL, "Referer": BROWSE_URL,
                 "X-Requested-With": "XMLHttpRequest"},
        timeout=120,
    )
    r.raise_for_status()
    body = r.json()
    ret = body.get("ret") or {}
    if body.get("error") or ret.get("result") != "0":
        msgs = ret.get("msgList") or []
        if any(m.startswith("IFUV000M1001") for m in msgs):
            return []          # 検索結果なし
        raise RuntimeError(f"NOTAM search failed: {msgs}")
    return [{k: v for k, v in n.items() if k not in NOISE}
            for n in (ret.get("notamList") or [])]


def e_text(n: dict) -> str:
    """ICAO 全文（list）から E) 項を切り出す。

    SWIM の contents には E) 項の1行目しか入っていないため。
    切り出せないときは contents を返す。
    """
    full = n.get("list") or ""
    m = re.search(r"(?:^|\s)E\)(.*?)(\n[FG]\)|\Z)", full, re.S)
    if not m:
        return n.get("contents") or ""
    text = m.group(1).strip()
    if not m.group(2):            # E) が最後の項なら NOTAM 末尾の ")" を除く
        text = text.removesuffix(")").rstrip()
    return text


def fg_text(n: dict) -> str:
    """ICAO 全文から F) 下限 / G) 上限を "下限 - 上限" の形で返す。無ければ空文字。"""
    full = n.get("list") or ""
    e = re.search(r"(?:^|\s)E\)", full)
    rest = full[e.end():] if e else full
    # G) は行頭か、F) の後ろにあるものだけを拾う（E) 本文の "INT OF G)" 等を避ける）
    m = re.search(r"\nF\)(.*?)(?:\s+G\)(.*))?\Z", rest, re.S)
    if m:
        lower, upper = m.group(1), m.group(2) or ""
    else:
        m = re.search(r"\nG\)(.*)\Z", rest, re.S)
        lower, upper = "", m.group(1) if m else ""
    if m and not upper:           # F) が最後の項なら NOTAM 末尾の ")" は F) 側に付く
        lower = lower.strip().removesuffix(")")
    lower = lower.strip()
    upper = upper.strip().removesuffix(")").strip()
    if not (lower or upper):
        return ""
    return f"{lower or '?'} - {upper or '?'}"

def main() -> int:
    ap = argparse.ArgumentParser(description="SWIM デジタルノータム検索")
    ap.add_argument("keyword", nargs="?", default="", help="キーワード")
    ap.add_argument("--fir", default="", help="FIR (例: RJJJ)")
    ap.add_argument("--location", default="", help="ロケーション (例: RJTT)")
    ap.add_argument("--nof", default="")
    ap.add_argument("--or", dest="use_or", action="store_true",
                    help="キーワードをOR検索にする")
    ap.add_argument("--json", action="store_true", help="生JSONを出力")
    ap.add_argument("--full", action="store_true",
                    help="ICAO形式のNOTAM全文を表示")
    ap.add_argument("--xml", metavar="DIR",
                    help="AIXM XMLを指定ディレクトリに1件1ファイルで保存")
    ap.add_argument("--code", default="", help="ノータムコード（Qの後ろ4文字、例: RTCA）")
    args = ap.parse_args()

    user = os.environ.get("SWIM_USER")
    password = os.environ.get("SWIM_PASS")
    if not user or not password:
        print("環境変数 SWIM_USER / SWIM_PASS を設定してください", file=sys.stderr)
        return 1

    s = requests.Session()
    login(s, user, password)
    notams = search(
        s,
        keyword=args.keyword,
        keywordAndOr="1" if args.use_or else "0",
        fir=args.fir,
        location=args.location,
        nof=args.nof,
        notamCode=args.code,
    )

    if args.json:
        json.dump(notams, sys.stdout, ensure_ascii=False, indent=2)
        print()
    else:
        print(f"{len(notams)} 件")
        for n in notams:
            if args.full:
                print("-" * 70)
                print(n.get("list", "").rstrip())
            else:
                print(f"{n['location']} {n['number']:<9} {n['notamCode']} "
                      f"{n['startDate']} - {n['endDate']}")
                for line in e_text(n).splitlines():
                    print(f"    {line}")
                if alt := fg_text(n):
                    print(f"    {alt}")

    if args.xml:
        os.makedirs(args.xml, exist_ok=True)
        for n in notams:
            name = n["number"].replace("/", "_")
            path = os.path.join(args.xml, f"{n['location']}_{name}.xml")
            with open(path, "w", encoding="utf-8") as f:
                f.write(n["digitalNotam"])
        print(f"AIXM XML を {args.xml}/ に {len(notams)} 件保存しました",
              file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
