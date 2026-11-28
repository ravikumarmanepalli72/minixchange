// Live price-trend chart for the selected symbol (plain SVG, no dependencies).
// Polls /api/trend/{symbol} every 3 seconds.
(() => {
  const root = document.getElementById("trend");
  if (!root) return;

  const symbol = root.dataset.symbol;
  const chartEl = root.querySelector(".trend-chart");
  const statsEl = root.querySelector(".trend-stats");
  const priceEl = root.querySelector(".trend-price");
  const liveEl = root.querySelector(".live");
  const buttons = [...root.querySelectorAll(".ranges button")];

  const RANGES = [15, 60, 1440, 0]; // minutes; 0 = all trades
  const POLL_MS = 3000;
  let W = 720, H = 320; // sized to the panel on every draw
  const PAD = { l: 56, r: 14, t: 12, b: 26 };
  const VOL_H = 54, GAP = 10;

  let minutes = 60;
  let firstLoad = true;

  const money = (n) => n.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const hhmm = (d) => d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  const axisTime = (t, withDate) => {
    const d = new Date(t);
    return withDate ? `${d.toLocaleDateString([], { month: "short", day: "numeric" })} ${hhmm(d)}` : hhmm(d);
  };

  function markActive() {
    buttons.forEach((b) => b.classList.toggle("active", Number(b.dataset.min) === minutes));
  }

  async function fetchTrend(mins) {
    const res = await fetch(`/api/trend/${symbol}?minutes=${mins}`, { cache: "no-store" });
    if (!res.ok) throw new Error(res.status);
    return res.json();
  }

  function renderPrice(d) {
    const c = d.current;
    if (!c) {
      priceEl.innerHTML = `<span class="px">—</span><span class="when">No trades yet</span>`;
      return;
    }
    const dir = c.prev_price == null || c.price === c.prev_price ? "" : c.price > c.prev_price ? "up" : "down";
    const arrow = dir === "up" ? "▲ " : dir === "down" ? "▼ " : "";
    const t = new Date(c.at);
    const when = t.toDateString() === new Date().toDateString()
      ? t.toLocaleTimeString()
      : t.toLocaleString([], { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
    priceEl.innerHTML = `<span class="px ${dir}">${arrow}${money(c.price)}</span>` +
                        `<span class="when">Current price · last trade ${when}</span>`;
  }

  function renderStats(d) {
    if (!d.trades) { statsEl.innerHTML = ""; return; }
    const sign = d.change >= 0 ? "+" : "−";
    const cls = d.change >= 0 ? "buy" : "sell";
    const cell = (label, value, c = "") => `<div><span>${label}</span><b class="${c}">${value}</b></div>`;
    statsEl.innerHTML =
      cell("Open", money(d.open)) +
      cell("High", money(d.high)) +
      cell("Low", money(d.low)) +
      cell("Change", `${sign}${money(Math.abs(d.change))} (${sign}${Math.abs(d.change_pct).toFixed(2)}%)`, cls) +
      cell("Volume", d.volume.toLocaleString()) +
      cell("Trades", d.trades.toLocaleString());
  }

  function draw(d) {
    renderPrice(d);
    renderStats(d);
    const pts = d.points.map((p) => ({ t: new Date(p.t).getTime(), price: p.price, qty: p.qty }));
    if (!pts.length) {
      chartEl.innerHTML =
        `<p class="empty muted">No ${symbol} trades in this range yet.<br>` +
        `Place a buy and a sell at the same price to create one.</p>`;
      return;
    }

    W = Math.min(720, Math.max(300, Math.round(chartEl.clientWidth || 720)));
    H = Math.round(W * (W < 500 ? 0.75 : 0.44));

    const now = Date.now();
    let x0, x1;
    if (minutes > 0) {
      x0 = now - minutes * 60000;
      x1 = now;
    } else {
      x0 = pts[0].t;
      x1 = pts[pts.length - 1].t;
      if (x1 - x0 < 60000) { x0 -= 30000; x1 += 30000; }
    }

    const prices = pts.map((p) => p.price);
    let lo = Math.min(...prices), hi = Math.max(...prices);
    const padP = (hi - lo) * 0.15 || Math.max(hi * 0.01, 0.5);
    lo -= padP; hi += padP;
    if (Math.min(...prices) > 0) lo = Math.max(lo, 0); // prices are never negative

    const plotL = PAD.l, plotR = W - PAD.r;
    const priceT = PAD.t, priceB = H - PAD.b - VOL_H - GAP;
    const volB = H - PAD.b;
    const sx = (t) => plotL + ((Math.min(Math.max(t, x0), x1) - x0) / (x1 - x0)) * (plotR - plotL);
    const sy = (v) => priceB - ((v - lo) / (hi - lo)) * (priceB - priceT);
    const maxQty = Math.max(...pts.map((p) => p.qty));
    const up = pts[pts.length - 1].price >= pts[0].price;

    let svg = `<svg class="${up ? "up" : "down"}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Price trend for ${symbol}">`;

    for (let i = 0; i <= 4; i++) {
      const v = lo + ((hi - lo) * i) / 4, y = sy(v);
      svg += `<line class="gl" x1="${plotL}" x2="${plotR}" y1="${y}" y2="${y}"/>` +
             `<text class="axis" x="${plotL - 8}" y="${y + 4}" text-anchor="end">${money(v)}</text>`;
    }
    const longSpan = x1 - x0 > 20 * 3600e3;
    const xTicks = W < 500 ? 2 : 4; // fewer time labels in the narrow panel
    for (let i = 0; i <= xTicks; i++) {
      const t = x0 + ((x1 - x0) * i) / xTicks;
      const anchor = i === 0 ? "start" : i === xTicks ? "end" : "middle";
      svg += `<text class="axis" x="${sx(t)}" y="${H - 8}" text-anchor="${anchor}">${axisTime(t, longSpan)}</text>`;
    }

    const bw = Math.max(2, Math.min(10, ((plotR - plotL) / pts.length) * 0.6));
    for (const p of pts) {
      const h = Math.max(2, (p.qty / maxQty) * VOL_H);
      svg += `<rect class="vol" x="${sx(p.t) - bw / 2}" y="${volB - h}" width="${bw}" height="${h}"/>`;
    }

    // step line: a price holds until the next trade; the last price runs on to "now"
    let line = `M${sx(pts[0].t)},${sy(pts[0].price)}`;
    for (let i = 1; i < pts.length; i++) line += `H${sx(pts[i].t)}V${sy(pts[i].price)}`;
    line += `H${plotR}`;
    svg += `<path class="area" d="${line}V${priceB}H${sx(pts[0].t)}Z"/>` +
           `<line class="lastline" x1="${plotL}" x2="${plotR}" y1="${sy(prices[prices.length - 1])}" y2="${sy(prices[prices.length - 1])}"/>` +
           `<path class="line" d="${line}"/>`;
    if (pts.length <= 80) {
      for (const p of pts) svg += `<circle class="dot" cx="${sx(p.t)}" cy="${sy(p.price)}" r="3"/>`;
    }

    svg += `<line class="cursor" y1="${priceT}" y2="${volB}" visibility="hidden"/>` +
           `<circle class="dot" r="5" visibility="hidden"/>` +
           `<rect class="overlay" x="${plotL}" y="${priceT}" width="${plotR - plotL}" height="${volB - priceT}"/></svg>` +
           `<div class="tip" hidden></div>`;
    chartEl.innerHTML = svg;

    const svgEl = chartEl.querySelector("svg");
    const overlay = chartEl.querySelector(".overlay");
    const cursor = chartEl.querySelector(".cursor");
    const cursorDot = svgEl.querySelector("circle:last-of-type");
    const tip = chartEl.querySelector(".tip");

    overlay.addEventListener("mousemove", (e) => {
      const r = svgEl.getBoundingClientRect();
      const mx = ((e.clientX - r.left) / r.width) * W;
      let best = pts[0];
      for (const p of pts) if (Math.abs(sx(p.t) - mx) < Math.abs(sx(best.t) - mx)) best = p;
      const px = sx(best.t), py = sy(best.price);
      cursor.setAttribute("x1", px); cursor.setAttribute("x2", px);
      cursorDot.setAttribute("cx", px); cursorDot.setAttribute("cy", py);
      cursor.setAttribute("visibility", "visible"); cursorDot.setAttribute("visibility", "visible");
      tip.textContent = `${new Date(best.t).toLocaleTimeString()} · ${money(best.price)} · ${best.qty} shares`;
      tip.style.left = `${(px / W) * r.width}px`;
      tip.style.top = `${(py / H) * r.height}px`;
      tip.hidden = false;
    });
    overlay.addEventListener("mouseleave", () => {
      cursor.setAttribute("visibility", "hidden"); cursorDot.setAttribute("visibility", "hidden");
      tip.hidden = true;
    });
  }

  async function load({ force = false } = {}) {
    if (!force && (document.hidden || chartEl.matches(":hover"))) return; // don't redraw under the cursor
    try {
      let data = await fetchTrend(minutes);
      if (firstLoad) {
        // first view: widen the range until it contains trades
        firstLoad = false;
        let i = RANGES.indexOf(minutes);
        while (!data.points.length && i < RANGES.length - 1) {
          minutes = RANGES[++i];
          data = await fetchTrend(minutes);
        }
        markActive();
      }
      draw(data);
      liveEl.classList.remove("off");
      liveEl.textContent = "● live";
    } catch (err) {
      liveEl.classList.add("off");
      liveEl.textContent = "● offline";
    }
  }

  buttons.forEach((b) =>
    b.addEventListener("click", () => {
      minutes = Number(b.dataset.min);
      firstLoad = false;
      markActive();
      load({ force: true });
    })
  );

  load({ force: true });
  setInterval(load, POLL_MS);
})();
