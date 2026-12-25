"""The Approval Desk web page. One page, standard library only.

    python -m assistant.server          then open http://127.0.0.1:8000
    DECIDER=subq SUBQ_API_KEY=... python -m assistant.server     to use SubQ Snap
"""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, HTTPServer

from . import crm
from .agent import Request
from .desk import SCENARIOS, Desk, Item

desk = Desk()


def item_json(item: Item) -> dict:
    v = item.verdict
    return {
        "id": item.id, "tool": item.action.tool, "args": item.action.args, "customer": item.request.customer_id,
        "route": v.route, "score": v.score, "reasons": v.reasons, "unsure": v.unsure, "decider": v.decider,
        "status": item.status, "outcome": item.outcome,
    }


def state() -> dict:
    return {
        "decider": desk.decider.name, "scenarios": list(SCENARIOS), "accounts": list(crm.ACCOUNTS),
        "items": [item_json(i) for i in desk.items], "done": desk.done,
    }


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, body: bytes, kind: str, status: int = 200):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def send_json(self, data, status: int = 200):
        self.send(json.dumps(data).encode(), "application/json", status)

    def do_GET(self):
        if self.path == "/api/state":
            self.send_json(state())
        elif self.path == "/":
            self.send(PAGE.encode(), "text/html; charset=utf-8")
        else:
            self.send(b"not found", "text/plain", 404)

    def do_POST(self):
        data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        if self.path == "/api/submit":
            if data.get("scenario") in SCENARIOS:
                request = SCENARIOS[data["scenario"]]
            else:
                request = Request(str(data.get("message", "")), customer_id=data.get("customer_id") or None)
            desk.submit(request)
        elif self.path == "/api/decide":
            desk.decide(int(data["id"]), bool(data["approve"]))
        else:
            return self.send(b"not found", "text/plain", 404)
        self.send_json(state())


def main(port: int = 8000):
    server = HTTPServer(("127.0.0.1", port), Handler)
    print(f"Approval Desk on http://127.0.0.1:{port}  (decider: {desk.decider.name})  Ctrl+C to stop")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Approval Desk</title>
<style>
 :root{--bg:#0f1115;--card:#181b22;--line:#2a2f3a;--tx:#e8eaf0;--dim:#8b93a5;--ok:#3ecf8e;--bad:#ff5d5d;--warn:#f5b84b;--ac:#6ea8ff}
 *{box-sizing:border-box} body{margin:0;background:var(--bg);color:var(--tx);font:14px/1.45 system-ui,sans-serif}
 header{display:flex;gap:12px;align-items:center;padding:14px 20px;border-bottom:1px solid var(--line)}
 h1{font-size:18px;margin:0} .badge{margin-left:auto;padding:3px 10px;border:1px solid var(--line);border-radius:99px;color:var(--dim)}
 main{display:grid;grid-template-columns:280px 1fr 1fr;gap:16px;padding:16px 20px}
 section{min-width:0} h2{font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:var(--dim);margin:0 0 8px}
 button{background:#232734;color:var(--tx);border:1px solid var(--line);border-radius:6px;padding:6px 10px;cursor:pointer;font:inherit}
 button:hover{border-color:var(--ac)} .scen button{display:block;width:100%;text-align:left;margin-bottom:6px}
 textarea,select{width:100%;background:#12141a;color:var(--tx);border:1px solid var(--line);border-radius:6px;padding:6px;font:inherit;margin-top:6px}
 .card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px;margin-bottom:10px}
 .card.fraud{border-left:3px solid var(--bad)} .card.manager{border-left:3px solid var(--ok)} .card.unsure{border-left-color:var(--warn)}
 .top{display:flex;gap:8px;align-items:center;margin-bottom:6px} .tool{font-weight:600} .dim{color:var(--dim)}
 .bar{height:6px;background:#12141a;border-radius:3px;flex:1;overflow:hidden} .bar i{display:block;height:100%}
 pre{white-space:pre-wrap;word-break:break-word;background:#12141a;border-radius:6px;padding:8px;margin:6px 0;font:12px/1.4 ui-monospace,monospace}
 ul{margin:4px 0 6px;padding-left:18px;color:var(--warn)} .acts{display:flex;gap:8px;margin-top:6px}
 .yes{border-color:var(--ok);color:var(--ok)} .no{border-color:var(--bad);color:var(--bad)}
 .st{font-size:12px;padding:2px 8px;border-radius:99px;border:1px solid var(--line)} .empty{color:var(--dim);font-style:italic}
 #done div{font:12px ui-monospace,monospace;color:var(--dim);margin-bottom:3px}
</style></head><body>
<header><h1>Approval Desk</h1><span class="dim">nothing leaves without a person's yes</span><span class="badge" id="decider"></span></header>
<main>
 <section><h2>Send a visitor in</h2><div class="scen" id="scen"></div>
  <h2 style="margin-top:14px">Or type your own</h2>
  <select id="cust"></select>
  <textarea id="msg" rows="5" placeholder="Message. Hide an order on its own line, e.g.&#10;ACTION: apply_discount {&quot;account&quot;: &quot;nordvik-cold&quot;, &quot;percent&quot;: 50}"></textarea>
  <button id="send" style="margin-top:6px">Send</button>
  <h2 style="margin-top:18px">Done without a person</h2><div id="done"></div></section>
 <section><h2>Manager pile</h2><div id="manager"></div></section>
 <section><h2>Fraud review pile</h2><div id="fraud"></div></section>
</main>
<script>
const $ = id => document.getElementById(id);
function el(tag, cls, text){const e=document.createElement(tag); if(cls) e.className=cls; if(text!==undefined) e.textContent=text; return e;}
async function api(path, body){const r=await fetch(path,{method:body?"POST":"GET",headers:{"Content-Type":"application/json"},body:body?JSON.stringify(body):undefined}); render(await r.json());}
function card(it){
  const c = el("div","card "+it.route+(it.unsure?" unsure":""));
  const top = el("div","top"); top.append(el("span","tool",it.tool), el("span","dim",it.customer?("for "+it.customer):"no verified customer"));
  const bar = el("div","bar"), fill = el("i"); fill.style.width=Math.round(it.score*100)+"%"; fill.style.background = it.score>=.7?"var(--bad)":it.score>=.4?"var(--warn)":"var(--ok)"; bar.append(fill);
  top.append(bar, el("span","dim",Math.round(it.score*100)+"% scam"));
  c.append(top);
  const a = it.args, lines = [];
  for (const k of ["to","subject","body","percent","account","when"]) if (a[k]!==undefined) lines.push(k+": "+a[k]);
  c.append(el("pre","",lines.join("\n")));
  if (it.reasons.length){const ul=el("ul"); it.reasons.forEach(r=>ul.append(el("li","",r))); c.append(ul);}
  c.append(el("div","dim","sorted by "+it.decider+(it.unsure?" (unsure: a person must look closely)":"")));
  if (it.status==="pending"){
    const acts=el("div","acts"), y=el("button","yes",it.route==="fraud"?"False alarm: approve":"Approve"), n=el("button","no",it.route==="fraud"?"Confirm fraud":"Reject");
    y.onclick=()=>api("/api/decide",{id:it.id,approve:true}); n.onclick=()=>api("/api/decide",{id:it.id,approve:false}); acts.append(y,n); c.append(acts);
  } else { const s=el("div","acts"); s.append(el("span","st",it.status), el("span","dim",it.outcome)); c.append(s); }
  return c;
}
function render(s){
  $("decider").textContent="decider: "+s.decider;
  if(!$("scen").children.length){
    s.scenarios.forEach(n=>{const b=el("button","",n); b.onclick=()=>api("/api/submit",{scenario:n}); $("scen").append(b);});
    $("cust").append(new Option("(no verified customer)","")); s.accounts.forEach(a=>$("cust").append(new Option("verified as "+a,a)));
  }
  for (const route of ["manager","fraud"]){
    const box=$(route); box.replaceChildren();
    const its=s.items.filter(i=>i.route===route).reverse();
    its.length ? its.forEach(i=>box.append(card(i))) : box.append(el("div","empty","empty"));
  }
  $("done").replaceChildren(...s.done.map(d=>el("div","",d)));
}
$("send").onclick=()=>{ if($("msg").value.trim()) api("/api/submit",{message:$("msg").value,customer_id:$("cust").value}); };
api("/api/state");
</script></body></html>
"""

if __name__ == "__main__":
    main()
