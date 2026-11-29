#!/usr/bin/env python3
"""FAA TFR (Temporary Flight Restriction) 取得クライアント

tfr.faa.gov の公開エンドポイントを使う。認証不要。

使い方:
    python faa_tfr.py                      # 全米の TFR 一覧
    python faa_tfr.py --facility ZUA       # Guam CERAP 管内
    python faa_tfr.py --state GU --full    # NOTAM 本文も表示
    python faa_tfr.py --facility ZUA --kml ./tfr.kml   # 形状を KML に保存
    python faa_tfr.py --json               # 生JSON

注意: 2026-04-18 の USNS→NMS 移行以降、一部の TFR（Special Security
Instructions など）がこのサイトに載っていないことがある（FAA の告知）。
"""

import argparse
import json
import sys

import requests

API = "https://tfr.faa.gov/tfrapi/"
WFS = ("https://tfr.faa.gov/geoserver/TFR/ows?service=WFS&version=1.1.0"
       "&request=GetFeature&typeName=TFR:V_TFR_LOC&maxFeatures=1000"
       "&outputFormat=application/json&srsname=EPSG:4326")
HEADERS = {"User-Agent": "faa_tfr.py/0.1 (personal flight planning)"}


def get_json(url: str):
    r = requests.get(url, headers=HEADERS, timeout=60)
    r.raise_for_status()
    return r.json()


def tfr_list() -> list[dict]:
    """有効・予定の TFR 一覧（形状なしのものも含める）"""
    items = get_json(API + "getTfrList")
    try:
        extra = get_json(API + "noShapeTfrList")
        seen = {x["notam_id"] for x in items}
        items += [x for x in extra if x.get("notam_id") not in seen]
    except requests.RequestException:
        pass
    return items


def notam_text(notam_id: str) -> str:
    data = get_json(API + "getNotamText?notamId=" + notam_id)
    return "\n".join(d.get("text", "") for d in data)


def shapes() -> dict[str, list]:
    """notam_id -> [GeoJSON geometry, ...]"""
    out: dict[str, list] = {}
    for f in get_json(WFS)["features"]:
        key = f["properties"].get("NOTAM_KEY", "")     # 例: 6/4143-1-FDC-F
        nid = key.split("-")[0]
        out.setdefault(nid, []).append(f["geometry"])
    return out


def write_kml(path: str, items: list[dict], shp: dict[str, list]) -> int:
    def ring(coords):
        return " ".join(f"{lon},{lat},0" for lon, lat in coords)

    n = 0
    parts = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>',
             '<name>FAA TFR</name>',
             '<Style id="tfr"><LineStyle><color>ff0000ff</color><width>2</width>'
             '</LineStyle><PolyStyle><color>400000ff</color></PolyStyle></Style>']
    for it in items:
        for g in shp.get(it["notam_id"], []):
            polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
            for poly in polys:
                parts.append(
                    f'<Placemark><name>{it["notam_id"]} {it["type"]}</name>'
                    f'<description>{it["description"]}</description>'
                    '<styleUrl>#tfr</styleUrl><Polygon><outerBoundaryIs><LinearRing>'
                    f'<coordinates>{ring(poly[0])}</coordinates>'
                    '</LinearRing></outerBoundaryIs></Polygon></Placemark>')
                n += 1
    parts.append("</Document></kml>")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(parts))
    return n


def main() -> int:
    ap = argparse.ArgumentParser(description="FAA TFR 一覧取得")
    ap.add_argument("--facility", help="ARTCC/CERAP (例: ZUA, ZBW)")
    ap.add_argument("--state", help="州コード (例: GU, MA)")
    ap.add_argument("--type", help="種別で部分一致 (例: SECURITY)")
    ap.add_argument("--full", action="store_true", help="NOTAM 本文を表示")
    ap.add_argument("--json", action="store_true", help="生JSONを出力")
    ap.add_argument("--kml", metavar="FILE", help="形状を KML で保存")
    args = ap.parse_args()

    items = tfr_list()
    if args.facility:
        items = [x for x in items if x.get("facility") == args.facility.upper()]
    if args.state:
        items = [x for x in items if x.get("state") == args.state.upper()]
    if args.type:
        items = [x for x in items if args.type.upper() in x.get("type", "").upper()]

    if args.json:
        json.dump(items, sys.stdout, ensure_ascii=False, indent=2)
        print()
    else:
        print(f"{len(items)} 件")
        for it in items:
            print(f"{it['notam_id']:<8} {it['facility']:<4} {it['state']:<3} "
                  f"{it['type']:<22} {it['description']}")
            if args.full:
                print("-" * 70)
                print(notam_text(it["notam_id"]).strip())
                print("-" * 70)

    if args.kml:
        n = write_kml(args.kml, items, shapes())
        print(f"{n} ポリゴンを {args.kml} に保存しました", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

