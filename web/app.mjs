import { $, el, link, read, count } from "./ui.mjs";
import { bucket, match } from "./model.mjs";
let codeFiles = new Map(),
  rows = [],
  hits = [],
  limit = 18,
  serial = 0;
function render() {
  $("results").replaceChildren();
  for (const [n, state, name, firm, risk, start, end, code, type] of hits.slice(
    0,
    limit,
  )) {
    const a = el("article");
    a.append(
      el(
        "span",
        state === "active" ? "Active file" : "Archived file",
        state === "active" ? "tag" : "tag warn",
      ),
      el("p", "Licence " + n + " · Class " + (risk || "unavailable"), "cap"),
      el("h2", name || "Licence name unavailable"),
      el("p", firm),
      el(
        "p",
        (type || "Type unavailable") + " · source status code " + code,
        "fine",
      ),
      el(
        "p",
        "First status date " +
          (start || "unavailable") +
          (end ? " · end date " + end : ""),
      ),
    );
    if (codeFiles.has(n))
      a.prepend(
        el(
          "p",
          "Identifier listed in " +
            [...codeFiles.get(n)].join(" and ") +
            " identifier file. Licence status is shown separately.",
          "fine",
        ),
      );
    a.append(
      link(
        "Verify " + n + " in the " + state + " register ↗",
        "https://health-products.canada.ca/mdall-limh/prepareSearch?type=" +
          state,
      ),
    );
    $("results").append(a);
  }
  $("more").hidden = hits.length <= limit;
}
async function search() {
  const ticket = ++serial,
    q = $("q").value.trim(),
    exact = $("mode").value === "code";
  limit = 18;
  hits = [];
  render();
  if (!rows.length) return;
  if (exact && !q) {
    $("status").textContent = "Enter an identifier from the product label.";
    return;
  }
  $("status").textContent = "Searching…";
  try {
    const ids = exact
      ? await read("./data/identifiers/" + (await bucket(q)) + ".json")
      : null;
    if (ticket !== serial) return;
    codeFiles = new Map();
    for (const [code, n, file] of ids || [])
      if (code === q.normalize("NFKC").trim().toUpperCase()) {
        if (!codeFiles.has(n)) codeFiles.set(n, new Set());
        codeFiles.get(n).add(file);
      }
    hits = match(rows, q, $("state").value, ids);
    const active = hits.filter((r) => r[1] === "active").length;
    $("status").textContent =
      count(hits.length) +
      " matching licence rows · " +
      count(active) +
      " in the active file · " +
      count(hits.length - active) +
      " in the archive. " +
      (!hits.length
        ? "Check spelling, filters and the official register. A missing match is inconclusive."
        : "Use the number to verify current details.");
    render();
  } catch {
    if (ticket === serial)
      $("status").textContent =
        "The identifier index could not be read. Try the Health Canada search below.";
  }
}
$("search").onsubmit = (e) => {
  e.preventDefault();
  search();
};
$("state").onchange = search;
$("mode").onchange = () => {
  $("q").value = "";
  serial++;
  hits = [];
  render();
  $("status").textContent = "Enter a search term.";
  $("q").focus();
};
$("sample").onclick = () => {
  $("q").value = "NHK 21 15-40";
  $("mode").value = "code";
  $("state").value = "";
  search();
};
$("all").onclick = () => {
  $("q").value = "";
  $("mode").value = "text";
  $("state").value = "";
  search();
};
$("more").onclick = () => {
  limit += 18;
  render();
};
try {
  const [all, s] = await Promise.all(
    ["./data/licences.json", "./data/status.json"].map(read),
  );
  rows = all;
  $("dates").textContent =
    s.sources
      .map(
        (x) =>
          count(x.licences) +
          " " +
          x.state +
          " file entries, latest row refresh " +
          x.latest,
      )
      .join(" · ") +
    ". Files checked " +
    (s.checked_at || "offline sample") +
    ".";
  await search();
} catch {
  $("status").textContent =
    "The saved files could not be opened. Use the official searches below.";
}
