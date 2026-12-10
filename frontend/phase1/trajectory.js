(() => {
    const byId = id => document.getElementById("trajectory-" + id);
    const period = byId("period"), date = byId("date"), reveal = byId("reveal");
    const names = {tree_cycle: "Phase 2 nominations", summaries: "Phase 3 aggregate graph",
        trajectory_logistic: "Phase 3 trajectory logistic", trajectory_tree: "Phase 3 trajectory tree",
        trajectory_fusion: "Phase 3 trajectory fusion", three_state: "Phase 3 three-state model",
        registry_phase2: "Phase 2 with case registry", registry_three_state: "Phase 3 with case registry"};
    let report, visible = false, request = 0;
    const percent = x => (100*x).toFixed(2) + "%";

    function table(target, headers, rows) {
        const element = document.createElement("table");
        element.className = "data-table";
        const head = element.createTHead().insertRow();
        headers.forEach(label => { const th = document.createElement("th"); th.textContent = label; head.append(th); });
        const body = element.createTBody();
        for (const values of rows) {
            const tr = body.insertRow();
            values.forEach(value => { tr.insertCell().textContent = value; });
        }
        target.replaceChildren(element);
    }
    function queue() {
        if (!report || date.selectedIndex < 0) return;
        const row = report.days[date.selectedIndex];
        const selected = byId("policy").value;
        const policies = [selected === "registry_three_state" ? "registry_phase2" : "tree_cycle",selected];
        const lines = row.queues.tree_cycle.map((_,idx) => [idx+1, ...policies.map(k => {
            const p = row.queues[k][idx];
            if (!visible) return p;
            const lead = (Date.parse(report.outcomes[p])-Date.parse(row.day))/86400000;
            return p + (lead >= 1 && lead <= 7 ? " · recorded " + lead + "d later" : " · no matching record");
        })]);
        table(byId("queues"),["Slot", ...policies.map(k=>names[k])],lines);
        reveal.textContent = visible ? "Hide following week" : "Reveal following week";
    }
    async function load() {
        const ticket = ++request;
        report = null;
        reveal.disabled = true;
        date.replaceChildren();
        byId("policy").replaceChildren();
        byId("metrics").replaceChildren();
        byId("queues").replaceChildren();
        byId("status").textContent = "Loading comparison…";
        try {
            const [study, window] = period.value.split("/");
            const r = await fetch("./phase3/" + study + "/evaluation/" + window);
            if (!r.ok) throw new Error("The comparison could not be loaded.");
            const data = await r.json();
            if (ticket !== request) return;
            report = data;
            const baseline = data.results.tree_cycle;
            byId("status").textContent = baseline.campaigns + " documented campaigns · " +
                baseline.alerts + " investigations per policy · " + data.classification.product_days.toLocaleString() +
                " eligible product-days." + (study === "discovery" ? " Registry rows assume cases become known eight days after recruitment." : "");
            const methods = study === "discovery"
                ? ["three_state","registry_phase2","registry_three_state"]
                : [data.selected,...Object.keys(data.results).filter(k => k !== "tree_cycle" && k !== data.selected)];
            for (const name of methods) byId("policy").add(new Option(names[name],name));
            const lines = ["tree_cycle",...methods].map(k => {
                const m = data.classification.methods[k];
                return [names[k],data.results[k].captured,percent(m.precision),percent(m.recall),percent(m.f1)];
            });
            table(byId("metrics"),["Policy","Campaigns caught","Precision","Recall","F1"],lines);
            for (const row of data.days) date.add(new Option(row.day,row.day));
            visible = false;
            reveal.disabled = false;
            queue();
        } catch (err) {
            if (ticket === request) byId("status").textContent = err.message;
        }
    }
    date.onchange = () => { visible = false; queue(); };
    byId("policy").onchange = () => { visible = false; queue(); };
    reveal.onclick = () => { visible = !visible; queue(); };
    period.onchange = load;
    byId("run").onclick = async () => {
        byId("run").disabled = true;
        try {
            const [study,policy] = byId("checkpoint").value.split("/");
            const response = await fetch("./phase3/" + study + "/closing-replay?policy=" + policy);
            if (!response.ok) throw new Error("Could not run the saved model.");
            const r = await response.json();
            byId("live").textContent = r.eligible_products + " eligible products. Ranked queue: " +
                r.queue.map(x=>x.product).join(", ");
        } catch (err) { byId("live").textContent = err.message; }
        finally { byId("run").disabled = false; }
    };
    function enter() { if (location.hash === "#phase3" && !report) load(); }
    window.addEventListener("hashchange",enter);
    enter();
})();

