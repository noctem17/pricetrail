// Gráfica de evolución de precios: pide los datos a la API JSON del servidor
// (/api/products/<id>/history) y los dibuja con Chart.js.

(function () {
  const canvas = document.getElementById("price-chart");
  if (!canvas || typeof Chart === "undefined") return;

  const css = getComputedStyle(document.documentElement);
  const token = (name) => css.getPropertyValue(name).trim();

  // El color sigue a la tienda, no a su posición en la lista.
  const STORE_COLORS = { olimpica: "--series-1", panamericana: "--series-2", jumbo: "--series-3", alkosto: "--series-4" };
  const FALLBACK = ["--series-1", "--series-2", "--series-3", "--series-4"];

  const cop = (value) =>
    value == null ? "—" : "$" + Math.round(value).toLocaleString("es-CO");

  const MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
  const pad = (n) => String(n).padStart(2, "0");
  const shortDate = (ms) => {
    const d = new Date(ms);
    return `${d.getDate()} ${MONTHS[d.getMonth()]}`;
  };
  const fullDate = (ms) => {
    const d = new Date(ms);
    return `${d.getDate()} ${MONTHS[d.getMonth()]} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
  };

  // Línea horizontal de referencia que cubre todo el rango de fechas.
  function guideLine(label, value, first, last, dash) {
    return {
      label,
      data: [{ x: first, y: value }, { x: last, y: value }],
      borderColor: token("--guide"),
      borderWidth: 1.5,
      borderDash: dash,
      pointRadius: 0,
      pointHoverRadius: 0,
      fill: false,
    };
  }

  fetch(canvas.dataset.url)
    .then((response) => {
      if (!response.ok) throw new Error("HTTP " + response.status);
      return response.json();
    })
    .then((data) => {
      if (!data.labels.length) {
        canvas.parentElement.innerHTML = '<p class="empty">Todavía no hay precios registrados en este rango.</p>';
        return;
      }
      const DAY = 24 * 60 * 60 * 1000;
      const times = data.timestamps;
      // Con una sola captura se muestra un día alrededor para que la gráfica no quede vacía.
      const single = times[0] === times[times.length - 1];
      const xMin = single ? times[0] - DAY / 2 : times[0];
      const xMax = single ? times[0] + DAY / 2 : times[times.length - 1];
      const datasets = data.series.map((serie, index) => {
        const color = token(STORE_COLORS[serie.slug] || FALLBACK[index % FALLBACK.length]);
        const points = [];
        serie.prices.forEach((price, i) => {
          if (price != null) points.push({ x: times[i], y: price, listPrice: serie.list_prices[i] });
        });
        return {
          label: serie.store,
          data: points,
          borderColor: color,
          backgroundColor: color,
          borderWidth: 2,
          pointRadius: 4,
          pointHoverRadius: 6,
          pointBorderColor: token("--surface"),
          pointBorderWidth: 2,
          spanGaps: true,
          tension: 0.15,
        };
      });
      if (data.target_price) datasets.push(guideLine("Precio objetivo", data.target_price, xMin, xMax, [2, 4]));
      if (data.historic_min) datasets.push(guideLine("Mínimo histórico", data.historic_min, xMin, xMax, [8, 5]));

      new Chart(canvas, {
        type: "line",
        data: { datasets },
        options: {
          maintainAspectRatio: false,
          parsing: false,
          // Muestra en el tooltip todas las tiendas capturadas en el mismo momento.
          interaction: { mode: "nearest", axis: "x", intersect: false },
          plugins: {
            legend: { position: "top", align: "start", labels: { color: token("--text-2"), usePointStyle: true, boxWidth: 8 } },
            tooltip: {
              filter: (item) => item.raw && item.raw.listPrice !== undefined,
              callbacks: {
                title: (items) => (items.length ? fullDate(items[0].parsed.x) : ""),
                label(ctx) {
                  const listPrice = ctx.raw.listPrice;
                  const extra = listPrice && listPrice > ctx.parsed.y ? `  (antes ${cop(listPrice)})` : "";
                  return `${ctx.dataset.label}: ${cop(ctx.parsed.y)}${extra}`;
                },
              },
            },
          },
          scales: {
            x: {
              type: "linear",
              min: xMin,
              max: xMax,
              grid: { display: false },
              afterBuildTicks(axis) {
                // Una marca por día (a medianoche) dentro del rango visible.
                const ticks = [];
                const start = new Date(axis.min);
                start.setHours(0, 0, 0, 0);
                for (let t = start.getTime() + DAY; t <= axis.max; t += DAY) ticks.push({ value: t });
                axis.ticks = ticks.length ? ticks : [{ value: times[0] }];
              },
              ticks: { color: token("--muted"), maxRotation: 0, callback: (value) => shortDate(value) },
            },
            y: {
              grid: { color: token("--border") },
              border: { display: false },
              ticks: { color: token("--muted"), callback: (value) => cop(value) },
            },
          },
        },
      });
    })
    .catch((error) => {
      canvas.parentElement.innerHTML = `<p class="empty">No se pudo cargar la gráfica (${error.message}).</p>`;
    });
})();
