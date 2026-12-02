(function () {
  "use strict";

  const tbody = document.getElementById("keranjang-tbody");
  const addBtn = document.getElementById("btn-add-keranjang");
  const hargaInp = document.getElementById("harga_per_kg");
  const siklusSel = document.getElementById("id_siklus");

  if (!tbody) return;

  function recalc() {
    let sumBruto = 0;
    let sumTara = 0;
    const rows = tbody.querySelectorAll("tr.basket-row");
    rows.forEach((tr, idx) => {
      tr.querySelector(".basket-idx").textContent = "Keranjang #" + (idx + 1);
      const b = Number(tr.querySelector(".bruto-inp").value || 0);
      const t = Number(tr.querySelector(".tara-inp").value || 0);
      const cell = tr.querySelector(".netto-cell");
      if (b > 0 && t >= 0 && b > t) {
        const net = b - t;
        sumBruto += b;
        sumTara += t;
        cell.innerHTML = net.toLocaleString("id-ID", { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + " kg";
      } else {
        cell.innerHTML = '<span class="badge badge-danger">Tara >= Bruto</span>';
      }
    });

    const netTotal = Math.max(0, sumBruto - sumTara);
    const harga = Number(hargaInp ? hargaInp.value : 0);
    const totalRp = netTotal * harga;

    document.getElementById("sum-bt").textContent =
      sumBruto.toLocaleString("id-ID", { minimumFractionDigits: 1, maximumFractionDigits: 1 }) +
      " kg / " +
      sumTara.toLocaleString("id-ID", { minimumFractionDigits: 1, maximumFractionDigits: 1 }) +
      " kg";
    document.getElementById("sum-netto").textContent =
      netTotal.toLocaleString("id-ID", { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + " kg";
    document.getElementById("sum-rp").textContent = "Rp " + Math.round(totalRp).toLocaleString("id-ID");

    const opt = siklusSel ? siklusSel.options[siklusSel.selectedIndex] : null;
    if (opt) {
      const pakan = Number(opt.dataset.pakan || 0);
      const benih = Number(opt.dataset.benih || 0);
      const fcrEl = document.getElementById("sum-fcr");
      if (netTotal > benih) {
        fcrEl.textContent = (pakan / (netTotal - benih)).toFixed(2);
      } else {
        fcrEl.textContent = "Butuh panen > " + benih.toFixed(1) + " kg";
      }
    }
  }

  addBtn.addEventListener("click", () => {
    const tr = document.createElement("tr");
    tr.className = "basket-row";
    tr.innerHTML = `
      <td class="basket-idx">Keranjang</td>
      <td><input type="number" step="0.1" name="bruto" class="compact-input bruto-inp" value="200.0" style="width:92px" required></td>
      <td><input type="number" step="0.1" name="tara" class="compact-input tara-inp" value="15.0" style="width:82px" required></td>
      <td class="num netto-cell">185,0 kg</td>
      <td><button type="button" class="btn btn-danger-ghost btn-del-row">Hapus</button></td>
    `;
    tbody.appendChild(tr);
    recalc();
  });

  tbody.addEventListener("input", recalc);
  tbody.addEventListener("click", (e) => {
    const btn = e.target.closest(".btn-del-row");
    if (!btn) return;
    if (tbody.querySelectorAll("tr.basket-row").length <= 1) return;
    btn.closest("tr.basket-row").remove();
    recalc();
  });
  if (hargaInp) hargaInp.addEventListener("input", recalc);
  if (siklusSel) siklusSel.addEventListener("change", recalc);

  recalc();
})();
