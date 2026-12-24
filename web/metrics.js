"use strict";
// Pure functions shared by the offline page and optional parity tests.
function dayOffset(date, days) {
  const value = new Date(date + "T00:00:00Z");
  value.setUTCDate(value.getUTCDate() + days);
  return value.toISOString().slice(0, 10);
}

function monday(date) {
  return dayOffset(
    date,
    -((new Date(date + "T00:00:00Z").getUTCDay() + 6) % 7),
  );
}

function observations(days, start, end, frequency) {
  const periods = new Map();
  for (const row of days) {
    const date = row[0];
    if (date < start || date > end) continue;
    const key =
      frequency === "Daily"
        ? date
        : frequency === "Weekly"
          ? monday(date)
          : date.slice(0, 7);
    periods.set(key, row);
  }
  return Array.from(periods.values());
}

function seriesFor(rows, report, owners, threshold) {
  let base = null;
  return rows.map(([date, reports], i) => {
    let count = 0,
      aged = 0,
      applicable = false;
    for (const [group, distribution] of reports[report]) {
      // A shared eTR enters the selected scope once even when several owners match.
      if (!group.some((id) => owners.has(id))) continue;
      applicable = true;
      for (const [age, n] of distribution) {
        count += n;
        if (age > threshold) aged += n;
      }
    }
    if (!applicable) return [null, null, null, null];
    if (!i) base = count;
    return [
      count,
      base ? (count * 100) / base : null,
      aged,
      count ? (aged * 100) / count : null,
    ];
  });
}
if (typeof module !== "undefined" && module.exports)
  module.exports = { observations, seriesFor };
