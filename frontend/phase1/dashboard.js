"use strict";
const $ = id => document.getElementById(id);
const fmt = n => n.toLocaleString("en-US");
const pct = n => (100*n).toFixed(1)+"%";
const charts = new Map();
const pendingRequests = new Map();
let summary, report, page=1, graph, reviewRequest=0, modelRequest=0;
async function api(path,options) {
    let response;
    const route = path.split("?")[0];
    try {
        response=await fetch("./"+path,options);
    } catch {
        throw Error("Could not reach the local server for "+route+". Check that the server is running.");
    }
    if (!response.ok) {
        const error = await response.json().catch(()=>null);
        throw Error(typeof error?.detail==="string" ? error.detail : route+" returned HTTP "+response.status+".");
    }
    return response.json();
}
function fail(e) {
    const retry = element("button","Reload dashboard");
    retry.type = "button";
    retry.onclick = ()=>location.reload();
    $("error").replaceChildren(e.message+" ",retry);
}
async function latest(panel,path,options) {
    pendingRequests.get(panel)?.abort();
    const controller = new AbortController();
    pendingRequests.set(panel,controller);
    try {
        const data = await api(path,{...options,signal:controller.signal});
        return controller.signal.aborted ? null : data;
    } catch(error) {
        if (!controller.signal.aborted) throw error;
        return null;
    } finally {
        if (pendingRequests.get(panel)===controller) pendingRequests.delete(panel);
    }
}
function element(tag,text) { const e=document.createElement(tag); e.textContent=text; return e; }
function facts(id,items) {
    $(id).replaceChildren(...items.map(([name,value])=>{
        const div=document.createElement("div"); div.className="fact";
        div.append(element("span",name),element("strong",String(value)));return div;
    }));
}
function table(id,headers,rows) {
    const t=document.createElement("table");t.className="data-table";
    const head=t.createTHead().insertRow();headers.forEach(h=>head.append(element("th",h)));
    const body=t.createTBody();
    rows.forEach(values=>{const r=body.insertRow();values.forEach(v=>{const cell=r.insertCell();if(v instanceof Node)cell.append(v);else cell.textContent=v;});});
    $(id).replaceChildren(rows.length?t:element("p","No matching records."));
}
function plot(id,type,labels,series,dark=false) {
    charts.get(id)?.destroy();
    const color=dark?"#bcd0d5":"#65757c";
    charts.set(id,new Chart($(id),{type,data:{labels,datasets:series},options:{
        maintainAspectRatio:false,animation:false,interaction:{intersect:false,mode:"index"},
        plugins:{legend:{display:series.length>1,position:"bottom"}},
        scales:{x:{ticks:{color,maxTicksLimit:8},grid:{display:false}},y:{beginAtZero:true,ticks:{color,maxTicksLimit:5},grid:{color:dark?"#344c57":"#e5ebec"}}}
    }}));
}
function line(id,points,dark=false) {
    plot(id,"line",points.map(p=>p[0]),[{label:"Reviews",data:points.map(p=>p[1]),borderColor:dark?"#62e0bf":"#188e79",backgroundColor:dark?"#55c8ae31":"#14866d20",borderWidth:2,pointRadius:0,fill:true,tension:.15}],dark);
}
function go(tab) {
    if(tab.startsWith("reviewer?")) tab="reviewer";
    const link=document.querySelector('.nav-item[data-tab="'+CSS.escape(tab)+'"]');
    if (!link) {
        location.replace("./product-benchmark#overview");
        return;
    }
    document.querySelectorAll(".nav-item,.tab-content").forEach(e=>e.classList.remove("active"));
    document.querySelector(".nav-item[aria-current]")?.removeAttribute("aria-current");
    link.setAttribute("aria-current","page");
    link.classList.add("active");$("tab-"+tab).classList.add("active");
    if (link.getClientRects().length) link.scrollIntoView({block:"nearest"});
    $("page-title").textContent=link.innerText.replace(/[\uE000-\uF8FF]/g,"").trim();
    document.querySelector(".content-scroll").scrollTop=0;
    document.querySelector(".app-container").classList.remove("open");$("menu").setAttribute("aria-expanded","false");
    requestAnimationFrame(()=>{charts.forEach(c=>c.resize());if(tab==="graph-analytics"&&graph){graph.redraw();graph.fit();}});
}
function navigate(t){location.hash=t;go(t);}
function fill(q){["reviewer","product","day"].forEach(k=>$(k).value=q[k]);}
async function analyze(){
    const q=Object.fromEntries(["reviewer","product","day"].map(k=>[k,$(k).value.trim()]));
    if (!q.reviewer || !q.product) {
        $("answer").textContent="Enter both a reviewer ID and a product ASIN.";
        return;
    }
    $("answer").textContent="Scoring…";
    const response=await latest("assessment","score",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(q)});
    if (!response) return;
    const status=response.score===null?"Unseen product · no score":response.alert?"At or above alert threshold":"Below alert threshold";
    facts("answer",[["Decision",status],["Reviewer",q.reviewer],["Product assessed",q.product],["Validation threshold",response.threshold.toFixed(4)],["Earlier reviews by this reviewer",response.prior_reviewer_reviews],["Earlier reviews of this product",response.prior_product_reviews],["History before (UTC)",response.as_of]]);
    const inspect=element("button","Inspect graph before this review");
    inspect.type="button";
    inspect.className="btn btn-outline";
    inspect.onclick=()=>{
        $("graph-id").value=q.product;
        $("graph-before").value=q.day;
        navigate("graph-analytics");
        neighborhood().catch(fail);
    };
    $("answer").append(inspect,reviewerLink(q,"Open reviewer history"));
    if(response.score!==null){
        const value=element("div",response.score.toFixed(4));value.className="score";
        const meter=element("div","");meter.className="meter";const bar=element("i","");bar.style.width=pct(response.score);meter.append(bar);
        const marker=element("b","");marker.className="threshold-marker";marker.style.left=pct(response.threshold);meter.append(marker);
        const caption=element("p","TGAT anomaly score");caption.className="score-caption";
        const scale=element("p","0 to 1 · Marker shows the validation threshold");scale.className="score-scale";
        $("answer").prepend(caption,value,meter,scale);
    }
}
function action(q) {
    const btn=element("button",q.product);btn.className="link";btn.title="Replay this interaction";
    btn.onclick=()=>{fill(q);navigate("anomaly-detection");analyze().catch(fail);};return btn;
}
function reviewerLink(q,label=q.reviewer){
    const link=element("a",label);
    link.href="#reviewer?"+new URLSearchParams({id:q.reviewer,product:q.product});
    link.className="rv-link";
    return link;
}
function reviewTable(id,rows){
    table(id,["UTC day","Product / replay","Reviewer","Stars","Score","Decision"],rows.map(q=>[q.day,action(q),reviewerLink(q),q.rating,q.score===null?"—":q.score.toFixed(4),q.decision]));
}
async function browse(){
    const serial=++reviewRequest;
    const q=new URLSearchParams({page,search:$("search").value,decision:$("filter").value});
    const data=await api("reviews?"+q);
    if(serial!==reviewRequest)return;
    reviewTable("records",data.rows);
    $("count").textContent=fmt(data.total)+" reviews · page "+page+" of "+Math.max(1,Math.ceil(data.total/15));
    $("prev").disabled=page<=1;$("next").disabled=page*15>=data.total;
}
function clearGraph(message){
    pendingRequests.get("graph")?.abort();
    graph?.destroy();graph=null;
    $("graph-meta").textContent=message;
}
async function neighborhood(){
    clearGraph("Loading earlier reviews…");
    const query=new URLSearchParams({product:$("graph-id").value.trim()});
    if ($("graph-before").value) query.set("before",$("graph-before").value);
    const data=await latest("graph","neighborhood?"+query);
    if (!data) return;
    $("graph-meta").textContent=data.nodes.length?data.nodes.length+" nodes · "+data.edges.length+" links · archive through "+data.as_of+" · green products, blue reviewers":"No earlier review history for this product in the selected period.";
    if(!data.nodes.length)return;
    graph=new vis.Network($("network"),data,{nodes:{shape:"dot",size:10,font:{size:11}},groups:{reviewer:{color:"#81b1cf"},product:{color:"#21a989",size:16}},edges:{color:"#adc4c7"},physics:{stabilization:{iterations:110}},interaction:{hover:true}});
    graph.once("stabilizationIterationsDone",()=>{if(graph){graph.setOptions({physics:false});graph.fit();}});
}
const modelLabels={popularity:"Product popularity",recency:"Product recency",edge_memory:"Edge memory",static_logistic:"Static logistic",upstream_weights_reconstructed_inputs:"Upstream weights · reconstructed inputs",tgat_13:"TGAT · seed 13",tgat_37:"TGAT · seed 37",tgat_73:"TGAT · seed 73"};
async function benchmarks(){
    const serial=++modelRequest;
    const r=await api("results?cohort="+$("cohort").value);
    const audit=await api("assets/phase1/stress-test.json");
    if(serial!==modelRequest)return;
    const cohort=audit.find(row=>row.cohort===r.cohort);
    table("stress-results",["Subset","Matched pairs","TGAT","Product only","Masked reviewer"],Object.entries(cohort.metrics).map(([key,v])=>[key==="all"?"All eligible reviews":"Returning reviewers",fmt(v.review_pairs),v.tgat.toFixed(3),v.product_only.toFixed(3),v.masked_reviewer.toFixed(3)]));

    table("metrics",["Model","AP","AUROC","F1","Observed alert rate"],Object.entries(r.results[$("policy").value]).map(([n,v])=>[modelLabels[n]||n,v.ap.toFixed(3),v.auc.toFixed(3),v.f1.toFixed(3),pct(v.observed_alert_rate)]));
}
function render(){
    const s=summary,d=s.decisions;
    for(const [id,n] of Object.entries({events:s.events,users:s.users,products:s.products,eligible:s.held_out-(d["Unseen product"]||0)}))$(id).textContent=fmt(n);
    facts("mix",[["Below threshold",fmt(d["Below threshold"]||0)],["Flagged for review",fmt(d.Flagged||0)],["Unseen product",fmt(d["Unseen product"]||0)]]);
    $("period").textContent=s.start+" to "+s.end+" · "+fmt(s.held_out)+" observed reviews";
    line("timeline",s.timeline.slice(-24),true);line("fulltime",s.timeline);
    plot("ratings","bar",["1 star","2 stars","3 stars","4 stars","5 stars"],[{label:"Recorded reviews",data:s.ratings,backgroundColor:"#589e95",borderRadius:4}]);
    plot("dist","bar",s.bins.map((_,i)=>(i/10).toFixed(1)+"–"+((i+1)/10).toFixed(1)),[{label:"Observed reviews",data:s.bins,backgroundColor:"#248d82",borderRadius:4}]);
    const names=["popularity","recency","tgat_13"];
    plot("compare","bar",["Popularity","Recency","TGAT · 13"],["uniform","degree_matched"].map((p,i)=>({label:i?"Popularity matched":"Uniform",data:names.map(n=>report.results[p][n].ap),backgroundColor:i?"#9ab6c8":"#148976",borderRadius:3})));
    charts.get("compare").options.scales.y.title={display:true,text:"Average precision"};charts.get("compare").update();
    $("threshold").textContent="Validation threshold "+s.threshold.toFixed(4)+". Higher scores resemble the sampled alternative links.";
    $("day").min=s.start;$("day").max=s.end;
}
document.querySelectorAll("[data-tab],[data-go]").forEach(e=>e.onclick=event=>{
    if(e.dataset.tab==="reviewer")return; // Follow the bookmarked reviewer and product.
    event.preventDefault();
    navigate(e.dataset.tab||e.dataset.go);
});
window.addEventListener("hashchange",()=>go(location.hash.slice(1)||"overview"));
$("menu").onclick=()=>{
    const open=document.querySelector(".app-container").classList.toggle("open");
    $("menu").setAttribute("aria-expanded",open);
    if(open) document.querySelector(".nav-item.active")?.scrollIntoView({block:"nearest"});
};
document.addEventListener("keydown",event=>{
    if(event.key==="Escape" && $("menu").getAttribute("aria-expanded")==="true"){
        $("menu").click();$("menu").focus();
    }
});
$("query").oninput=()=>{
    pendingRequests.get("assessment")?.abort();
    $("answer").textContent="Inputs changed. Score this interaction to see the updated assessment.";
};
$("query").onsubmit=e=>{e.preventDefault();analyze().catch(error=>{$("answer").textContent=error.message;});};
$("example").onclick=()=>api("example").then(q=>{fill(q);return analyze();}).catch(fail);
$("graph-form").oninput=()=>clearGraph("Inputs changed. Explore the graph to update the review history.");
$("graph-form").onsubmit=e=>{e.preventDefault();neighborhood().catch(error=>clearGraph(error.message));};
$("filters").onsubmit=e=>{e.preventDefault();page=1;browse().catch(fail);};
$("filter").onchange=()=>{page=1;browse().catch(fail);};
$("prev").onclick=()=>{page--;browse().catch(fail);};$("next").onclick=()=>{page++;browse().catch(fail);};
$("all-alerts").onclick=()=>{$("filter").value="Flagged";$("search").value="";page=1;navigate("dataset");browse().catch(fail);};
$("policy").onchange=$("cohort").onchange=()=>benchmarks().catch(fail);
async function init(){
    if (!location.hash && !document.querySelector('[data-tab="campaign-forecast"]')) {
        location.replace("./product-benchmark#overview");
        return;
    }
    go(location.hash.slice(1)||"overview");
    const [s,r,q,h]=await Promise.all(["summary","results","example","health"].map(path=>api(path)));
    summary=s;report=r;
    if(!$("reviewer").value&&!$("product").value&&!$("day").value)fill(q);
    if(!$("graph-id").value)$("graph-id").value=q.product;
    render();
    facts("service",[["Checkpoint","Electronics · seed "+h.seed],["Status",h.status],["Held-out replay",s.start+" to "+s.end],["History policy","Strictly earlier UTC days"]]);
    await Promise.all([analyze(),benchmarks(),browse(),neighborhood(),api("reviews?decision=Flagged").then(d=>reviewTable("alerts",d.rows.slice(0,8)))]);
    $("sidebar-status-text").textContent="Service ready";$("sidebar-status-dot").classList.add("ready");
}
init().catch(error=>{$("sidebar-status-text").textContent="Dashboard initialization failed";fail(error);});
