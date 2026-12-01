"use strict";
(async function rollingEvaluation() {
    const methodNames = {
        pairwise:"Pairwise logistic ranker", pointwise:"Pointwise logistic classifier",
        boosted:"Refitted boosted trees", volume:"Review-volume ratio", overlap:"Adjusted overlap",
        fusion:"Equal-weight rank fusion", tgat:"Latest TGAT score"
    };
    const inputs = ["Recent review count","Previous review count","Volume ratio","Recent mean rating",
        "Five-star share","Days since review","Distinct reviewers","Maximum shared reviewers",
        "Adjusted overlap","Rating availability"];
    const dayMs = 86400000;
    try {
        const [data,uncertainty] = await Promise.all(["rolling-forecast","rolling-uncertainty"]
            .map(name=>api("assets/phase1/"+name+".json")));
        const period = $("rolling-period"), date = $("rolling-date"), method = $("rolling-method");
        const product = $("rolling-product"), reveal = $("rolling-reveal");
        let lookupRequest = 0;
        async function lookup() {
            const request = ++lookupRequest;
            const asin = $("rolling-asin").value.trim();
            $("rolling-trace").replaceChildren();
            $("rolling-inputs").replaceChildren();
            if(!asin) {
                $("rolling-status").textContent = "Enter a product ASIN.";
                return;
            }
            $("rolling-status").textContent = "Looking up product…";
            try {
                const query = new URLSearchParams({day:date.value,product:asin});
                const record = await api("forecast/product?"+query);
                if(request!==lookupRequest) return;
                const current = record.trace.at(-1);
                let status = "Outside the trailing 28-day candidate set on "+record.as_of+".";
                if(record.evidence) {
                    const decision = current.slot ? "Selected in slot "+current.slot : current.cooldown ?
                        "Unavailable during the seven-day cooldown" : "Below the five available slots";
                    status = decision+". Rank "+current.rank+" of "+current.candidates+".";
                }
                $("rolling-status").textContent = record.product+" · "+status;
                if(record.evidence) {
                    const e = record.evidence;
                    const values = data.features.map((key,i)=>{
                        const raw = key==="rating_available" ? Number(e.features.mean_stars!==null) : e.features[key];
                        return [inputs[i],raw===null?"Unavailable":Number(raw.toFixed(3)),e.contributions[key]];
                    }).sort((a,b)=>Math.abs(b[2])-Math.abs(a[2]));
                    table("rolling-inputs",["As-of input","Observed value","Signed score contribution"],
                        values.map(([label,value,c])=>[label,value,c.toFixed(3)]));
                }
                table("rolling-trace",["Eligible replay day","Rank","Candidates","Queue decision"],
                    record.trace.slice().reverse().map(r=>[r.day,r.rank,r.candidates,r.slot?"Slot "+r.slot:r.cooldown?"Cooldown":"Outside queue"]));
            } catch(error) { if(request===lookupRequest) $("rolling-status").textContent=error.message; }
        }
        const foldLabel = f=>f.start+" through "+f.end;
        period.add(new Option("All 33 forecast dates","all"));
        data.folds.forEach((f,i)=>period.add(new Option(foldLabel(f),String(i))));
        period.add(new Option("April comparison with cooldown reset","reset"));
        data.days.forEach(d=>date.add(new Option(d.day,d.day)));
        Object.entries(methodNames).forEach(([k,name])=>method.add(new Option(name,k)));
        const challenger = $("rolling-challenger");
        for(const key of ["pointwise","boosted","pairwise","volume","overlap","fusion"]) {
            challenger.add(new Option(methodNames[key],key));
        }
        function firstWarnings(key) {
            const warnings = new Map();
            for(const day of data.days) {
                for(const asin of day.queues[key]) {
                    const lead = (Date.parse(data.outcomes[asin])-Date.parse(day.day))/dayMs;
                    if(lead>=1 && lead<=7 && !warnings.has(asin)) warnings.set(asin,day.day);
                }
            }
            return warnings;
        }
        function replayButton(day,key,asin) {
            if(!day) return "—";
            const button = document.createElement("button");
            button.type = "button";
            button.className = "btn btn-outline";
            button.textContent = day;
            button.setAttribute("aria-label","Replay "+methodNames[key]+" queue for "+asin+" on "+day);
            button.onclick = ()=>{
                date.value = day;
                method.value = key;
                $("rolling-asin").value = asin;
                showDay();
                reveal.focus();
            };
            return button;
        }
        function compareWithTgat() {
            const key = challenger.value;
            const model = firstWarnings(key), baseline = firstWarnings("tgat");
            const products = [...new Set([...model.keys(),...baseline.keys()])].sort(
                (a,b)=>data.outcomes[a].localeCompare(data.outcomes[b]) || a.localeCompare(b));
            const shared = model.size+baseline.size-products.length;
            $("rolling-paired-summary").textContent = "Across all "+data.days.length+" days: "+
                (model.size-shared)+" campaigns caught only by "+methodNames[key]+", "+
                (baseline.size-shared)+" only by TGAT, "+shared+" by both, and "+
                (data.results.tgat.campaigns-products.length)+" by neither. Each detector issued "+
                data.results[key].alerts+" alerts.";
            table("rolling-paired-cases",["Product","Documented recruitment","First warning · "+methodNames[key],"First warning · TGAT"],
                products.map(p=>[p,data.outcomes[p],replayButton(model.get(p),key,p),replayButton(baseline.get(p),"tgat",p)]));
        }
        challenger.onchange = compareWithTgat;
        compareWithTgat();
        function benchmark() {
            let sample = data;
            let message = "Cooldown carries across all four refits.";
            if(period.value==="reset") {
                sample = data.april_reset;
                message = "April 6–17 with fresh cooldown histories, for comparison with the archived 12-day study.";
            } else if(period.value!=="all") {
                sample = data.folds[Number(period.value)];
                message = "Training decisions "+sample.train_start+" through "+sample.train_end+
                    ". Outcome windows matured by "+sample.matured_through+". Cooldown carries across refits.";
            }
            $("rolling-scope").textContent = message+" "+sample.eligible+" of "+sample.results.volume.campaigns+
                " documented campaigns appeared in a candidate set during the advance window.";
            table("rolling-results",["Detector","Captured","Missed","Capture","Median lead (days)","Issued alerts"],
                Object.entries(sample.results).map(([k,r])=>[methodNames[k],r.captured,r.missed,pct(r.captured/r.campaigns),r.median_lead ?? "—",r.alerts]));
        }
        function showQueue() {
            const d = data.days[date.selectedIndex];
            const fold = data.folds.find(f=>f.start<=d.day && d.day<=f.end);
            const modelInfo = ["pointwise","pairwise","boosted"].includes(method.value)
                ? "Last training decision date "+fold.train_end+". Labels matured through "+fold.matured_through+"."
                : method.value==="tgat" ? "Uses the frozen February TGAT checkpoint." : "Uses a fixed ranking rule.";
            $("rolling-fit").textContent = d.risk_set+" eligible products. "+modelInfo+
                " This queue uses the continuous cooldown history.";
            const exposed = reveal.getAttribute("aria-expanded")==="true";
            const headers = ["Investigation slot","Product"];
            if(exposed) headers.push("Recruitment within seven days");
            table("rolling-queue",headers,d.queues[method.value].map((p,i)=>{
                const row = [i+1,p];
                if(exposed) {
                    const lead = (Date.parse(data.outcomes[p])-Date.parse(d.day))/dayMs;
                    row.push(lead>=1 && lead<=7 ? data.outcomes[p]+" ("+lead+" days ahead)" : "Unverified in window");
                }
                return row;
            }));
        }
        function explain() {
            const d = data.days[date.selectedIndex];
            const e = d.explanations[product.value];
            $("rolling-margin").textContent = "Rank "+e.rank+" among "+d.risk_set+" before cooldown. "+
                "The signed feature contributions sum to the ranking score of "+e.margin.toFixed(3)+
                ". Positive values raise the score relative to the training average.";
            const rows = e.contributions.map((v,i)=>[inputs[i],v]);
            rows.sort((a,b)=>Math.abs(b[1])-Math.abs(a[1]));
            table("rolling-contributions",["Input","Contribution to score"],rows.map(([name,v])=>[name,v.toFixed(3)]));
        }
        function resetReveal() {
            reveal.setAttribute("aria-expanded","false");
            reveal.textContent = "Reveal next seven days";
        }
        function showDay() {
            resetReveal();
            const d = data.days[date.selectedIndex];
            product.replaceChildren(...d.queues.pairwise.map(p=>new Option(p,p)));
            if(!$("rolling-asin").value) $("rolling-asin").value=product.value;
            showQueue();
            explain();
            lookup();
        }
        reveal.onclick=()=>{
            const exposed = reveal.getAttribute("aria-expanded")==="false";
            reveal.setAttribute("aria-expanded",String(exposed));
            reveal.textContent = exposed ? "Hide outcomes" : "Reveal next seven days";
            showQueue();
        };
        date.onchange=showDay;
        method.onchange=()=>{resetReveal();showQueue();};
        product.onchange=explain;
        $("rolling-search").onsubmit=event=>{event.preventDefault();lookup();};
        $("rolling-demo").onclick=()=>{
            date.value="2020-04-09";
            method.value="pairwise";
            $("rolling-asin").value="B083BC2VWW";
            showDay();
            product.value="B083BC2VWW";
            explain();
            reveal.scrollIntoView({block:"center"});
            reveal.focus({preventScroll:true});
        };
        period.onchange=benchmark;
        $("rolling-uncertainty-note").textContent="Paired differences across "+uncertainty.campaigns+
            " recruitment-labeled products. Intervals resample seven-day blocks of recruitment dates. "+
            uncertainty.full_window_campaigns+" campaigns had all seven decision dates in the replay.";
        table("rolling-uncertainty",["Detector","Only this method","Only volume","Both","Gain (pp)","95% interval (pp)","Hits with full window"],
            Object.entries(uncertainty.methods).map(([k,s])=>[methodNames[k],s.method_only,s.volume_only,s.both,
                s.difference_pp.toFixed(2),s.interval_pp.map(x=>x.toFixed(2)).join(" to "),s.full_window_hits]));
        benchmark();
        showDay();
    } catch(error) { fail(error); }
})();
