/* R49: local-only capacity price preview. All values come from the visible offer's data attributes. */
(() => {
  "use strict";
  const root = document.querySelector("[data-capacity-estimator]");
  if (!root) return;
  const keys = ["users", "concurrent", "file", "db", "cpu", "memory"];
  const read = el => Object.fromEntries(["price", ...keys].map(k => [k, Number(el.dataset["capacity" + k[0].toUpperCase() + k.slice(1)])]));
  const plans = Array.from(document.querySelectorAll("[data-capacity-plan]"), el => ({ id: el.dataset.capacityPlan, name: el.querySelector("h2").textContent, ...read(el) }));
  const fields = Array.from(root.querySelectorAll("[data-capacity-pack]"), el => ({ el, ...read(el) }));
  const select = document.getElementById("capacity-plan");
  const totalEl = document.getElementById("capacity-total");
  const allowances = document.getElementById("capacity-allowances");
  const advice = document.getElementById("capacity-advice");
  const fmt = n => new Intl.NumberFormat("en-ZA", { style: "currency", currency: "ZAR" }).format(n);
  let current = null;
  function calculate() {
    const plan = plans.find(p => p.id === select.value);
    if (!plan || fields.some(f => !Number.isInteger(f.el.valueAsNumber) || f.el.valueAsNumber < 0 || f.el.valueAsNumber > 99)) {
      current = null;
      totalEl.textContent = "Enter valid quantities";
      allowances.replaceChildren();
      advice.textContent = "Use whole numbers from 0 to 99 for every pack.";
      document.getElementById("capacity-to-savings").disabled = true;
      return;
    }
    const result = { ...plan };
    for (const f of fields) {
      const quantity = f.el.valueAsNumber;
      for (const k of ["price", ...keys]) result[k] += quantity * f[k];
    }
    current = result;
    totalEl.textContent = fmt(result.price);
    const lines = [
      result.users + " named users / " + result.concurrent + " concurrent users",
      result.file + " GB files / " + result.db + " GB database",
      result.cpu + " vCPU-hours / " + result.memory + " GiB-hours per month"
    ];
    allowances.replaceChildren(...lines.map(line => {
      const li = document.createElement("li");
      li.textContent = line;
      return li;
    }));
    // Compare alternative base-only plans against the full selected envelope, not price alone.
    const alternative = plans.filter(p => p.id !== plan.id && p.price < result.price && keys.every(k => p[k] >= result[k])).sort((a,b) => a.price-b.price)[0];
    advice.textContent = alternative
      ? alternative.name + " alone covers this entire proposed envelope and would cost " + fmt(result.price - alternative.price) + " less per month. Switching is optional."
      : "Keep " + plan.name + " with the selected packs if this envelope suits you. No compulsory tier upgrade. Compare alternative combinations before committing.";
    document.getElementById("capacity-to-savings").disabled = false;
  }
  root.addEventListener("input", calculate);
  root.addEventListener("change", calculate);
  document.getElementById("capacity-reset").addEventListener("click", () => {
    for (const f of fields) f.el.value = "0";
    calculate();
  });
  document.getElementById("capacity-to-savings").addEventListener("click", () => {
    if (!current) return;
    const field = document.getElementById("cost-turbine");
    field.value = String(current.price);
    field.dispatchEvent(new Event("input", { bubbles: true }));
    location.hash = "savings";
    field.focus({ preventScroll: true });
  });
  calculate();
})();
