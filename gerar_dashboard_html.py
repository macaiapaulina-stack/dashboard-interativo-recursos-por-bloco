import json
import codecs
from pathlib import Path

import pandas as pd


def load_excel(path: Path):
    df = pd.read_excel(path)
    df = df.rename(columns=lambda col: col.strip())
    df = df.loc[:, ~df.columns.str.contains(r"^Unnamed", na=False)]
    if "bloco" not in df.columns:
        raise ValueError("A coluna 'bloco' não foi encontrada no Excel.")
    if "recursos estimados" in df.columns:
        df = df.rename(columns={"recursos estimados": "recursos"})
    elif "recursos_estimados" in df.columns and "recursos" not in df.columns:
        df = df.rename(columns={"recursos_estimados": "recursos"})
    elif "recursos" not in df.columns:
        raise ValueError("Coluna de recursos não encontrada. Esperado 'recursos estimados'.")

    df["bloco"] = df["bloco"].astype(str).str.strip()
    df["recursos"] = pd.to_numeric(df["recursos"], errors="coerce")
    df = df.dropna(subset=["recursos"])
    return df.to_dict(orient="records")


def load_geojson(path: Path):
    with codecs.open(path, "r", "latin-1") as handle:
        return json.load(handle)


def escape_script(payload: str) -> str:
    return payload.replace("</", "<\\/")


def main():
    base_dir = Path(__file__).parent
    excel_path = base_dir / "recursos_estimados_por_bloco.xlsx"
    geojson_path = base_dir / "Concessao_Angola_2025.geojson"

    excel_data = load_excel(excel_path)
    geojson_data = load_geojson(geojson_path)

    excel_json = escape_script(json.dumps(excel_data, ensure_ascii=False))
    geojson_json = escape_script(json.dumps(geojson_data, ensure_ascii=False))

    html_template = """<!DOCTYPE html>
<html lang=\"pt\">
<head>
  <meta charset=\"UTF-8\" />
  <title>Dashboard Interactivo - Recursos por Bloco</title>
  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\" />
  <link rel=\"stylesheet\" href=\"https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css\" />
  <link rel=\"stylesheet\" href=\"https://unpkg.com/leaflet@1.9.4/dist/leaflet.css\" />
  <link rel=\"stylesheet\" href=\"https://cdn.datatables.net/1.13.6/css/dataTables.bootstrap5.min.css\" />
  <style>
    body {{ background-color: #f8f9fa; }}
    .value-card {{ border-radius: 0.75rem; padding: 1.5rem; color: #fff; margin-bottom: 1rem; }}
    .value-card h3 {{ font-size: 1.15rem; margin-bottom: 0.5rem; }}
    .value-card p {{ font-size: 2rem; margin: 0; }}
    #map {{ height: 520px; border-radius: 0.75rem; }}
    .filter-section {{ background: #fff; border-radius: 0.75rem; padding: 1.5rem; box-shadow: 0 1px 4px rgba(0,0,0,0.08); }}
    .card-custom {{ border-radius: 0.75rem; box-shadow: 0 1px 4px rgba(0,0,0,0.08); margin-bottom: 1.5rem; }}
    .card-custom .card-header {{ border-top-left-radius: 0.75rem; border-top-right-radius: 0.75rem; }}
    iframe {{ width: 100%; min-height: 600px; border: none; }}
    footer {{ padding: 1rem 0; text-align: center; color: #6c757d; }}
  </style>
</head>
<body>
  <div class=\"container-fluid py-4\">
    <h1 class=\"mb-4 text-center\">Dashboard Interactivo - Recursos por Bloco</h1>
    <div class=\"row g-4 mb-3\">
      <div class=\"col-md-3\">
        <div class=\"value-card\" style=\"background: linear-gradient(135deg,#1abc9c,#16a085);\">
          <h3>Recursos Totais</h3>
          <p id=\"valor-total\">–</p>
        </div>
      </div>
      <div class=\"col-md-3\">
        <div class=\"value-card\" style=\"background: linear-gradient(135deg,#3498db,#2980b9);\">
          <h3>Média por Bloco</h3>
          <p id=\"valor-media\">–</p>
        </div>
      </div>
      <div class=\"col-md-3\">
        <div class=\"value-card\" style=\"background: linear-gradient(135deg,#f1c40f,#f39c12);\">
          <h3>Blocos Activos</h3>
          <p id=\"valor-contagem\">–</p>
        </div>
      </div>
      <div class=\"col-md-3\">
        <div class=\"value-card\" style=\"background: linear-gradient(135deg,#9b59b6,#8e44ad);\">
          <h3>Cobertura GeoJSON</h3>
          <p id=\"valor-cobertura\">–</p>
        </div>
      </div>
    </div>

    <div class=\"filter-section mb-4\">
      <div class=\"row g-3 align-items-end\">
        <div class=\"col-md-3\">
          <label class=\"form-label\">Pesquisa</label>
          <input type=\"text\" id=\"filtro-texto\" class=\"form-control\" placeholder=\"Bloco, operador, contrato...\" />
        </div>
        <div class=\"col-md-3\">
          <label class=\"form-label\">Operador</label>
          <select id=\"filtro-operador\" class=\"form-select\" multiple></select>
          <div class=\"form-text\">Use CTRL/CMD para seleccionar múltiplos</div>
        </div>
        <div class=\"col-md-3\">
          <label class=\"form-label\">Contrato</label>
          <select id=\"filtro-contrato\" class=\"form-select\" multiple></select>
        </div>
        <div class=\"col-md-3\">
          <label class=\"form-label\">Bloco</label>
          <select id=\"filtro-bloco\" class=\"form-select\" multiple></select>
          <div class=\"form-text\">Use CTRL/CMD para seleccionar múltiplos</div>
        </div>
      </div>
      <div class=\"row mt-3\">
        <div class=\"col-md-3\">
          <label class=\"form-label\">Recursos (intervalo)</label>
          <div class=\"input-group\">
            <input type=\"number\" class=\"form-control\" id=\"recurso-min\" placeholder=\"Mín\" />
            <span class=\"input-group-text\">até</span>
            <input type=\"number\" class=\"form-control\" id=\"recurso-max\" placeholder=\"Máx\" />
          </div>
        </div>
        <div class=\"col-md-3\">
          <label class=\"form-label\">Métrica do mapa</label>
          <select id=\"metrica-mapa\" class=\"form-select\">
            <option value=\"recursos\">Recursos estimados</option>
            <option value=\"densidade\">Densidade (recursos/km²)</option>
          </select>
        </div>
        <div class=\"col-md-3\">
          <label class=\"form-label\">Paleta</label>
          <select id=\"paleta\" class=\"form-select\">
            <option value=\"viridis\">Viridis</option>
            <option value=\"plasma\">Plasma</option>
            <option value=\"inferno\">Inferno</option>
            <option value=\"cividis\">Cividis</option>
            <option value=\"turbo\">Turbo</option>
          </select>
        </div>
        <div class=\"col-md-3 d-flex align-items-end\">
          <button class=\"btn btn-outline-secondary w-100\" id=\"btn-reset\">Repor filtros</button>
        </div>
      </div>
    </div>

    <div class=\"row g-4\">
      <div class=\"col-lg-8\">
        <div class=\"card card-custom\">
          <div class=\"card-header bg-primary text-white\">WebGIS interactivo (OpenStreetMap)</div>
          <div class=\"card-body\">
            <div id=\"map\"></div>
          </div>
        </div>
      </div>
      <div class=\"col-lg-4\">
        <div class=\"card card-custom mb-4\">
          <div class=\"card-header bg-success text-white\">Top 10 blocos</div>
          <div class=\"card-body\">
            <div id=\"graf-top\"></div>
          </div>
        </div>
        <div class=\"card card-custom\">
          <div class=\"card-header bg-info text-white\">Recursos por operador</div>
          <div class=\"card-body\">
            <div id=\"graf-operador\"></div>
          </div>
        </div>
      </div>
    </div>

    <div class=\"card card-custom mt-4\">
      <div class=\"card-header bg-secondary text-white\">Área vs Recursos</div>
      <div class=\"card-body\">
        <div id=\"graf-dispersao\" style=\"height:450px;\"></div>
      </div>
    </div>

    <div class=\"card card-custom mt-4\">
      <div class=\"card-header bg-dark text-white\">Tabela detalhada</div>
      <div class=\"card-body\">
        <table id=\"tabela\" class=\"table table-striped\" style=\"width:100%\"></table>
      </div>
    </div>

    <div class=\"card card-custom mt-4\">
      <div class=\"card-header bg-warning text-dark\">Blocos sem geometria</div>
      <div class=\"card-body\">
        <table id=\"tabela-missing\" class=\"table table-sm\"></table>
      </div>
    </div>

    <div class=\"card card-custom mt-4\">
      <div class=\"card-header bg-primary text-white\">Tabela original do Excel</div>
      <div class=\"card-body\">
        <table id=\"tabela-excel\" class=\"table table-striped\" style=\"width:100%\"></table>
      </div>
    </div>

    <div class=\"card card-custom mt-4\">
      <div class=\"card-header bg-danger text-white\">Mapa PDF fornecido</div>
      <div class=\"card-body\">
        <iframe src=\"mapa de concessoes angola.pdf\"></iframe>
      </div>
    </div>

    <footer class=\"mt-4\">Dados combinados do Excel e GeoJSON | Dashboard estático</footer>
  </div>

  <script>
    const excelData = __EXCEL_DATA__;
    const geoJsonData = __GEOJSON_DATA__;
  </script>
  <script src=\"https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js\"></script>
  <script src=\"https://unpkg.com/leaflet@1.9.4/dist/leaflet.js\"></script>
  <script src=\"https://unpkg.com/@turf/turf@6.5.0/turf.min.js\"></script>
  <script src=\"https://cdn.plot.ly/plotly-2.32.0.min.js\"></script>
  <script src=\"https://code.jquery.com/jquery-3.7.1.min.js\"></script>
  <script src=\"https://cdn.datatables.net/1.13.6/js/jquery.dataTables.min.js\"></script>
  <script src=\"https://cdn.datatables.net/1.13.6/js/dataTables.bootstrap5.min.js\"></script>
  <script>
    const palettes = {{
      viridis: ['#440154','#482878','#3e4a89','#31688e','#26828e','#1f9d8a','#6cce5a','#b6de2b','#fee825'],
      plasma: ['#0d0887','#41049d','#6a00a8','#8f0da4','#b12a90','#cc4778','#e16462','#f2844b','#fca636'],
      inferno: ['#000004','#1f0c48','#550f6d','#88226a','#ac3a5a','#ca562c','#e36c09','#f89441','#f8c123'],
      cividis: ['#00224e','#073062','#163a76','#264689','#3a5298','#525fa6','#6c6fb1','#8880ba','#a895c2'],
      turbo: ['#30123b','#4145ad','#468bee','#3aded1','#41f387','#aadc32','#fde725']
    }};

    const normalize = value => {{
      if (!value) return null;
      let cleaned = String(value).trim();
      if (!cleaned) return null;
      cleaned = cleaned.normalize('NFD').replace(/[\\u0300-\\u036f]/g, '');
      cleaned = cleaned.replace(/_/g, '/');
      cleaned = cleaned.replace(/\\./g, '');
      cleaned = cleaned.toUpperCase();
      cleaned = cleaned.replace(/\\s+/g, '');
      cleaned = cleaned.replace(/-/g, '');
      cleaned = cleaned.replace(/^BLOCO/, '');
      cleaned = cleaned.replace(/^BL/, '');
      cleaned = cleaned.replace(/^AREA(LIVRE|S)?/, '');
      cleaned = cleaned.replace(/^AREAS/, '');
      cleaned = cleaned.replace(/^AREALIVRE(S)?/, '');
      cleaned = cleaned.replace(/^AREASUNIFICADAS/, '');
      cleaned = cleaned.replace(/^AREASLIVRES/, '');
      cleaned = cleaned.replace(/^LIVRE/, '');
      cleaned = cleaned.replace(/[^A-Z0-9/]/g, '');
      return cleaned || null;
    }};

    const resourceMap = new Map();
    excelData.forEach(row => {{
      const key = normalize(row.bloco);
      if (!key) return;
      resourceMap.set(key, {{ bloco: row.bloco, recursos: Number(row.recursos) || 0 }});
    }});

    const candidateFields = ['Nome','NOME_FINAL','Lease_ID','OPERADOR','CONTRACTO','NOTA','CATEGORIA','CATEGORIA_','BLOCO'];
    const matchedFeatures = [];
    const unmatchedKeys = new Set(resourceMap.keys());

    geoJsonData.features.forEach(feature => {{
      const props = feature.properties || {{}};
      const candidates = [];
      candidateFields.forEach(field => {{ if (props[field]) candidates.push(props[field]); }});
      const found = candidates.map(normalize).find(key => key && resourceMap.has(key));
      if (found) {{
        const recurso = resourceMap.get(found);
        unmatchedKeys.delete(found);
        feature.properties._match_key = found;
        feature.properties._bloco_original = recurso.bloco;
        feature.properties._recursos = recurso.recursos;
        matchedFeatures.push(feature);
      }}
    }});

    const missingBlocks = Array.from(unmatchedKeys).map(key => resourceMap.get(key)).filter(Boolean);

    const computeArea = feature => {{
      try {{
        return turf.area(feature) / 1e6;
      }} catch (err) {{
        return null;
      }}
    }};

    matchedFeatures.forEach(feature => {{
      const areaKm2 = computeArea(feature);
      feature.properties._area_km2 = areaKm2;
      feature.properties._densidade = areaKm2 && areaKm2 > 0 ? feature.properties._recursos / areaKm2 : null;
    }});

    const initFilters = () => {
      const operadorSelect = document.getElementById('filtro-operador');
      const contratoSelect = document.getElementById('filtro-contrato');
      const blocoSelect = document.getElementById('filtro-bloco');
      operadorSelect.innerHTML = '';
      contratoSelect.innerHTML = '';
      blocoSelect.innerHTML = '';

      const operadores = new Set();
      const contratos = new Set();
      const blocos = new Set();
      matchedFeatures.forEach(f => {
        if (f.properties.OPERADOR) operadores.add(f.properties.OPERADOR);
        if (f.properties.CONTRACTO) contratos.add(f.properties.CONTRACTO);
        const blocoNome = f.properties._bloco_original || f.properties.Nome || f.properties.NOME_FINAL;
        if (blocoNome) blocos.add(blocoNome);
      });

      Array.from(operadores).sort().forEach(op => {
        const option = document.createElement('option');
        option.value = op;
        option.textContent = op;
        operadorSelect.appendChild(option);
      });

      Array.from(contratos).sort().forEach(co => {
        const option = document.createElement('option');
        option.value = co;
        option.textContent = co;
        contratoSelect.appendChild(option);
      });

      Array.from(blocos).sort().forEach(bl => {
        const option = document.createElement('option');
        option.value = bl;
        option.textContent = bl;
        blocoSelect.appendChild(option);
      });

      const recursos = matchedFeatures.map(f => f.properties._recursos || 0);
      const min = Math.min(...recursos);
      const max = Math.max(...recursos);
      document.getElementById('recurso-min').value = Number.isFinite(min) ? Math.floor(min) : 0;
      document.getElementById('recurso-max').value = Number.isFinite(max) ? Math.ceil(max) : 0;
    };

    let mapInstance = null;
    let geoLayer = null;
    let layerControl = null;
    const overlayLabel = 'Blocos de concessão';

    const baseLayers = {
      'OSM Padrão': L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
        maxZoom: 19,
        attribution: '&copy; OpenStreetMap contributors'
      }),
      'OSM Humanitário': L.tileLayer('https://{s}.tile.openstreetmap.fr/hot/{z}/{x}/{y}.png', {
        maxZoom: 19,
        attribution: '&copy; OpenStreetMap contributors, Tiles style by Humanitarian OpenStreetMap Team'
      }),
      'OpenTopoMap': L.tileLayer('https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png', {
        maxZoom: 17,
        attribution: 'Map data: &copy; OpenStreetMap contributors, SRTM | Map style: &copy; OpenTopoMap'
      })
    };

    const initMap = () => {
      mapInstance = L.map('map', {
        layers: [baseLayers['OSM Padrão']]
      });

      layerControl = L.control.layers(baseLayers, {}, { collapsed: false }).addTo(mapInstance);
      L.control.scale({ metric: true, imperial: false, position: 'bottomleft' }).addTo(mapInstance);

      geoLayer = L.geoJSON(matchedFeatures, {
        style: () => ({ color: '#2c3e50', weight: 1, fillOpacity: 0.7 }),
        onEachFeature: (feature, layer) => {
          layer.on('mouseover', () => layer.setStyle({ weight: 3, color: '#16a085' }));
          layer.on('mouseout', () => geoLayer.resetStyle(layer));
        }
      }).addTo(mapInstance);

      if (layerControl) {
        layerControl.addOverlay(geoLayer, overlayLabel);
      }

      const bounds = geoLayer.getBounds();
      if (bounds.isValid()) {
        mapInstance.fitBounds(bounds);
      }
    };

    const getSelected = select => Array.from(select.selectedOptions).map(opt => opt.value);

    const aplicarFiltros = () => {
      const texto = document.getElementById('filtro-texto').value.trim().toUpperCase();
      const operadores = new Set(getSelected(document.getElementById('filtro-operador')));
      const contratos = new Set(getSelected(document.getElementById('filtro-contrato')));
      const blocos = new Set(getSelected(document.getElementById('filtro-bloco')));
      const min = Number(document.getElementById('recurso-min').value) || 0;
      const max = Number(document.getElementById('recurso-max').value) || Number.MAX_SAFE_INTEGER;

      return matchedFeatures.filter(feature => {
        const props = feature.properties;
        const blocoOriginal = props._bloco_original || props.Nome || props.NOME_FINAL || '';
        const bloco = blocoOriginal.toUpperCase();
        const nome = (props.Nome || props.NOME_FINAL || '').toUpperCase();
        const operador = (props.OPERADOR || '').toUpperCase();
        const contrato = (props.CONTRACTO || '').toUpperCase();
        const recursos = props._recursos || 0;

        if (recursos < min || recursos > max) return false;
        if (operadores.size && !operadores.has(props.OPERADOR)) return false;
        if (contratos.size && !contratos.has(props.CONTRACTO)) return false;
        if (blocos.size && !blocos.has(blocoOriginal)) return false;
        if (texto && !(bloco.includes(texto) || nome.includes(texto) || operador.includes(texto) || contrato.includes(texto))) return false;
        return true;
      });
    };

    let tabelaPrincipal = null;
    let tabelaMissing = null;
    let tabelaExcel = null;

    const formatColumnTitle = key => key.replace(/_/g, ' ').replace(/\\b\\w/g, char => char.toUpperCase());

    const actualizarKPIs = features => {{
      const total = features.reduce((acc, f) => acc + (f.properties._recursos || 0), 0);
      const media = features.length ? total / features.length : 0;
      document.getElementById('valor-total').textContent = total.toLocaleString('pt-PT');
      document.getElementById('valor-media').textContent = media.toLocaleString('pt-PT', {{ maximumFractionDigits: 1 }});
      document.getElementById('valor-contagem').textContent = features.length;
      const cobertura = ((matchedFeatures.length / (matchedFeatures.length + missingBlocks.length)) * 100) || 0;
      document.getElementById('valor-cobertura').textContent = cobertura.toFixed(1) + '%';
    }};

    const actualizarMapa = features => {{
      const metric = document.getElementById('metrica-mapa').value;
      const paleta = palettes[document.getElementById('paleta').value];
      const values = features.map(f => metric === 'densidade' ? (f.properties._densidade || 0) : (f.properties._recursos || 0));
      const min = Math.min(...values);
      const max = Math.max(...values);
      const colorScale = value => {{
        if (!Number.isFinite(value) || max === min) return paleta[paleta.length - 1];
        const t = (value - min) / (max - min);
        const idx = Math.min(paleta.length - 1, Math.floor(t * paleta.length));
        return paleta[idx];
      }};

      if (geoLayer) {
        if (layerControl) layerControl.removeLayer(geoLayer);
        mapInstance.removeLayer(geoLayer);
      }
      geoLayer = L.geoJSON(features, {{
        style: feature => ({
          color: '#2c3e50',
          weight: 1,
          fillOpacity: 0.7,
          fillColor: colorScale(metric === 'densidade' ? (feature.properties._densidade || 0) : (feature.properties._recursos || 0))
        }),
        onEachFeature: (feature, layer) => {{
          const props = feature.properties;
          const dens = props._densidade ? props._densidade.toLocaleString('pt-PT', {{ maximumFractionDigits: 2 }}) : '—';
          const area = props._area_km2 ? props._area_km2.toLocaleString('pt-PT', {{ maximumFractionDigits: 1 }}) : '—';
          layer.bindPopup(`
            <strong>${{props._bloco_original || 'Bloco'}}</strong><br>
            <em>${{props.Nome || props.NOME_FINAL || 'Sem nome'}}</em><br>
            <b>Operador:</b> ${{props.OPERADOR || '—'}}<br>
            <b>Contrato:</b> ${{props.CONTRACTO || '—'}}<br>
            <b>Recursos:</b> ${{(props._recursos || 0).toLocaleString('pt-PT')}}<br>
            <b>Área:</b> ${{area}} km²<br>
            <b>Densidade:</b> ${{dens}}
          `);
        }}
      }}).addTo(mapInstance);
      if (layerControl) {{
        layerControl.addOverlay(geoLayer, overlayLabel);
      }}
      if (features.length && geoLayer.getBounds().isValid()) {{ mapInstance.fitBounds(geoLayer.getBounds()); }}
    }};

    const actualizarGraficos = features => {{
      const top = [...features].sort((a, b) => (b.properties._recursos || 0) - (a.properties._recursos || 0)).slice(0, 10);
      Plotly.react('graf-top', [{
        type: 'bar',
        orientation: 'h',
        x: top.map(f => f.properties._recursos),
        y: top.map(f => f.properties._bloco_original || f.properties.Nome || 'Bloco'),
        marker: { color: '#2980b9' }
      }], {
        margin: { l: 140, r: 40, t: 10, b: 40 },
        xaxis: { title: 'Recursos estimados' },
        yaxis: { automargin: true }
      });

      const operadorAgg = {};
      features.forEach(f => {
        const op = f.properties.OPERADOR || 'Não informado';
        operadorAgg[op] = (operadorAgg[op] || 0) + (f.properties._recursos || 0);
      });
      const operadorData = Object.entries(operadorAgg).sort((a, b) => b[1] - a[1]);
      Plotly.react('graf-operador', [{
        type: 'treemap',
        labels: operadorData.map(d => d[0]),
        values: operadorData.map(d => d[1]),
        textinfo: 'label+value'
      }], { margin: { t: 10, l: 0, r: 0, b: 0 } });

      const scatter = features.filter(f => Number.isFinite(f.properties._area_km2) && Number.isFinite(f.properties._densidade));
      Plotly.react('graf-dispersao', [{
        type: 'scatter',
        mode: 'markers',
        x: scatter.map(f => f.properties._area_km2),
        y: scatter.map(f => f.properties._recursos),
        text: scatter.map(f => f.properties._bloco_original || 'Bloco'),
        marker: {
          size: scatter.map(f => Math.sqrt(f.properties._recursos) / 2 + 6),
          color: scatter.map(f => f.properties._densidade),
          colorscale: 'Viridis',
          showscale: true,
          colorbar: { title: 'Densidade' }
        }
      }], {
        xaxis: { title: 'Área (km²)', type: 'log' },
        yaxis: { title: 'Recursos estimados', type: 'log' },
        margin: { t: 10 }
      });
    }};

    const actualizarTabela = features => {{
      const rows = features.map(f => {{
        const p = f.properties;
        return {{
          bloco: p._bloco_original || p.Nome || 'Bloco',
          nome: p.Nome || p.NOME_FINAL || '—',
          operador: p.OPERADOR || '—',
          contrato: p.CONTRACTO || '—',
          recursos: p._recursos || 0,
          area: p._area_km2,
          densidade: p._densidade
        }};
      }});

      const columns = [
        {{ title: 'Bloco', data: 'bloco' }},
        {{ title: 'Nome', data: 'nome' }},
        {{ title: 'Operador', data: 'operador' }},
        {{ title: 'Contrato', data: 'contrato' }},
        {{ title: 'Recursos', data: 'recursos', render: $.fn.dataTable.render.number('.', ',', 0) }},
        {{ title: 'Área (km²)', data: 'area', render: d => d ? d.toLocaleString('pt-PT', {{ maximumFractionDigits: 2 }}) : '—' }},
        {{ title: 'Densidade', data: 'densidade', render: d => d ? d.toLocaleString('pt-PT', {{ maximumFractionDigits: 2 }}) : '—' }}
      ];

      if (!tabelaPrincipal) {{
        tabelaPrincipal = $('#tabela').DataTable({{
          data: rows,
          columns,
          paging: true,
          pageLength: 15,
          order: [[4, 'desc']]
        }});
      }} else {{
        tabelaPrincipal.clear().rows.add(rows).draw();
      }}

      const missingRows = missingBlocks.map(m => ({{ bloco: m.bloco, recursos: m.recursos }}));
      if (!tabelaMissing) {{
        tabelaMissing = $('#tabela-missing').DataTable({{
          data: missingRows,
          paging: false,
          searching: false,
          info: false,
          columns: [
            {{ title: 'Bloco (Excel)', data: 'bloco' }},
            {{ title: 'Recursos', data: 'recursos', render: $.fn.dataTable.render.number('.', ',', 0) }}
          ]
        }});
      }} else {{
        tabelaMissing.clear().rows.add(missingRows).draw();
      }}
    }};

    const actualizarTudo = () => {{
      const filtradas = aplicarFiltros();
      actualizarKPIs(filtradas);
      actualizarMapa(filtradas);
      actualizarGraficos(filtradas);
      actualizarTabela(filtradas);
    }};

    document.addEventListener('DOMContentLoaded', () => {{
      initFilters();
      initMap();

      const columnKeys = excelData.length ? Object.keys(excelData[0]) : ['bloco', 'recursos'];
      const excelColumns = columnKeys.map(key => {{
        const column = {{ title: formatColumnTitle(key), data: key }};
        if (key === 'recursos') {{
          column.render = $.fn.dataTable.render.number('.', ',', 0);
        }}
        return column;
      }});
      tabelaExcel = $('#tabela-excel').DataTable({{
        data: excelData,
        columns: excelColumns,
        paging: true,
        pageLength: 15,
        order: excelColumns.findIndex(col => col.data === 'recursos') >= 0 ? [[excelColumns.findIndex(col => col.data === 'recursos'), 'desc']] : []
      }});

      actualizarTudo();

      ['filtro-texto', 'metrica-mapa', 'paleta'].forEach(id => {{
        document.getElementById(id).addEventListener('input', actualizarTudo);
        document.getElementById(id).addEventListener('change', actualizarTudo);
      }});

      ['filtro-operador', 'filtro-contrato', 'filtro-bloco', 'recurso-min', 'recurso-max'].forEach(id => {{
        document.getElementById(id).addEventListener('change', actualizarTudo);
      }});

      document.getElementById('btn-reset').addEventListener('click', () => {{
        document.getElementById('filtro-texto').value = '';
        document.getElementById('filtro-operador').selectedIndex = -1;
        document.getElementById('filtro-contrato').selectedIndex = -1;
        document.getElementById('filtro-bloco').selectedIndex = -1;
        initFilters();
        actualizarTudo();
      }});
    }});
  </script>
</body>
</html>
"""

    html_template = html_template.replace("{{", "{").replace("}}", "}")

    html_content = html_template.replace("__EXCEL_DATA__", excel_json).replace("__GEOJSON_DATA__", geojson_json)
    output_path = base_dir / "dashboard_interactivo.html"
    output_path.write_text(html_content, encoding="utf-8")
    print(f"Dashboard gerado em: {output_path}")


if __name__ == "__main__":
    main()

