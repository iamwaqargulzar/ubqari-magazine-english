/* Search and Arabic filters for the plain-file site, where no server can answer ?q=. Mirrors KBStore in app/db.py. */
(function () {
  const PER_PAGE = 20;
  const params = new URLSearchParams(location.search);
  const param = (k) => (params.get(k) || "").trim();
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  // Same letter folding as app/text_norm.py, plus Latin accents as SQLite does.
  const FOLD = { "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ی": "ي", "ے": "ي", "ة": "ه", "ہ": "ه", "ھ": "ه", "ک": "ك", "ؤ": "و", "ئ": "ي" };
  const norm = (s) =>
    String(s || "")
      .replace(/[\u0640\u064B-\u065F\u0670\u06D6-\u06ED]/g, "")
      .replace(/[أإآٱىیےةہھکؤئ]/g, (c) => FOLD[c])
      .normalize("NFD")
      .replace(/\p{M}/gu, "")
      .toLowerCase();
  const words = (s) => norm(s).match(/[\p{L}\p{N}]+/gu) || [];

  function queryTokens(q) {
    const all = [...new Set(words(q))];
    return all.filter((t) => !(all.length > 1 && ["and", "or", "not", "near"].includes(t)) && !/^[\x00-\x7f]$/.test(t));
  }

  const FIELDS = [["title_en", 5], ["titles", 3], ["summary_en", 3], ["body", 1], ["extra", 4]];

  function rank(articles, tokens, needAll) {
    const wanted = new Set(tokens);
    const seenIn = Object.fromEntries(tokens.map((t) => [t, 0]));
    const hits = [];
    for (const art of articles) {
      const score = {};
      for (const [field, weight] of FIELDS) {
        const counts = {};
        for (const w of words(art[field])) if (wanted.has(w)) counts[w] = (counts[w] || 0) + 1;
        for (const w in counts) score[w] = (score[w] || 0) + (weight * counts[w]) / (counts[w] + 1.2);
      }
      const found = Object.keys(score);
      found.forEach((w) => seenIn[w]++);
      if (found.length && (!needAll || found.length === tokens.length)) hits.push({ art, score });
    }
    const rarity = (w) => Math.log(1 + articles.length / seenIn[w]);
    const total = (h) => Object.keys(h.score).reduce((sum, w) => sum + h.score[w] * rarity(w), 0);
    return hits.map((h) => [total(h), h.art]).sort((a, b) => b[0] - a[0]).map((h) => h[1]);
  }

  function snippet(art, tokens) {
    const parts = art.body.replace(/\*\*|`|#{2,}\s*/g, "").split(/\s+/);
    const isHit = (p) => words(p).some((w) => tokens.includes(w));
    const at = parts.findIndex(isHit);
    if (at < 0) return esc(art.summary_en);
    const from = Math.max(0, at - 10);
    const cut = parts.slice(from, from + 26).map((p) => (isHit(p) ? `<mark>${esc(p)}</mark>` : esc(p)));
    return `${from ? "…" : ""}${cut.join(" ")}${from + 26 < parts.length ? "…" : ""}`;
  }

  // Same markup as _rows.html.
  function rowHtml(art, tokens) {
    const text = tokens.length ? snippet(art, tokens) : esc(art.summary_en);
    const arabic = art.arabic_count ? `, ${art.arabic_count} Arabic text${art.arabic_count === 1 ? "" : "s"}` : "";
    return `<li>
      <span class="folio">${esc(art.mag_pages)}</span>
      <div>
        <h3><a href="${esc(art.url)}">${esc(art.title_en)}</a></h3>
        ${text ? `<p>${text}</p>` : ""}
        <p class="meta">${esc(art.category_short)}, ${esc(art.issue_id)}${arabic}${art.has_scan ? ", original scan" : ""}</p>
      </div>
      ${art.pdf_page ? `<a class="util-btn" href="/editions/${esc(art.issue_id)}/read?p=${art.pdf_page}" aria-label="Open page ${esc(art.mag_pages)} in the magazine">In magazine</a>` : ""}
    </li>`;
  }

  async function initSearch(box) {
    const form = document.querySelector(".page-head form");
    const q = param("q");
    form.elements.q.value = q;
    for (const k of ["issue", "category", "need"]) form.elements[k].value = param(k);
    const [issue, category, need] = ["issue", "category", "need"].map((k) => form.elements[k].value);

    let articles;
    try {
      const resp = await fetch(document.body.dataset.index);
      if (!resp.ok) throw new Error(resp.status);
      articles = await resp.json();
    } catch {
      box.innerHTML = "<p>Search could not be loaded. Check your connection and reload the page.</p>";
      return;
    }

    const inIssue = articles.filter((a) => !issue || a.issue_id === issue);
    let needLabel = "";
    for (const opt of form.elements.need.options) {
      if (!opt.value) continue;
      const label = opt.text.replace(/ \(\d+\)$/, "");
      if (opt.value === need) needLabel = label;
      opt.text = `${label} (${inIssue.filter((a) => a.needs.includes(opt.value)).length})`;
    }
    if (needLabel || q) document.querySelector(".page-head h1").textContent = needLabel || q;

    const tokens = queryTokens(q);
    let found = inIssue.filter((a) => (!category || a.category === category) && (!need || a.needs.includes(need)));
    if (q) {
      const pool = found;
      found = rank(pool, tokens, true);
      if (!found.length && tokens.length > 1) found = rank(pool, tokens, false);
    }
    if (!found.length) {
      box.innerHTML = `<h2>Nothing matched that</h2>
        <p>Try a simpler word, such as “cough” in place of “chronic cough remedy”, or clear the filters.</p>
        <div class="actions"><a class="btn btn-sm" href="/search">Show everything</a></div>`;
      return;
    }

    const pages = Math.ceil(found.length / PER_PAGE);
    const page = Math.min(pages, Math.max(1, parseInt(param("page"), 10) || 1));
    const link = (n, label) => {
      const p = new URLSearchParams({ q, issue, category, need, page: n });
      return `<a class="btn btn-sm" href="/search?${esc(p)}">${label}</a>`;
    };
    const shown = found.slice((page - 1) * PER_PAGE, page * PER_PAGE);
    box.innerHTML = `
      <p class="meta">${found.length} article${found.length === 1 ? "" : "s"}</p>
      <ol class="rows">${shown.map((a) => rowHtml(a, tokens)).join("")}</ol>
      ${pages > 1 ? `<nav class="pager" aria-label="Result pages">
        ${page > 1 ? link(page - 1, "Previous") : "<span></span>"}
        <span>Page ${page} of ${pages}</span>
        ${page < pages ? link(page + 1, "Next") : "<span></span>"}
      </nav>` : ""}`;
  }

  // The page holds every Arabic text already; hide the ones that do not match.
  function initCompendium(list) {
    const form = document.querySelector(".page-head form");
    const [q, type] = [param("q"), param("type")];
    form.elements.q.value = q;
    form.elements.issue.value = param("issue");
    const issue = form.elements.issue.value;
    if (type) form.insertAdjacentHTML("beforeend", `<input type="hidden" name="type" value="${esc(type)}" />`);

    const tokens = words(q);
    const counts = {};
    let total = 0;
    let shown = 0;
    for (const item of list.querySelectorAll(".arabic")) {
      const inIssue = !issue || item.querySelector(`a.link[href^="/editions/${issue}/"]`);
      if (inIssue) {
        total++;
        counts[item.dataset.type] = (counts[item.dataset.type] || 0) + 1;
      }
      const hay = norm([...item.querySelectorAll(".arabic-script, .arabic-translit, .arabic-meaning, .arabic-ref, a.link")].map((el) => el.textContent).join(" "));
      const show = inIssue && (!type || item.dataset.type === type) && tokens.every((t) => hay.includes(t));
      item.hidden = !show;
      if (show) shown++;
    }
    if (!shown) list.insertAdjacentHTML("beforeend", "<p>No Arabic text matched. Try fewer letters, or another kind of text.</p>");

    for (const tab of document.querySelectorAll(".tabs a")) {
      const kind = new URL(tab.href).searchParams.get("type") || "";
      const count = kind ? counts[kind] || 0 : total;
      tab.querySelector("i").textContent = count;
      tab.hidden = Boolean(kind) && !count;
      tab.href = `/compendium?${new URLSearchParams({ type: kind, q, issue })}`;
      if (kind === type) tab.setAttribute("aria-current", "page");
      else tab.removeAttribute("aria-current");
    }
  }

  const results = document.getElementById("search-results");
  if (results) initSearch(results);
  const compendium = document.querySelector(".arabic-list");
  if (compendium) initCompendium(compendium);
})();
