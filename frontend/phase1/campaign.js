"use strict";
(async function campaignReplay() {
    const names = {adjusted_overlap:"Adjusted reviewer overlap", raw_overlap:"Raw reviewer overlap", volume_burst:"Review-volume spike", tgat:"Mean TGAT anomaly score"};
    const select = $("campaign-day");
    let network;
    function showCase(item) {
        $("campaign-queue").querySelectorAll("button").forEach(button=>{
            button.setAttribute("aria-pressed",String(button.textContent===item.product));
        });
        const evidence = item.evidence;
        facts("campaign-details", [["Product",item.product],["Coordination score",item.score.toFixed(3)],
            ["First positive score in replay",item.first_signal || "None"],["Partner product",evidence?.partner || "None"],
            ["Weighted overlap",evidence?.weighted.toFixed(3) || "0"],["Expected overlap",evidence?.expected.toFixed(3) || "—"]]);
        network?.destroy();
        network = null;
        $("campaign-graph").replaceChildren();
        $("campaign-events").replaceChildren();
        const button = $("campaign-remove");
        button.hidden = !evidence;
        $("campaign-effect").textContent = item.score ? "" : "Allocated to fill the daily budget. No positive coordination score.";
        if (!evidence) return;
        const reviewers = evidence.reviewers;
        const aliases = new Map(reviewers.map((r,i)=>[r.id,"Reviewer "+(i+1)]));
        const timeline = reviewers.flatMap(r=>[[r.focal_day,aliases.get(r.id),item.product],[r.partner_day,aliases.get(r.id),evidence.partner]]);
        timeline.sort((a,b)=>a[0].localeCompare(b[0]));
        table("campaign-events",["Date","Reviewer","Product"],timeline);
        const nodes = [item.product,evidence.partner].map(id=>({id,label:id,shape:"box",color:"#68d4bf"}));
        const edges = [];
        reviewers.forEach(r=>{
            nodes.push({id:r.id,label:aliases.get(r.id),color:"#c5d7f8"});
            edges.push({from:r.id,to:item.product},{from:r.id,to:evidence.partner});
        });
        network = new vis.Network($("campaign-graph"),{nodes,edges},{height:"260px",physics:{stabilization:{iterations:80}}});
        let removed = false;
        button.textContent = "Remove strongest reviewer";
        button.onclick = ()=>{
            removed = !removed;
            button.textContent = removed ? "Restore reviewer" : "Remove strongest reviewer";
            $("campaign-effect").textContent = removed ? "After removing "+aliases.get(evidence.omitted)+" across the window, the recomputed score is "+evidence.without_score.toFixed(3)+". Best remaining partner: "+(evidence.without_partner || "none")+"." : "Original evidence restored.";
        };
    }
    try {
        const replay = await api("assets/phase1/campaign-replay.json");
        const budgets = Object.keys(replay.workload).sort((a,b)=>Number(a)-Number(b));
        const colors = ["#5c48b9","#a04a77","#148176","#57667c"];
        plot("capacity-chart","line",budgets.map(k=>k+" slots"),Object.entries(names).map(([key,label],i)=>({
            label,data:budgets.map(k=>replay.workload[k][key].captured),
            borderColor:colors[i],backgroundColor:colors[i],pointRadius:4,borderWidth:2
        })));
        const workspaceDay = $("workspace-day");
        for (const control of [select,workspaceDay]) {
            replay.days.forEach(d=>control.add(new Option(d.day,d.day)));
        }
        $("workspace-period").textContent = "Amazon campaign development replay · "+replay.start+" through "+replay.end;
        $("workspace-campaigns").textContent = replay.results.adjusted_overlap.campaigns;
        $("workspace-eligible").textContent = replay.diagnostics.eligible_campaigns;
        $("workspace-budget").textContent = replay.budget;
        $("workspace-days").textContent = replay.days.length;
        $("workspace-horizon").textContent = "Within seven days of recruitment at "+replay.budget+" daily slots.";
        facts("workspace-captures",Object.entries(replay.results).sort((a,b)=>b[1].captured-a[1].captured)
            .map(([method,r])=>[names[method],r.captured]));
        select.selectedIndex = Math.max(0,replay.days.findIndex(d=>d.queue.some(q=>q.score>0)));
        function showDay() {
            const day = replay.days[select.selectedIndex];
            $("campaign-risk").textContent = day.risk_set+" active products with prior history before cooldown.";
            workspaceDay.value = day.day;
            for (const id of ["campaign-queue","workspace-queue"]) {
                table(id,["Product","Score","Reviews today"],day.queue.map(item=>{
                    const b=element("button",item.product);
                    b.className="btn btn-outline";
                    b.onclick=()=>{
                        if (id==="workspace-queue") navigate("campaigns");
                        showCase(item);
                    };
                    return [b,item.score.toFixed(3),item.reviews_today];
                }));
            }
            showCase(day.queue[0]);
        }
        select.onchange = showDay;
        workspaceDay.onchange = ()=>{select.value=workspaceDay.value;showDay();};
        $("campaign-period").textContent = replay.start+" through "+replay.end+" · "+replay.budget+" slots per day · "+replay.cooldown+" days between alerts for the same product.";
        table("campaign-results",["Detector","Captured / campaigns","Capture","Missed","Median days","Alerts"],Object.entries(replay.results).map(([key,r])=>[names[key],r.captured+" / "+r.campaigns,pct(r.capture_rate),r.missed,r.median_detected_delay ?? "—",r.alerts]));
        const comparison = replay.diagnostics;
        $("campaign-coverage").textContent = comparison.eligible_campaigns+" campaigns had an eligible product-day during the detection window. Adjusted overlap and volume both captured "+comparison.both+" campaigns. Adjusted overlap alone captured "+comparison.overlap_only+" and volume alone captured "+comparison.volume_only+".";
        const capacity = $("campaign-capacity");
        Object.keys(replay.workload).forEach(k=>capacity.add(new Option(k,k)));
        capacity.value = String(replay.budget);
        function showWorkload() {
            table("campaign-workload",["Detector","Captured","Missed","Alerts reviewed","Median delay (days)"],
                Object.entries(replay.workload[capacity.value]).map(([key,r])=>
                    [names[key],r.captured,r.missed,r.alerts,r.median_detected_delay ?? "—"]));
        }
        capacity.onchange = showWorkload;
        showWorkload();
        const misses = replay.miss_reasons;
        table("campaign-misses",["Observation during detection window","Missed campaigns"],[
            ["No review observed",misses.no_reviews],["Reviews only on a first-seen product day",misses.no_prior_product],
            ["Eligible but no positive coordination score",misses.no_positive_overlap],
            ["Positive coordination score but no alert within the window",misses.positive_unselected]]);
        showDay();
        window.addEventListener("hashchange",()=>{if(location.hash==="#campaigns") requestAnimationFrame(()=>{network?.redraw();network?.fit();});});
    } catch(error) { fail(error); }
})();
