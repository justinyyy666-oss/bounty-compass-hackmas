#!/usr/bin/env python3
"""Bounty Compass: a read-only personal opportunity triage agent."""
import argparse, datetime as dt, html, json, os, re, sys, urllib.request, urllib.parse
from pathlib import Path

QUERIES = (
    "current free online AI hackathons cash prize open submissions January 2027 official contest rules",
    "open funded AI coding design bounty December 2026 deadline official cash prize no entry fee",
    "AI allowed game jam cash prize January 2027 open submission official rules",
)

def urlsane(s):
    try:
        u = urllib.parse.urlsplit(s)
        return u.scheme == "https" and bool(u.hostname) and not u.username and not u.password
    except (ValueError, AttributeError):
        return False

def clean(s, n=1800):
    return " ".join(str(s or "").split())[:n]

class MCP:
    def __init__(self, endpoint):
        u = urllib.parse.urlsplit(endpoint)
        # This agent only talks to Fly's documented internal gateway, not arbitrary endpoints.
        if u.hostname not in ("sprite.internal", "api.sprites.dev") or "/v1/gateway/" not in u.path:
            raise ValueError("Expected a Fly Sprites connector gateway URL")
        self.endpoint = endpoint
        self.session = None
        self.seq = 0
        self.protocol = "2025-03-26"
    def call(self, method, params=None, notification=False):
        self.seq += 1
        body = {"jsonrpc":"2.0","method":method}
        if not notification: body["id"] = self.seq
        if params is not None: body["params"] = params
        headers = {"Content-Type":"application/json","Accept":"application/json, text/event-stream","MCP-Protocol-Version":self.protocol}
        if self.session: headers["Mcp-Session-Id"] = self.session
        with urllib.request.urlopen(urllib.request.Request(self.endpoint, json.dumps(body).encode(), headers), timeout=60) as r:
            self.session = r.headers.get("Mcp-Session-Id", self.session)
            if notification or r.status == 202: return {}
            # Read SSE until the corresponding response, not an endless stream.
            if "text/event-stream" in r.headers.get("Content-Type",""):
                response = None
                for raw in r:
                    if raw.startswith(b"data:"):
                        obj = json.loads(raw[5:])
                        if obj.get("id") == self.seq:
                            response = obj
                            break
                if response is None: raise RuntimeError("Connector returned no matching response")
            else: response = json.load(r)
        if "error" in response: raise RuntimeError(str(response["error"])[:400])
        return response.get("result", {})
    def init(self):
        r = self.call("initialize", {"protocolVersion":self.protocol,"capabilities":{},"clientInfo":{"name":"bounty-compass","version":"0.1.0"}})
        self.protocol = r.get("protocolVersion", self.protocol)
        self.call("notifications/initialized", {}, True)
        tools = self.call("tools/list").get("tools", [])
        for t in tools:
            if t.get("name") in ("tavily_search","search"):
                return t["name"], t.get("inputSchema",{}).get("properties",{})
        raise RuntimeError("Tavily search tool not available")
    def search(self, tool, props, query):
        args = {"query":query}
        for k,v in {"search_depth":"basic","max_results":5,"include_answer":False,"include_raw_content":False,"auto_parameters":False}.items():
            if k in props: args[k]=v
        r=self.call("tools/call", {"name":tool,"arguments":args})
        if r.get("isError"): raise RuntimeError("Search connector rejected the request")
        return unwrap(r)

def unwrap(r):
    out=[]
    def walk(x):
        if isinstance(x,list):
            for i in x: walk(i)
        elif isinstance(x,dict):
            if urlsane(x.get("url")) and ("content" in x or "title" in x):
                out.append({"url": x["url"],"title":clean(x.get("title"),160),"content":clean(x.get("content"),1800)})
            elif "results" in x:
                walk(x["results"])
            elif "structuredContent" in x:
                walk(x["structuredContent"])
            elif "content" in x:
                walk(x["content"])
            elif x.get("type")=="text":
                try: walk(json.loads(x.get("text","")))
                except (ValueError, TypeError): pass
    walk(r)
    return out

def triage(row):
    t=(row["title"]+" "+row["content"]).lower()
    evidence=[]
    for label,pattern in (
        ("fee-free mention",r"\b(?:free to enter|free entry|no entry fee|no registration fee|free registration)\b"),
        ("AI-permitted mention",r"\b(?:ai (?:is )?(?:allowed|permitted|welcome)|use any ai tools|ai[- ]generated (?:work|content) (?:is )?(?:allowed|permitted))\b"),
        ("cash mention",r"(?:\$\s?\d[\d,.]*|\b\d[\d,.]*\s?usd\b|cash prize)"),
        ("deadline mention",r"\b(?:deadline|submissions? (?:close|due)|ends? on|apply by)\b"),
        ("possible fee or restriction",r"\b(?:entry fee|registration fee|deposit required|students only|residents only|invite only)\b"),
    ):
        m=re.search(pattern,t)
        if m:
            # Don't misclassify the phrase "no entry fee" as an adverse fee.
            if label=="possible fee or restriction" and re.search(r"no (?:entry|registration) fee",t):
                continue
            evidence.append({"signal":label,"snippet":t[max(0,m.start()-45):min(len(t),m.end()+75)]})
    flags={x["signal"] for x in evidence}
    score=sum(2 for k in ("fee-free mention","AI-permitted mention","cash mention","deadline mention") if k in flags)
    if "possible fee or restriction" in flags: score-=3
    return {**row,"score":score,"signals":evidence,"status":"REVIEW REQUIRED","missing":["current official full rules","eligibility and geographic restrictions","exact deadline and time zone","actual prize/payment conditions","allowed AI method and submission requirements"]}

def shortlist(rows):
    uniq={}
    for row in rows:
        if not urlsane(row.get("url")): continue
        u=urllib.parse.urlsplit(row["url"])
        k=(u.hostname,u.path.rstrip("/"))
        candidate=triage(row)
        if k not in uniq or candidate["score"]>uniq[k]["score"]: uniq[k]=candidate
    return sorted(uniq.values(), key=lambda x:(-x["score"],x["title"]))[:12]

def report(rows, mode, query_count, errors=()):
    return {"generated_utc":dt.datetime.now(dt.timezone.utc).isoformat(),"mode":mode,
            "queries_attempted":query_count,"errors":list(errors),
            "disclaimer":"Signals are search excerpts, not verified eligibility, a payout, or an application. All entries require official-rule review. The agent never submits, spends or sends messages.",
            "candidates":shortlist(rows)}

def markdown(r):
    lines=["# Bounty Compass","",f"Mode: {r['mode']} · {r['generated_utc']}","",r["disclaimer"],""]
    if r["errors"]: lines += ["Search errors: "+ "; ".join(r["errors"]), ""]
    for i,c in enumerate(r["candidates"],1):
        lines += [f"## {i}. {c['title']}",c["url"],f"Status: {c['status']} · evidence score {c['score']}",""]
        for s in c["signals"]: lines += [f"- {s['signal']}: {s['snippet']}"]
        lines += ["- Verify: "+"; ".join(c["missing"]),""]
    return "\n".join(lines)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--fixture",type=Path,help="Offline test fixture, never treated as live")
    p.add_argument("--gateway",default=os.environ.get("TAVILY_FLY_GATEWAY",""))
    p.add_argument("--out",type=Path,default=Path("report.json"))
    a=p.parse_args()
    rows=[]; errors=[]; attempted=0
    if a.fixture:
        rows=unwrap(json.loads(a.fixture.read_text()))
        mode="OFFLINE TEST FIXTURE"
    else:
        mode="LIVE FLY TAVILY CONNECTOR"
        if not a.gateway:
            p.error("Supply the approved connector gateway URL from sprite-env connectors find")
        try:
            m=MCP(a.gateway)
            tool,props=m.init()
            for q in QUERIES:
                attempted+=1
                try: rows.extend(m.search(tool,props,q))
                except Exception as e:
                    errors.append(type(e).__name__+": "+str(e)[:160])
                    break
        except Exception as e: errors.append(type(e).__name__+": "+str(e)[:160])
    r=report(rows,mode,attempted,errors)
    a.out.write_text(json.dumps(r,indent=2,ensure_ascii=False))
    a.out.with_suffix(".md").write_text(markdown(r))
    print(f"{mode}: {len(r['candidates'])} candidates, {attempted} searches, {len(errors)} errors")
    return 1 if errors else 0

if __name__=="__main__": sys.exit(main())
