(() => {
  let filasDesviacion = [];
  let filasUtilizacion = [];
  let resumenCostos = {
    costo_estimado: 0,
    gastos_reales: 0,
    desviacion: 0,
  };

  const repEstimado = document.getElementById("rep-estimado");
  const repReales = document.getElementById("rep-reales");
  const repDesviacion = document.getElementById("rep-desviacion");
  const tbodyUtil = document.getElementById("tabla-utilizacion");
  const tbodyDesv = document.getElementById("tabla-desviaciones");
  const btnActualizar = document.getElementById("btn-actualizar-reportes");
  const btnExportar = document.getElementById("btn-exportar-csv");

  if (!tbodyUtil || !tbodyDesv) return;

  const formatMonto = (val) => Number(val || 0).toFixed(2);

  const cargarReportes = async () => {
    try {
      const [rCostos, rUtil, rDesv] = await Promise.all([
        fetch("/api/reportes/costos"),
        fetch("/api/reportes/utilizacion"),
        fetch("/api/reportes/desviaciones"),
      ]);

      if (rCostos.ok) {
        const c = await rCostos.json();
        resumenCostos = {
          costo_estimado: Number(c.costo_estimado || 0),
          gastos_reales: Number(c.gastos_reales || 0),
          desviacion: Number(c.desviacion || 0),
        };
        if (repEstimado) repEstimado.textContent = `Bs ${formatMonto(resumenCostos.costo_estimado)}`;
        if (repReales) repReales.textContent = `Bs ${formatMonto(resumenCostos.gastos_reales)}`;
        if (repDesviacion) repDesviacion.textContent = `Bs ${formatMonto(resumenCostos.desviacion)}`;
      } else {
        tbodyDesv.innerHTML = `<tr><td colspan="4" class="text-center text-danger py-3">Error al cargar costos (${rCostos.status})</td></tr>`;
      }

      if (rUtil.ok) {
        const u = await rUtil.json();
        const entries = Object.entries(u.servicios_por_vehiculo || {});
        filasUtilizacion = entries.map(([vehId, cant]) => ({
          vehiculo_id: vehId,
          servicios: Number(cant || 0),
        }));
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
                <td class="text-end">Bs ${formatMonto(row.estimado)}</td>
                <td class="text-end">Bs ${formatMonto(row.gastos)}</td>
                <td class="text-end">Bs ${formatMonto(row.desviacion)}</td>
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
    const sep = ";";
    const escapeCell = (val) => {
      const str = String(val ?? "");
      return /[;"\r\n]/.test(str) ? `"${str.replace(/"/g, '""')}"` : str;
    };
    const filaDesdeB = (celdas) => ["", ...celdas].map(escapeCell).join(sep);

    const lines = [
      `sep=${sep}`,
      "",
      filaDesdeB(["servicio_id", "estimado_bs", "gastos_reales_bs", "desviacion_bs"]),
      ...filasDesviacion.map((r) =>
        filaDesdeB([
          r.servicio_id ?? "",
          formatMonto(r.estimado),
          formatMonto(r.gastos),
          formatMonto(r.desviacion),
        ])
      ),
      "",
      filaDesdeB(["vehiculo_id", "total_servicios"]),
      ...filasUtilizacion.map((u) => filaDesdeB([u.vehiculo_id ?? "", u.servicios ?? 0])),
      "",
      filaDesdeB(["costo_estimado_total_bs", "gastos_reales_total_bs", "desviacion_neta_bs"]),
      filaDesdeB([
        formatMonto(resumenCostos.costo_estimado),
        formatMonto(resumenCostos.gastos_reales),
        formatMonto(resumenCostos.desviacion),
      ]),
    ];

    const csvContent = "\uFEFF" + lines.join("\r\n");
    const blob = new Blob([csvContent], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "reporte_desviaciones.csv";
    a.click();
    URL.revokeObjectURL(url);
  });

  cargarReportes();
})();