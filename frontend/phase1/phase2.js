"use strict";
(() => {
    const labels = {
        density:"Local density", density_cycle:"Four-model nominations",
        adaptive_cycle:"Matured-label schedule",tree_first:"Tree-first schedule",balanced_cycle:"Balanced schedule",
        eligible_cycle:"Cooldown-aware nominations",
        tree_cycle:"Phase 2 · Three-model nominations", daily_tree:"Phase 2 · Within-day boosted ranker",
        interleaved:"Phase 2 Â· Alternating nominations", reciprocal:"Phase 2 Â· Reciprocal-rank fusion",
        pointwise:"Phase 1 Â· Pointwise logistic", boosted:"Phase 1 Â· Boosted trees",
        pairwise:"Phase 1 Â· Pairwise logistic", volume:"Phase 1 Â· Volume", tgat:"Phase 1 Â· TGAT",
        overlap:"Phase 1 Â· Reviewer overlap", fusion:"Phase 1 Â· Rank fusion",
        activity_only:"Phase 2 Â· Activity only", graph_only:"Phase 2 Â· Graph only",
        muted_graph:"Phase 2 Â· Graph score muted"
    };
    const dates=$("p2-date"), methods=$("p2-method"), reveal=$("p2-reveal");
    let report;
    function scoreTable(id, rows) {
        table(id,["Slot","Product","Raw rank","Activity","Graph","Total"],
            rows.map((r,i)=>[i+1,r.product,r.rank,r.activity.toFixed(3),r.graph.toFixed(3),
                (r.margin ?? r.score).toFixed(3)]));
    }
    function selectedDay() { return report.days.find(row=>row.day===dates.value); }
    function showCapacity(){
        const budget=$("p2-capacity").value, day=selectedDay();
        const totals=report.capacity[budget], queues=day.capacity_queues[budget];
        const percent=n=>(100*n).toFixed(3)+"%";
        table("p2-cap-summary",["Policy","Investigations","Campaigns caught","Precision","Recall","F1","Accuracy"],
            ["tree_cycle","activity_only"].map(name=>{
                const m=totals[name];
                return [labels[name],m.alerts,m.captured+" / "+m.campaigns,percent(m.precision),
                        percent(m.recall),percent(m.f1),percent(m.accuracy)];
            }));
        $("p2-cap-day").textContent=day.day+" · "+budget+" daily slots";
        table("p2-cap-queues",["Slot","Three-model nominations","Activity only"],
            queues.tree_cycle.map((p,i)=>[i+1,p,queues.activity_only[i] || "—"]));
    }
    function update() {
        showCapacity();
        const row=selectedDay(), method=methods.value;
        scoreTable("p2-combined",row.contributions);
        if(method==="eligible_cycle"){
            table("p2-control",["Slot","Product","Nominated by","Source rank"],row.nominations.map(
                (r,i)=>[i+1,r.product,labels[r.nominator] || "Combined model",r.source_rank]));
        } else {
            table("p2-control",["Slot","Product"],row.queues[method].map((p,i)=>[i+1,p]));
        }
        const main=report.results.two_branch, control=report.results[method];
        $("p2-totals").textContent="Across all 33 dates, the combined model captured "+main.captured+
            " of "+main.campaigns+" documented campaigns. This detector captured "+control.captured+".";
        const classification=report.classification;
        const formatPercent=n=>(100*n).toFixed(3)+"%";
        const names=[...new Set([method,"tree_cycle","no_alerts"])];
        table("p2-metrics",["Policy","F1","Accuracy","Recall","TP","FP","TN","FN"],names.map(name=>{
            const m=classification.methods[name];
            return [labels[name] || "No alerts",formatPercent(m.f1),formatPercent(m.accuracy),
                    formatPercent(m.recall),m.tp,m.fp,m.tn,m.fn];
        }));
        $("p2-metric-note").textContent=fmt(classification.labeled_positive_days)+" of "+
            fmt(classification.product_days)+" eligible product-days preceded a documented recruitment post by 1–7 days. Unrecorded outcomes are unverified.";
        reveal.setAttribute("aria-expanded","false");
        reveal.textContent="Reveal following week";
        $("p2-outcome").textContent="";
    }
    reveal.onclick=()=>{
        const row=selectedDay();
        if(reveal.getAttribute("aria-expanded")==="true"){update();return;}
        const outcome=method=>{
          const hits=row.queues[method].filter(p=>{
            const days=(Date.parse(report.outcomes[p])-Date.parse(row.day))/86400000;
            return days>=1 && days<=7;
        });
        return hits.length?hits.map(p=>p+" Â· "+report.outcomes[p]).join(" / "):
            "No documented matches.";
        };
        $("p2-outcome").textContent="Combined queue: "+outcome("two_branch")+" | "+labels[methods.value]+": "+outcome(methods.value);
        reveal.setAttribute("aria-expanded","true");reveal.textContent="Hide following week";
    };
    function syncLiveBudget(){
        const variable=["tree_cycle","activity_only"].includes($("p2-policy").value);
        if(!variable) $("p2-live-budget").value="5";
        $("p2-live-budget").disabled=!variable;
    }
    $("p2-policy").onchange=syncLiveBudget;
    syncLiveBudget();
    async function run(upload) {
        const status=$("p2-status");
        $("p2-policy").disabled=$("p2-live-budget").disabled=true;
        $("p2-run").disabled=$("p2-upload").disabled=true;
        $("p2-live").replaceChildren();status.textContent="Scoring reviewsâ€¦";
        try {
            let route="phase2/closing-replay", options={method:"POST"};
            if(upload){
                const file=$("p2-file").files[0];
                if(!file) throw Error("Choose a JSON file first.");
                const payload=JSON.parse(await file.text());
                route="phase2/forecast";options={method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)};
            }
            const policy=$("p2-policy");
            const result=await api(route+"?policy="+encodeURIComponent(policy.value)+"&budget="+$("p2-live-budget").value,options);
            status.textContent=policy.selectedOptions[0].text+" Â· "+result.as_of+" Â· "+fmt(result.reviews_used)+" reviews Â· "+
                fmt(result.eligible_products)+" eligible products Â· "+result.queue.length+" alerts";
            scoreTable("p2-live",result.queue);
        } catch(error){status.textContent=error.message;}
        finally{$("p2-policy").disabled=false;syncLiveBudget();$("p2-run").disabled=$("p2-upload").disabled=false;}
    }
    $("p2-run").onclick=()=>run(false);$("p2-upload").onclick=()=>run(true);
    reveal.disabled=true;
    api("phase2/development").then(data=>{
        report=data;
        for(const row of data.days) dates.add(new Option(row.day,row.day));
        for(const [id,label] of Object.entries(labels)) methods.add(new Option(label,id));
        dates.value="2020-03-17";dates.onchange=methods.onchange=update;
        $("p2-capacity").onchange=showCapacity;reveal.disabled=false;update();
    }).catch(error=>{$("p2-combined").textContent=error.message;});
})();
