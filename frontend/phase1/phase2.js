"use strict";
(() => {
    const labels = {
        tree_cycle:"Phase 2 � Three-model nominations", daily_tree:"Phase 2 � Within-day boosted ranker",
        interleaved:"Phase 2 · Alternating nominations", reciprocal:"Phase 2 · Reciprocal-rank fusion",
        pointwise:"Phase 1 · Pointwise logistic", boosted:"Phase 1 · Boosted trees",
        pairwise:"Phase 1 · Pairwise logistic", volume:"Phase 1 · Volume", tgat:"Phase 1 · TGAT",
        overlap:"Phase 1 · Reviewer overlap", fusion:"Phase 1 · Rank fusion",
        activity_only:"Phase 2 · Activity only", graph_only:"Phase 2 · Graph only",
        muted_graph:"Phase 2 · Graph score muted"
    };
    const dates=$("p2-date"), methods=$("p2-method"), reveal=$("p2-reveal");
    let report;
    function scoreTable(id, rows) {
        table(id,["Slot","Product","Raw rank","Activity","Graph","Total"],
            rows.map((r,i)=>[i+1,r.product,r.rank,r.activity.toFixed(3),r.graph.toFixed(3),
                (r.margin ?? r.score).toFixed(3)]));
    }
    function selectedDay() { return report.days.find(row=>row.day===dates.value); }
    function update() {
        const row=selectedDay(), method=methods.value;
        scoreTable("p2-combined",row.contributions);
        table("p2-control",["Slot","Product"],row.queues[method].map((p,i)=>[i+1,p]));
        const main=report.results.two_branch, control=report.results[method];
        $("p2-totals").textContent="Across all 33 dates, the combined model captured "+main.captured+
            " of "+main.campaigns+" documented campaigns. This detector captured "+control.captured+".";
        reveal.setAttribute("aria-expanded","false");
        reveal.textContent="Reveal following week";
        $("p2-outcome").textContent="";
    }
    reveal.onclick=()=>{
        const row=selectedDay();
        if(reveal.getAttribute("aria-expanded")==="true"){update();return;}
        const hits=row.queues.two_branch.filter(p=>{
            const days=(Date.parse(report.outcomes[p])-Date.parse(row.day))/86400000;
            return days>=1 && days<=7;
        });
        $("p2-outcome").textContent=hits.length?hits.map(p=>p+" · "+report.outcomes[p]).join(" / "):
            "No documented recruitment post for these five products in the following week.";
        reveal.setAttribute("aria-expanded","true");reveal.textContent="Hide following week";
    };
    async function run(upload) {
        const status=$("p2-status");
        $("p2-policy").disabled=true;
        $("p2-run").disabled=$("p2-upload").disabled=true;
        $("p2-live").replaceChildren();status.textContent="Scoring reviews…";
        try {
            let route="phase2/closing-replay", options={method:"POST"};
            if(upload){
                const file=$("p2-file").files[0];
                if(!file) throw Error("Choose a JSON file first.");
                const payload=JSON.parse(await file.text());
                route="phase2/forecast";options={method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)};
            }
            const policy=$("p2-policy");
            const result=await api(route+"?policy="+encodeURIComponent(policy.value),options);
            status.textContent=policy.selectedOptions[0].text+" · "+result.as_of+" · "+fmt(result.reviews_used)+" reviews · "+
                fmt(result.eligible_products)+" eligible products · "+result.queue.length+" alerts";
            scoreTable("p2-live",result.queue);
        } catch(error){status.textContent=error.message;}
        finally{$("p2-policy").disabled=false;$("p2-run").disabled=$("p2-upload").disabled=false;}
    }
    $("p2-run").onclick=()=>run(false);$("p2-upload").onclick=()=>run(true);
    reveal.disabled=true;
    api("phase2/development").then(data=>{
        report=data;
        for(const row of data.days) dates.add(new Option(row.day,row.day));
        for(const [id,label] of Object.entries(labels)) methods.add(new Option(label,id));
        dates.value="2020-03-17";dates.onchange=methods.onchange=update;
        reveal.disabled=false;update();
    }).catch(error=>{$("p2-combined").textContent=error.message;});
})();
