// Only included in the restricted build. Keep source values out of innerHTML.
function wireDetails(ids, rows, selected, age) {
  const one = rows.length === 1;
  [...el("body").rows].forEach((tr, n) => {
    const i = ids[n], series = seriesFor(rows, i, selected, age);
    function link(col, pos, type) {
      if (!valid(series.at(pos)[type])) return;
      const cell = tr.cells[col], btn = document.createElement("button");
      btn.className = "drill";
      btn.textContent = cell.textContent;
      btn.title = reports[i] + " · " + rows.at(pos)[0] +
        (type >= 2 ? " · View aged entries" : " · View outstanding entries");
      btn.onclick = () => inspectEntries(i, rows, selected, age, pos, type, series);
      cell.replaceChildren(btn);
    }
    if (one) {
      link(1,-1,0); link(2,-1,2); link(3,-1,3);
    } else {
      link(2,-2,metric); link(3,-1,metric); link(6,-1,metric < 2 ? 3 : 0);
    }
  });
}

function inspectEntries(code, rows, selected, threshold, pos, type, series) {
  const date = el("asOf"), subset = el("subset"), search = el("query");
  el("entryTitle").textContent = reportLabel(code) + " · Entry details";
  date.replaceChildren(...rows.map(([d]) => new Option(formatDate(d),d)));
  date.value = rows.at(pos)[0];
  subset.replaceChildren(new Option("All outstanding","all"),
    new Option("Over " + threshold + " days","aged"));
  subset.selectedIndex = type >= 2 ? 1 : 0;
  search.value = "";
  el("order").selectedIndex = 0;
  el("viewMode").value = "source";
  const standard = ["Opened / Approval", "Analyst", "Team", "Manager", "Region",
    ...(code === 0 ? ["Single Name (normalized view)"] : cashIds.includes(code) ? ["Amount (normalized)"] : []),
    "Source file", "Sheet", "Excel row", "Snapshot ID"];
  // Presentation only. Keep source strings intact for searches, exports and IDs.
  let formats = [];
  function columnFormat(label) {
    const name = label.replace(/ \[[A-Z]+\]$/, "").trim().toLowerCase();
    if (/^(entry|age|age ?\(days\)|age days|agedays|days?|days? (os|o|outstanding)|excel row|count|quantity|qty|rate)$/.test(name))
      return "number";
    if (/^(amount \(normalized\)|amt|amount|balance|principal|interest|fee|fees|debit|credit|value amount)$/.test(name) ||
        /(?:^| )(?:amount|amt|balance)(?: (?:usd|cad|eur|gbp)| \([^)]+\))?$/.test(name))
      return "money";
    if (/date|^(opened \/ approval|post|value)$/.test(name)) return "dateValue";
    if (/^(account|uid|srf|loan|trans ref|their ref|ref|trid|resp transit|booking point|sheet)$|id$|loan(nr| number)$|reference/.test(name))
      return "reference";
    return "";
  }
  function formatAmount(value) {
    // Avoid converting potentially long digit strings to a JS Number.
    const match = /^([+-]?)(\d+)(?:\.(\d+))?$/.exec(String(value));
    if (!match) return value;
    const integral = match[2].replace(/\B(?=(\d{3})+(?!\d))/g,",");
    return match[1]+integral+"."+(match[3] || "").padEnd(2,"0");
  }
  function addRow(parent, values, tag, start=false) {
    const tr = document.createElement("tr");
    if (start) tr.className = "groupStart";
    for (const [i,v] of values.entries()) {
      const cell = document.createElement(tag);
      const fmt = formats[i];
      cell.className = fmt === "money" ? "number" : fmt;
      const displayed = tag === "td" && fmt === "money" ? formatAmount(v) : v;
      cell.textContent = displayed ?? "—";
      if (displayed !== v) cell.title = String(v);
      tr.append(cell);
    }
    parent.append(tr);
  }
  let headers = [], columnKeys = [];
  const keyFor = c => JSON.stringify([c[0],c[1]]);
  const standardValues = r => [r[4],r[5],r[6],owners[r[1]][1],owners[r[1]][0],
    ...(code === 0 ? [r[7]] : cashIds.includes(code) ? [r[8]] : []),
    r[9],r[10],r[11],r[12]];
  function originalValues(r) {
    const map = new Map((r[13] || []).map(c=>[keyFor(c),c[2]]));
    return columnKeys.map(k=>map.get(k) ?? null);
  }
  function rowValues(r, groupNumber) {
    return [groupNumber, r[2], ...originalValues(r), ...standardValues(r)];
  }
  function headerFor(groups) {
    const keys = new Map();
    for (const group of groups) for (const r of group)
      for (const c of r[13] || []) keys.set(keyFor(c), (c[1] || "Unnamed") + " [" + c[0] + "]");
    columnKeys = el("viewMode").value === "source" ? [...keys.keys()] : [];
    headers = ["Entry", "Age (days)", ...columnKeys.map(k=>keys.get(k)), ...standard];
    formats = headers.map(columnFormat);
    el("fields").replaceChildren();
    addRow(el("fields"), headers, "th");
  }
  let items, page, total;
  function show() {
    const body = el("records");
    body.replaceChildren();
    const start = page*50, end = Math.min(start+50,items.length);
    items.slice(start,end).forEach((group,i)=>group.forEach((r,j)=>
      addRow(body,rowValues(r,start+i+1),"td",j===0)));
    // Line up decimals even for source values saved with more than two places.
    formats.forEach((fmt,i)=>{
      if (fmt !== "money") return;
      const values = Array.from(body.rows, row => row.cells[i]).map(cell =>
        [cell, /\.(\d+)$/.exec(cell.textContent)?.[1].length || 0]);
      const places = values.reduce((n,[,len])=>Math.max(n,len),2);
      for (const [cell,len] of values)
        if (len && places > len) cell.style.setProperty("--decimal-gap",(places-len)+"ch");
    });
    const physical = items.reduce((n,g)=>n+g.length,0);
    el("shown").textContent = (end ? (start+1)+"–"+end : "0")+" of "+items.length+
      (items.length !== total ? " matching entries · "+total+" in scope" : " entries") + " · "+physical+" source rows";
    el("back").disabled = page === 0;
    el("next").disabled = end >= items.length;
    el("exportDetails").disabled = !items.length;
    el("entries").querySelector(".grid").scrollTo(0,0);
  }
  function update() {
    page = 0;
    const aged = subset.value === "aged", groups = new Map();
    for (const r of data.entries[date.value] || []) {
      if (r[0] !== code || !selected.has(r[1]) || (aged && r[2] <= threshold)) continue;
      const key = code ? groups.size : JSON.stringify([r[3],r[4]]);
      if (!groups.has(key)) groups.set(key,[]);
      groups.get(key).push(r);
    }
    const counts = series[date.selectedIndex];
    total = groups.size;
    const expected = counts[aged ? 2 : 0];
    el("basis").textContent = expected === null ? "Report unavailable for this scope." :
      total !== expected ? "Detail count mismatch. Verify the snapshot before use." :
      counts[2]+" aged of "+counts[0]+" outstanding. "+
      (type === 1 ? "Index baseline on "+rows[0][0]+" was "+(series[0][0] ?? "unavailable")+". " : "")+
      (code ? "¹ Opening date may be derived from reported age." :
      "One entry per normalized name and approval date. Repeated entry numbers identify all underlying source rows.");
    const all = [...groups.values()];
    headerFor(all);
    const raw = all.flat().filter(r=>Array.isArray(r[13])).length, physical=all.flat().length;
    el("coverage").textContent = !physical ? "No underlying rows for this selection." :
      raw === 0 ? "Original report fields were not saved for this snapshot. Showing available normalized fields." :
      raw < physical ? raw+" of "+physical+" source rows have original fields. Remaining rows show available normalized fields." :
      raw+" source rows with original report fields. Column letters identify the original Excel positions.";
    const term = search.value.trim().toLowerCase();
    items = all.filter(group=>group.some(r=>
      [...standardValues(r),r[2],...(r[13] || []).flat(),...originalValues(r).map((v,i)=>formats[i+2]==="money" ? formatAmount(v) : ""),formatAmount(r[8])].join(" ").toLowerCase().includes(term)))
      .sort((a,b)=>el("order").selectedIndex ? a[0][2]-b[0][2] : b[0][2]-a[0][2]);
    show();
  }
  date.onchange = subset.onchange = el("order").onchange = el("viewMode").onchange = search.oninput = update;
  el("exportDetails").onclick = () => {
    // Protect spreadsheet consumers from formula-like text in source cells.
    const csv = v => {
      let text = String(v ?? "");
      if (/^[\s]*[=+@-]/.test(text) && !/^-?\d+(\.\d+)?$/.test(text)) text = "'" + text;
      return '"' + text.replaceAll('"','""') + '"';
    };
    const exported = [["Reporting date", "Report", ...headers],
      ...items.flatMap((group,i)=>group.map(r=>[date.value,reports[code],...rowValues(r,i+1)]))];
    const blob = new Blob(["\uFEFF"+exported.map(r=>r.map(csv).join(",")).join("\r\n")],{type:"text/csv;charset=utf-8"});
    const a=document.createElement("a");
    a.href=URL.createObjectURL(blob); a.download="Restricted_"+reports[code]+"_"+date.value+".csv";
    a.click(); setTimeout(()=>URL.revokeObjectURL(a.href),1000);
  };
  el("back").onclick = ()=>{page--;show()};
  el("next").onclick = ()=>{page++;show()};
  el("dismiss").onclick = ()=>el("entries").close();
  update();
  el("entries").showModal();
}
