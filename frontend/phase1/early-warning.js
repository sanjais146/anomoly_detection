"use strict";
(async function initEarlyWarning() {
    try {
        const [data,audit] = await Promise.all(["early-warning","forecast-audit"].map(name=>api("assets/phase1/"+name+".json")));
        const names={learned:"Trained gradient-boosted ranker",volume:"Review-volume ratio",overlap:"Adjusted reviewer overlap",fusion:"Equal-weight rank fusion",tgat:"Latest available TGAT score"};
        const select = $("warning-date");
        const reveal = $("warning-reveal");
        const product = $("warning-product");
        const comparator = $("warning-comparator");
        Object.entries(names).forEach(([key,label])=>comparator.add(new Option(label,key)));
        comparator.value = "volume";
        function showEvidence() {
            const c = audit.cases[select.value][product.value];
            const scenarios = {volume:"Match last week's volume",ratings:"Mask recent ratings",coordination:"Remove overlap features"};
            $("warning-agreement").textContent = "Selected this day by "+c.methods.map(k=>names[k]).join(", ")+".";
            const rows = [["Observed inputs",c.score.toFixed(5),"—"]];
            for(const [key,label] of Object.entries(scenarios)) {
                const diff=c.scenarios[key]-c.score;
                rows.push([label,c.scenarios[key].toFixed(5),(diff>0?"+":"")+diff.toFixed(5)]);
            }
            table("warning-scenarios",["Scenario","Score","Change"],rows);
            plot("warning-history","line",c.history.map(row=>row[0].slice(5)),[
                {label:"Trailing week",data:c.history.map(row=>row[1]),borderColor:"#5746ae",pointRadius:3},
                {label:"Previous week",data:c.history.map(row=>row[2]),borderColor:"#148176",pointRadius:3}]);
        }
        function showLedger() {
            const d = data.days[select.selectedIndex];
            const revealed = reveal.getAttribute("aria-expanded")==="true";
            const headings = ["Slot","Product","On learned watchlist"];
            if(revealed) headings.push("Recruitment in window");
            const rows=audit.ledger[comparator.value][d.day].map((p,i)=>{
                const cells = [i+1,p,d.queue.some(q=>q.product===p)?"Yes":"No"];
                if(revealed) cells.push(data.outcomes[p]>d.day && data.outcomes[p]<=d.as_of_plus_seven?data.outcomes[p]:"Unverified");
                return cells;
            });
            table("warning-ledger",headings,rows);
        }
        data.days.forEach(d=>select.add(new Option(d.day,d.day)));
        function display(showOutcomes) {
            const d = data.days[select.selectedIndex];
            $("warning-window").textContent = "Evidence through "+d.day+" · Outcome window ends "+d.as_of_plus_seven+". Rank is among visible products before cooldown. Reviews compare the last two seven-day windows.";
            const headings = ["Product","Rank","Previous replay rank","Last review","Reviews this week / prior","Maximum shared reviewers","Adjusted-overlap partner"];
            if (showOutcomes) headings.push("Documented recruitment");
            const inWindow = p=>data.outcomes[p]>d.day && data.outcomes[p]<=d.as_of_plus_seven;
            table("warning-list",headings,d.queue.map(q=>{
                const cells = [q.product,q.rank,q.previous_rank ?? "—",q.last_review,q.recent+" / "+q.previous,q.shared,q.partner ?? "—"];
                if(showOutcomes) cells.push(inWindow(q.product)?data.outcomes[q.product]:"Unverified in window");
                return cells;
            }));
            const hits = d.queue.filter(q=>inWindow(q.product)).length;
            const all = Object.keys(data.outcomes).filter(inWindow);
            const selected = new Set(d.queue.map(q=>q.product));
            const missed = all.filter(p=>!selected.has(p));
            const result = $("warning-outcomes");
            result.replaceChildren();
            if(showOutcomes) {
                result.append(element("p",hits+" watchlisted products had a recorded recruitment post. "+missed.length+" other labeled products had posts in the same window."));
                if(missed.length) {
                    const details = document.createElement("details");
                    details.append(element("summary","Show products missed by this daily list"),element("p",missed.join(", ")));
                    result.append(details);
                }
            }
            reveal.textContent = showOutcomes ? "Hide outcomes" : "Reveal next seven days";
            reveal.setAttribute("aria-expanded",String(showOutcomes));
            showLedger();
        }
        function showDate() {
            const day = data.days[select.selectedIndex];
            product.replaceChildren(...day.queue.map(q=>new Option(q.product,q.product)));
            display(false);
            showEvidence();
        }
        product.onchange=showEvidence;
        comparator.onchange=showLedger;
        select.onchange=showDate;
        reveal.onclick=()=>display(reveal.getAttribute("aria-expanded")!=="true");
        showDate();
        const buckets={outside_risk_set:"Never in the eligible product set",top_five_on_cooldown:"Ranked 1–5 during cooldown",rank_6_to_25:"Best rank 6–25",below_top_25:"Best rank 26 or lower"};
        table("warning-miss-ranks",["Best opportunity","Missed products"],Object.entries(buckets).map(([key,label])=>[label,audit.misses[key] ?? 0]));
        const random=audit.random;
        $("warning-random").textContent = "Random selection at the same workload captured an average of "+random.mean.toFixed(2)+" campaigns in "+random.trials+" simulated queues. The middle 95% captured "+random.central_range.join(" to ")+".";
        $("warning-benchmark-period").textContent = data.test.join(" through ")+" · Development holdout · Five alerts per day per detector. Lead time uses the earliest correct warning per captured product.";
        table("warning-benchmark",["Detector","Captured / campaigns","Missed","Median days in advance","Alerts"],Object.entries(data.results).map(([k,r])=>[names[k],r.captured+" / "+r.campaigns,r.missed,r.median_lead ?? "—",r.alerts]));
    } catch (error) { fail(error); }
})();
