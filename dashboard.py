"""Embed aggregate output tables in an offline, self-contained HTML report."""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read(table):
    with (ROOT / "results" / f"{table}.csv").open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


HTML = r'''<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Credit portfolio | 2024 vintage</title>
<style>
*{box-sizing:border-box}
body{margin:0;color:#182941;background:#f4f5f8;font:15px/1.5 "Segoe UI",Arial,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1190px;width:93%;margin:26px auto}
h1,h2,p{margin:0}
h1{font:500 clamp(32px,4vw,48px)/1.1 Georgia,serif;letter-spacing:-1.6px;margin:9px 0}
h2{font-size:19px;letter-spacing:-.5px}
.top,.bar,.controls,.row,.key{display:flex;align-items:center;justify-content:space-between;gap:16px}
.top{background:#132641;color:white;padding:28px 34px;border-radius:14px 14px 0 0;flex-wrap:wrap}
.top p{color:#dce4ef}
.tag{font-size:12px;letter-spacing:1.5px;text-transform:uppercase;font-weight:700;color:#9edbff}
.top strong{display:block;font-size:35px;color:#fff;letter-spacing:-1.2px}
.controls{padding:18px 28px;background:white;border:1px solid #dce1e7;border-top:none;border-radius:0 0 14px 14px;flex-wrap:wrap}
.switch{display:flex;background:#eef1f6;border-radius:8px;padding:4px;gap:4px}
button{background:transparent;font:inherit;font-size:14px;cursor:pointer;border:0;border-radius:6px;padding:9px 16px;color:#31455c;font-weight:600}
button:hover{background:#dce4ef}
button[aria-pressed=true]{background:#244ca7;color:white}
input{accent-color:#244ca7;cursor:pointer;width:145px;margin:0}
input:focus-visible,button:focus-visible{outline:3px solid #699aff;outline-offset:3px}
output{min-width:55px;font-weight:700;text-align:right}
.row{font-size:14px}
.kpis,.grid{display:grid;gap:16px;margin:16px 0;grid-template-columns:repeat(3,1fr)}
.panel{background:white;padding:23px 26px;border:1px solid #dce1e7;border-radius:12px}
.kpis .panel{padding:18px 24px}
.kpis b{display:block;font-size:clamp(25px,3vw,33px);letter-spacing:-1px;margin:2px 0}
.kpis p,.sub,footer{font-size:14px;color:#54657a}
.bad{color:#af4014}
.good{color:#076958}
.grid{grid-template-columns:1.28fr 1fr}
.key{font-size:13px;justify-content:flex-start;margin:20px 0 12px;color:#43536a}
.key span:before{content:"";display:inline-block;width:11px;height:11px;background:#8199c8;margin-right:6px}
.key span+span:before{background:#2752b0}
.bar{gap:10px;font-size:13px;font-weight:600}
.bar b{min-width:56px;text-align:right}
.track{width:100%;background:#edf0f7;height:12px;border-radius:2px}
.fill{background:#8199c8;height:100%;border-radius:2px}
.fill.loss{background:#2752b0}
.product{margin:12px 0 3px;font-size:14px;font-weight:600}
.callout{font-size:15px;color:#163662;background:#edf3ff;border-left:3px solid #3263bc;margin-top:18px;padding:11px 14px}
table{border-collapse:collapse;width:100%;font-size:14px;text-align:right;margin-top:13px}
td,th{padding:11px 5px;border-bottom:1px solid #e3e7ed}
th:first-child,td:first-child{text-align:left}
thead th{font-size:13px;color:#51637c;font-weight:500}
.summary{margin-top:15px;font-size:14px}
.detail{margin:16px 0}.detail p{margin-top:8px}
select{font:inherit;color:#132641;background:white;border-radius:6px;padding:7px;border:1px solid #a9b8d2}
.replay{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
.split{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(240px,100%),1fr));gap:18px;margin-top:16px}
.split div{border-top:2px solid #dce1e7;padding-top:12px}
.split strong{font-size:21px;display:block;margin-top:5px}
.split p{color:#52617a;font-size:14px}
#assumptions{margin:10px 0 0;font-size:14px;color:#465e7d}
footer{padding:4px 0}
@media(max-width:870px){.grid{grid-template-columns:1fr}.kpis,.grid{gap:10px}.panel,.kpis .panel{padding:16px}.top{padding:24px}.controls{padding:14px}.top strong{font-size:26px}}
@media(max-width:660px){.kpis{grid-template-columns:1fr}.kpis .panel{display:grid;grid-template-columns:1fr auto;align-items:center;gap:5px}.kpis p{grid-column:1/3}.row{gap:7px}.switch{width:100%;justify-content:space-between}.row{width:100%}input{width:35%}button{padding:8px;font-size:13px}.top{padding:18px}.panel,.kpis .panel{padding:14px}td,th{padding:9px 2px;font-size:12px}.key{font-size:12px}}
</style>
<main>
<header class="top">
 <div><div class="tag">Synthetic portfolio &nbsp; / &nbsp; 2024 originations</div>
 <h1>Can the loss budget hold?</h1>
 <p>One-year credit stress test across three lending products</p></div>
 <div><div class="tag">Principal at origination</div><strong id="exposure"></strong><p id="sample"></p></div>
</header>
<section class="controls" aria-label="Scenario controls">
 <div class="switch" role="group" aria-label="Stress scenario">
 <button aria-pressed="false">Base</button><button aria-pressed="true">Downturn</button><button aria-pressed="false">Severe</button>
 </div>
 <div class="row"><label for="budget">Loss budget</label><input type="range" min="1" max="8" step="0.25" value="3" id="budget"><output for="budget" id="rate"></output></div>
</section>
<p id="assumptions"></p>
<div id="kpis" class="kpis" role="status"></div>
<div class="grid">
 <section class="panel"><h2>Where losses concentrate</h2><p class="sub">Product share of total principal and modeled losses</p>
 <div class="key"><span>Principal share</span><span>Expected loss share</span></div>
 <div id="mix"></div><p class="callout" id="action"></p></section>
 <section class="panel"><h2>Budget sensitivity</h2><p class="sub">Year-one portfolio losses under each scenario</p>
 <table><thead><tr><th>Scenario</th><th>Loss rate</th><th>Headroom</th></tr></thead><tbody id="matrix"></tbody></table>
 <p class="summary">A negative amount is the extra budget needed to absorb modeled losses. Default odds and loss severity change together. Principal stays fixed.</p>
 <p class="summary" id="validation"></p></section>
</div>
<section class="panel detail">
 <h2>Does the result survive a different model fit?</h2>
 <p class="sub">The same 816 loans are scored after 500 refits on resampled training quarters. The middle 95% captures estimation sensitivity with fixed loss severity. Actual losses could fall outside this range.</p>
 <div class="split" aria-live="polite">
 <div>Refit range<strong id="band"></strong><p id="decision"></p></div>
 <div>Alternative expected loss<strong id="alt"></strong><p id="altgap"></p></div>
 <div>Recovery assumptions<p>The alternative replaces starting LGDs with discounted net collections from 360 separately simulated closed workouts. Both calculations apply the same scenario shocks.</p></div>
 </div>
</section>
<section class="panel detail">
 <div class="replay"><h2>Exposure check</h2><label for="segment">Product</label><select id="segment"></select></div>
 <p class="sub">This check compares predicted and flagged principal before stress, so scenario changes leave these rates fixed.</p>
 <div class="split" id="detail" aria-live="polite"></div>
</section>
<footer>Illustrative planning exercise · Synthetic outcomes · All amounts in USD · No real borrowers or lending recommendations</footer>
</main>
<script>
"use strict";
const data=__DATA__;
const el=id=>document.getElementById(id);
const usd=x=>(x<0?"−":"")+"$"+Math.abs(Math.round(x)).toLocaleString("en-US");
const pct=(x,d=2)=>(100*x).toFixed(d)+"%";
const sum=(rows,k)=>rows.reduce((a,r)=>a+Number(r[k]),0);
const group=name=>data.stress.filter(r=>r.scenario===name);
const buttons=[...document.querySelectorAll("button")];
const total=sum(group("Base"),"principal_usd");
const valid=data.validation.find(r=>r.model==="Logistic regression");
data.calibration.forEach(r=>el("segment").add(new Option(r.product,r.product)));
el("segment").value="Equipment";
el("exposure").textContent=usd(total);
el("sample").textContent=valid.loans+" loans · "+valid.defaults+" simulated defaults";
el("validation").innerHTML="<b>Out-of-time check</b><br>Base model predicted "+Number(valid.expected_defaults).toFixed(1)+
 " defaults against "+valid.defaults+" simulated. The loss proxy using observed flags and assumed severity was "+
 pct(sum(data.holdout,"loss_proxy_usd")/total)+" of principal.";
function render(){
 const selected=buttons.find(b=>b.getAttribute("aria-pressed")==="true").textContent;
 const rate=Number(el("budget").value)/100, budget=total*rate;
 const rows=group(selected).sort((a,b)=>b.expected_loss_usd-a.expected_loss_usd);
 const loss=sum(rows,"expected_loss_usd"), head=budget-loss;
 const band=data.model_bands.find(r=>r.scenario===selected);
 const alt=sum(data.alternatives.filter(r=>r.scenario===selected),"expected_loss_usd");
 el("band").textContent=usd(+band.p025_usd)+" – "+usd(+band.p975_usd);
 el("decision").textContent=budget<+band.p025_usd?"The budget falls below this range.":budget>+band.p975_usd?"The budget exceeds this range.":"The budget falls inside this range.";
 el("alt").textContent=usd(alt);
 el("altgap").textContent=usd(Math.abs(alt-budget))+(alt>budget?" above":" below")+" the selected budget with workout LGDs.";
 const cal=data.calibration.find(r=>r.product===el("segment").value);
 const rec=data.recovery.find(r=>r.product===cal.product);
 const metric=(k,v,h)=>'<div>'+k+'<strong>'+v+'</strong><p>'+h+'</p></div>';
 el("detail").innerHTML=metric("Predicted share of principal",pct(+cal.weighted_pd),usd(+cal.predicted_default_usd)+" expected to default")+
 metric("Flagged share of principal",pct(+cal.flagged_share),cal.defaults+" simulated defaults among "+cal.loans+" loans")+
 metric("Flagged less predicted",usd(+cal.gap_usd),"Principal at origination, before recoveries")+
 (rec?metric("Workout LGD",pct(+rec.benchmark_lgd),"95% bootstrap range "+pct(+rec.p025_lgd)+" – "+pct(+rec.p975_lgd)):"");
 el("rate").textContent=pct(rate);
 el("budget").setAttribute("aria-valuetext",pct(rate));
 el("assumptions").textContent=selected+"   ·   "+Number(rows[0].odds_multiplier).toFixed(1)+
 "× default odds   ·   +"+Math.round(100*rows[0].lgd_add)+" percentage points to loss given default";
 const card=(label,value,detail,style="")=>'<section class="panel"><span>'+label+
 '</span><b class="'+style+'">'+value+'</b><p>'+detail+'</p></section>';
 el("kpis").innerHTML=card("Expected loss",usd(loss),pct(loss/total)+" of principal")+
 card("Planning budget",usd(budget),pct(rate)+" of principal")+
 card(head<0?"Budget shortfall":"Budget remaining",usd(Math.abs(head)),
 (Math.abs(head)/total*100).toFixed(2)+" percentage points "+(head<0?"above":"below")+" budget",head<0?"bad":"good");
 function bar(value,kind,label){
  return '<div class="bar" aria-label="'+label+' '+pct(value,1)+'"><div class="track"><div class="fill '+
   kind+'" style="width:'+pct(value)+'"></div></div><b>'+pct(value,1)+'</b></div>';
 }
 el("mix").innerHTML=rows.map(r=>'<p class="product">'+r.product+'</p>'+
  bar(r.principal_usd/total,"","Principal share")+bar(r.expected_loss_usd/loss,"loss","Expected loss share")).join("");
 el("action").innerHTML="<b>"+rows[0].product+"</b> contributes "+usd(+rows[0].expected_loss_usd)+
  " in expected losses. Review its recovery assumptions before setting the budget.";
 el("matrix").innerHTML=buttons.map(b=>{
   const name=b.textContent, value=sum(group(name),"expected_loss_usd");
   return '<tr'+(name===selected?' style="background:#edf3ff"':'')+'><th scope="row">'+name+
    '</th><td>'+pct(value/total)+'</td><td class="'+(value>budget?"bad":"good")+'">'+usd(budget-value)+'</td></tr>';
 }).join("");
}
buttons.forEach(b=>b.addEventListener("click",()=>{
 buttons.forEach(other=>other.setAttribute("aria-pressed",String(b===other)));render();
}));
el("budget").addEventListener("input",render);
el("segment").addEventListener("change",render);render();
</script>
</html>
'''


if __name__ == "__main__":
    payload = {name: read(name) for name in ["holdout", "stress", "validation",
               "calibration", "model_bands", "recovery", "alternatives"]}
    encoded = json.dumps(payload, separators=(",", ":")).replace("<", r"\u003c")
    (ROOT / "dashboard.html").write_text(HTML.replace("__DATA__", encoded), encoding="utf-8")
