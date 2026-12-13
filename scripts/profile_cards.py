"""Refresh public profile cards using Spotify OAuth and public LeetCode counts."""
import argparse
from datetime import datetime, timezone
from html import escape
import json
import os
from pathlib import Path
import re
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets/workshop"
CLIENT = "1abe9e674345467cb2d2c6fb569012f8"
NS = "{http://www.w3.org/2000/svg}"


def request(url, data=None, headers=None):
    req = Request(url, data, {"User-Agent":"SaamarthS-profile", **(headers or {})})
    with urlopen(req, timeout=20) as response:
        content = response.read()
    return json.loads(content) if content else {}


def write(name, width, height, title, body, metadata=None):
    meta = "" if metadata is None else "<metadata>"+escape(json.dumps(metadata))+"</metadata>"
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
           f'<title>{escape(title)}</title>{meta}<style>text{{font-family:Arial,sans-serif}}.mono{{font-family:Consolas,monospace}}</style>'
           f'<rect width="100%" height="100%" fill="#151514" stroke="#424240"/>{body}</svg>\n')
    dest = ASSETS / (name+".svg")
    dest.write_bytes(svg.encode())


def label(x,y,value,size,color="#f2f2f0",mono=False,bold=False):
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" class="{"mono" if mono else ""}" '
            f'font-weight="{700 if bold else 400}">{escape(str(value))}</text>')


def shorten(value, limit):
    return value if len(value)<=limit else value[:limit-1].rstrip()+"…"


def spotify_card(track, playing):
    title = track.get("name","Listening on Spotify")
    artists = track.get("artists","")
    for name,width in [("spotify",850),("spotify-mobile",360)]:
        heading = "SPOTIFY / " + ("PLAYING AT LAST CHECK" if playing else "LAST PLAYED") if track else "SPOTIFY"
        art = '<rect width="4" height="92" fill="#ff2600"/>'
        if playing:
            art += '<style>@media(prefers-reduced-motion:no-preference){.beat{animation:pulse .85s ease-in-out infinite alternate;transform-box:fill-box;transform-origin:bottom}@keyframes pulse{to{transform:scaleY(.55)}}}</style>'
        for i,h in enumerate([12,23,34,18,29,23,12]):
            art+=f'<rect class="beat" style="animation-delay:-{i*.13:.2f}s" x="{14+5*i}" y="{60-h}" width="3" height="{h}" fill="#ff5739"/>'
        art+=label(62,24,heading,11,"#ff977f",True)+label(62,50,shorten(title,24 if width==360 else 60),20,bold=True)
        art+=label(62,72,shorten(artists,32 if width==360 else 85),14,"#c8c8c5")
        write(name,width,92,f"{heading}. {title}. {artists}",art,track)
    readme=ROOT/"README.md"
    text=readme.read_text(encoding="utf-8")
    href=track.get("url","https://open.spotify.com/")
    assert href=="https://open.spotify.com/" or re.fullmatch(r"https://open\.spotify\.com/track/[A-Za-z0-9]+",href)
    text,n=re.subn(r'(<!-- spotify -->\s*<a href=")[^"]*',lambda m:m[1]+href,text)
    assert n==1
    readme.write_bytes(text.encode())


def song(item, timestamp):
    if not item or item.get("type")!="track" or not re.fullmatch(r"[a-zA-Z0-9]+",item.get("id") or ""):
        return {}
    return {"name":item["name"],"artists":", ".join(a["name"] for a in item["artists"]),
            "url":"https://open.spotify.com/track/"+item["id"],"seen":timestamp}


def spotify():
    refresh=os.environ.get("SPOTIFY_REFRESH_TOKEN")
    if not refresh:
        print("Spotify awaits its repository secret.")
        return
    meta=ElementTree.parse(ASSETS/"spotify.svg").getroot().find(NS+"metadata")
    saved=json.loads(meta.text) if meta is not None else {}
    token=request("https://accounts.spotify.com/api/token",urlencode(dict(client_id=CLIENT,grant_type="refresh_token",refresh_token=refresh)).encode())
    headers={"Authorization":"Bearer "+token["access_token"]}
    current=request("https://api.spotify.com/v1/me/player/currently-playing",headers=headers)
    now=int(datetime.now(timezone.utc).timestamp())
    track=song(current.get("item"),now) if current.get("is_playing") else {}
    if track:
        if track["url"]==saved.get("url"):
            track["seen"]=saved["seen"]
        spotify_card(track,True)
        return
    recent=request("https://api.spotify.com/v1/me/player/recently-played?limit=1",headers=headers).get("items",[])
    if recent:
        when=int(datetime.fromisoformat(recent[0]["played_at"].replace("Z","+00:00")).timestamp())
        last=song(recent[0]["track"],when)
        if last and when>=saved.get("seen",0):
            saved=last
    spotify_card(saved,False)


def leetcode_card(counts):
    total=counts["All"]
    assert all(type(counts[k]) is int and counts[k]>=0 for k in ("All","Easy","Medium","Hard"))
    assert total==sum(counts[k] for k in ("Easy","Medium","Hard"))
    for name,w in [("leetcode",850),("leetcode-mobile",360)]:
        art=label(16,27,"LeetCode",21,bold=True)+label(w-105,25,"Saamarth_S ↗",12,"#c8c8c5",True)
        art+=label(16,76,total,41,bold=True)+label(17,98,"problems solved",13,"#c8c8c5")
        for i,(k,c) in enumerate([("Easy","#f2f2f0"),("Medium","#ff2600"),("Hard","#7676ff")]):
            x=160+i*225 if w>400 else 148
            y=70 if w>400 else 49+22*i
            art+=label(x,y,f"{k}   {counts[k]}",12,"#f2f2f0",True)
            for j in range(16):
                fill=c if j<round(16*counts[k]/max(1,total)) else "#383836"
                art+=f'<rect x="{x+10*j}" y="{y+4}" width="8" height="5" fill="{fill}"/>'
        write(name,w,112,f'LeetCode: {total} solved. Easy {counts["Easy"]}, Medium {counts["Medium"]}, Hard {counts["Hard"]}.',art)


def leetcode():
    q='query { matchedUser(username:"Saamarth_S"){submitStatsGlobal{acSubmissionNum{difficulty count}}}}'
    data=request("https://leetcode.com/graphql/",json.dumps({"query":q}).encode(),
                 {"Content-Type":"application/json","Referer":"https://leetcode.com/u/Saamarth_S/"})
    rows=data["data"]["matchedUser"]["submitStatsGlobal"]["acSubmissionNum"]
    leetcode_card({r["difficulty"]:r["count"] for r in rows})


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("service",choices=["leetcode","spotify"])
    args=parser.parse_args()
    (spotify if args.service=="spotify" else leetcode)()
