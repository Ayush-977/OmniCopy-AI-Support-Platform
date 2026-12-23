// Count dates in the browser's timezone. Legacy tickets without resolution times
// still appear in all-time totals but never get a made-up resolution date.
function daily(items, days, field = "created_at") {
  const dates = Array.from({ length: days }, (_, i) => {
    const date = new Date();
    date.setDate(date.getDate() + i - days + 1);
    return date;
  });
  const indexes = new Map(dates.map((d, i) => [d.toDateString(), i]));
  const values = dates.map(() => 0);
  for (const t of items) {
    if (!t[field]) continue;
    const index = indexes.get(parseTime(t[field]).toDateString());
    if (index !== undefined) values[index]++;
  }
  return { dates, values };
}
function pathFor(values, w, h, top) {
  // Cubic interpolation with bounded slopes at peaks and valleys.
  const dx = w / (values.length - 1);
  const y = values.map((n) => h - (h * n) / top);
  const slope = y.map((v, i) => {
    const a = v - y[i - 1],
      b = y[i + 1] - v;
    return i === 0
      ? b
      : i === y.length - 1
        ? a
        : a * b > 0
          ? (2 * a * b) / (a + b)
          : 0;
  });
  let line = "M0 " + y[0];
  for (let i = 1; i < y.length; i++) {
    line +=
      " C" +
      [
        (i - 2 / 3) * dx,
        y[i - 1] + slope[i - 1] / 3,
        (i - 1 / 3) * dx,
        y[i] - slope[i] / 3,
        i * dx,
        y[i],
      ].join(" ");
  }
  return line;
}
function series(values, w, h, max, color, key, stroke = 2.5, opacity = 0.2) {
  const d = pathFor(values, w, h, max);
  return `<defs><linearGradient id="${key}" x1="0%" y1="0%" x2="0%" y2="100%"><stop offset="0" stop-color="${color}" stop-opacity="${opacity}"/><stop offset="1" stop-color="${color}" stop-opacity="0.015"/></linearGradient></defs><path d="${d} L${w} ${h} H0 Z" fill="url(#${key})"/><path d="${d}" fill="none" vector-effect="non-scaling-stroke" stroke="${color}" stroke-width="${stroke}" stroke-linecap="round"/>`;
}
const stats = [
  ["Total tickets", "Ticket", "#6755ec", ""],
  ["Open", "Inbox", "#3781ed", "OPEN"],
  ["In progress", "Timer", "#ed9b24", "IN_PROGRESS"],
  ["Resolved", "CircleCheck", "#0cb58b", "RESOLVED"],
];
function metrics() {
  return (
    '<div class="metrics">' +
    stats
      .map(([label, name, color, status], i) => {
        const items = state.tickets.filter(
          (t) => !status || normalize(t.status) === status,
        );
        const data = daily(
          items,
          14,
          i === 3 ? "resolved_at" : "created_at",
        ).values;
        return `<button class="panel metric" data-view="${status}" style="--tone:${color}" title="View ${label.toLowerCase()} tickets · 14-day trend"><div class="row"><span class="tile">${icon(name, 18)}</span>${label}</div><div class="row between"><strong>${items.length.toLocaleString()}</strong><svg aria-hidden="true" viewBox="0 0 110 36" preserveAspectRatio="none">${series(data, 110, 36, Math.max(1, ...data), color, "spark" + i, 1.9, 0.26)}</svg></div></button>`;
      })
      .join("") +
    "</div>"
  );
}
const colors = {
  URGENT: "#f36b71",
  HIGH: "#f7b34b",
  MEDIUM: "#7060ec",
  LOW: "#45c5b2",
};
function donut() {
  let offset = 0,
    segments = "",
    legend = "";
  const n = state.tickets.length;
  for (const [key, color] of Object.entries(colors)) {
    const count = state.tickets.filter((t) => t.priority === key).length,
      pct = n ? (count / n) * 100 : 0;
    if (count)
      segments += `<circle cx="85" cy="85" r="73" pathLength="100" stroke="${color}" stroke-dasharray="${pct === 100 ? 100 : Math.max(0.1, pct - Math.min(0.68, pct * 0.22))} 100" stroke-dashoffset="-${offset}"/>`;
    offset += pct;
    legend += `<button data-priority="${key}"><i class="dot" style="background:${color}"></i>${pretty(key)}<b>${count}</b></button>`;
  }
  return `<section class="panel breakdown"><h2>Tickets by priority</h2><div class="ring-body"><div class="ring"><svg viewBox="0 0 170 170" fill="none" stroke-width="21" aria-hidden="true">${segments || '<circle cx="85" cy="85" r="73" stroke="#eceef6"/>'}</svg><div><strong>${n}</strong><small>Total tickets</small></div></div><div class="ringlabels">${legend}</div></div></section>`;
}
function activity() {
  const n = state.period,
    { dates, values: a } = daily(state.tickets, n),
    b = daily(state.tickets, n, "resolved_at").values;
  const step = Math.max(1, Math.ceil(Math.max(...a, ...b) / 4)),
    max = step * 4;
  const tick = (i) =>
    dates[i].toLocaleDateString("en-US", { month: "short", day: "numeric" });
  const ticks = Array.from({ length: 7 }, (_, i) =>
    Math.round((i * (n - 1)) / 6),
  );
  return `<section class="panel activity">
 <div class="row between"><h2>Ticket activity</h2><select id="days" aria-label="Chart date range">${[7, 14, 30].map((v) => `<option value="${v}" ${v === n ? "selected" : ""}>Last ${v} days</option>`).join("")}</select></div>
 <div class="legend row"><i class="dot violet"></i>Created<i class="dot mint"></i>Resolved</div>
 <div class="plot">${Array.from({ length: 5 }, (_, i) => `<div class="gridline" style="bottom:${25 * i}%"><span>${i * step}</span></div>`).join("")}
 <svg viewBox="0 0 600 160" preserveAspectRatio="none" aria-label="Created and resolved tickets by date">${series(a, 600, 160, max, "#6b55f0", "created")}${series(b, 600, 160, max, "#21b797", "resolved", 2.35, 0.13)}</svg>
 <div class="dates">${ticks.map((i) => `<small style="left:${(i * 100) / (n - 1)}%">${tick(i)}</small>`).join("")}</div>
 <div class="points">${a.map((v, i) => `<button aria-label="${tick(i)}, ${v} created, ${b[i]} resolved" style="left:${(i * 100) / (n - 1)}%;width:${100 / (n - 1)}%"><span style="bottom:${(v * 100) / max}%"></span><span style="bottom:${(b[i] * 100) / max}%"></span><em class="${i > n * 0.6 ? "flip" : ""}">${tick(i)}<br>Created <b>${v}</b><br>Resolved <b>${b[i]}</b></em></button>`).join("")}</div>
 </div></section>`;
}
function charts() {
  return '<div class="charts">' + activity() + donut() + "</div>";
}
