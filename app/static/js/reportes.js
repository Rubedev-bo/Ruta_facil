(() => {
  let filasDesviacion = [];

  const repEstimado = document.getElementById("rep-estimado");
  const repReales = document.getElementById("rep-reales");
  const repDesviacion = document.getElementById("rep-desviacion");
  const tbodyUtil = document.getElementById("tabla-utilizacion");
  const tbodyDesv = document.getElementById("tabla-desviaciones");
  const btnActualizar = document.getElementById("btn-actualizar-reportes");
  const btnExportar = document.getElementById("btn-exportar-csv");

  if (!tbodyUtil || !tbodyDesv) return;

  const cargarReportes = async () => {
    try {
      const [rCostos, rUtil, rDesv] = await Promise.all([
        fetch("/api/reportes/costos"),
        fetch("/api/reportes/utilizacion"),
        fetch("/api/reportes/desviaciones"),
      ]);

      if (rCostos.ok) {
        const c = await rCostos.json();
        if (repEstimado) repEstimado.textContent = `Bs ${Number(c.costo_estimado || 0).toFixed(2)}`;
        if (repReales) repReales.textContent = `Bs ${Number(c.gastos_reales || 0).toFixed(2)}`;
        if (repDesviacion) repDesviacion.textContent = `Bs ${Number(c.desviacion || 0).toFixed(2)}`;
      } else {
        tbodyDesv.innerHTML = `<tr><td colspan="4" class="text-center text-danger py-3">Error al cargar costos (${rCostos.status})</td></tr>`;
      }

      if (rUtil.ok) {
        const u = await rUtil.json();
        const entries = Object.entries(u.servicios_por_vehiculo || {});
        tbodyUtil.innerHTML = entries.length
          ? entries.map(([vehId, cant]) => `<tr><td>#${vehId}</td><td class="text-end">${cant}</td></tr>`).join("")
          : `<tr><td colspan="2" class="text-center text-muted py-3">Sin datos</td></tr>`;
      } else {
        tbodyUtil.innerHTML = `<tr><td colspan="2" class="text-center text-danger py-3">Error (${rUtil.status})</td></tr>`;
      }

      if (rDesv.ok) {
        filasDesviacion = await rDesv.json();
        tbodyDesv.innerHTML = filasDesviacion.length
          ? filasDesviacion.map((row) => `
              <tr>
                <td>#${row.servicio_id}</td>
                <td class="text-end">Bs ${Number(row.estimado || 0).toFixed(2)}</td>
                <td class="text-end">Bs ${Number(row.gastos || 0).toFixed(2)}</td>
                <td class="text-end">Bs ${Number(row.desviacion || 0).toFixed(2)}</td>
              </tr>
            `).join("")
          : `<tr><td colspan="4" class="text-center text-muted py-3">Sin datos</td></tr>`;
      } else {
        tbodyDesv.innerHTML = `<tr><td colspan="4" class="text-center text-danger py-3">Error (${rDesv.status})</td></tr>`;
      }
    } catch {
      tbodyUtil.innerHTML = `<tr><td colspan="2" class="text-center text-danger py-3">Error de conexión</td></tr>`;
      tbodyDesv.innerHTML = `<tr><td colspan="4" class="text-center text-danger py-3">Error de conexión</td></tr>`;
    }
  };

  btnActualizar?.addEventListener("click", cargarReportes);

  btnExportar?.addEventListener("click", () => {
    const headers = ["servicio_id", "estimado", "gastos", "desviacion"];
    const lines = [
      headers.join(","),
      ...filasDesviacion.map((r) => headers.map((h) => JSON.stringify(r[h] ?? "")).join(",")),
    ];
    const blob = new Blob([lines.join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "reporte_desviaciones.csv";
    a.click();
    URL.revokeObjectURL(url);
  });

  cargarReportes();
})();