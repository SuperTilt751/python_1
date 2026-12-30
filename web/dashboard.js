"use strict";
const el = (id) => document.getElementById(id);
const data = JSON.parse(el("payload").textContent);
const { days, owners, reports, colors, descriptions, metrics, omsIds, cashIds } = data;
const earliest = days[0][0],
  latest = days.at(-1)[0];
const reportIDs = reports.map((_, i) => i);
const reportLabel = (i) => omsIds.includes(i)
  ? reports[i] + " · " + descriptions[i] : reports[i];
const descriptionHTML = descriptions.map((label) => {
  const span = document.createElement("span");
  span.textContent = label;
  return span.innerHTML;
});
let metric = 0,
  downloadRows = [];
const formatDate = (date, year = true) =>
  new Date(date + "T00:00:00Z").toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    ...(year ? { year: "numeric" } : {}),
    timeZone: "UTC",
  });
const number = (n, decimals) =>
  n.toLocaleString("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
const valid = (n) => Number.isFinite(n);
const na = '<span class="na">N/A</span>';
function fmt(n, type = metric, delta = false) {
  if (!valid(n)) return na;
  const sign = delta && n > 0 ? "+" : "";
  const suffix = type === 3 ? (delta ? " pp" : "%") : "";
  return sign + number(n, type % 2 ? 1 : 0) + suffix;
}
function spark(values, color) {
  const use = values.filter(valid);
  if (!use.length) return "—";
  const lo = Math.min(...use),
    hi = Math.max(...use);
  let draw = false,
    d = "",
    x,
    y;
  values.forEach((v, i) => {
    if (!valid(v)) {
      draw = false;
      return;
    }
    x = values.length === 1 ? 60 : 3 + (114 * i) / (values.length - 1);
    y = hi === lo ? 12 : 21 - (18 * (v - lo)) / (hi - lo);
    d += (draw ? "L" : "M") + x.toFixed(1) + " " + y.toFixed(1);
    draw = true;
  });
  return (
    '<svg width="120" height="24" aria-hidden="true"><path d="' +
    d +
    '" stroke="' +
    color +
    '" stroke-width="1.8" stroke-linejoin="round" fill="none"/><circle cx="' +
    x +
    '" cy="' +
    y +
    '" r="2.6" fill="' +
    color +
    '"/></svg>'
  );
}

function fillList(id, entries) {
  const list = el(id).querySelector(".list");
  list.replaceChildren();
  for (const [idx, name] of entries) {
    const label = document.createElement("label"),
      box = document.createElement("input");
    box.type = "checkbox";
    box.value = idx;
    box.checked = true;
    box.onchange = render;
    label.append(box, document.createTextNode(name));
    list.append(label);
  }
}
function managers() {
  fillList(
    "managers",
    owners
      .map(([region, name], i) => [
        i,
        owners.filter((x) => x[1] === name).length > 1
          ? name + " · " + region
          : name,
        region,
      ])
      .filter(
        ([i, name, region]) =>
          el("region").value === "All" || region === el("region").value,
      ),
  );
}
function boxes(id) {
  return [...el(id).querySelectorAll("input")];
}
function selection(id) {
  const all = boxes(id),
    selected = all.filter((c) => c.checked);
  const label =
    selected.length === 0
      ? "None selected"
      : selected.length === all.length
        ? id === "reports"
          ? "All " + reports.length + " reports"
          : "All managers"
        : selected.length === 1
          ? selected[0].parentElement.textContent
          : selected.length + " selected";
  const span = document.createElement("span");
  span.textContent = label;
  const summary = el(id).querySelector("summary");
  summary.replaceChildren(span);
  summary.title = selected.map((c) => c.parentElement.textContent).join(", ");
  return selected.map((c) => Number(c.value));
}
function reset() {
  el("region").value = "All";
  managers();
  fillList("reports", reportIDs.map((i) => [i, reportLabel(i)]));
  el("freq").value = monday(earliest) === monday(latest) ? "Daily" : "Weekly";
  el("age").value = 30;
  el("from").value = [earliest, dayOffset(monday(latest), -84)].sort().at(-1);
  el("to").value = latest;
  metric = 0;
  render();
}
function drawChart(traces, dates) {
  const every = Math.min(
    dates.length,
    Math.max(2, Math.min(13, Math.floor(el("chart").clientWidth / 75))),
  );
  const tickvals =
    every === 1
      ? dates
      : Array.from(
          { length: every },
          (_, i) => dates[Math.round((i * (dates.length - 1)) / (every - 1))],
        );
  const max = Math.max(...traces.flatMap((t) => t.y.filter(valid)));
  const integer = metric === 0 || metric === 2;
  const layout = {
    margin: { l: 48, r: 30, b: 37, t: 14 },
    autosize: true,
    showlegend: false,
    hovermode: "x unified",
    font: { family: "Segoe UI, Arial, sans-serif", color: "#516781", size: 12 },
    hoverlabel: { bgcolor: "#fff", font: { size: 13 } },
    xaxis: {
      type: "date",
      tickvals,
      tickformat: "%b %d",
      hoverformat: "%b %d, %Y",
      showgrid: false,
      linecolor: "#d6e1ef",
      ticks: "outside",
      ticklen: 9,
      tickcolor: "white",
      automargin: true,
      ...(dates.length === 1
        ? { range: [dayOffset(dates[0], -1), dayOffset(dates[0], 1)] }
        : {}),
    },
    yaxis: {
      gridcolor: "#e4ecf5",
      nticks: 6,
      ticksuffix: metric === 3 ? "%" : "",
      automargin: true,
      tickformat: integer ? ",.0f" : ".3~f",
      zeroline: false,
      rangemode: metric === 1 ? "normal" : "tozero",
      ticklabelstandoff: 8,
      ...(integer && max < 6 ? { dtick: 1 } : {}),
      ...(max === 0 ? { range: [0, 1] } : {}),
    },
    shapes:
      metric === 1
        ? [
            {
              type: "line",
              x0: 0,
              x1: 1,
              xref: "paper",
              y0: 100,
              y1: 100,
              line: { dash: "dot", width: 1.6, color: "#8292a6" },
              layer: "below",
            },
          ]
        : [],
  };
  if (dates.length === 1) {
    layout.xaxis = { type: "category", automargin: true };
    layout.hovermode = "closest";
    layout.margin.t = 32;
    layout.bargap = 0.42;
    layout.yaxis.rangemode = "tozero";
    layout.yaxis.range = [0, Math.max(1, max * 1.22)];
    traces = [
      {
        type: "bar",
        x: traces.map((t) => t.name),
        y: traces.map((t) => t.y[0]),
        marker: { color: traces.map((t) => t.line.color) },
        text: traces.map((t) => fmt(t.y[0])),
        textposition: "outside",
        cliponaxis: false,
        hovertemplate: "%{x} · %{text}<extra></extra>",
      },
    ];
  }
  Plotly.react("chart", traces, layout, {
    responsive: true,
    displaylogo: false,
    scrollZoom: false,
    modeBarButtonsToRemove: ["select2d", "lasso2d"],
    toImageButtonOptions: { filename: "Inventory_" + metrics[metric] },
  });
}
function attachDetails(ids, rows, selected, age) {
  const status = el("detailStatus");
  try {
    if (typeof wireDetails !== "function" || !el("entries") || !status) {
      throw new Error("Check web/details.js and web/details.html.");
    }
    wireDetails(ids, rows, selected, age);
    status.textContent = "Select an underlined count to inspect the entries.";
  } catch (error) {
    const warning = "Drill-through unavailable. Restore the matching web folder and run python refresh.py --rebuild.";
    if (status) status.textContent = warning;
    else el("kind").textContent = "Restricted · " + warning;
    console.error("Drill-through initialization failed", error);
  }
}

function render() {
  const selected = new Set(selection("managers")),
    ids = selection("reports");
  const start = el("from").value,
    end = el("to").value,
    frequency = el("freq").value,
    age = el("age").valueAsNumber;
  const rows = observations(days, start, end, frequency),
    dates = rows.map((r) => r[0]);
  const region = el("region").value;
  const people = [...selected].map((i) => owners[i].join(" / "));
  const scope =
    people.length === boxes("managers").length
      ? "All managers"
      : people.join(" | ");
  const groupNames = [region === "All" ? "All regions" : region, scope];
  const titles = [
    "Outstanding entries",
    "Indexed inventory",
    "Aged entries",
    "Share of aged entries",
  ];
  el("metricName").textContent = titles[metric];
  [...el("segments").children].forEach((btn, i) =>
    btn.setAttribute("aria-pressed", i === metric),
  );
  [...el("legend").children].forEach((btn, i) =>
    btn.setAttribute("aria-pressed", ids.includes(i)),
  );
  let message = "";
  if (!start || !end || start < earliest || end > latest || start > end)
    message =
      "Choose a valid date range from " +
      formatDate(earliest) +
      " through " +
      formatDate(latest) +
      ".";
  else if (!rows.length)
    message = "No snapshots in that range. Include at least one snapshot.";
  else if (!Number.isSafeInteger(age) || age < 1)
    message = "Enter a positive whole number of days.";
  else if (!selected.size) message = "Select at least one deal manager.";
  else if (!ids.length)
    message = "Choose a report below or use Reports to restore all reports.";
  const traces = [],
    table = [],
    missing = [],
    undefinedData = [];
  downloadRows = [];
  if (!message) {
    for (const i of ids) {
      const name = reports[i],
        color = colors[i],
        series = seriesFor(rows, i, selected, age);
      const values = series.map((row) => row[metric]),
        current = values.at(-1),
        prior = values.at(-2);
      const delta = valid(current) && valid(prior) ? current - prior : null;
      const relative = valid(delta) && prior ? (delta * 100) / prior : null;
      const context = metric < 2 ? 3 : 0;
      if (!series.some((r) => valid(r[0]))) missing.push(name);
      else if (!values.some(valid)) undefinedData.push(name);
      else {
        const suffix = [
          "",
          " · %{customdata[0]} entries",
          " of %{customdata[0]}",
          " · %{customdata[2]} of %{customdata[0]}",
        ][metric];
        traces.push({
          type: "scatter",
          x: dates,
          y: values,
          name,
          customdata: series,
          connectgaps: false,
          mode:
            dates.length <= 28 || values.includes(null)
              ? "lines+markers"
              : "lines",
          line: { color, width: 2.6 },
          marker: {
            size: dates.length <= 28 ? 6.5 : 4,
            line: { color: "white", width: 1 },
          },
          hovertemplate:
            name +
            " &nbsp;<b>%{y:,." +
            (metric % 2 ? 1 : 0) +
            "f}" +
            (metric === 3 ? "%" : "") +
            "</b>" +
            suffix +
            "<extra></extra>",
        });
      }
      table.push(
        '<tr><th scope="row"><span class="dot" style="background:' +
          color +
          '"></span>' +
          name +
          '<span class="desc">' +
          descriptionHTML[i] +
          "</span></th><td>" +
          spark(values, color) +
          "</td><td>" +
          fmt(prior) +
          "</td><td><strong>" +
          fmt(current) +
          "</strong></td><td>" +
          fmt(delta, metric, true) +
          "</td><td>" +
          (relative === null
            ? na
            : (relative > 0 ? "+" : "") + number(relative, 1) + "%") +
          "</td><td>" +
          fmt(series.at(-1)[context], context) +
          "</td></tr>",
      );
      series.forEach((row, j) =>
        downloadRows.push([
          data.kind,
          dates[j],
          name,
          region,
          scope,
          frequency,
          age,
          ...row.map((v) => (valid(v) ? +v.toFixed(4) : "N/A")),
        ]),
      );
    }
  }
  const info = [
    "Count at each snapshot",
    "Base 100 on " + (dates.length ? formatDate(dates[0]) : ""),
    "Open longer than " + age + " days",
    "Share open longer than " + age + " days",
  ][metric];
  el("subtitle").textContent = message
    ? ""
    : info +
      "  ·  " +
      dates.length +
      " " +
      frequency.toLowerCase() +
      " observation" +
      (dates.length === 1 ? "" : "s") +
      "  ·  " +
      traces.length +
      " of " +
      ids.length +
      " reports plotted";
  el("unavailable").textContent = [
    missing.length ? "N/A in this scope · " + missing.join(", ") : "",
    undefinedData.length
      ? (metric === 1
          ? "No positive baseline · "
          : "No outstanding inventory · ") + undefinedData.join(", ")
      : "",
  ]
    .filter(Boolean)
    .join("   /   ");
  el("empty").hidden = !!traces.length;
  el("empty").textContent =
    message ||
    "No values available for this selection. Try a different scope or metric.";
  el("chart").hidden = !traces.length;
  el("export").disabled = !!message;
  el("comparison").hidden = !!message;
  if (message) return;
  if (traces.length) drawChart(traces, dates);
  const last = dates.at(-1),
    prev = dates.at(-2);
  el("compareDates").textContent =
    formatDate(last) +
    (prev ? " vs " + formatDate(prev) : " · No earlier observation in range") +
    "  ·  " +
    titles[metric];
  el("scope").textContent = groupNames.join("  /  ");
  const headers = [
    "Report",
    "Trend",
    prev ? formatDate(prev, false) : "Prior",
    formatDate(last, false),
    "Change",
    "Relative Δ",
    metric < 2 ? "Over " + age + "d (%)" : "Outstanding",
  ];
  el("thead").innerHTML =
    "<tr>" +
    headers.map((h) => '<th scope="col">' + h + "</th>").join("") +
    "</tr>";
  el("body").innerHTML = table.join("");
  el("comparisonTitle").textContent = prev
    ? "Period comparison"
    : "Snapshot detail";
  if (!prev) {
    el("thead").innerHTML =
      "<tr>" +
      ["Report", "Outstanding", "Over " + age + " days", "Aged %"]
        .map((h) => "<th>" + h + "</th>")
        .join("") +
      "</tr>";
    el("body").innerHTML = ids
      .map((i) => {
        const [count, index, aged, share] = seriesFor(
          rows,
          i,
          selected,
          age,
        )[0];
        return (
          '<tr><th scope="row"><span class="dot" style="background:' +
          colors[i] +
          '"></span>' +
          reports[i] +
          '<span class="desc">' +
          descriptionHTML[i] +
          "</span></th><td>" +
          fmt(count, 0) +
          "</td><td>" +
          fmt(aged, 2) +
          "</td><td>" +
          fmt(share, 3) +
          "</td></tr>"
        );
      })
      .join("");
    if (data.entries) attachDetails(ids, rows, selected, age);
    el("note").textContent =
      "One observation is available. Select at least two periods to compare trends.";
    return;
  }
  if (data.entries) attachDetails(ids, rows, selected, age);
  el("note").textContent =
    "Trend lines use separate scales by row. " +
    (metric === 3
      ? "Change is measured in percentage points (pp)."
      : metric === 1
        ? "Change is measured in index points."
        : "Change is measured in entries.");
}
function exportCSV() {
  const header = [
    "Dataset",
    "Snapshot date",
    "Report",
    "Region",
    "Deal managers",
    "Frequency",
    "Age over (days)",
    ...metrics,
  ];
  const quote = (v) =>
    '"' +
    String(v)
      .replace(/^[=+@-]/, "'$&")
      .replaceAll('"', '""') +
    '"';
  const text = [header, ...downloadRows]
    .map((row) => row.map(quote).join(","))
    .join("\r\n");
  const url = URL.createObjectURL(
    new Blob(["\uFEFF", text], { type: "text/csv;charset=utf-8" }),
  );
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = "Inventory_" + el("to").value + ".csv";
  anchor.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
el("kind").textContent = data.kind;
el("cashRule").textContent =
  "Absolute cash threshold" +
  (data.cashMin.length > 1 ? "s across history" : "") +
  " in account currency units · " +
  data.cashMin.join(", ") +
  ".";
el("latest").textContent = "Latest snapshot   " + formatDate(latest);
data.regions.forEach((r) => el("region").add(new Option(r, r)));
el("region").onchange = () => {
  managers();
  render();
};
for (const id of ["from", "to"]) {
  el(id).min = earliest;
  el(id).max = latest;
  el(id).onchange = render;
}
el("age").oninput = render;
el("freq").onchange = render;
el("reset").onclick = reset;
el("export").onclick = exportCSV;
metrics.forEach((name, i) => {
  const button = document.createElement("button");
  button.textContent = name;
  button.onclick = () => {
    metric = i;
    render();
  };
  el("segments").append(button);
});
reportIDs.forEach((i) => {
  const button = document.createElement("button");
  button.innerHTML =
    '<span class="swatch" style="--c:' + colors[i] + '"></span>' + reports[i];
  button.title = "Toggle " + reportLabel(i) + " in chart, table and export";
  button.onclick = () => boxes("reports")[i].click();
  el("legend").append(button);
});
document.querySelectorAll("[data-kind]").forEach(
  (btn) =>
    (btn.onclick = () => {
      const { group, kind } = btn.dataset;
      boxes(group).forEach(
        (c, i) =>
          (c.checked =
            kind === "all" ||
            (kind === "cash" && cashIds.includes(i)) ||
            (kind === "oms" && omsIds.includes(i))),
      );
      render();
    }),
);
const menus = [el("managers"), el("reports")];
document.addEventListener("click", (e) =>
  menus.forEach((d) => {
    if (!d.contains(e.target)) d.open = false;
  }),
);
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") menus.forEach((d) => (d.open = false));
});
reset();
let previousWidth = window.innerWidth;
let resizeTimer;
window.addEventListener("resize", () => {
  if (window.innerWidth === previousWidth) return;
  previousWidth = window.innerWidth;
  clearTimeout(resizeTimer);
  resizeTimer = setTimeout(render, 160);
});
