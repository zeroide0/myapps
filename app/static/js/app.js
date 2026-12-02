(function () {
  "use strict";

  const sel = document.getElementById("id_siklus");
  const beratInp = document.getElementById("berat_pakan_kg");
  const btnD3 = document.getElementById("btn-apply-d3");
  const alertEl = document.getElementById("js-overfeed-alert");
  const wrapEl = document.getElementById("overfeed-wrap");

  if (!sel || !beratInp) return;

  function refreshCalc() {
    const opt = sel.options[sel.selectedIndex];
    if (!opt) return;
    const pop = Number(opt.dataset.pop || 0);
    const bio = Number(opt.dataset.bio || 0);
    const d3 = Number(opt.dataset.d3 || 0);
    const d4 = Number(opt.dataset.d4 || 0);

    document.getElementById("ssr-pop").textContent = pop.toLocaleString("id-ID") + " ekor";
    document.getElementById("ssr-bio").textContent = bio.toLocaleString("id-ID", { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + " kg";
    document.getElementById("ssr-d3").textContent = d3.toLocaleString("id-ID", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + " kg/hari";
    document.getElementById("ssr-d4").textContent = d4.toLocaleString("id-ID", { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + " kg/hari";
    checkWeight(d4);
  }

  function checkWeight(d4) {
    const val = Number(beratInp.value || 0);
    if (val > 0 && d4 > 0 && val > d4) {
      alertEl.textContent = "Peringatan Overfeeding (BR-02): Berat " + val.toFixed(2) + " kg melebihi batas 4% biomassa (" + d4.toFixed(2) + " kg).";
      alertEl.hidden = false;
      wrapEl.hidden = false;
    } else if (beratInp.value.trim() !== "" && val > 0) {
      alertEl.hidden = true;
    }
  }

  sel.addEventListener("change", refreshCalc);
  beratInp.addEventListener("input", () => {
    const opt = sel.options[sel.selectedIndex];
    checkWeight(Number(opt ? opt.dataset.d4 : 0));
  });
  if (btnD3) {
    btnD3.addEventListener("click", () => {
      const opt = sel.options[sel.selectedIndex];
      if (!opt) return;
      beratInp.value = Number(opt.dataset.d3 || 0).toFixed(2);
      checkWeight(Number(opt.dataset.d4 || 0));
    });
  }

  refreshCalc();
})();
