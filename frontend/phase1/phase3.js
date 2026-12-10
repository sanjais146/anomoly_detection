(() => {
    const get = id => document.getElementById(id);
    const period = get("p3-period"), day = get("p3-day"), reveal = get("p3-reveal");
    let report, sequence = 0, revealed = false;

    function render() {
        if (!report) return;
        const row = report.days[day.selectedIndex];
        for (const name of ["tree_cycle","paths"]) {
            const list = get("p3-" + name);
            list.replaceChildren();
            for (const product of row.queues[name]) {
                const item = document.createElement("li"), e = row.evidence[product];
                item.textContent = product + " · " + e.reviews + " reviews · " + e.paths_used + " paths";
                if (revealed) item.textContent += e.days_to_record
                    ? " · recruitment recorded " + e.days_to_record + " days later"
                    : " · no recruitment recorded in the following week";
                list.append(item);
            }
        }
        reveal.textContent = revealed ? "Hide following week" : "Reveal following week";
    }
    async function load() {
        const current = ++sequence;
        report = null;
        day.replaceChildren();
        for (const id of ["p3-tree_cycle","p3-paths","p3-status"]) get(id).replaceChildren();
        reveal.disabled = true;
        try {
            const response = await fetch("./phase3/evaluation/" + period.value);
            if (!response.ok) throw new Error("This evaluation is unavailable.");
            const result = await response.json();
            if (sequence !== current) return;
            report = result;
            for (const r of result.days) day.add(new Option(r.day,r.day));
            get("p3-status").textContent = "Documented campaigns captured across this period: Phase 2 " +
                result.results.tree_cycle.captured + ", temporal paths " + result.results.paths.captured +
                ", frozen TGAT " + result.results.tgat.captured + ". " + result.eligible_campaigns + " of " +
                result.results.paths.campaigns + " campaigns had an eligible forecast opportunity.";
            revealed = false;
            reveal.disabled = false;
            render();
        } catch (error) {
            if (current === sequence) get("p3-status").textContent = error.message;
        }
    }
    day.onchange = () => { revealed = false; render(); };
    reveal.onclick = () => { revealed = !revealed; render(); };
    period.onchange = load;
    function enter() {
        if (location.hash === "#phase3" && !report) load();
    }
    window.addEventListener("hashchange",enter);
    enter();
})();

