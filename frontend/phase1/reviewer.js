"use strict";
// Electronics review IDs are separate from the case-local aliases in the product benchmark.
(() => {
    const input=$("rv-id"), report=$("rv-report"), status=$("rv-status");
    const scope=$("rv-scope"), filter=$("rv-product"), perPage=6;
    let profile, selected, peerPage=0, request=0;
    const current=()=>profile.reviews[selected];
    const tone=r=>r.score===null?"muted":r.decision==="Flagged"?"alert":"clear";
    const number=n=>n.toFixed(4);
    const days=(a,b)=>Math.round((Date.parse(a)-Date.parse(b))/86400000);
    function add(parent,tag,text="",cls=""){
        const el=element(tag,text);
        el.className=cls;
        parent.append(el);
        return el;
    }
    function button(parent,label,handler,cls=""){
        const btn=add(parent,"button",label,cls);
        btn.type="button";
        btn.onclick=handler;
        return btn;
    }
    function stat(parent,label,value,cls=""){
        const row=add(parent,"div","","rv-stat "+cls);
        add(row,"span",label);
        add(row,"strong",value);
    }
    function url(id,product){
        const params=new URLSearchParams({id});
        if(product)params.set("product",product);
        return "#reviewer?"+params;
    }
    function remember(){
        const hash=url(profile.reviewer,current().product);
        if(location.hash!==hash)history.replaceState(null,"",hash);
        document.querySelector('[data-tab="reviewer"]').href=hash;
    }
    function summarize(){
        const {reviews,reviewer,connections}=profile;
        const flagged=reviews.filter(r=>r.decision==="Flagged").length;
        const scored=reviews.filter(r=>r.score!==null).length;
        const dates=new Map(), peers=new Map();
        for(const r of reviews)dates.set(r.day,(dates.get(r.day)||0)+1);
        for(const row of connections){
            if(!peers.has(row.reviewer))peers.set(row.reviewer,new Set());
            peers.get(row.reviewer).add(row.product);
        }
        const repeat=[...peers.values()].filter(products=>products.size>1).length;
        const counts=$("rv-summary");
        counts.replaceChildren();
        stat(counts,"Reviewer ID",reviewer,"rv-identity");
        stat(counts,"Reviews",reviews.length);
        stat(counts,"Scored",scored);
        stat(counts,"Flagged",flagged,flagged?"rv-flag":"");
        stat(counts,"Other reviewers",fmt(peers.size));
        const indicators=$("rv-indicators");
        indicators.replaceChildren();
        stat(indicators,"Most reviews in one day",Math.max(...dates.values()));
        stat(indicators,"Five-star reviews",reviews.filter(r=>r.rating===5).length+" of "+reviews.length);
        stat(indicators,"Reviewers sharing 2+ products",fmt(repeat));
        stat(indicators,"Flags with no reviewer history",reviews.filter(r=>!r.prior_reviewer&&r.decision==="Flagged").length);
        $("rv-range").textContent=reviews[0].day===reviews.at(-1).day?reviews[0].day:reviews[0].day+" to "+reviews.at(-1).day;
        $("rv-coverage").textContent="This archive ends on "+profile.archive_end+". Reviews before "+profile.replay_start+
            " provide history only. TGAT skips products with no earlier reviews.";
    }
    function timeline(){
        const box=$("rv-timeline");
        box.replaceChildren();
        const scored=profile.reviews.some(r=>r.score!==null);
        box.classList.toggle("rv-archive",!scored);
        document.querySelector(".rv-legend").hidden=!scored;
        $("rv-timeline-note").textContent=scored?
            "Select a review to inspect its TGAT anomaly score. Dates are in UTC.":
            "No reviews qualify for a TGAT score. Select a dated rating to see why.";
        function choose(i){
            select(i);
            box.querySelector('[aria-pressed="true"]').focus({preventScroll:true});
        }
        if(!scored){
            box.setAttribute("aria-label","Recorded ratings by review");
            profile.reviews.forEach((r,i)=>{
                const event=button(box,"",()=>choose(i),"rv-record");
                event.setAttribute("aria-pressed",String(selected===i));
                add(event,"strong",r.day);
                add(event,"span",r.product);
                add(event,"b",r.rating+" / 5 stars");
                add(event,"small",r.decision);
            });
            return;
        }
        box.setAttribute("aria-label","Interaction scores by review");
        const plot=add(box,"div","","rv-plot");
        plot.style.setProperty("--count",profile.reviews.length);
        plot.style.setProperty("--cut",profile.threshold*100+"%");
        for(const x of [0,0.5,1]){
            const tick=add(plot,"span",String(x),"rv-tick");
            tick.style.bottom=x*100+"%";
        }
        add(plot,"span","","rv-cut");
        $("rv-threshold").textContent="Threshold "+number(profile.threshold);
        profile.reviews.forEach((r,i)=>{
            const btn=button(plot,"",()=>choose(i),"rv-event "+tone(r));
            btn.style.setProperty("--level",(r.score===null?0:r.score*100)+"%");
            btn.setAttribute("aria-pressed",String(selected===i));
            btn.setAttribute("aria-label",r.day+" · "+r.product+" · "+r.decision+(r.score===null?"":" · "+number(r.score)));
            btn.title=btn.getAttribute("aria-label");
            if(r.score!==null)add(btn,"i");
            add(btn,"b",r.score===null?"—":number(r.score));
            const caption=add(btn,"span",r.day);
            add(caption,"small",r.product);
        });
        const active=plot.querySelector('[aria-pressed="true"]');
        box.scrollLeft=active.offsetLeft+active.offsetWidth/2-box.clientWidth/2;
    }
    function explain(){
        const r=current(), panel=$("rv-decision");
        panel.replaceChildren();
        const head=add(panel,"div","","rv-heading");
        add(head,"h3","Selected interaction");
        add(head,"span",r.decision,"rv-badge "+tone(r));
        add(panel,"p",r.product+" · "+r.day+" · "+r.rating+(r.rating===1?" star":" stars"),"rv-sub");
        if(r.score!==null){
            const scoreLine=add(panel,"div","","rv-score");
            add(scoreLine,"strong",number(r.score));
            add(scoreLine,"span","TGAT score");
            const diff=r.score-profile.threshold;
            add(panel,"p","The score is "+(diff===0?"at":number(Math.abs(diff))+(diff>0?" above":" below"))+
                " the alert threshold of "+number(profile.threshold)+".");
        }else{
            add(panel,"p",r.decision==="Unseen product"?
                "No earlier product reviews were available. TGAT withheld a score.":
                "This review predates the evaluation period. It is available as history for later reviews.","rv-note");
        }
        const prior=add(panel,"div","","rv-prior");
        stat(prior,"Earlier by this reviewer",r.prior_reviewer);
        stat(prior,"Earlier for this product",fmt(r.prior_product));
        if(r.last_product_day){
            const gap=days(r.day,r.last_product_day);
            add(panel,"p","Last product review · "+r.last_product_day+" ("+fmt(gap)+(gap===1?" day":" days")+" earlier)","rv-sub");
        }
        if(r.attention){
            const detail=add(panel,"details");
            add(detail,"summary","What changed the score?");
            add(detail,"p","A high score means this interaction looks unusual to TGAT. It cannot tell us the probability of fraud. TGAT combines activity summaries with messages from up to eight previous interactions on each side. Only earlier UTC days contribute.");
            const a=r.attention;
            for(const [name,value] of [["Activity summaries alone",a.summary_only],["Reviewer-side messages",a.reviewer_effect],["Product-side messages",a.product_effect]]){
                const line=add(detail,"div","","rv-heading");
                add(line,"span",name);
                add(line,"strong",(name!=="Activity summaries alone"&&value>0?"+":"")+value.toFixed(6));
            }
            add(detail,"p","Each change averages the effect of adding that side’s messages first or last. The three values sum to the score up to rounding. The current star rating is excluded.");
        }
        const actions=add(panel,"div","","rv-actions");
        if(r.score!==null)actions.append(action({...r,reviewer:profile.reviewer}));
        if(actions.firstChild)actions.firstChild.textContent="Replay score";
        if(r.prior_product)button(actions,"Earlier product graph",()=>{
            $("graph-id").value=r.product;
            $("graph-before").value=r.day;
            navigate("graph-analytics");
            neighborhood().catch(fail);
        },"link");
    }
    function historyTable(){
        const rows=profile.reviews.map((r,i)=>{
            const item=element("button",r.product);
            item.className="link";item.type="button";
            item.setAttribute("aria-pressed",String(selected===i));
            item.onclick=()=>{
                select(i);
                $("rv-decision").scrollIntoView({block:"center"});
            };
            const label=element("span",r.decision);
            label.className="rv-badge "+tone(r);
            return [r.day,item,r.rating,r.prior_reviewer,r.prior_product,r.score===null?"—":number(r.score),label];
        });
        table("rv-table",["UTC day","Product","Stars","Reviewer history","Product history","TGAT score","Decision"],rows.reverse());
    }

    function network(){
        const earlier=scope.value==="before", focus=current();
        const eligible=profile.reviews.filter(r=>!earlier||r===focus||r.day<focus.day);
        const own=new Map(eligible.map(r=>[r.product,r.day]));
        const previous=filter.value;
        filter.replaceChildren(new Option("All products",""),...Array.from(own.keys(),p=>new Option(p,p)));
        if(own.has(previous))filter.value=previous;
        const products=filter.value?[filter.value]:[...own.keys()];
        const peers=new Map();
        for(const row of profile.connections){
            if(!products.includes(row.product)||(earlier&&row.day>=focus.day))continue;
            if(!peers.has(row.reviewer)) peers.set(row.reviewer,new Map());
            peers.get(row.reviewer).set(row.product,row.day);
        }
        const ranked=[...peers].sort(([u,a],[v,b])=>b.size-a.size||u.localeCompare(v));
        const start=peerPage*perPage, visible=ranked.slice(start,start+perPage);
        $("rv-scope-note").textContent=(earlier?
            "Selected review on "+focus.day+" plus links strictly before that day.":
            "All recorded links through "+profile.archive_end+", including reviews after the selected date.")+
            " Network links are for exploration and do not change TGAT scores.";
        const box=$("rv-network");
        box.replaceChildren();
        const tools=add(box,"div","","rv-heading rv-page");
        add(tools,"strong",fmt(ranked.length)+" other "+(ranked.length===1?"reviewer":"reviewers")+" · "+products.length+(products.length===1?" product":" products"));
        if(ranked.length>perPage){
            const pager=add(tools,"div","","rv-actions");
            button(pager,"Previous",()=>{peerPage--;network();}).disabled=!peerPage;
            add(pager,"span",(start+1)+"–"+(start+visible.length)+" of "+fmt(ranked.length));
            button(pager,"Next",()=>{peerPage++;network();}).disabled=start+visible.length===ranked.length;
        }
        if(!visible.length){
            add(box,"p","No other reviewer appears on these products in this time range.","rv-note");
            return;
        }
        add(box,"p","Select a product to filter the graph or a reviewer to see shared dates. Reviewers with the most products in common appear first.","rv-sub");
        const layout=add(box,"div","","rv-map-layout");
        const frame=add(layout,"div","","rv-map-frame");
        const plot=add(frame,"div","","rv-map");
        if([profile.reviewer,...visible.map(([peer])=>peer)].some(id=>id.length>16)){
            plot.classList.add("rv-long-ids");
        }
        const detail=add(layout,"div","","rv-peer");
        const h=50+Math.max(products.length,visible.length)*44;
        plot.style.height=h+"px";
        const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
        svg.setAttribute("aria-hidden","true");
        svg.setAttribute("viewBox","0 0 100 "+h);
        svg.setAttribute("preserveAspectRatio","none");
        plot.append(svg);
        const edges=[],items=[],ys=(i,n)=>40+(h-40)*(i+.5)/n;
        function point(node,x,y){
            node.style.left=x+"%";node.style.top=y+"px";
        }
        function connect(x,y,u,v,product,peer){
            const path=document.createElementNS(svg.namespaceURI,"path");
            const mid=(x+u)/2;
            path.setAttribute("d","M"+x+" "+y+" C"+mid+" "+y+" "+mid+" "+v+" "+u+" "+v);
            svg.append(path);edges.push({path,product,peer});
        }
        function inspect(person){
            const shared=peers.get(person);
            for(const edge of edges)edge.path.classList.toggle("rv-lit",edge.peer?edge.peer===person:shared.has(edge.product));
            for(const item of items){
                if(item.peer)item.btn.setAttribute("aria-pressed",String(item.peer===person));
                else item.btn.classList.toggle("rv-related",shared.has(item.product));
            }
            detail.replaceChildren();
            add(detail,"span","Connected reviewer","rv-sub");
            add(detail,"h4",person);
            add(detail,"p",shared.size+" shared "+(shared.size===1?"product":"products")+" in this view");
            for(const [product,day] of shared){
                const pair=add(detail,"div","","rv-dates");
                add(pair,"strong",product);
                add(pair,"span","Selected · "+own.get(product));
                add(pair,"span","Connected · "+day);
            }
            add(detail,"a","Investigate reviewer →","rv-link").href=url(person);
        }
        for(const [x,label] of [[16,"Reviewer"],[49,"Products"],[82,"Other reviewers"]])point(add(plot,"small",label),x,20);
        point(add(plot,"span",profile.reviewer),16,ys(0,1));
        for(const [i,p] of products.entries()){
            const y=ys(i,products.length);
            connect(16,ys(0,1),49,y,p);
            const btn=button(plot,p,()=>{filter.value=filter.value?"":p;peerPage=0;network();});
            btn.title=filter.value?"Show all products":"Show reviewers of "+p;
            point(btn,49,y);items.push({btn,product:p});
        }
        for(const [i,[peer,shared]] of visible.entries()){
            const y=ys(i,visible.length);
            const btn=button(plot,peer,()=>inspect(peer));
            point(btn,82,y);items.push({btn,peer});
            for(const p of shared.keys())connect(49,ys(products.indexOf(p),products.length),82,y,p,peer);
        }
        inspect(visible[0][0]);
    }
    for(const select of [filter,scope])select.onchange=()=>{peerPage=0;network();};
    function select(i){
        selected=i;
        peerPage=0;filter.value="";
        remember();timeline();explain();historyTable();network();
    }
    function cancel(){
        request++;
        pendingRequests.get("reviewer")?.abort();
        report.hidden=true;
        profile=null;
    }
    async function lookup(id,product){
        cancel();
        const serial=request;
        input.value=id.trim().toUpperCase();
        if(!input.value){status.textContent="Enter a reviewer ID or choose an example.";return;}
        status.textContent="Loading recorded reviews…";
        try{
            const data=await latest("reviewer","reviewer?"+new URLSearchParams({reviewer:input.value}));
            if(!data||serial!==request)return;
            profile=data;
            let i=data.reviews.findIndex(row=>row.product===product);
            if(i<0)i=data.reviews.findIndex(row=>row.decision==="Flagged");
            if(i<0)i=data.reviews.length-1;
            status.textContent="";
            scope.value="all";report.hidden=false;
            summarize();select(i);
        }catch(error){
            if(serial===request){report.hidden=true;status.textContent=error.message;}
        }
    }
    function route(){
        const [name,query]=location.hash.slice(1).split("?");
        if(name!=="reviewer"){cancel();return;}
        const args=new URLSearchParams(query);
        lookup(args.get("id")??"A3P9WO6BXBSM54",args.get("product"));
    }
    function open(id){
        const hash=url(id.trim().toUpperCase());
        if(location.hash===hash)route();
        else location.hash=hash;
    }
    $("rv-search").onsubmit=event=>{event.preventDefault();open(input.value);};
    document.querySelector('[data-tab="reviewer"]').addEventListener("click",event=>{
        if(event.currentTarget.hash===location.hash&&report.hidden)route();
    });
    input.oninput=()=>{cancel();status.textContent="Look up the new ID to load its reviews.";};
    document.querySelectorAll("#rv-search [data-reviewer]").forEach(btn=>btn.onclick=()=>open(btn.dataset.reviewer));
    window.addEventListener("hashchange",route);
    route();
})();
