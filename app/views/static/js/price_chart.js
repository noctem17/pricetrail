// Gráfica de evolución de precios: pide los datos a la API JSON del servidor
// (/api/products/<id>/history) y los dibuja con Chart.js.

(function () {
  const canvas = document.getElementById("price-chart");
  if (!canvas || typeof Chart === "undefined") return;

  const css = getComputedStyle(document.documentElement);
  const token = (name) => css.getPropertyValue(name).trim();

  // El color sigue a la tienda, no a su posición en la lista.
  const STORE_COLORS = { olimpica: "--series-1", panamericana: "--series-2", jumbo: "--series-3" };
  const FALLBACK = ["--series-1", "--series-2", "--series-3"];

  const cop = (value) =>
    value == null ? "—" : "$" + Math.round(value).toLocaleString("es-CO");

  function guideLine(label, value, length, dash) {
    return {
      label,
      data: Array(length).fill(value),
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
      const datasets = data.series.map((serie, index) => {
        const color = token(STORE_COLORS[serie.slug] || FALLBACK[index % FALLBACK.length]);
        return {
          label: serie.store,
          data: serie.prices,
          listPrices: serie.list_prices,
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
      if (data.target_price) datasets.push(guideLine("Precio objetivo", data.target_price, data.labels.length, [2, 4]));
      if (data.historic_min) datasets.push(guideLine("Mínimo histórico", data.historic_min, data.labels.length, [8, 5]));

      new Chart(canvas, {
        type: "line",
        data: { labels: data.labels, datasets },
        options: {
          maintainAspectRatio: false,
          interaction: { mode: "index", intersect: false },
          plugins: {
            legend: { position: "top", align: "start", labels: { color: token("--text-2"), usePointStyle: true, boxWidth: 8 } },
            tooltip: {
              callbacks: {
                label(ctx) {
                  const listPrice = ctx.dataset.listPrices ? ctx.dataset.listPrices[ctx.dataIndex] : null;
                  const extra = listPrice && listPrice > ctx.parsed.y ? `  (antes ${cop(listPrice)})` : "";
                  return `${ctx.dataset.label}: ${cop(ctx.parsed.y)}${extra}`;
                },
              },
            },
          },
          scales: {
            x: { grid: { display: false }, ticks: { color: token("--muted"), maxRotation: 0, autoSkip: true } },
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
