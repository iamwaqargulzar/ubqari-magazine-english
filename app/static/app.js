/* Ubqari Magazine — Editorial Reader Engine & Interactive Controls */

(function () {
  const STORAGE_THEME = "ubqari_theme";
  const STORAGE_SCALE = "ubqari_font_scale";
  const STORAGE_SAVED = "ubqari_saved_ids";

  function escapeHtml(s) {
    return String(s || "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  }

  const REDUCED = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const ARABIC_LABELS = { quran_verse: "Qur'an", dua: "Dua", wazifa: "Wazifa", asma_ul_husna: "Asma-ul-Husna", durood: "Durood", hadith: "Hadith", phrase: "Phrase" };

  // Same markup as _arabic.html: a text with misprints shows the corrected and the printed version.
  function arabicScriptHtml(ab) {
    const script = (text, words, cls = "") => {
      const html = words.reduce((h, w) => h.replace(escapeHtml(w), (m) => `<mark>${m}</mark>`), escapeHtml(text));
      return `<div class="arabic-script ${cls}" lang="ar" dir="rtl">${html}</div>`;
    };
    const fixes = ab.corrections || [];
    if (!fixes.length) return script(ab.arabic, []);
    return `
      <p class="version">Corrected, recite this one</p>
      ${script(ab.arabic_corrected, fixes.map((c) => c.correct))}
      <p class="version">As the magazine printed it</p>
      ${script(ab.arabic, fixes.map((c) => c.printed), "printed")}
      <p class="meta">Checked against: ${escapeHtml(ab.correction_source)}</p>`;
  }

  function arabicHtml(ab, source = "") {
    return `
      <div class="arabic">
        <div class="arabic-bar">
          <span class="tag">${escapeHtml(ARABIC_LABELS[ab.type] || "Arabic")}</span>
          ${ab.reference ? `<span class="arabic-ref">${escapeHtml(ab.reference)}</span>` : ""}
          <span class="arabic-tools">
            <button type="button" class="util-btn" data-action="copy-text" data-copy="${escapeHtml(ab.arabic_corrected || ab.arabic)}">Copy Arabic</button>
            ${ab.transliteration ? `<button type="button" class="util-btn" data-action="copy-text" data-copy="${escapeHtml(ab.transliteration)}">Copy transliteration</button>` : ""}
          </span>
        </div>
        ${arabicScriptHtml(ab)}
        ${ab.transliteration ? `<div class="arabic-translit">${escapeHtml(ab.transliteration)}</div>` : ""}
        ${ab.translation_en ? `<div class="arabic-meaning">${escapeHtml(ab.translation_en)}</div>` : ""}
        ${source}
      </div>`;
  }

  // 1. Theme & Font Scale
  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem(STORAGE_THEME, theme);
    const btn = document.getElementById("theme-toggle");
    if (btn) btn.textContent = theme === "dark" ? "Light" : "Dark";
  }

  function applyScale(scale) {
    const clamped = Math.max(0.88, Math.min(1.28, Number(scale) || 1));
    document.documentElement.style.setProperty("--font-scale", clamped.toFixed(2));
    localStorage.setItem(STORAGE_SCALE, clamped.toFixed(2));
  }

  const savedTheme =
    localStorage.getItem(STORAGE_THEME) ||
    (window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  applyTheme(savedTheme);
  applyScale(localStorage.getItem(STORAGE_SCALE) || 1);

  // 2. Global Delegated Click Actions
  document.addEventListener("click", (e) => {
    const t = e.target.closest("[data-action]");
    if (!t) return;
    const action = t.dataset.action;

    if (action === "toggle-theme") {
      const cur = document.documentElement.getAttribute("data-theme") || "light";
      applyTheme(cur === "dark" ? "light" : "dark");
    } else if (action === "font-inc") {
      const cur = parseFloat(localStorage.getItem(STORAGE_SCALE) || "1");
      applyScale(cur + 0.08);
    } else if (action === "font-dec") {
      const cur = parseFloat(localStorage.getItem(STORAGE_SCALE) || "1");
      applyScale(cur - 0.08);
    } else if (action === "font-reset") {
      applyScale(1);
    } else if (action === "copy-text") {
      const text = t.dataset.copy || "";
      if (navigator.clipboard && text) {
        navigator.clipboard.writeText(text).then(() => {
          const orig = t.textContent;
          t.textContent = "Copied";
          setTimeout(() => (t.textContent = orig), 1400);
        });
      }
    } else if (action === "copy-url") {
      if (navigator.clipboard) {
        navigator.clipboard.writeText(window.location.href).then(() => {
          const orig = t.textContent;
          t.textContent = "Copied";
          setTimeout(() => (t.textContent = orig), 1400);
        });
      }
    } else if (action === "share-whatsapp") {
      const title = t.dataset.title || document.title;
      const summary = t.dataset.summary || "";
      const msg = `${title}\n${summary ? summary + "\n" : ""}${window.location.href}`;
      window.open(`https://wa.me/?text=${encodeURIComponent(msg)}`, "_blank", "noopener");
    } else if (action === "toggle-save") {
      const id = t.dataset.articleId;
      if (id) toggleSaved(id);
    } else if (action === "remove-saved") {
      toggleSaved(t.dataset.articleId);
    } else if (action === "open-lightbox") {
      const src = t.dataset.src;
      const lb = document.getElementById("img-lightbox");
      const img = document.getElementById("img-lightbox-target");
      if (lb && img && src) {
        img.src = src;
        lb.classList.add("open");
      }
    } else if (action === "close-lightbox") {
      const lb = document.getElementById("img-lightbox");
      if (lb) lb.classList.remove("open");
    } else if (action === "print-page") {
      window.print();
    }
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      const lb = document.getElementById("img-lightbox");
      if (lb) lb.classList.remove("open");
      const toc = document.getElementById("reader-toc-overlay");
      if (toc) toc.classList.remove("open");
    }
  });

  // 3. On-Device Saved Bookmarks
  function getSavedIds() {
    try {
      const arr = JSON.parse(localStorage.getItem(STORAGE_SAVED) || "[]");
      return Array.isArray(arr) ? arr : [];
    } catch {
      return [];
    }
  }

  function setSavedIds(ids) {
    localStorage.setItem(STORAGE_SAVED, JSON.stringify(ids));
    refreshSaveUI();
  }

  function toggleSaved(id) {
    const ids = getSavedIds();
    const idx = ids.indexOf(id);
    if (idx >= 0) ids.splice(idx, 1);
    else ids.unshift(id);
    setSavedIds(ids);
    if (document.getElementById("saved-list")) {
      hydrateSavedPage();
    }
  }

  function refreshSaveUI() {
    const ids = getSavedIds();
    document.querySelectorAll(".saved-count").forEach((b) => {
      b.textContent = ids.length ? `(${ids.length})` : "";
    });
    document.querySelectorAll("[data-action='toggle-save']").forEach((btn) => {
      const isSaved = ids.includes(btn.dataset.articleId);
      btn.textContent = isSaved ? "Saved" : "Save";
    });
  }

  async function hydrateSavedPage() {
    const container = document.getElementById("saved-list");
    if (!container) return;
    const ids = getSavedIds();
    if (!ids.length) {
      container.innerHTML = "<p>Nothing saved yet. Open any article and select <b>Save</b> to keep it here.</p>";
      return;
    }
    try {
      const index = document.body.dataset.index; // only set on the plain-file site
      const resp = await fetch(index || `/api/articles/batch?ids=${encodeURIComponent(ids.join(","))}`);
      const data = await resp.json();
      const items = index ? ids.map((id) => data.find((a) => a.id === id)).filter(Boolean) : data.items || [];
      if (!items.length) {
        container.innerHTML = "<p>Those saved articles are no longer in the archive.</p>";
        return;
      }
      container.innerHTML = `<ol class="rows">${items
        .map(
          (a) => `
          <li>
            <span class="folio">${escapeHtml(a.mag_pages)}</span>
            <div>
              <h3><a href="${escapeHtml(a.url)}">${escapeHtml(a.title_en)}</a></h3>
              ${a.summary_en ? `<p>${escapeHtml(a.summary_en)}</p>` : ""}
              <p class="meta">${escapeHtml(a.category_short)}, ${escapeHtml(a.month_label || a.issue_id)}</p>
            </div>
            <button type="button" class="util-btn" data-action="remove-saved" data-article-id="${escapeHtml(a.id)}">Remove</button>
          </li>`
        )
        .join("")}</ol>`;
    } catch {
      container.innerHTML = "<p>Your saved list could not be loaded. Check your connection and reload the page.</p>";
    }
  }

  // 4. Two-Page Spread / Page-by-Page Magazine Reader Engine
  async function initMagazineReader() {
    const root = document.getElementById("magazine-reader");
    if (!root) return;

    const issueId = root.dataset.issueId;
    const book = document.getElementById("spread-viewport");
    const pageLeft = document.getElementById("page-left");
    const pageRight = document.getElementById("page-right");
    const prevBtns = [document.getElementById("spread-prev"), document.getElementById("bar-prev")].filter(Boolean);
    const nextBtns = [document.getElementById("spread-next"), document.getElementById("bar-next")].filter(Boolean);
    const modeBtn = document.getElementById("reader-mode-btn");
    const tocBtn = document.getElementById("reader-toc-btn");
    const tocOverlay = document.getElementById("reader-toc-overlay");
    const tocClose = document.getElementById("reader-toc-close");
    const tocList = document.getElementById("reader-toc-list");
    const tocFilter = document.getElementById("toc-filter-input");
    const scrubber = document.getElementById("reader-scrubber");
    const scrubberCur = document.getElementById("scrubber-cur");
    const folioInd = document.getElementById("reader-folio-indicator");
    const fsBtn = document.getElementById("reader-fs-btn");

    let highlights = [];
    try {
      const hEl = document.getElementById("reader-highlights-json");
      if (hEl) highlights = JSON.parse(hEl.textContent || "[]");
    } catch {}

    let pages = [];
    let currentPdfPage = Math.max(1, parseInt(new URLSearchParams(location.search).get("p") || root.dataset.initialPage, 10) || 1);
    let singleMode = window.innerWidth < 980;
    let allTocEntries = [];

    const resp = await fetch(`/api/editions/${encodeURIComponent(issueId)}/pages.json`);
    const payload = await resp.json();
    pages = payload.pages || [];
    const issue = payload.issue || {};

    // Build TOC entries across all pages
    pages.forEach((pg) => {
      pg.articles.forEach((art) => {
        allTocEntries.push({
          pdf_page: pg.pdf_page,
          folio: pg.folio,
          title_en: art.title_en,
          category_short: art.category_short,
          has_arabic: (art.arabic_blocks || []).length > 0,
          has_diagram: (art.diagram_urls || []).length > 0,
        });
      });
    });

    function renderToc(filterText = "") {
      if (!tocList) return;
      const q = filterText.trim().toLowerCase();
      const matched = allTocEntries.filter(
        (e) => !q || e.title_en.toLowerCase().includes(q) || e.category_short.toLowerCase().includes(q) || e.folio.toLowerCase().includes(q)
      );
      tocList.innerHTML = matched
        .map(
          (e) => `
          <li><button type="button" data-jump-page="${e.pdf_page}">
            <span class="folio">${escapeHtml(e.folio)}</span>
            <span><b>${escapeHtml(e.title_en)}</b><small>${escapeHtml(e.category_short)}${e.has_arabic ? ", Arabic" : ""}${e.has_diagram ? ", naqsh" : ""}</small></span>
          </button></li>`
        )
        .join("");
    }
    renderToc();

    if (tocList) {
      tocList.addEventListener("click", (ev) => {
        const row = ev.target.closest("[data-jump-page]");
        if (!row) return;
        goToPage(parseInt(row.dataset.jumpPage, 10));
        if (tocOverlay) tocOverlay.classList.remove("open");
      });
    }
    if (tocFilter) tocFilter.addEventListener("input", () => renderToc(tocFilter.value));
    if (tocBtn && tocOverlay) tocBtn.addEventListener("click", () => tocOverlay.classList.add("open"));
    if (tocClose && tocOverlay) tocClose.addEventListener("click", () => tocOverlay.classList.remove("open"));
    if (tocOverlay) tocOverlay.addEventListener("click", () => tocOverlay.classList.remove("open"));

    function renderCoverPageHtml() {
      if (issue.cover_url) {
        return `<img class="cover-img" src="${escapeHtml(issue.cover_url)}" alt="Cover of Ubqari, ${escapeHtml(issue.month_label)}" />`;
      }
      const lines = highlights.map((h) => `<li>${escapeHtml(h)}</li>`).join("");
      return `
        <div class="cover-type">
          <b lang="ur" dir="rtl">عبقری</b>
          <h2>${escapeHtml(issue.theme_en)}</h2>
          ${lines ? `<ul>${lines}</ul>` : ""}
          <p>${escapeHtml(issue.month_label)}, ${escapeHtml(issue.hijri)}</p>
        </div>`;
    }

    function renderInsideCoverHtml() {
      return `
        <div class="page-body-scroll inside-cover">
          <p class="ur" lang="ur" dir="rtl">${escapeHtml(issue.theme_ur || "عبقری")}</p>
          <h2>${escapeHtml(issue.month_label)}</h2>
          <p>Issue ${escapeHtml(issue.issue_number)} in English, page for page. The Arabic is given as the magazine printed it, and the naqsh pages keep their original scans.</p>
          <p>Turn the page with the arrow keys, the buttons below, or a swipe.</p>
        </div>`;
    }

    function renderInsidePageHtml(pg, sideLabel) {
      if (!pg) {
        return `<div class="page-body-scroll inside-cover"><h2>End of the issue</h2></div>`;
      }

      const contHtml = (pg.continuations || [])
        .map(
          (c) => `
          <p class="continued">Continued from page ${escapeHtml(c.started_mag_page)}: <a class="link" href="${escapeHtml(c.url)}">${escapeHtml(c.title_en)}</a></p>`
        )
        .join("");

      const artsHtml = (pg.articles || [])
        .map((art) => {
          const isFeature = ["editorial", "spiritual_account", "guidance"].includes(art.category);
          const arHtml = (art.arabic_blocks || [])
            .map((ab) => arabicHtml(ab))
            .join("");

          const medHtml = art.is_medical
            ? `<div class="medical"><b>Before you try this</b> A traditional remedy as printed, not tested medical advice. Speak to a doctor first.</div>`
            : "";

          return `
            <article class="mag-article ${isFeature ? "is-feature" : ""}">
              <h2 class="${art.title_en.length > 60 ? "long" : ""}"><a href="${escapeHtml(art.url)}">${escapeHtml(art.title_en)}</a></h2>
              ${art.title_ur ? `<p class="ur" lang="ur" dir="rtl">${escapeHtml(art.title_ur)}</p>` : ""}
              <p class="meta">${escapeHtml(art.category_short)}${art.author ? ", by " + escapeHtml(art.author) : ""}</p>
              ${medHtml}
              ${arHtml}
              <div class="prose">${art.body_html || ""}</div>
            </article>`;
        })
        .join("");

      const diagHtml = (pg.diagram_urls || [])
        .map(
          (url) => `
          <button type="button" class="scan-btn" data-action="open-lightbox" data-src="${escapeHtml(url)}">
            <img src="${escapeHtml(url)}" alt="Original scan of page ${escapeHtml(pg.folio)}. Select to enlarge." loading="lazy" />
          </button>`
        )
        .join("");

      const marginHtml = (pg.margin_notes || []).length
        ? `<div class="marginalia"><b>In the margin</b>${pg.margin_notes.map((m) => `<p>${escapeHtml(m).replace(/https?:\/\/[^\s<>*]+(?<![.,;:!?)])/g, '<a class="link" href="$&" target="_blank" rel="noopener">$&</a>')}</p>`).join("")}</div>`
        : "";

      // Running head copied from the print edition: issue box, title, page box.
      return `
        <div class="running-head ${sideLabel}">
          <span>${escapeHtml(issue.issue_number)}</span>
          <b>${escapeHtml(issue.theme_en)}</b>
          <span class="running-folio">${escapeHtml(issue.month_label)}<i>${escapeHtml(pg.folio)}</i></span>
        </div>
        <div class="page-body-scroll" tabindex="0" role="region" aria-label="Page ${escapeHtml(pg.folio)}">
          ${contHtml}
          ${artsHtml}
          ${diagHtml}
          ${marginHtml}
        </div>`;
    }

    function normalizePageForSpread(p) {
      const total = pages.length;
      const clamped = Math.max(1, Math.min(total, p));
      if (singleMode) return clamped;
      if (clamped === 1) return 1;
      if (clamped === total && total % 2 === 0) return total;
      // Inside spreads always start on an even pdf_page (2-3, 4-5, ..., 66-67 -> Mag p. 01-02, 03-04, ..., 65-66)
      return clamped % 2 === 0 ? clamped : clamped - 1;
    }

    let shownPage = 0;

    function clonePage(el) {
      const c = el.cloneNode(true);
      c.removeAttribute("id");
      return c;
    }

    // Lay a leaf over the new spread and rotate it about the spine: old page on its front, new page on its back.
    function turnLeaf(forward, oldLeft, oldRight) {
      const leaf = document.createElement("div");
      leaf.className = `leaf ${forward ? "fwd" : "back"}`;
      const front = forward ? oldRight : oldLeft;
      const back = clonePage(forward ? pageLeft : pageRight);
      front.classList.add("leaf-front");
      back.classList.add("leaf-back");
      leaf.append(front, back);
      const under = forward ? oldLeft : oldRight; // stays visible until the leaf lands on it
      under.classList.add("leaf-under", forward ? "on-left" : "on-right");
      const layer = document.createElement("div");
      layer.className = "leaf-layer";
      layer.setAttribute("aria-hidden", "true");
      layer.inert = true;
      layer.append(under, leaf);
      book.append(layer);
      leaf.addEventListener("animationend", () => layer.remove(), { once: true });
    }

    function renderSpread(animate = true) {
      if (!pages.length) return;
      const total = pages.length;
      currentPdfPage = normalizePageForSpread(currentPdfPage);

      const apply = () => {
        book.classList.toggle("single-mode", singleMode);
        book.classList.toggle("cover-spread", !singleMode && currentPdfPage === 1);

        if (singleMode) {
          pageRight.style.display = "none";
          const pg = pages[currentPdfPage - 1];
          pageLeft.className = `mag-page ${pg.is_cover ? "is-cover-page" : ""}`;
          pageLeft.innerHTML = pg.is_cover ? renderCoverPageHtml() : renderInsidePageHtml(pg, "recto");
          if (folioInd) folioInd.textContent = `${pg.folio} / ${total - 1}`;
        } else {
          pageRight.style.display = "flex";
          if (currentPdfPage === 1) {
            pageLeft.className = "mag-page verso";
            pageRight.className = "mag-page recto is-cover-page";
            pageLeft.innerHTML = renderInsideCoverHtml();
            pageRight.innerHTML = renderCoverPageHtml();
            if (folioInd) folioInd.textContent = `Cover / ${total - 1}`;
          } else {
            const leftPg = pages[currentPdfPage - 1] || null;
            const rightPg = pages[currentPdfPage] || null;
            pageLeft.className = "mag-page verso";
            pageRight.className = "mag-page recto";
            pageLeft.innerHTML = renderInsidePageHtml(leftPg, "verso");
            pageRight.innerHTML = renderInsidePageHtml(rightPg, "recto");
            const lf = leftPg ? leftPg.folio : "—";
            const rf = rightPg ? rightPg.folio : "—";
            if (folioInd) folioInd.textContent = rightPg ? `${lf} — ${rf}` : `${lf}`;
          }
        }

        if (scrubber) scrubber.value = String(currentPdfPage);
        if (scrubberCur) scrubberCur.textContent = pages[currentPdfPage - 1]?.folio || String(currentPdfPage);

        const atStart = currentPdfPage <= 1;
        const atEnd = singleMode ? currentPdfPage >= total : currentPdfPage >= normalizePageForSpread(total);
        prevBtns.forEach((b) => (b.disabled = atStart));
        nextBtns.forEach((b) => (b.disabled = atEnd));
        if (modeBtn) modeBtn.textContent = singleMode ? "Two pages" : "Single page";

        const url = new URL(window.location.href);
        url.searchParams.set("p", String(currentPdfPage));
        window.history.replaceState({}, "", url.toString());
      };

      book.querySelectorAll(".leaf-layer").forEach((l) => l.remove());
      const flip = animate && !REDUCED && !singleMode && shownPage && shownPage !== currentPdfPage && pageRight.style.display !== "none";
      const oldLeft = flip && clonePage(pageLeft);
      const oldRight = flip && clonePage(pageRight);
      const forward = currentPdfPage > shownPage;
      apply();
      if (flip) turnLeaf(forward, oldLeft, oldRight);
      shownPage = currentPdfPage;
    }

    function goToPage(p) {
      currentPdfPage = p;
      renderSpread(true);
    }

    function stepNext() {
      const total = pages.length;
      if (singleMode) {
        if (currentPdfPage < total) goToPage(currentPdfPage + 1);
      } else {
        const nextP = currentPdfPage === 1 ? 2 : currentPdfPage + 2;
        if (nextP <= total) goToPage(nextP);
      }
    }

    function stepPrev() {
      if (singleMode) {
        if (currentPdfPage > 1) goToPage(currentPdfPage - 1);
      } else {
        const prevP = currentPdfPage <= 2 ? 1 : currentPdfPage - 2;
        if (prevP !== currentPdfPage) goToPage(prevP);
      }
    }

    prevBtns.forEach((b) => b.addEventListener("click", stepPrev));
    nextBtns.forEach((b) => b.addEventListener("click", stepNext));

    if (modeBtn) {
      modeBtn.addEventListener("click", () => {
        singleMode = !singleMode;
        renderSpread(true);
      });
    }

    if (scrubber) {
      scrubber.addEventListener("input", () => {
        const p = parseInt(scrubber.value, 10);
        if (scrubberCur && pages[p - 1]) scrubberCur.textContent = pages[p - 1].folio;
      });
      scrubber.addEventListener("change", () => goToPage(parseInt(scrubber.value, 10)));
    }

    if (fsBtn) {
      fsBtn.addEventListener("click", () => {
        if (!document.fullscreenElement) document.documentElement.requestFullscreen?.();
        else document.exitFullscreen?.();
      });
    }

    document.addEventListener("keydown", (e) => {
      if (document.activeElement && ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) return;
      if (e.key === "ArrowRight") stepNext();
      if (e.key === "ArrowLeft") stepPrev();
    });

    // Touch swipe support for mobile phones
    let touchStartX = null;
    book.addEventListener("touchstart", (e) => {
      if (e.touches.length === 1) touchStartX = e.touches[0].clientX;
    }, { passive: true });
    book.addEventListener("touchend", (e) => {
      if (touchStartX === null) return;
      const dx = e.changedTouches[0].clientX - touchStartX;
      touchStartX = null;
      if (Math.abs(dx) > 55) {
        if (dx < 0) stepNext();
        else stepPrev();
      }
    }, { passive: true });

    renderSpread(false);
  }

  // 5. Grounded Ask Ubqari AI Journal
  function initChatWidget(rootEl) {
    if (!rootEl) return;
    const form = rootEl.querySelector("form[data-chat-form]");
    const input = form && form.querySelector("input[name='question']");
    const issueSelect = form && form.querySelector("select[name='issue_id']");
    const messagesEl = rootEl.querySelector("[data-chat-messages]");
    const history = [];

    const submitBtn = form && form.querySelector('[type="submit"]');
    let asking = false;

    async function submitQuestion(questionText) {
      const q = (questionText || "").trim();
      if (!q || !messagesEl || asking) return;
      asking = true;
      if (submitBtn) submitBtn.disabled = true;

      const entry = document.createElement("div");
      entry.className = "qa-entry";
      entry.innerHTML = `
        <h2>${escapeHtml(q)}</h2>
        <div class="qa-answer"><p>Looking through the magazine…</p></div>
      `;
      messagesEl.appendChild(entry);
      const ansEl = entry.querySelector(".qa-answer");

      try {
        const resp = await fetch("/api/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            question: q,
            issue_id: issueSelect ? issueSelect.value || null : null,
            history: history.slice(-4),
          }),
        });
        const data = await resp.json();
        if (!resp.ok) {
          ansEl.innerHTML = `<div class="notice">${escapeHtml(data.detail || "Unable to process request right now.")}</div>`;
          return;
        }

        history.push({ role: "user", content: q });
        history.push({ role: "assistant", content: data.answer_md || "" });

        let html = "";
        if (data.fallback_notice) {
          html += `<div class="notice">${escapeHtml(data.fallback_notice)}</div>`;
        }
        html += `<div class="prose">${data.answer_html || ""}</div>`;

        if (data.has_medical_content) {
          html += `<div class="medical"><b>Before you try this</b> These are traditional remedies as printed, not tested medical advice. Speak to a doctor first.</div>`;
        }

        if (data.verbatim_arabic && data.verbatim_arabic.length) {
          data.verbatim_arabic.forEach((ab) => {
            html += arabicHtml(ab, `<p class="meta">In <a class="link" href="${escapeHtml(ab.article_url)}">${escapeHtml(ab.article_title)}</a> (${escapeHtml(ab.edition)}, page ${escapeHtml(ab.mag_pages)})</p>`);
          });
        }

        if (data.citations && data.citations.length) {
          html += `<h3 class="strip-head"><span>Where this comes from</span></h3><ol class="rows">`;
          data.citations.forEach((c) => {
            html += `<li><span class="folio">${escapeHtml(c.mag_pages)}</span><div><h3><a href="${escapeHtml(c.url)}">${escapeHtml(c.title_en)}</a></h3><p class="meta">${escapeHtml(c.month_label)}</p></div></li>`;
          });
          html += `</ol>`;
        }

        ansEl.innerHTML = html;
      } catch {
        ansEl.innerHTML = "<div class=\"notice\">The question did not go through. Check your connection and ask again.</div>";
      } finally {
        asking = false;
        if (submitBtn) submitBtn.disabled = false;
      }
    }

    if (form) {
      form.addEventListener("submit", (e) => {
        e.preventDefault();
        if (!input || asking) return;
        const val = input.value;
        input.value = "";
        submitQuestion(val);
      });
    }

    rootEl.querySelectorAll("[data-starter]").forEach((btn) => {
      btn.addEventListener("click", () => submitQuestion(btn.dataset.starter));
    });

    const initial = rootEl.dataset.initialQuery;
    if (initial && initial.trim()) {
      submitQuestion(initial.trim());
    }
  }

  // 6. Cover lattice: the eight-point stars from the magazine's cover, opening as a flame drifts behind them.
  function initLattice() {
    const cv = document.getElementById("hero-lattice");
    if (!cv) return;
    const ctx = cv.getContext("2d");
    const CELL = 76;
    const star = new Path2D();
    for (let i = 0; i < 16; i++) {
      const a = (i * Math.PI) / 8;
      const r = i % 2 ? 0.3827 : 0.5;
      star[i ? "lineTo" : "moveTo"](Math.cos(a) * r, Math.sin(a) * r);
    }
    star.closePath();

    let w = 0, h = 0, visible = true, raf = 0, pointer = null;
    const flame = { x: 0, y: 0 };

    function draw(time) {
      const drift = { x: w * (0.72 + 0.24 * Math.sin(time / 5200)), y: h * (0.5 + 0.36 * Math.sin(time / 3700 + 1)) };
      const target = pointer || drift;
      const ease = REDUCED ? 1 : 0.06;
      flame.x += (target.x - flame.x) * ease;
      flame.y += (target.y - flame.y) * ease;
      ctx.clearRect(0, 0, w, h);
      const reach = Math.max(240, Math.min(w, h) * 0.6);
      for (let y = CELL / 2; y < h + CELL; y += CELL) {
        for (let x = CELL / 2; x < w + CELL; x += CELL) {
          const near = Math.max(0, 1 - Math.hypot(x - flame.x, y - flame.y) / reach);
          const heat = near * near * (w < 900 ? 0.25 : Math.min(1, Math.max(0.2, (x / w - 0.45) * 5))); // stay dim behind the headline
          ctx.save();
          ctx.translate(x, y);
          ctx.rotate((heat * Math.PI) / 4);
          const s = CELL * (1 - heat * 0.34);
          ctx.scale(s, s);
          ctx.lineWidth = 1.4 / s;
          if (heat > 0.02) {
            ctx.fillStyle = `rgba(${242 - heat * 20}, ${179 - heat * 90}, ${61 - heat * 20}, ${heat * 0.95})`;
            ctx.fill(star);
          }
          ctx.strokeStyle = `rgba(255, 255, 255, ${0.2 + heat * 0.5})`;
          ctx.stroke(star);
          ctx.restore();
        }
      }
    }

    function loop(time) {
      draw(time);
      raf = visible && !document.hidden ? requestAnimationFrame(loop) : 0;
    }
    function wake() {
      if (!REDUCED && !raf && visible && !document.hidden) raf = requestAnimationFrame(loop);
    }
    function resize() {
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      w = cv.clientWidth;
      h = cv.clientHeight;
      cv.width = w * dpr;
      cv.height = h * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      draw(REDUCED ? 0 : performance.now());
    }

    new ResizeObserver(resize).observe(cv);
    new IntersectionObserver(([e]) => {
      visible = e.isIntersecting;
      wake();
    }).observe(cv);
    document.addEventListener("visibilitychange", wake);
    const hero = cv.parentElement;
    hero.addEventListener("pointermove", (e) => {
      if (e.pointerType !== "mouse") return;
      const b = cv.getBoundingClientRect();
      pointer = { x: e.clientX - b.left, y: e.clientY - b.top };
    });
    hero.addEventListener("pointerleave", () => (pointer = null));
    resize();
    wake();
  }

  document.addEventListener("DOMContentLoaded", () => {
    initLattice();
    refreshSaveUI();
    hydrateSavedPage();
    initMagazineReader();
    document.querySelectorAll("[data-chat-widget]").forEach(initChatWidget);
  });
})();
