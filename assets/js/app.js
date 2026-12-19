"use strict";
const D = window.DATA;
const MUN = D.municipios, CAT = D.catalogo, VAL = D.valores;
const CATI = Object.fromEntries(CAT.map(c => [c.id, c]));
const ORIG = ["fonte","calculado_fonte","estimado","calculado_estimado"];
const ORIG_TXT = {fonte:"Direto da fonte", calculado_fonte:"Calculado da fonte", estimado:"Estimado", calculado_estimado:"Calculado de estimado"};
const S = {mun:new Set(), ind:[], ymode:"last", y0:null, y1:null, tab:"tab", total:false, sort:null, munOnlySel:false};
const $ = id => document.getElementById(id);
/* ---------- apresentação: painel de filtros recolhível ---------- */
const narrow = () => window.matchMedia("(max-width:860px)").matches;
function setFilters(open){
  document.body.classList.toggle("f-open", open);
  $("fToggle").setAttribute("aria-expanded", String(open));
  $("fToggle").textContent = open ? "Ocultar filtros" : `Filtros · ${S.mun.size} mun. · ${S.ind.length} ind.`;
}
const fmt = (v, u) => v == null ? "–" : v.toLocaleString("pt-BR", {maximumFractionDigits: Math.abs(v) >= 100 ? 0 : (Math.abs(v) >= 1 ? 2 : 4)});
const esc = s => String(s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const years = id => Object.keys(VAL[id] || {}).map(Number).sort((a,b) => a-b);
const ALLY = [...new Set(CAT.flatMap(c => years(c.id)))].sort((a,b) => a-b);
/* cobertura no ano mais recente (fração de municípios com dado) */
const COB = Object.fromEntries(CAT.map(c => { const ys = years(c.id), e = ys.length && VAL[c.id][ys[ys.length-1]];
  return [c.id, e ? e.v.filter(v => v != null).length / MUN.length : 0]; }));
/* explicação curta de cada fonte, para quem não conhece as bases */
const TEMA_TXT = {
  "CNPJ": "Cadastro da Receita Federal: conta <b>negócios registrados</b> (inclui MEI). Diz quantas empresas existem, não quantas pessoas trabalham.",
  "RAIS": "Ministério do Trabalho: <b>empregos com carteira e servidores</b> em 31/12. Não inclui MEI, sócios nem informais.",
  "CEMPRE": "Pesquisa do IBGE: <b>pessoas ocupadas</b> (inclui sócios) e unidades de empresas formais. Alguns setores pequenos são estimados por sigilo.",
  "Finanças": "Contas declaradas pela própria prefeitura ao Tesouro (Siconfi). Valores em R$ do ano, sem correção pela inflação."};
/* atalhos: conjuntos prontos de indicadores para perguntas comuns */
const PRESETS = [
  ["Retrato geral do município", ["pop", "pib_pc", "renda_pc_media", "rais_vinc_total", "cnpj_ativos", "ideb_anos_iniciais", "mort_infantil"], "Visão geral"],
  ["Porte econômico: população, PIB e VAB", ["pop", "pib", "vab_total", "pib_pc"], "Visão geral"],
  ["Demografia", ["pop", "densidade", "cresc_pop_10_22", "pct_urbana", "idade_mediana", "indice_envelhecimento", "pct_0_14", "pct_15_64", "pct_65mais"], "Visão geral"],
  ["Estrutura do VAB (setores)", ["vab_total", "vab_agro", "vab_industria", "vab_servicos", "vab_adm_publica"], "Economia"],
  ["PIB, impostos e renda", ["pib", "impostos", "pib_pc", "renda_pc_media", "renda_pc_mediana"], "Economia"],
  ["Renda do trabalho", ["renda_trab_media", "renda_trab_mediana", "renda_pc_media", "renda_pc_mediana"], "Economia"],
  ["Agropecuária", ["agro_estab", "agro_po", "agro_valor_prod", "agro_pct_familiar", "vab_agro", "rais_vinc_agro"], "Economia"],
  ["Negócios por porte (CNPJ)", ["cnpj_ativos", "cnpj_mei", "cnpj_me", "cnpj_epp", "cnpj_demais"], "Empresas e emprego"],
  ["Negócios por setor (CNPJ)", ["cnpj_comercio", "cnpj_industria", "cnpj_serv_basicos", "cnpj_serv_tecnicos", "cnpj_serv_especializados", "cnpj_tecnologia", "cnpj_turismo", "cnpj_agro"], "Empresas e emprego"],
  ["MEI e formalização", ["cnpj_ativos", "cnpj_mei", "cnpj_mei_existentes", "cnpj_mei_comercio", "cnpj_mei_industria", "cnpj_mei_serv_basicos"], "Empresas e emprego"],
  ["Tecnologia e turismo", ["cnpj_tecnologia", "cnpj_turismo", "rais_vinc_tecnologia", "rais_vinc_turismo", "cempre_po_tecnologia", "cempre_po_turismo"], "Empresas e emprego"],
  ["Empregos formais por setor (RAIS)", ["rais_vinc_total", "rais_vinc_comercio", "rais_vinc_industria", "rais_vinc_serv_basicos", "rais_vinc_tecnologia", "rais_vinc_turismo"], "Empresas e emprego"],
  ["Empregos por porte do estabelecimento (RAIS)", ["rais_vinc_total", "rais_vinc_micro", "rais_vinc_pequena", "rais_vinc_media", "rais_vinc_grande"], "Empresas e emprego"],
  ["Estabelecimentos por porte (RAIS)", ["rais_estab_total", "rais_estab_micro", "rais_estab_pequena", "rais_estab_media", "rais_estab_grande"], "Empresas e emprego"],
  ["Pessoal ocupado por setor (CEMPRE)", ["cempre_po", "cempre_po_comercio", "cempre_po_industria", "cempre_po_serv_basicos", "cempre_po_serv_tecnicos", "cempre_po_serv_especializados", "cempre_po_tecnologia", "cempre_po_turismo"], "Empresas e emprego"],
  ["Abertura e fechamento de empresas", ["cnpj_aberturas", "cnpj_baixas", "cnpj_existentes"], "Empresas e emprego"],
  ["Educação (Ideb e alfabetização)", ["ideb_anos_iniciais", "ideb_anos_finais", "ideb_ensino_medio", "alfabetizacao"], "Social"],
  ["Saúde e saneamento", ["mort_infantil", "leitos_por_mil", "pct_esgoto_rede", "pct_agua_rede", "nascidos_vivos"], "Social"],
  ["Assistência social (CadÚnico, Bolsa Família, BPC)", ["pct_pop_cadunico", "cadunico_familias", "bolsa_familias", "bolsa_valor", "bpc_beneficios"], "Social"],
  ["Social e saúde", ["renda_pc_media", "pct_pop_cadunico", "bolsa_familias", "mort_infantil", "leitos_por_mil", "pct_esgoto_rede"], "Social"],
  ["Finanças da prefeitura (per capita)", ["rec_total_pc", "rec_tributaria_pc", "autonomia_fiscal", "desp_saude_pc", "desp_educacao_pc"], "Finanças"],
  ["Receitas próprias (IPTU, ISS, ITBI)", ["rec_tributaria", "rec_iptu", "rec_iss", "rec_itbi", "autonomia_fiscal"], "Finanças"],
  ["Dependência de transferências", ["rec_total", "rec_fpm", "rec_icms", "rec_transf_correntes", "autonomia_fiscal"], "Finanças"],
  ["Despesa por função", ["desp_total", "desp_saude", "desp_educacao", "desp_assistencia", "desp_urbanismo", "desp_saneamento", "desp_agricultura"], "Finanças"]
].map(([n, ids, g]) => [n, ids.filter(i => CATI[i]), g]).filter(p => p[1].length);

function cellRaw(id, y, i){
  const e = VAL[id] && VAL[id][y]; if (!e) return null;
  const v = e.v[i]; if (v == null) return null;
  const o = e.o && e.o[i] != null ? ORIG[e.o[i]] : CATI[id].origem;
  const a = e.ai ? (e.ai[i] >= 0 ? e.a[e.ai[i]].split(" ; ") : []) : (e.a || []);
  return {v, o, lo: e.lo && e.lo[i], hi: e.hi && e.hi[i], a};
}
/* "por mil habitantes": só para contagens somáveis; usa a população do mesmo ano (ou do ano mais próximo) */
const perMilOk = id => S.permil && id !== "pop" && CATI[id].agregacao === "soma";
const unit = id => CATI[id].unidade + (perMilOk(id) ? " por mil hab." : "");
function cell(id, y, i){
  const c = cellRaw(id, y, i); if (!c || !perMilOk(id)) return c;
  const py = years("pop").reduce((b, x) => Math.abs(x - y) < Math.abs(b - y) ? x : b, years("pop")[0]);
  const p = cellRaw("pop", py, i); if (!p || !p.v) return null;
  const k = 1000 / p.v, est = c.o.includes("estimado") || p.o.includes("estimado");
  return {v: c.v * k, o: est ? "calculado_estimado" : "calculado_fonte", lo: c.lo != null ? c.lo * k : null, hi: c.hi != null ? c.hi * k : null,
          a: [...c.a, ...p.a], pm: {base: c.v, baseO: c.o, pop: p.v, popAno: py}};
}
/* ---------- rastreio de um valor até a fonte ---------- */
const FONTE = Object.fromEntries(D.fontes.map(f => [f.arquivo, f]));
const MI = Object.fromEntries(MUN.map((m, i) => [m.cod_ibge, i]));
function tabKey(a){ // mesma regra de chave_tabela() em pipeline/mart/m01_build.py
  const p = a.split("/").slice(0, -1);
  if (p[0] === "ibge" && p[1] === "sidra") return p.slice(0, 3).join("/");
  if (/^(19|20)\d\d(-\d\d)?$/.test(p[p.length-1])) p.pop();
  return p.join("/");
}
function cellUrl(url, cod, ano){ // URL do download original, restrita ao município e ano do valor
  if (/apisidra\.ibge\.gov\.br\/values/.test(url))
    return url.replace(/\/n6\/[^/]+/, "/n6/" + cod).replace(/\/p\/all/, "/p/" + ano).replace(/\?formato=csv$/, "");
  if (/misocial/.test(url)) return url.replace("codigo_ibge:42*", "codigo_ibge:" + Math.floor(cod / 10));
  return url;
}
function trace(id, y, i){
  const c = cell(id, y, i); if (!c) return null;
  const m = MUN[i], ci = CATI[id];
  const tabs = [...new Set(c.a.map(a => D.tabelas[tabKey(a)] || tabKey(a)))];
  let urls = [...new Set(c.a.map(a => FONTE[a] ? cellUrl(FONTE[a].url, m.cod_ibge, y) : null).filter(Boolean))];
  // pastas compartilhadas (ex.: CNPJ/RFB "link :: pasta/arquivo"): um link só, com a lista de arquivos
  const grp = {}; urls = urls.filter(u => { const k = u.split(" :: "); if (k.length < 2) return true;
    const [dir, f] = [k[1].slice(0, k[1].lastIndexOf("/") + 1), k[1].slice(k[1].lastIndexOf("/") + 1)];
    (grp[k[0] + " :: " + dir] ||= []).push(f); return false; });
  Object.entries(grp).forEach(([k, fs]) => urls.push(`${k}{${fs.join(", ")}}`));
  if (ci.sidra_filtro) { // CEMPRE: link extra só com a variável e as categorias CNAE que entram na conta
    const f = JSON.parse(ci.sidra_filtro);
    urls.filter(u => /\/n6\//.test(u)).forEach(u => { const tb = (u.match(/\/t\/(\d+)/) || [])[1];
      if (f.c12762[tb]) urls.unshift(u.replace(/\/v\/[^/]+/, "/v/" + f.v).replace(/\/c12762\/[^/]+/, "/c12762/" + f.c12762[tb])); });
  }
  const sel = `Município ${m.municipio} (código IBGE ${m.cod_ibge}), ano ${y}. ${ci.metodo}` +
              (ci.variaveis ? ` Variáveis: ${ci.variaveis}.` : "") + (ci.filtro_cnae ? ` ${ci.filtro_cnae}.` : "");
  const selPm = c.pm ? ` Convertido para "por mil habitantes": valor ÷ população ${c.pm.popAno} × 1.000.` : "";
  return {c, m, ci, tabs, urls, sel: sel + selPm};
}
const ORIG_LONGO = {
  fonte: "Número exatamente como a fonte publica.",
  calculado_fonte: "Conta exata feita sobre números publicados pela fonte (soma de microdados, razão, per capita ou %). Nada é estimado.",
  estimado: "A fonte não publica este número (sigilo estatístico ou ano sem dado oficial). O valor é uma estimativa; quando há mínimo e máximo, o valor verdadeiro está garantidamente dentro desse intervalo.",
  calculado_estimado: "Conta que usa ao menos um número estimado (por exemplo, um per capita com a população interpolada)."};
function showDetail(id, y, i){
  const t = trace(id, y, i); if (!t) return;
  const {c, m, ci} = t;
  const all = MUN.map((_, j) => cell(id, y, j)).filter(Boolean).map(x => x.v).sort((a, b) => b - a);
  const rank = all.indexOf(c.v) + 1, media = all.reduce((a, b) => a + b, 0) / (all.length || 1);
  const pos = all.length > 1 ? `<div class="box">Posição em SC: <b>${rank}º de ${all.length}</b> municípios com dado (1º = maior). Mediana estadual: <b>${fmt(all[Math.floor(all.length / 2)])}</b> · média: ${fmt(media)}.</div>` : "";
  const pm = c.pm ? `<div class="box">Por mil habitantes = ${fmt(c.pm.base)} ${esc(ci.unidade)} (${ORIG_TXT[c.pm.baseO].toLowerCase()}) ÷ população ${c.pm.popAno} (${fmt(c.pm.pop)}) × 1.000.</div>` : "";
  const link = u => /^https?:/.test(u) ? `<a href="${esc(u.split(" :: ")[0])}" target="_blank" rel="noopener noreferrer"><code>${esc(u)}</code></a>` : `<code>${esc(u)}</code>`;
  $("detBody").innerHTML = `<h3>${esc(ci.nome)}</h3><div class="note" style="margin:0">${esc(m.municipio)} · ${y}</div>
    <div class="big" style="margin-top:8px">${fmt(c.v)} <small style="font-size:13px;font-weight:400;color:var(--ink2)">${esc(unit(id))}</small></div>${pm}${pos}
    <div class="box o-${c.o}"><b>${ORIG_TXT[c.o]}.</b> ${ORIG_LONGO[c.o]}${c.lo != null ? `<br>Intervalo possível: <b>${fmt(c.lo)}</b> a <b>${fmt(c.hi)}</b>.` : ""}
      ${c.o.includes("estimado") ? ` <button class="link" data-goto="met-estimativas">Como é estimado?</button>` : ""}</div>
    <dl>
      <dt>Base / tabela na fonte</dt><dd>${t.tabs.map(esc).join("<br>")}</dd>
      <dt>Seleção exata e método</dt><dd>${esc(t.sel)}</dd>
      <dt>Consultar na fonte</dt><dd>${t.urls.map(link).join("<br><br>")}<div class="note">Links do IBGE abrem a consulta já restrita ao município e ao ano (resposta em JSON).${ci.sidra_filtro ? " O primeiro link traz só a variável e os grupos CNAE que entram na conta; o seguinte traz toda a hierarquia CNAE do município (necessária para conferir deduções e intervalos); o de 'n3/42' é o total estadual usado nas médias." : ""} Arquivos de microdados (RAIS, DATASUS, CNPJ) são o arquivo inteiro: aplique o filtro descrito acima.</div></dd>
      <dt>Arquivo bruto guardado (auditoria)</dt><dd>${c.a.map(a => { const f = FONTE[a] || {};
        return `<code>${esc(a)}</code><br><small>baixado em ${esc(f.baixado_em_utc || "?")} · SHA-256 <code>${esc((f.sha256_original || "?").slice(0, 16))}…</code></small>`; }).join("<br>")}</dd>
      <dt>Indicador</dt><dd><code>${esc(ci.id)}</code> · fonte: ${esc(ci.fonte)} · tema: ${esc(ci.tema)}</dd>
    </dl>`;
  $("det").style.display = "block";
}
$("detX").onclick = () => $("det").style.display = "none";
document.addEventListener("keydown", e => { if (e.key === "Escape") $("det").style.display = "none"; });
document.addEventListener("click", e => { const g = e.target.closest("[data-goto]"); if (!g) return;
  $("det").style.display = "none"; setTab("met"); setTimeout(() => { const el = document.getElementById(g.dataset.goto); if (el) el.scrollIntoView({behavior: "smooth"}); }, 30); });

function rowsYears(id){
  if (S.ymode === "last") { const ys = years(id); return ys.length ? [ys[ys.length-1]] : []; }
  return years(id).filter(y => y >= S.y0 && y <= S.y1);
}

/* ---------- estado na URL (para compartilhar uma seleção) ---------- */
function save(){
  const h = new URLSearchParams({m:[...S.mun].join("."), i:S.ind.join("."), y:S.ymode === "last" ? "last" : S.y0 + "-" + S.y1}); if (S.permil) h.set("pm", "1");
  h.set("v", S.tab); h.set("ct", chartType); h.set("sc", chartScale); h.set("f", document.body.classList.contains("f-open") ? "1" : "0"); // apresentação: aba e painel de filtros também ficam na URL
  history.replaceState(null, "", "#" + h.toString());
}
function load(){
  const h = new URLSearchParams(location.hash.slice(1));
  if (CTYPES.some(c => c[0] === h.get("ct"))) chartType = h.get("ct");
  if (SCALES.some(c => c[0] === h.get("sc"))) chartScale = h.get("sc");
  S.tab = ["tab", "chart", "map", "met"].includes(h.get("v")) ? h.get("v") : "map"; // abre no mapa com o gráfico ao lado
  const codes = new Set(MUN.map(m => String(m.cod_ibge)));
  (h.get("m") || "").split(".").filter(c => codes.has(c)).forEach(c => S.mun.add(+c));
  S.ind = (h.get("i") || "").split(".").filter(i => CATI[i]);
  S.permil = h.get("pm") === "1";
  const y = h.get("y") || "last";
  if (y !== "last") { const [a,b] = y.split("-").map(Number); S.ymode = "range"; S.y0 = a; S.y1 = b; }
  if (!S.mun.size && !S.ind.length) { // seleção inicial de exemplo
    MUN.filter(m => /^Grande Florianópolis|^Florianópolis/.test(m.regiao_intermediaria || "")).forEach(m => S.mun.add(m.cod_ibge));
    S.ind = ["pop","pib_pc","rais_vinc_total","rais_vinc_pm_comercio","cempre_po_tecnologia","renda_pc_media"].filter(i => CATI[i]);
  }
}

/* ---------- municípios ---------- */
function grpOptions(){
  const t = $("grpTipo").value;
  const vals = [...new Set(MUN.map(m => m[t]).filter(Boolean))].sort((a,b) => a.localeCompare(b, "pt"));
  $("grpVal").innerHTML = vals.map(v => `<option>${esc(v)}</option>`).join("");
}
function renderMun(){
  const q = $("munQ").value.trim().toLowerCase();
  const ms = MUN.filter(m => (!q || m.municipio.toLowerCase().includes(q)) && (!S.munOnlySel || S.mun.has(m.cod_ibge)));
  $("munList").innerHTML = ms.map(m => `<label><input type="checkbox" data-c="${m.cod_ibge}" ${S.mun.has(m.cod_ibge) ? "checked" : ""}> ${esc(m.municipio)} <small>${esc(m.regiao_imediata || "")}</small></label>`).join("") || '<div class="note">Nenhum município.</div>';
  $("nMun").textContent = S.mun.size + " de " + MUN.length;
}
$("munList").addEventListener("change", e => { const c = +e.target.dataset.c; e.target.checked ? S.mun.add(c) : S.mun.delete(c); $("nMun").textContent = S.mun.size + " de " + MUN.length; update(); });
$("munQ").addEventListener("input", renderMun);
$("grpTipo").addEventListener("change", grpOptions);
$("grpAdd").onclick = () => { const t = $("grpTipo").value, v = $("grpVal").value; MUN.filter(m => m[t] === v).forEach(m => S.mun.add(m.cod_ibge)); renderMun(); update(); };
$("munAll").onclick = () => { MUN.forEach(m => S.mun.add(m.cod_ibge)); renderMun(); update(); };
$("munNone").onclick = () => { S.mun.clear(); renderMun(); update(); };
$("munSel").onclick = e => { S.munOnlySel = !S.munOnlySel; e.target.textContent = S.munOnlySel ? "mostrar todos" : "só selecionados"; renderMun(); };

/* ---------- indicadores ---------- */
function renderInd(){
  const q = $("indQ").value.trim().toLowerCase();
  const temas = {};
  CAT.forEach(c => { if (!q || (c.nome + " " + c.tema + " " + c.subtema).toLowerCase().includes(q)) (temas[c.tema] = temas[c.tema] || []).push(c); });
  $("indList").innerHTML = Object.entries(temas).map(([t, cs]) => {
    const nsel = cs.filter(c => S.ind.includes(c.id)).length, dica = Object.entries(TEMA_TXT).find(([k]) => t.includes(k));
    return `<details ${q || nsel ? "open" : ""}><summary>${esc(t)} <span class="cnt">(${nsel ? nsel + "/" : ""}${cs.length})</span></summary>${dica ? `<p class="note">${dica[1]}</p>` : ""}<div class="list ind">` +
      cs.map(c => { const ys = years(c.id), cob = COB[c.id];
        return `<label title="${esc(c.metodo)}"><input type="checkbox" data-i="${c.id}" ${S.ind.includes(c.id) ? "checked" : ""}> <span>${esc(c.nome)} <small>${esc(c.unidade)} · ${ys[0]}${ys.length > 1 ? "–" + ys[ys.length-1] : ""}</small> <span class="badge ${c.origem}">${ORIG_TXT[c.origem]}</span>${cob < 0.95 ? ` <span class="badge warn" title="No ano mais recente, só ${Math.round(cob * MUN.length)} de ${MUN.length} municípios têm dado">incompleto: ${Math.round(cob * 100)}% dos municípios</span>` : ""}</span></label>`; }).join("") +
      `</div></details>`;
  }).join("");
  $("nInd").textContent = S.ind.length + " selecionados";
}
$("indList").addEventListener("change", e => { const i = e.target.dataset.i; if (!i) return;
  if (e.target.checked) S.ind.push(i); else S.ind = S.ind.filter(x => x !== i);
  $("nInd").textContent = S.ind.length + " selecionados"; update(); });
$("indQ").addEventListener("input", renderInd);
$("indNone").onclick = () => { S.ind = []; renderInd(); update(); };

/* ---------- anos ---------- */
$("y0").innerHTML = $("y1").innerHTML = ALLY.map(y => `<option>${y}</option>`).join("");
document.querySelectorAll("input[name=ymode]").forEach(r => r.onchange = () => { S.ymode = r.value; update(); });
$("y0").onchange = $("y1").onchange = () => { S.ymode = "range"; document.querySelector("input[value=range]").checked = true; S.y0 = +$("y0").value; S.y1 = +$("y1").value; if (S.y0 > S.y1) [S.y0, S.y1] = [S.y1, S.y0]; update(); };

/* ---------- dados da seleção ---------- */
function selection(){
  const idx = MUN.map((m, i) => [m, i]).filter(([m]) => S.mun.has(m.cod_ibge));
  const long = [];
  for (const id of S.ind) for (const y of rowsYears(id)) for (const [m, i] of idx) {
    const c = cell(id, y, i); if (!c) continue;
    long.push({i, cod_ibge: m.cod_ibge, municipio: m.municipio, ano: y, indicador: id, valor: c.v, origem: c.o, minimo: c.lo ?? null, maximo: c.hi ?? null, arquivos: c.a});
  }
  return {idx, long};
}

/* ---------- tabela ---------- */
function tableData(){
  const {idx, long} = selection();
  const map = new Map(long.map(r => [r.cod_ibge + "|" + r.ano + "|" + r.indicador, {v: r.valor, o: r.origem, lo: r.minimo, hi: r.maximo}]));
  const last = S.ymode === "last";
  const cols = S.ind.map(id => ({id, ano: last ? rowsYears(id)[0] : null}));
  let rows;
  if (last) rows = idx.map(([m]) => ({m, ano: null}));
  else { const ys = ALLY.filter(y => y >= S.y0 && y <= S.y1); rows = idx.flatMap(([m]) => ys.map(y => ({m, ano: y}))); }
  rows = rows.map(r => ({...r, cells: cols.map(c => map.get(r.m.cod_ibge + "|" + (last ? c.ano : r.ano) + "|" + c.id) || null)}));
  if (!last) rows = rows.filter(r => r.cells.some(Boolean));
  return {cols, rows, last, long};
}
function renderTable(){
  const v = $("view");
  if (!S.mun.size || !S.ind.length) { v.innerHTML = '<div class="empty">Escolha municípios e indicadores à esquerda.</div>'; return; }
  const {cols, rows, last} = tableData();
  if (S.sort) { const {k, dir} = S.sort; rows.sort((a, b) => {
      const va = k < 0 ? a.m.municipio : (a.cells[k] ? a.cells[k].v : -Infinity), vb = k < 0 ? b.m.municipio : (b.cells[k] ? b.cells[k].v : -Infinity);
      return (typeof va === "string" ? va.localeCompare(vb, "pt") : va - vb) * dir; }); }
  let h = `<table><thead><tr><th data-k="-1">Município${last ? "" : " · ano"}</th>` + cols.map((c, k) => { const ci = CATI[c.id];
    return `<th data-k="${k}" title="${esc(ci.metodo)}">${esc(ci.nome)}<small>${esc(unit(c.id))}${c.ano ? " · " + c.ano : ""}</small></th>`; }).join("") + "</tr></thead><tbody>";
  for (const r of rows) {
    h += `<tr><td>${esc(r.m.municipio)}${r.ano ? " · " + r.ano : ""}</td>` + r.cells.map((c, k) => {
      if (!c) return '<td class="na">–</td>';
      const id = cols[k].id, y = last ? cols[k].ano : r.ano;
      const t = ORIG_TXT[c.o] + (c.lo != null ? ` · possível entre ${fmt(c.lo)} e ${fmt(c.hi)}` : "") + " · " + CATI[id].fonte + " · clique para ver a fonte exata";
      return `<td class="o-${c.o}" title="${esc(t)}" tabindex="0" data-i="${id}" data-y="${y}" data-m="${MI[r.m.cod_ibge]}">${fmt(c.v)}</td>`; }).join("") + "</tr>";
  }
  if (S.total && last) {
    h += '<tr class="total"><td>Total da seleção</td>' + cols.map((c, k) => {
      if (CATI[c.id].agregacao !== "soma") return '<td class="na" title="Não somável (razão, média ou índice)">n/a</td>';
      const cs = rows.map(r => r.cells[k]).filter(Boolean); if (!cs.length) return "<td>–</td>";
      const s = cs.reduce((a, c) => a + c.v, 0), est = cs.some(c => c.o === "estimado" || c.o === "calculado_estimado");
      return `<td class="${est ? "o-calculado_estimado" : ""}" title="Soma de ${cs.length} municípios${est ? " (inclui estimados)" : ""}">${fmt(s)}</td>`; }).join("") + "</tr>";
  }
  const anos = [...new Set(cols.map(c => c.ano).filter(Boolean))];
  const aviso = last && anos.length > 1 ? `<p class="note warnbar">Atenção: as colunas mostram <b>anos diferentes</b> (${anos.sort().join(", ")}), porque cada fonte publica em um ritmo. Para comparar o mesmo ano, use "Intervalo" no passo 3.</p>` : "";
  v.innerHTML = aviso + h + "</tbody></table>";
  v.querySelector("tbody").onclick = e => { const td = e.target.closest("td[data-i]"); if (td) showDetail(td.dataset.i, +td.dataset.y, +td.dataset.m); };
  v.querySelector("tbody").onkeydown = e => { if (e.key !== "Enter" && e.key !== " ") return; const td = e.target.closest("td[data-i]"); if (td) { e.preventDefault(); showDetail(td.dataset.i, +td.dataset.y, +td.dataset.m); } };
  v.querySelectorAll("th").forEach(th => { th.tabIndex = 0; th.onkeydown = e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); th.click(); } };
    th.onclick = () => { const k = +th.dataset.k; S.sort = {k, dir: S.sort && S.sort.k === k ? -S.sort.dir : (k < 0 ? 1 : -1)}; renderTable(); }; });
}

/* ---------- cores dos gráficos: cada município mantém a mesma cor enquanto estiver na tela ----------
   A cor segue a entidade (não a posição na lista). Paleta categórica fixa de 8 posições (--s1..--s8),
   "Demais" usa um cinza neutro (--other). Nada é sorteado: a mesma seleção sempre gera as mesmas cores. */
const SLOT = new Map();
function colorSlots(cods){
  cods = [...cods].sort((a, b) => a - b); // ordem canônica: a mesma seleção sempre gera as mesmas cores
  const used = new Set(), out = new Map();
  cods.forEach(c => { const s = SLOT.get(c); if (s && !used.has(s)) { used.add(s); out.set(c, s); } });
  cods.forEach(c => { if (out.has(c)) return;
    for (let s = 1; s <= 8; s++) if (!used.has(s)) { used.add(s); out.set(c, s); SLOT.set(c, s); break; } });
  return out;
}
const CTYPES = [["line", "Linhas · valores"], ["pct", "Linhas · variação acumulada (%)"], ["yoy", "Linhas · variação anual (%)"], ["share", "Participação (%) na seleção"]];
const CTYPE_HELP = {
  line: "Valor de cada município ao longo dos anos.",
  pct: "Variação percentual acumulada em relação ao primeiro ano com dado de cada município (primeiro ano = 0%).",
  yoy: "Variação percentual em relação ao ano anterior (só quando os dois anos têm dado).",
  share: "Quanto cada município representa da soma da seleção (valores absolutos, sem o \"por mil hab.\"). Só para indicadores somáveis."};
let chartInd = null, chartType = "line", chartScale = "zero", CH = null;
const SCALES = [["zero", "Escala linear (a partir do zero)"], ["auto", "Escala linear ajustada aos dados"], ["log", "Escala logarítmica"]];
/* anos do gráfico: acompanham o "Intervalo" do filtro 3; em "ano mais recente" mostram a série inteira */
const chartYears = ind => { const ys = years(ind); return S.ymode === "range" ? ys.filter(y => y >= S.y0 && y <= S.y1) : ys; };
function setRange(a, b){ if (a > b) [a, b] = [b, a]; S.ymode = "range"; S.y0 = a; S.y1 = b; $("y0").value = a; $("y1").value = b; document.querySelector("input[value=range]").checked = true; update(); }
const MAXS = 8;
const DASH = ["", "", "", "7 4", "7 4", "7 4", "2 3", "2 3"]; // linhas: tons variantes ganham tracejado (reforço além da cor)

function selIdx(){ return MUN.map((m, i) => [m, i]).filter(([m]) => S.mun.has(m.cod_ibge)); }
function lastVal(ind, i, raw){ const ys = years(ind); for (let k = ys.length - 1; k >= 0; k--) { const c = (raw ? cellRaw : cell)(ind, ys[k], i); if (c) return c.v; } return -Infinity; }
function chartControls(withInd){
  return `<div class="toolbar ctlrow">${withInd ? `<select id="chInd" aria-label="Indicador do gráfico">${S.ind.map(i => `<option value="${i}" ${i === chartInd ? "selected" : ""}>${esc(CATI[i].nome)} (${esc(unit(i))})</option>`).join("")}</select>` : ""}
    <select id="chType" aria-label="Tipo de gráfico">${CTYPES.map(([k, n]) => `<option value="${k}" ${k === chartType ? "selected" : ""}>${n}</option>`).join("")}</select>
    <select id="chScale" aria-label="Escala do eixo vertical" ${chartType === "share" ? "disabled" : ""}>${SCALES.map(([k, n]) => `<option value="${k}" ${k === chartScale ? "selected" : ""}>${n}</option>`).join("")}</select>
    <span class="yr"><label>De <select id="chY0" aria-label="Ano inicial do gráfico">${ALLY.map(y => `<option ${y === (S.ymode === "range" ? S.y0 : ALLY[0]) ? "selected" : ""}>${y}</option>`).join("")}</select></label>
      <label>até <select id="chY1" aria-label="Ano final do gráfico">${ALLY.map(y => `<option ${y === (S.ymode === "range" ? S.y1 : ALLY[ALLY.length - 1]) ? "selected" : ""}>${y}</option>`).join("")}</select></label>
      <button type="button" class="link" id="chAll">todo o período</button></span></div>
    <p class="note chhelp" id="chHelp">${CTYPE_HELP[chartType]}</p>`;
}
function drawChart(host, ind){
  const W = Math.max(300, host.clientWidth);
  host.innerHTML = chartBody(ind, chartType, W);
  const svg = host.querySelector("svg"); if (svg && CH) hover(svg);
}
function bindChartControls(root, withInd, redraw){
  if (withInd) $("chInd").onchange = e => { chartInd = e.target.value; redraw(); };
  $("chType").onchange = e => { chartType = e.target.value; $("chHelp").textContent = CTYPE_HELP[chartType]; $("chScale").disabled = chartType === "share"; redraw(); };
  $("chScale").onchange = e => { chartScale = e.target.value; save(); redraw(); };
  $("chY0").onchange = $("chY1").onchange = () => setRange(+$("chY0").value, +$("chY1").value);
  $("chAll").onclick = () => setRange(ALLY[0], ALLY[ALLY.length - 1]);
}
function renderChart(){
  const v = $("view");
  if (!S.mun.size || !S.ind.length) { v.innerHTML = '<div class="empty">Escolha municípios e indicadores nos filtros acima.</div>'; return; }
  if (!S.ind.includes(chartInd)) chartInd = S.ind[0];
  v.innerHTML = `<div id="chart">${chartControls(true)}<div id="chBody"></div></div>`;
  const redraw = () => drawChart($("chBody"), chartInd);
  bindChartControls(v, true, redraw); redraw();
}
/* monta as séries (um ponto por ano) conforme o tipo de gráfico */
function buildSeries(ind, type, ys){
  let sel = selIdx(), cut = 0;
  if (sel.length > MAXS) { cut = sel.length - MAXS; sel = sel.map(x => [x, lastVal(ind, x[1])]).sort((a, b) => b[1] - a[1]).slice(0, MAXS).map(a => a[0]).sort((a, b) => a[1] - b[1]); }
  const slots = colorSlots(sel.map(([m]) => m.cod_ibge));
  const ser = sel.map(([m, i]) => {
    const raw = ys.map(y => ({y, c: cell(ind, y, i)}));
    let base = null; for (const p of raw) if (p.c) { base = p.c.v; break; }
    const pts = raw.map((p, k) => {
      if (!p.c) return {y: p.y, v: null};
      const est = p.c.o.includes("estimado");
      if (type === "line") return {y: p.y, v: p.c.v, est};
      if (type === "pct") return {y: p.y, v: base ? (p.c.v - base) / Math.abs(base) * 100 : null, est, raw: p.c.v};
      const q = raw[k - 1]; return {y: p.y, v: q && q.c && q.c.v ? (p.c.v - q.c.v) / Math.abs(q.c.v) * 100 : null, est: est || (q && q.c && q.c.o.includes("estimado")), raw: p.c.v};
    });
    return {m, col: `var(--s${slots.get(m.cod_ibge)})`, dash: DASH[slots.get(m.cod_ibge) - 1], pts};
  });
  return {ser, cut};
}
function chartBody(ind, type, W){
  if (!S.mun.size) return '<div class="empty">Escolha ao menos um município.</div>';
  const ys = chartYears(ind), ci = CATI[ind];
  if (type === "share") {
    if (ci.agregacao !== "soma") return `<div class="note warnbar">Participação (%) só faz sentido para indicadores somáveis (contagens e valores em R$). “${esc(ci.nome)}” é uma razão, média ou índice; escolha outro tipo de gráfico.</div>`;
    return shareChart(ind, ys, W);
  }
  if (ys.length < 2) return `<div class="note">${S.ymode === "range" ? `No período escolhido (${S.y0}–${S.y1}) este indicador tem ${ys.length ? "um único ano (" + ys[0] + ")" : "nenhum ano"}; amplie o intervalo ou veja-o na tabela e no mapa.` : `Este indicador tem um único ano (${ys[0] || "–"}); veja-o na tabela, no mapa ou em “Participação (%)”.`}</div>`;
  const {ser, cut} = buildSeries(ind, type, ys);
  return (cut ? `<p class="note">Há ${ser.length + cut} municípios selecionados: o gráfico mostra os ${MAXS} maiores no último ano com dado. Veja todos na tabela.</p>` : "") + lineChart(ser, ys, type, W);
}
function legendHtml(items, est){
  return `<div class="legend">` + items.map(([n, col]) => `<span><span class="sw" style="background:${col};border:none"></span>${esc(n)}</span>`).join("") + (est ? `<span>○ = ponto estimado</span>` : "") + `</div>`;
}
function lineChart(ser, ys, type, W){
  const wide = W >= 560, H = wide ? 340 : 290, R = wide ? 130 : 14, T = 14, B = 30, pc = type !== "line", suf = pc ? "%" : "";
  let vals = ser.flatMap(s => s.pts.filter(p => p.v != null).map(p => p.v));
  if (!vals.length) return '<div class="note">Sem dados para esta combinação.</div>';
  let sc = chartScale, scNote = "";
  if (sc === "log" && (pc || !vals.some(v => v > 0))) { sc = "zero"; scNote = '<p class="note">A escala logarítmica só vale para valores positivos (não para variações em %); o gráfico usa a escala linear.</p>'; }
  let lo, hi, nice, yv;
  if (sc === "log") { // eixo logarítmico: valores ≤ 0 não aparecem
    ser = ser.map(s => ({...s, pts: s.pts.map(p => p.v > 0 ? p : {...p, v: null})})); vals = vals.filter(v => v > 0);
    const l0 = Math.floor(Math.log10(Math.min(...vals))), l1 = Math.max(Math.ceil(Math.log10(Math.max(...vals))), l0 + 1);
    lo = Math.pow(10, l0); hi = Math.pow(10, l1); nice = [];
    for (let d = l0; d <= l1; d++) for (const m of (l1 - l0 <= 4 ? [1, 2, 5] : [1])) { const t = m * Math.pow(10, d); if (t >= lo && t <= hi) nice.push(t); }
    yv = v => T + (H - T - B) * (1 - (Math.log10(v) - l0) / (l1 - l0));
  } else {
    const mn = Math.min(...vals), mx = Math.max(...vals);
    lo = sc === "auto" ? mn : Math.min(0, mn); hi = sc === "auto" ? mx : Math.max(0, mx); if (hi === lo) hi = lo + 1;
    if (sc === "auto") { const pad = (hi - lo) * .06; lo -= pad; hi += pad; if (mn >= 0 && lo < 0) lo = 0; }
    nice = niceTicks(lo, hi); lo = nice[0]; hi = nice[nice.length - 1];
    yv = v => T + (H - T - B) * (1 - (v - lo) / (hi - lo));
  }
  const L = Math.max(wide ? 56 : 44, Math.max(...nice.map(t => (fmt(t) + suf).length)) * 6.4 + 16); // margem esquerda cabe o maior rótulo
  const x = y => L + (W - L - R) * (ys.length === 1 ? .5 : (y - ys[0]) / (ys[ys.length - 1] - ys[0]));
  const tipFn = y => `<b>${y}</b>${pc ? ` <small>(${type === "pct" ? "acumulada" : "vs. ano anterior"})</small>` : ""}<br>` + ser.map(s => { const p = s.pts.find(p => p.y === y); return p && p.v != null ? {s, p} : null; }).filter(Boolean)
    .sort((a, b) => b.p.v - a.p.v).map(({s, p}) => `<span class="sw" style="background:${s.col};border:none;width:9px;height:9px"></span> ${esc(s.m.municipio)}: <b>${pc && p.v > 0 ? "+" : ""}${fmt(p.v)}${suf}</b>${pc ? ` <small>(${fmt(p.raw)})</small>` : ""}${p.est ? " <i>(estimado)</i>" : ""}`).join("<br>");
  CH = {x, W, H, T, B, ys, tip: tipFn, line: true};
  let g = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${esc(CATI[chartInd || S.ind[0]].nome)}: ${esc(CTYPES.find(c => c[0] === type)[1])}">`;
  nice.forEach(t => g += `<line x1="${L}" x2="${W - R}" y1="${yv(t)}" y2="${yv(t)}" stroke="${t === 0 && pc ? "var(--ink2)" : "var(--line)"}"${t === 0 && pc ? ' stroke-width="1.4"' : ""}/><text x="${L - 8}" y="${yv(t) + 4}" text-anchor="end">${fmt(t)}${suf}</text>`);
  const step = Math.ceil(ys.length / (wide ? 10 : 5));
  ys.forEach((y, k) => { if (k === ys.length - 1 || (k % step === 0 && ys.length - 1 - k >= step * .6)) g += `<text x="${x(y)}" y="${H - 10}" text-anchor="middle">${y}</text>`; });
  const ends = [];
  ser.forEach(s => {
    let d = "", pen = false;
    s.pts.forEach(p => { if (p.v == null) { pen = false; return; } d += (pen ? "L" : "M") + x(p.y).toFixed(1) + " " + yv(p.v).toFixed(1); pen = true; });
    g += `<path d="${d}" fill="none" stroke="${s.col}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"${s.dash ? ` stroke-dasharray="${s.dash}"` : ""}/>`;
    s.pts.forEach(p => { if (p.v != null && p.est) g += `<circle cx="${x(p.y)}" cy="${yv(p.v)}" r="4" fill="var(--surface)" stroke="${s.col}" stroke-width="2"/>`; });
    const lp = [...s.pts].reverse().find(p => p.v != null);
    if (lp) ends.push({s, y: yv(lp.v), x: x(lp.y)});
  });
  if (wide && ser.length <= 5) { // rótulo direto no fim de cada linha, sem sobreposição
    ends.sort((a, b) => a.y - b.y); for (let k = 1; k < ends.length; k++) if (ends[k].y - ends[k - 1].y < 14) ends[k].ty = (ends[k - 1].ty ?? ends[k - 1].y) + 14;
    ends.forEach(e => g += `<text x="${e.x + 8}" y="${(e.ty ?? e.y) + 4}" style="fill:var(--ink)">${esc(e.s.m.municipio)}</text>`); }
  g += `<line id="xh" y1="${T}" y2="${H - B}" stroke="var(--ink2)" stroke-dasharray="3 3" style="display:none"/></svg>`;
  return scNote + g + legendHtml(ser.map(s => [s.m.municipio, s.col]), ser.some(s => s.pts.some(p => p.est)));
}
/* participação (%) de cada município na soma da seleção */
function shareChart(ind, ys, W){
  let sel = selIdx(); const total = sel.length;
  const rank = sel.map(x => [x, lastVal(ind, x[1], true)]).sort((a, b) => b[1] - a[1]).map(a => a[0]);
  const shown = rank.length > MAXS ? rank.slice(0, MAXS - 1) : rank, rest = rank.slice(shown.length);
  const slots = colorSlots(shown.map(([m]) => m.cod_ibge));
  const items = shown.map(([m, i]) => ({n: m.municipio, i, col: `var(--s${slots.get(m.cod_ibge)})`}));
  if (rest.length) items.push({n: `Demais (${rest.length})`, is: rest.map(r => r[1]), col: "var(--other)"});
  const val = (it, y) => { const ids = it.is || [it.i]; let s = 0, any = false; ids.forEach(i => { const c = cellRaw(ind, y, i); if (c && c.v > 0) { s += c.v; any = true; } }); return any ? s : null; };
  const cols = ys.map(y => { const vs = items.map(it => val(it, y)); const tot = vs.reduce((a, b) => a + (b || 0), 0); return {y, vs, tot}; }).filter(c => c.tot > 0);
  if (!cols.length) return '<div class="note">Sem dados para esta seleção.</div>';
  const unitTxt = esc(CATI[ind].unidade), note = total > 1 ? "" : '<p class="note">Com um único município a participação é sempre 100%. Selecione mais municípios.</p>';
  const leg = legendHtml(items.map(it => [it.n, it.col]), false);
  const wide = W >= 560;
  if (cols.length === 1) { // um ano só: barras horizontais ordenadas
    const c = cols[0], rows = items.map((it, k) => ({it, v: c.vs[k]})).filter(r => r.v != null), RH = 28, LW = wide ? 170 : 110, VW = 70, H = rows.length * RH + 12;
    const bw = Math.max(40, W - LW - VW - 8);
    let g = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="Participação percentual na seleção, ${c.y}">`;
    rows.forEach((r, k) => { const sh = r.v / c.tot * 100, y0 = 6 + k * RH;
      g += `<text x="${LW - 8}" y="${y0 + 16}" text-anchor="end" style="fill:var(--ink)">${esc(r.it.n.length > 24 ? r.it.n.slice(0, 23) + "…" : r.it.n)}</text><rect x="${LW}" y="${y0 + 3}" width="${Math.max(1.5, bw * sh / 100)}" height="18" rx="4" fill="${r.it.col}"/><text x="${LW + Math.max(1.5, bw * sh / 100) + 6}" y="${y0 + 16}" style="fill:var(--ink)">${fmt(sh)}%</text>`; });
    CH = null; return `<p class="note">${c.y} · soma da seleção: <b>${fmt(c.tot)}</b> ${unitTxt}</p>` + g + "</svg>" + note;
  }
  const H = wide ? 340 : 290, L = wide ? 52 : 42, R = 10, T = 12, B = 30, pw = W - L - R, step = pw / cols.length, bw = Math.min(46, step * .72);
  const cx = k => L + step * (k + .5), yv = p => T + (H - T - B) * (1 - p / 100);
  CH = {x: y => cx(cols.findIndex(c => c.y === y)), W, H, T, B, ys: cols.map(c => c.y), line: false,
    tip: y => { const c = cols.find(c => c.y === y); return `<b>${y}</b> <small>soma: ${fmt(c.tot)}</small><br>` + items.map((it, k) => c.vs[k] == null ? "" :
      `<span class="sw" style="background:${it.col};border:none;width:9px;height:9px"></span> ${esc(it.n)}: <b>${fmt(c.vs[k] / c.tot * 100)}%</b> <small>(${fmt(c.vs[k])})</small>`).filter(Boolean).join("<br>"); }};
  let g = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="Participação percentual na seleção por ano">`;
  [0, 25, 50, 75, 100].forEach(t => g += `<line x1="${L}" x2="${W - R}" y1="${yv(t)}" y2="${yv(t)}" stroke="var(--line)"/><text x="${L - 6}" y="${yv(t) + 4}" text-anchor="end">${t}%</text>`);
  const lstep = Math.ceil(cols.length / (wide ? 12 : 5));
  cols.forEach((c, k) => { let acc = 0;
    items.forEach((it, j) => { if (c.vs[j] == null) return; const h0 = c.vs[j] / c.tot * 100, y1 = yv(acc + h0), y2 = yv(acc);
      g += `<rect x="${cx(k) - bw / 2}" y="${y1}" width="${bw}" height="${Math.max(0, y2 - y1)}" fill="${it.col}" stroke="var(--surface)" stroke-width="1.5"/>`; acc += h0; });
    if (k === cols.length - 1 || (k % lstep === 0 && cols.length - 1 - k >= lstep * .6)) g += `<text x="${cx(k)}" y="${H - 10}" text-anchor="middle">${c.y}</text>`; });
  return g + `</svg>` + leg + note;
}
function niceTicks(lo, hi){
  const span = hi - lo, step0 = Math.pow(10, Math.floor(Math.log10(span / 5))), err = span / 5 / step0;
  const step = step0 * (err >= 7.5 ? 10 : err >= 3.5 ? 5 : err >= 1.5 ? 2 : 1);
  const a = Math.floor(lo / step) * step, out = []; for (let t = a; t <= hi + step * .999; t += step) out.push(+t.toPrecision(12)); return out;
}
function hover(svg){
  const tip = $("tip"), xh = svg.querySelector("#xh"), C = CH;
  svg.addEventListener("pointermove", e => {
    const r = svg.getBoundingClientRect(), px = (e.clientX - r.left) * (C.W / r.width);
    const y = C.ys.reduce((a, b) => Math.abs(C.x(b) - px) < Math.abs(C.x(a) - px) ? b : a);
    if (xh) { xh.setAttribute("x1", C.x(y)); xh.setAttribute("x2", C.x(y)); xh.style.display = ""; }
    tip.innerHTML = C.tip(y); tip.style.display = "block";
    tip.style.left = Math.max(6, Math.min(e.clientX + 14, innerWidth - 330)) + "px"; tip.style.top = Math.min(e.clientY + 14, innerHeight - 140) + "px";
  });
  svg.addEventListener("pointerleave", () => { tip.style.display = "none"; if (xh) xh.style.display = "none"; });
}

/* ---------- mapa (um indicador, um ano, todos os municípios) com zoom + gráfico ao lado ---------- */
let mapInd = null, mapYear = null, mapOnlySel = false, MV = null, mapAbort = null;
function renderMap(){
  const v = $("view");
  if (!S.ind.length) { v.innerHTML = '<div class="empty">Escolha ao menos um indicador nos filtros acima para colorir o mapa.</div>'; return; }
  if (!S.ind.includes(mapInd)) mapInd = S.ind[0];
  const ys = years(mapInd); if (!ys.includes(mapYear)) mapYear = ys[ys.length - 1];
  const ci = CATI[mapInd], G = D.mapa;
  const B0 = {x: -2, y: -2, w: G.w + 4, h: G.h + 4};
  if (!MV || MV.bw !== G.w) MV = {...B0, bw: G.w};
  const cs = MUN.map((m, i) => (mapOnlySel && !S.mun.has(m.cod_ibge)) ? null : cell(mapInd, mapYear, i));
  const vals = cs.filter(Boolean).map(c => c.v).sort((a, b) => a - b);
  const q = p => vals[Math.floor(p * (vals.length - 1))];
  const br = vals.length ? [...new Set([q(.2), q(.4), q(.6), q(.8)])].filter(b => b < vals[vals.length - 1]) : [];
  const nC = br.length + 1, cls = x => { const k = br.findIndex(b => x <= b); return k < 0 ? br.length : k; };
  const col = k => `var(--q${nC === 1 ? 3 : 1 + Math.round(k * 4 / (nC - 1))})`;
  let h = `<div class="mapgrid"><section class="panel mapcol" id="map"><div class="ctl">
    <select id="mpInd" aria-label="Indicador do mapa">${S.ind.map(i => `<option value="${i}" ${i === mapInd ? "selected" : ""}>${esc(CATI[i].nome)} (${esc(unit(i))})</option>`).join("")}</select>
    <select id="mpY" aria-label="Ano do mapa">${ys.map(y => `<option ${y === mapYear ? "selected" : ""}>${y}</option>`).join("")}</select>
    <label class="opt"><input type="checkbox" id="mpSel" ${mapOnlySel ? "checked" : ""}> colorir só os selecionados</label></div>
    <div class="mapwrap"><svg class="mapsvg" viewBox="${MV.x} ${MV.y} ${MV.w} ${MV.h}" role="img" aria-label="Mapa de ${esc(ci.nome)}, ${mapYear}">
    <defs><pattern id="hatch" patternUnits="userSpaceOnUse" width="5" height="5" patternTransform="rotate(45)"><line x1="0" y1="0" x2="0" y2="5" stroke="var(--ink)" stroke-width="1.3" opacity=".6"/></pattern></defs>`;
  const sel = [], over = [];
  MUN.forEach((m, i) => { const d = G.p[m.cod_ibge]; if (!d) return; const c = cs[i];
    h += `<path d="${d}" data-m="${i}" fill="${c ? col(cls(c.v)) : "var(--na)"}" stroke="var(--surface)" stroke-width=".6" vector-effect="non-scaling-stroke"/>`;
    if (c && c.o.includes("estimado")) over.push(`<path d="${d}" fill="url(#hatch)" pointer-events="none"/>`);
    if (S.mun.has(m.cod_ibge)) sel.push(`<path d="${d}" fill="none" stroke="var(--ink)" stroke-width="1.6" vector-effect="non-scaling-stroke" pointer-events="none"/>`); });
  h += over.join("") + sel.join("") + `</svg>
    <div class="zoomctl" role="group" aria-label="Zoom do mapa"><button type="button" id="zIn" aria-label="Aproximar" title="Aproximar">+</button><button type="button" id="zOut" aria-label="Afastar" title="Afastar">−</button><button type="button" id="zReset" aria-label="Mostrar o estado inteiro" title="Mostrar o estado inteiro">⤢</button></div>
    <span class="zoomhint">Role, arraste ou use + / − para dar zoom</span></div>`;
  const lim = [vals[0], ...br, vals[vals.length - 1]];
  const fmtL = x => x.toLocaleString("pt-BR", {maximumFractionDigits: Math.abs(x) >= 100 ? 0 : 1});
  h += `<div class="legend maplegend">` + (vals.length ? Array.from({length: nC}, (_, k) =>
      `<span><span class="sw" style="background:${col(k)};border:none"></span>${k === 0 ? fmtL(lim[0]) : "> " + fmtL(lim[k])} – ${fmtL(lim[k + 1])}</span>`).join("") : "") +
    `<span><span class="sw" style="background:var(--na);border:none"></span>sem dado</span>
     <span><svg width="14" height="14" aria-hidden="true"><rect width="14" height="14" fill="var(--q2)"/><rect width="14" height="14" fill="url(#hatch)"/></svg>hachurado = estimado</span>
     <span><span class="sw" style="background:none;border:2px solid var(--ink)"></span>selecionado</span></div>
    <p class="note">${esc(unit(ci.id))}, ${mapYear}. Cores por quintis (cada faixa reúne cerca de 1/5 dos municípios com dado). Passe o mouse para ver o número e a origem; clique para incluir ou tirar o município da seleção.</p></section>
    <section class="panel chartcol"><h3>${esc(ci.nome)} ao longo do tempo</h3>${chartControls(false)}<div id="chBody"></div></section></div>`;
  v.innerHTML = h;
  $("mpInd").onchange = e => { mapInd = e.target.value; chartInd = mapInd; renderMap(); };
  $("mpY").onchange = e => { mapYear = +e.target.value; renderMap(); };
  $("mpSel").onchange = e => { mapOnlySel = e.target.checked; renderMap(); };
  chartInd = mapInd;
  const redraw = () => selIdx().length ? drawChart($("chBody"), mapInd) : ($("chBody").innerHTML = '<div class="empty">Selecione municípios (filtros ou clique no mapa) para ver o gráfico.</div>');
  bindChartControls(v, false, redraw); redraw();
  const svg = v.querySelector(".mapsvg"), tip = $("tip");
  /* tooltip e seleção por clique */
  let moved = false;
  svg.addEventListener("mousemove", e => { const p = e.target.closest("path[data-m]"); if (!p) { tip.style.display = "none"; return; }
    const i = +p.dataset.m, m = MUN[i], c = cs[i];
    tip.innerHTML = `<b>${esc(m.municipio)}</b> · ${mapYear}<br>` + (c ? `${esc(ci.nome)}: <b>${fmt(c.v)}</b> ${esc(unit(ci.id))}<br>` +
      `<span class="cs o-${c.o}">${ORIG_TXT[c.o]}</span>${c.lo != null ? ` possível entre ${fmt(c.lo)} e ${fmt(c.hi)}` : ""}<br><small>${esc(trace(mapInd, mapYear, i).tabs.join(" ; "))}</small>` : "sem dado") +
      `<br><small>${S.mun.has(m.cod_ibge) ? "clique para tirar da seleção" : "clique para selecionar"}</small>`;
    tip.style.display = "block"; tip.style.left = Math.max(6, Math.min(e.clientX + 14, innerWidth - 330)) + "px"; tip.style.top = Math.min(e.clientY + 14, innerHeight - 150) + "px"; });
  svg.addEventListener("mouseleave", () => tip.style.display = "none");
  svg.addEventListener("click", e => { if (moved) { moved = false; return; } const p = e.target.closest("path[data-m]"); if (!p) return; const cod = MUN[+p.dataset.m].cod_ibge;
    S.mun.has(cod) ? S.mun.delete(cod) : S.mun.add(cod); tip.style.display = "none"; renderMun(); update(); });
  /* zoom: roda do mouse, duplo clique, botões, arrastar (mover) e pinça no celular */
  if (mapAbort) mapAbort.abort(); mapAbort = new AbortController(); const sig = {signal: mapAbort.signal};
  const apply = () => { MV.w = Math.min(B0.w, Math.max(B0.w / 16, MV.w)); MV.h = MV.w * B0.h / B0.w;
    MV.x = Math.min(B0.x + B0.w - MV.w, Math.max(B0.x, MV.x)); MV.y = Math.min(B0.y + B0.h - MV.h, Math.max(B0.y, MV.y));
    svg.setAttribute("viewBox", `${MV.x} ${MV.y} ${MV.w} ${MV.h}`); svg.classList.toggle("zoomed", MV.w < B0.w - 1); };
  const toSvg = (cx, cy) => { const m = svg.getScreenCTM(); return m ? new DOMPoint(cx, cy).matrixTransform(m.inverse()) : {x: MV.x + MV.w / 2, y: MV.y + MV.h / 2}; };
  const zoom = (f, px, py) => { px ??= MV.x + MV.w / 2; py ??= MV.y + MV.h / 2; const nw = Math.min(B0.w, Math.max(B0.w / 16, MV.w / f)), k = nw / MV.w;
    MV.x = px - (px - MV.x) * k; MV.y = py - (py - MV.y) * k; MV.w = nw; apply(); };
  $("zIn").onclick = () => zoom(1.5); $("zOut").onclick = () => zoom(1 / 1.5);
  $("zReset").onclick = () => { Object.assign(MV, B0); apply(); };
  svg.addEventListener("wheel", e => { e.preventDefault(); const p = toSvg(e.clientX, e.clientY); zoom(e.deltaY < 0 ? 1.25 : 1 / 1.25, p.x, p.y); }, {passive: false});
  svg.addEventListener("dblclick", e => { const p = toSvg(e.clientX, e.clientY); zoom(2, p.x, p.y); });
  const ptr = new Map(); let pan = null, pinch = 0;
  svg.addEventListener("pointerdown", e => { ptr.set(e.pointerId, {x: e.clientX, y: e.clientY}); moved = false;
    if (ptr.size === 1) pan = {x: e.clientX, y: e.clientY}; else { pan = null; const [a, b] = [...ptr.values()]; pinch = Math.hypot(a.x - b.x, a.y - b.y); } });
  addEventListener("pointermove", e => { if (!ptr.has(e.pointerId)) return; const prev = ptr.get(e.pointerId); ptr.set(e.pointerId, {x: e.clientX, y: e.clientY});
    if (ptr.size === 2) { const [a, b] = [...ptr.values()], d = Math.hypot(a.x - b.x, a.y - b.y); if (pinch) { const p = toSvg((a.x + b.x) / 2, (a.y + b.y) / 2); zoom(d / pinch, p.x, p.y); } pinch = d; moved = true; return; }
    if (pan && ptr.size === 1) { if (!moved && Math.hypot(e.clientX - pan.x, e.clientY - pan.y) < 5) return; moved = true;
      const k = 1 / svg.getScreenCTM().a; MV.x -= (e.clientX - prev.x) * k; MV.y -= (e.clientY - prev.y) * k; apply(); tip.style.display = "none"; } }, sig);
  const up = e => { ptr.delete(e.pointerId); pinch = 0; if (!ptr.size) pan = null; else if (ptr.size === 1) { const r = [...ptr.values()][0]; pan = {x: r.x, y: r.y}; } };
  addEventListener("pointerup", up, sig); addEventListener("pointercancel", up, sig);
  apply();
}

/* ---------- metodologia e fontes ---------- */
function hasEst(id){ return Object.values(VAL[id] || {}).some(e => e.o && Object.values(e.o).some(k => k >= 2)) || CATI[id].origem.includes("estimado"); }
function renderMet(){
  const est = CAT.filter(c => hasEst(c.id));
  const grp = {}; D.fontes.forEach(f => { const k = tabKey(f.arquivo); const g = grp[k] = grp[k] || {n: 0, url: f.url, d0: f.baixado_em_utc, d1: f.baixado_em_utc};
    g.n++; if (f.baixado_em_utc < g.d0) g.d0 = f.baixado_em_utc; if (f.baixado_em_utc > g.d1) g.d1 = f.baixado_em_utc; });
  $("view").innerHTML = `<div class="met">
  <nav><a href="#met-origem">Origem dos números</a><a href="#met-auditar">Como auditar</a><a href="#met-estimativas">Estimativas</a><a href="#met-cuidados">Cuidados</a><a href="#met-ind">Indicadores</a><a href="#met-bases">Bases de dados</a></nav>
  <h3 id="met-origem">Origem de cada número</h3>
  <p>Cada valor do painel tem uma das quatro origens abaixo. A classificação é feita <b>valor por valor</b>: um mesmo indicador pode ser exato em um município e estimado em outro.</p>
  <table><tr><th>Origem</th><th>Significado</th></tr>${ORIG.map(o => `<tr><td><span class="cs o-${o}">${ORIG_TXT[o]}</span></td><td>${ORIG_LONGO[o]}</td></tr>`).join("")}</table>
  <h3 id="met-auditar">Como auditar qualquer valor</h3>
  <ol><li>Clique no número (tabela) ou passe o mouse (mapa). O painel mostra a <b>tabela na fonte</b>, a <b>seleção exata</b> (município, ano, variável oficial, categorias ou grupos CNAE) e o <b>link de consulta</b>.</li>
  <li>Nos dados do IBGE/SIDRA, o link é a mesma consulta usada no download, restrita ao município e ao ano: o número aparece na resposta.</li>
  <li>Em microdados (RAIS, DATASUS, CNPJ) o valor é uma contagem ou soma de muitos registros: o link leva ao arquivo oficial e a seleção diz qual filtro aplicar.</li>
  <li>Cada arquivo bruto foi guardado sem alteração, com data do download e hash SHA-256 (aba <b>fontes</b> do Excel). Baixando de novo e comparando o hash, sabe-se se a fonte mudou o arquivo desde então.</li>
  <li>Todo o processamento é reproduzível: <code>pipeline/run_all.py</code>.</li></ol>
  <h3 id="met-estimativas">Como os números estimados são feitos</h3>
  <p><b>1. CEMPRE (IBGE): pessoal ocupado e assalariados por setor em cada município.</b> O IBGE oculta com "X" o número de grupos CNAE que poderiam identificar empresas. O painel usa tudo o que o IBGE publica para o município: o total, as seções, as divisões e os grupos visíveis.</p>
  <ul><li><b>Dedução exata:</b> se só um grupo está oculto dentro de um nível conhecido, ele é a diferença (pai − filhos publicados). Esses valores aparecem como <i>calculado da fonte</i>, não como estimados.</li>
  <li><b>Intervalo (mínimo e máximo):</b> para cada nível conhecido acima dos grupos ocultos, sabe-se exatamente quanto está oculto ali dentro. O setor recebe no mínimo a parte oculta que só pode ser dele e no máximo toda a parte oculta que pode ser dele. Assim, "possível entre 64.535 e 64.615" quer dizer que o valor verdadeiro está garantidamente nesse intervalo, dado o que o IBGE publicou.</li>
  <li><b>Valor central:</b> a parte oculta é repartida entre os grupos ocultos proporcionalmente ao número de estabelecimentos de cada um (publicado pelo IBGE) × pessoal médio por estabelecimento do mesmo grupo em SC. O resultado fica sempre dentro do intervalo.</li>
  <li><b>Exemplo de por que isso importa:</b> em Florianópolis (2014), a divisão 78 publicada obriga "Serviços técnicos" a somar exatamente 33.546 pessoas; a planilha v5 estimava 19.530.</li>
  <li>Se o próprio total do município é sigiloso, o setor que dependeria de rateio fica vazio em vez de inventado.</li></ul>
  <p><b>2. População em ano sem número oficial (2023).</b> O IBGE não publicou estimativa nem censo para 2023. Usa-se interpolação linear entre 2022 (Censo) e 2024 (estimativa). Tudo o que divide pela população de 2023 vira <i>calculado de estimado</i>.</p>
  <p><b>Indicadores que têm valores estimados</b> (o método completo de cada um):</p>
  <table><tr><th>Indicador</th><th>Método</th></tr>${est.map(c => `<tr><td>${esc(c.nome)}<br><code>${c.id}</code></td><td>${esc(c.metodo)}</td></tr>`).join("")}</table>
  <h3 id="met-cuidados">Cuidados de interpretação</h3>
  <ul><li><b>CEMPRE 2021→2022:</b> o cadastro passou a usar o eSocial; são tabelas diferentes (6450 até 2021, 9528 a partir de 2022).</li>
  <li><b>RAIS 2023:</b> o número de estabelecimentos declarados salta (eSocial). Os indicadores usam só estabelecimentos com pelo menos 1 vínculo, o que suaviza mas não elimina a quebra.</li>
  <li><b>Porte na RAIS</b> é do estabelecimento (régua Sebrae de empregados), não da empresa: o arquivo público não identifica a empresa.</li>
  <li><b>CEMPRE × RAIS</b> medem coisas diferentes: pessoal ocupado (inclui sócios) por unidade local × vínculos formais ativos em 31/12.</li>
  <li><b>População 2021→2022:</b> as estimativas anteriores ao Censo 2022 não foram revistas pelo IBGE; alguns municípios mostram saltos de nível.</li>
  <li><b>Mortalidade infantil</b> é instável em municípios pequenos; prefira somar vários anos.</li>
  <li><b>Siconfi:</b> valores declarados pelo município; ano sem declaração fica vazio.</li></ul>
  <h3 id="met-ind">Indicadores (${CAT.length})</h3>
  <input type="search" id="metQ" placeholder="Filtrar indicadores…" style="max-width:360px">
  <table id="metT"><thead><tr><th>Indicador</th><th>Unidade · anos</th><th>Origem padrão</th><th>Fonte e método</th></tr></thead><tbody>${CAT.map(c => { const ys = years(c.id);
    return `<tr><td>${esc(c.nome)}<br><code>${c.id}</code><br><small>${esc(c.tema)}</small></td><td>${esc(c.unidade)}<br>${ys[0] || ""}${ys.length > 1 ? "–" + ys[ys.length-1] : ""}</td><td><span class="cs o-${c.origem}">${ORIG_TXT[c.origem]}</span></td>
      <td><b>${esc(c.fonte)}</b> · ${esc(c.metodo)}${c.variaveis ? `<br><small>Variáveis: ${esc(c.variaveis)}</small>` : ""}${c.filtro_cnae ? `<br><small>${esc(c.filtro_cnae)}</small>` : ""}</td></tr>`; }).join("")}</tbody></table>
  <h3 id="met-bases">Bases de dados baixadas (${D.fontes.length} arquivos brutos)</h3>
  <table><tr><th>Base / tabela</th><th>Arquivos</th><th>Baixado em (UTC)</th><th>Exemplo de URL do download</th></tr>${Object.entries(grp).sort().map(([k, g]) =>
    `<tr><td>${esc(D.tabelas[k] || k)}<br><code>data/raw/${esc(k)}/</code></td><td>${g.n}</td><td>${esc(g.d0.slice(0, 10))}${g.d1.slice(0, 10) !== g.d0.slice(0, 10) ? " a " + esc(g.d1.slice(0, 10)) : ""}</td><td><code>${esc(g.url)}</code></td></tr>`).join("")}</table>
  <p class="note">A lista completa (arquivo, URL, data e SHA-256) está em <code>data/raw/manifest.csv</code> e, para a seleção atual, na aba "fontes" do Excel.</p>
  <h3 id="met-download">Baixar os dados completos</h3>
  <p>Os arquivos brutos exatamente como as fontes entregaram, as tabelas padronizadas e o código que gera este painel ficam guardados no GitHub: <a href="https://github.com/kauemicheletti/painel-municipios-sc/releases/latest" target="_blank" rel="noopener noreferrer">dados para download</a> · <a href="https://github.com/kauemicheletti/painel-municipios-sc" target="_blank" rel="noopener noreferrer">código-fonte</a>.</p></div>`;
  $("metQ").oninput = e => { const q = e.target.value.toLowerCase(); $("metT").querySelectorAll("tbody tr").forEach(tr => tr.style.display = tr.textContent.toLowerCase().includes(q) ? "" : "none"); };
  $("view").querySelectorAll(".met nav a").forEach(a => a.onclick = ev => { ev.preventDefault(); document.getElementById(a.getAttribute("href").slice(1)).scrollIntoView({behavior: "smooth"}); });
}

/* ---------- exportação ---------- */
function exportRows(){
  const {long} = selection();
  return long.map(r => { const c = CATI[r.indicador], t = trace(r.indicador, r.ano, r.i);
    return {cod_ibge: r.cod_ibge, municipio: r.municipio, ano: r.ano, indicador: r.indicador, nome: c.nome, unidade: unit(r.indicador),
            valor: r.valor, origem: ORIG_TXT[r.origem], minimo_possivel: r.minimo, maximo_possivel: r.maximo, fonte: c.fonte,
            tabela_na_fonte: t.tabs.join(" ; "), selecao_e_metodo: t.sel, consulta_na_fonte: t.urls.join(" ; "),
            arquivo_bruto: r.arquivos.join(" ; ")}; });
}
function usedSources(){
  const used = new Set(selection().long.flatMap(r => r.arquivos));
  return D.fontes.filter(f => used.has(f.arquivo)).map(f => ({arquivo_bruto: f.arquivo, tabela_na_fonte: D.tabelas[tabKey(f.arquivo)] || "", fonte: f.fonte,
    url_do_download: f.url, baixado_em_utc: f.baixado_em_utc, sha256: f.sha256_original}));
}
function wide(){
  const {cols, rows, last} = tableData();
  return rows.map(r => { const o = {cod_ibge: r.m.cod_ibge, municipio: r.m.municipio, regiao_imediata: r.m.regiao_imediata, regiao_intermediaria: r.m.regiao_intermediaria};
    if (!last) o.ano = r.ano;
    cols.forEach((c, k) => { const key = CATI[c.id].nome + " (" + unit(c.id) + (c.ano ? ", " + c.ano : "") + ")"; o[key] = r.cells[k] ? r.cells[k].v : null;
      o["origem: " + key] = r.cells[k] ? ORIG_TXT[r.cells[k].o] : null; });
    return o; });
}
function stamp(){ return new Date().toISOString().slice(0, 10); }
$("xlsx").onclick = () => {
  if (!S.mun.size || !S.ind.length) return alert("Escolha municípios e indicadores primeiro.");
  const wb = XLSX.utils.book_new();
  const leia = [
    ["Seleção exportada do painel 'Municípios de SC — dados rastreáveis'"], ["Exportado em", stamp()], ["Base gerada em", D.gerado_em], [],
    ["Origem", "Significado"],
    ["Direto da fonte", "Número exatamente como a fonte publica"],
    ["Calculado da fonte", "Conta exata sobre dados da fonte (soma de microdados, razão, per capita, %)"],
    ["Estimado", "A fonte não publica (sigilo ou ano sem dado); valor estimado, com mínimo e máximo possíveis quando aplicável"],
    ["Calculado de estimado", "Conta que usa ao menos um valor estimado"], [],
    ["Abas"], ["dados", "Uma linha por município (e ano), uma coluna por indicador, com a origem ao lado"],
    ["dados_longo", "Uma linha por valor: origem, mínimo e máximo possíveis, tabela na fonte, seleção exata (município, ano, variável, filtro), link de consulta e arquivo bruto"],
    ["dicionario", "Definição, unidade, fonte, método, variáveis oficiais e grupos CNAE de cada indicador"],
    ["fontes", "Arquivos brutos usados: tabela, URL do download, data e hash SHA-256 (para conferir que o arquivo é o mesmo)"], [],
    ["Como auditar um valor"], ["1", "Em dados_longo, abra o link de 'consulta_na_fonte' (IBGE: já filtrado no município e ano)"],
    ["2", "Para microdados (RAIS, DATASUS, CNPJ), baixe o arquivo e aplique o filtro de 'selecao_e_metodo'"],
    ["3", "Estimados: o método está em 'selecao_e_metodo' e no painel, aba 'Metodologia e fontes'"]];
  XLSX.utils.book_append_sheet(wb, XLSX.utils.aoa_to_sheet(leia), "leia_me");
  XLSX.utils.book_append_sheet(wb, XLSX.utils.json_to_sheet(wide()), "dados");
  XLSX.utils.book_append_sheet(wb, XLSX.utils.json_to_sheet(exportRows()), "dados_longo");
  XLSX.utils.book_append_sheet(wb, XLSX.utils.json_to_sheet(S.ind.map(i => { const c = CATI[i];
    return {indicador: c.id, nome: c.nome, unidade: c.unidade, tema: c.tema, fonte: c.fonte, origem_padrao: ORIG_TXT[c.origem], metodo: c.metodo, variaveis_oficiais: c.variaveis || "", grupos_cnae: c.filtro_cnae || "", somavel: c.agregacao === "soma" ? "sim" : "não"}; })), "dicionario");
  XLSX.utils.book_append_sheet(wb, XLSX.utils.json_to_sheet(usedSources()), "fontes");
  XLSX.writeFile(wb, `municipios_sc_${stamp()}.xlsx`);
};
$("csv").onclick = () => {
  if (!S.mun.size || !S.ind.length) return alert("Escolha municípios e indicadores primeiro.");
  const rows = exportRows(), keys = Object.keys(rows[0] || {});
  const csv = [keys.join(";")].concat(rows.map(r => keys.map(k => r[k] == null ? "" : typeof r[k] === "number" ? String(r[k]).replace(".", ",") : '"' + String(r[k]).replace(/"/g, '""') + '"').join(";"))).join("\r\n");
  const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob(["\ufeff" + csv], {type: "text/csv"})); a.download = `municipios_sc_${stamp()}.csv`; a.click();
};

/* ---------- abas e ciclo ---------- */
function markTab(){ document.querySelectorAll(".tabs button").forEach(x => { const on = x.dataset.tab === S.tab; x.classList.toggle("on", on); x.setAttribute("aria-pressed", String(on)); }); }
function setTab(t){ S.tab = t; update(); }
$("fToggle").onclick = () => { setFilters(!document.body.classList.contains("f-open")); save(); if (S.tab !== "tab") update(); };
let rzT; addEventListener("resize", () => { clearTimeout(rzT); rzT = setTimeout(() => { if (S.tab === "chart" || S.tab === "map") update(); }, 150); });
document.querySelectorAll(".tabs button").forEach(b => b.onclick = () => setTab(b.dataset.tab));
$("showTotal").onchange = e => { S.total = e.target.checked; update(); };
$("permil").onchange = e => { S.permil = e.target.checked; update(); };
$("preset").innerHTML = '<option value="">— escolha uma pergunta pronta —</option>' + [...new Set(PRESETS.map(p => p[2]))].map(g =>
  `<optgroup label="${esc(g)}">` + PRESETS.map((p, k) => p[2] === g ? `<option value="${k}">${esc(p[0])}</option>` : "").join("") + "</optgroup>").join("");
/* ---------- filtro de municípios por porte (população, PIB, VAB) ---------- */
const BASES = {pop: "pop", pib: "pib", vab: "vab_total"};
function bsFill(){ const ind = BASES[$("bsInd").value], ys = years(ind); $("bsY").innerHTML = ys.slice().reverse().map(y => `<option>${y}</option>`).join("");
  $("bsU").textContent = CATI[ind].unidade; bsInfo(); }
function bsRank(pool){ // [{cod, v}] com dado no ano escolhido, dentro do conjunto "pool"
  const ind = BASES[$("bsInd").value], y = +$("bsY").value;
  return MUN.map((m, i) => ({m, v: (cellRaw(ind, y, i) || {}).v})).filter(r => r.v != null && (!pool || pool.has(r.m.cod_ibge))); }
function bsMatches(pool){
  const mode = $("bsMode").value, r = bsRank(pool);
  if (mode === "range") { const a = $("bsMin").value === "" ? -Infinity : +$("bsMin").value, b = $("bsMax").value === "" ? Infinity : +$("bsMax").value; return r.filter(x => x.v >= a && x.v <= b).map(x => x.m.cod_ibge); }
  const n = Math.max(1, +$("bsN").value || 1); r.sort((x, y) => mode === "top" ? y.v - x.v : x.v - y.v); return r.slice(0, n).map(x => x.m.cod_ibge);
}
function bsInfo(){ const mode = $("bsMode").value; $("bsTop").hidden = mode === "range"; $("bsRng").hidden = mode !== "range";
  const k = bsMatches(null).length; $("bsInfo").textContent = `${k} município${k === 1 ? "" : "s"} atendem ao critério` + (k ? "" : " (ajuste a faixa)"); }
["bsInd", "bsY", "bsMode", "bsN", "bsMin", "bsMax"].forEach(id => $(id).addEventListener(id === "bsInd" ? "change" : "input", () => id === "bsInd" ? bsFill() : bsInfo()));
const bsApply = f => { f(); renderMun(); setFilters(false); scrollTo(0, 0); update(); }; // recolhe os filtros para mostrar o resultado
$("bsAdd").onclick = () => bsApply(() => bsMatches(null).forEach(c => S.mun.add(c)));
$("bsOnly").onclick = () => bsApply(() => { S.mun = new Set(bsMatches(null)); });
$("bsKeep").onclick = () => bsApply(() => { S.mun = new Set(bsMatches(new Set(S.mun))); });
bsFill();
$("preset").onchange = e => { if (e.target.value === "") return; S.ind = [...PRESETS[+e.target.value][1]]; S.sort = null; renderInd(); setFilters(false); scrollTo(0, 0); update(); };
function update(){ markTab(); save(); $("tip").style.display = "none";
  setFilters(document.body.classList.contains("f-open")); // atualiza o rótulo do botão de filtros
  $("showTotal").parentElement.style.display = S.tab === "tab" ? "" : "none";
  $("view").classList.toggle("plain", S.tab === "map");
  ({tab: renderTable, chart: renderChart, map: renderMap, met: renderMet})[S.tab](); }

load(); { const fp = new URLSearchParams(location.hash.slice(1)).get("f"); document.body.classList.toggle("f-open", fp ? fp === "1" : !narrow()); }
if (S.y0 == null) { S.y1 = ALLY[ALLY.length-1]; S.y0 = Math.max(ALLY[0], S.y1 - 4); }
$("y0").value = S.y0; $("y1").value = S.y1;
document.querySelector(`input[value=${S.ymode}]`).checked = true;
$("sub").textContent = `${MUN.length} municípios · ${CAT.length} indicadores · base gerada em ${D.gerado_em}`;
$("permil").checked = !!S.permil;
grpOptions(); renderMun(); renderInd(); update();
