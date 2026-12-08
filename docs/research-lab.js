(() => {
  "use strict";

  const WORKSPACE_KEY = "master-promt.research.workspace.v1";
  const RESULTS_KEY = "master-promt.research.results.v1";

  const $ = id => document.getElementById(id);
  const clean = value => String(value ?? "").trim();
  const clone = value => JSON.parse(JSON.stringify(value));
  const newId = () =>
    globalThis.crypto?.randomUUID?.() ||
    `${Date.now()}-${Math.random().toString(16).slice(2)}`;

  const DEFAULT_WORKSPACE = {
    market: "Local website redesign and digital presence services",
    location: "Tacoma, Lakewood, and Pierce County, Washington",
    audience: "Established local service-business owners",
    objective: "Find emerging demand, content angles, outreach triggers, and service opportunities",
    timeframe: "30",
    resultCount: "10",
    platforms: ["Google Search", "TikTok", "YouTube", "Reddit", "Local news"],
    notes:
      "Prioritize trends that can support a one-time website-redesign offer. Advertising and ongoing growth services are separate."
  };

  const PLATFORM_OPTIONS = [
    "Google Search",
    "Google Trends",
    "TikTok",
    "YouTube",
    "Instagram",
    "Facebook",
    "Reddit",
    "LinkedIn",
    "Local news",
    "Industry publications",
    "Competitor websites"
  ];

  function load(key, fallback) {
    try {
      const parsed = JSON.parse(localStorage.getItem(key));
      return parsed ?? clone(fallback);
    } catch {
      return clone(fallback);
    }
  }

  function save(key, value) {
    localStorage.setItem(key, JSON.stringify(value));
  }

  function parseNumber(value, fallback = 0) {
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : fallback;
  }

  function parseSources(value) {
    if (Array.isArray(value)) return value.map(clean).filter(Boolean);
    const raw = clean(value);
    if (!raw) return [];
    try {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed)) return parsed.map(clean).filter(Boolean);
    } catch {
      // Continue to delimiter parsing.
    }
    return raw
      .split(/\r?\n|,\s*(?=https?:\/\/)/)
      .map(clean)
      .filter(Boolean);
  }

  function safeSource(value) { try { const u = new URL(value); return ["http:", "https:"].includes(u.protocol) ? u.href : ""; } catch { return ""; } }
  function normalizeTrend(input = {}, index = 0) {
    if (!input || typeof input !== "object") input = {};
    const title = clean(input.title || input.trend || input.name);
    const sources = parseSources(input.sources || input.evidenceLinks).map(safeSource).filter(Boolean);
    const trendId =
      clean(input.trendId || input.id) ||
      `trend-${title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || newId()}`;

    return {
      trendId,
      title,
      category: clean(input.category),
      platforms: Array.isArray(input.platforms)
        ? input.platforms.map(clean).filter(Boolean)
        : clean(input.platform || input.platforms)
            .split(",")
            .map(clean)
            .filter(Boolean),
      summary: clean(input.summary || input.description),
      evidence: clean(input.evidence || input.evidenceSummary),
      momentum: clean(input.momentum || input.velocity || input.direction),
      stage: clean(input.stage || input.lifecycleStage),
      audience: clean(input.audience),
      businessImplication: clean(
        input.businessImplication || input.implication || input.whyItMatters
      ),
      recommendedAction: clean(
        input.recommendedAction || input.action || input.nextAction
      ),
      contentAngle: clean(input.contentAngle || input.contentIdea),
      offerAngle: clean(input.offerAngle || input.offerIdea),
      risk: clean(input.risk || input.caution),
      score: Math.max(0, Math.min(100, parseNumber(input.score, 0))),
      confidence: clean(input.confidence),
      sources,
      observedAt: clean(input.observedAt || input.date || new Date().toISOString()),
      createdAt: clean(input.createdAt || new Date().toISOString()),
      updatedAt: new Date().toISOString(),
      rank: parseNumber(input.rank, index + 1)
    };
  }

  function unwrapTrendRows(parsed) {
    if (Array.isArray(parsed)) return parsed;
    const possible = [
      parsed?.trends,
      parsed?.results,
      parsed?.opportunities,
      parsed?.data
    ];
    const rows = possible.find(Array.isArray);
    if (rows) return rows;
    throw new Error(
      'Paste a JSON array or an object containing a "trends", "results", "opportunities", or "data" array.'
    );
  }

  function parsePastedTrends(text) {
    const raw = clean(text);
    if (!raw) throw new Error("Paste the trend-analysis JSON first.");

    const unfenced = raw
      .replace(/^```(?:json)?\s*/i, "")
      .replace(/\s*```$/i, "")
      .trim();

    return unwrapTrendRows(JSON.parse(unfenced));
  }

  function getWorkspaceFromForm() {
    return {
      market: clean($("axisTrendMarket")?.value),
      location: clean($("axisTrendLocation")?.value),
      audience: clean($("axisTrendAudience")?.value),
      objective: clean($("axisTrendObjective")?.value),
      timeframe: clean($("axisTrendTimeframe")?.value || "30"),
      resultCount: clean($("axisTrendCount")?.value || "10"),
      platforms: Array.from(
        document.querySelectorAll("input[name='axisTrendPlatform']:checked")
      ).map(input => input.value),
      notes: clean($("axisTrendNotes")?.value)
    };
  }

  function setWorkspaceForm(workspace) {
    $("axisTrendMarket").value = workspace.market || DEFAULT_WORKSPACE.market;
    $("axisTrendLocation").value = workspace.location || DEFAULT_WORKSPACE.location;
    $("axisTrendAudience").value = workspace.audience || DEFAULT_WORKSPACE.audience;
    $("axisTrendObjective").value = workspace.objective || DEFAULT_WORKSPACE.objective;
    $("axisTrendTimeframe").value = workspace.timeframe || DEFAULT_WORKSPACE.timeframe;
    $("axisTrendCount").value = workspace.resultCount || DEFAULT_WORKSPACE.resultCount;
    $("axisTrendNotes").value = workspace.notes || DEFAULT_WORKSPACE.notes;

    const selected = new Set(workspace.platforms || DEFAULT_WORKSPACE.platforms);
    document
      .querySelectorAll("input[name='axisTrendPlatform']")
      .forEach(input => {
        input.checked = selected.has(input.value);
      });
  }

  function buildPrompt(workspace) {
    const today = new Date().toISOString().slice(0, 10);
    const platforms = workspace.platforms.length
      ? workspace.platforms.join(", ")
      : "Google Search, TikTok, YouTube, Reddit, local news, and industry publications";

    return `You are Axis, a trend-intelligence and commercial-opportunity analyst.

TASK
Use current public web research to identify and rank the strongest ${workspace.resultCount} trends relevant to:

Market: ${workspace.market}
Location: ${workspace.location}
Audience: ${workspace.audience}
Business objective: ${workspace.objective}
Research window: the most recent ${workspace.timeframe} days
Priority platforms and evidence environments: ${platforms}
Additional operating notes: ${workspace.notes || "None"}
Current date: ${today}

RESEARCH STANDARD
- Search current sources and verify each trend.
- Compare the date an article or post was published with the date the underlying event or behavior occurred.
- Prefer primary sources, official data, platform data, Google Trends evidence, credible industry publications, and corroborated public discussion.
- Do not describe a single viral post as a durable trend without corroboration.
- Separate facts from inference.
- Do not invent search volume, view counts, growth percentages, revenue, demand, or customer behavior.
- Use exact dates where relevant.
- Include direct evidence URLs in sources.
- Score opportunity from 0 to 100 using:
  - evidence strength: 25
  - momentum and recency: 20
  - audience relevance: 20
  - commercial applicability: 20
  - actionability within 30 days: 15
- A high score means strong evidence and practical applicability. It does not guarantee revenue or results.
- Prioritize trends that can create specific actions: content, outreach, offer packaging, landing-page changes, prospect targeting, or service positioning.
- For website redesign research, keep one-time redesign separate from optional advertising and ongoing growth services.

RETURN FORMAT
Return only valid JSON. Do not use markdown fences or commentary.

{
  "trends": [
    {
      "rank": 1,
      "trendId": "trend-stable-unique-slug",
      "title": "Clear trend name",
      "category": "Demand, platform, buyer behavior, regulation, technology, content, competition, or local market",
      "platforms": ["Platform or evidence source"],
      "summary": "What is changing.",
      "evidence": "The strongest verified evidence and exact dates.",
      "momentum": "Emerging, accelerating, stable, seasonal, declining, or uncertain",
      "stage": "Early, growing, established, peaking, or declining",
      "audience": "Who is affected.",
      "businessImplication": "Why it matters commercially without promising outcomes.",
      "recommendedAction": "One concrete action to execute within 30 days.",
      "contentAngle": "A specific content concept.",
      "offerAngle": "A specific offer or positioning implication.",
      "risk": "What could make this interpretation wrong or short-lived.",
      "score": 0,
      "confidence": "High, medium-high, medium, or low",
      "sources": [
        "https://source-one.example/",
        "https://source-two.example/"
      ],
      "observedAt": "${today}"
    }
  ]
}`;
  }

  function copyText(text, status) {
    navigator.clipboard
      ?.writeText(text)
      .then(() => status("Copied to clipboard."))
      .catch(() => {
        const textarea = document.createElement("textarea");
        textarea.value = text;
        document.body.appendChild(textarea);
        textarea.select();
        document.execCommand("copy");
        textarea.remove();
        status("Copied to clipboard.");
      });
  }

  function hostname(value) {
    try {
      return new URL(value).hostname.replace(/^www\./, "");
    } catch {
      return value;
    }
  }

  function actionBrief(trend) {
    return `TREND ACTION BRIEF

Trend: ${trend.title}
Score: ${trend.score}/100
Confidence: ${trend.confidence || "Not stated"}
Momentum: ${trend.momentum || "Not stated"}
Stage: ${trend.stage || "Not stated"}

What is changing:
${trend.summary || "Not provided"}

Verified evidence:
${trend.evidence || "Not provided"}

Business implication:
${trend.businessImplication || "Not provided"}

Recommended action:
${trend.recommendedAction || "Not provided"}

Content angle:
${trend.contentAngle || "Not provided"}

Offer angle:
${trend.offerAngle || "Not provided"}

Risk / uncertainty:
${trend.risk || "Not provided"}

Sources:
${trend.sources.length ? trend.sources.join("\n") : "No sources provided"}`;
  }

  function renderResults() {
    const root = $("axisTrendResults");
    if (!root) return;

    const trends = load(RESULTS_KEY, []);
    root.innerHTML = "";

    if (!trends.length) {
      root.innerHTML =
        '<p class="axis-trend-empty">No saved trend analysis yet. Build a prompt, run the research, and paste the JSON result.</p>';
      return;
    }

    const query = clean($("axisTrendFilter")?.value).toLowerCase();
    const sorted = trends.filter(t => !query || JSON.stringify(t).toLowerCase().includes(query)).sort(
      (a, b) => (Number(b.score) || 0) - (Number(a.score) || 0)
    );

    sorted.forEach(trend => {
      const card = document.createElement("article");
      card.className = "axis-trend-card";
      card.dataset.trendId = trend.trendId;

      const sourceLinks = trend.sources.map(safeSource).filter(Boolean)
        .map(
          source =>
            `<a href="${escapeHtml(source)}" target="_blank" rel="noopener noreferrer">${escapeHtml(hostname(source))}</a>`
        )
        .join("");

      card.innerHTML = `
        <div class="axis-trend-card__top">
          <div>
            <span class="axis-trend-score">${escapeHtml(trend.score)}/100</span>
            <span class="axis-trend-confidence">${escapeHtml(trend.confidence || "Confidence not stated")}</span>
          </div>
          <button class="text-button axisTrendDelete" type="button" data-id="${escapeHtml(trend.trendId)}">Delete</button>
        </div>
        <h3>${escapeHtml(trend.title || "Untitled trend")}</h3>
        <p class="axis-trend-meta">${escapeHtml(
          [trend.category, trend.momentum, trend.stage].filter(Boolean).join(" • ")
        )}</p>
        <p>${escapeHtml(trend.summary || "")}</p>
        <div class="axis-trend-grid">
          <div><strong>Evidence</strong><p>${escapeHtml(trend.evidence || "Not provided")}</p></div>
          <div><strong>Business implication</strong><p>${escapeHtml(
            trend.businessImplication || "Not provided"
          )}</p></div>
          <div><strong>Recommended action</strong><p>${escapeHtml(
            trend.recommendedAction || "Not provided"
          )}</p></div>
          <div><strong>Risk</strong><p>${escapeHtml(trend.risk || "Not provided")}</p></div>
        </div>
        <div class="axis-trend-angles">
          <p><strong>Content:</strong> ${escapeHtml(trend.contentAngle || "Not provided")}</p>
          <p><strong>Offer:</strong> ${escapeHtml(trend.offerAngle || "Not provided")}</p>
        </div>
        <div class="axis-trend-sources">${sourceLinks}</div>
        <div class="actions">
          <button class="secondary axisTrendCopyBrief" type="button" data-id="${escapeHtml(trend.trendId)}">Copy action brief</button>
        </div>
      `;

      root.appendChild(card);
    });

    root.querySelectorAll(".axisTrendDelete").forEach(button => {
      button.addEventListener("click", () => {
        const id = button.dataset.id;
        const next = load(RESULTS_KEY, []).filter(trend => trend.trendId !== id);
        save(RESULTS_KEY, next);
        renderResults();
        setTrendStatus("Trend removed.");
      });
    });

    root.querySelectorAll(".axisTrendCopyBrief").forEach(button => {
      button.addEventListener("click", () => {
        const trend = load(RESULTS_KEY, []).find(
          item => item.trendId === button.dataset.id
        );
        if (trend) copyText(actionBrief(trend), setTrendStatus);
      });
    });
  }

  function escapeHtml(value) {
    return String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#039;");
  }

  function setTrendStatus(message, error = false) {
    const status = $("axisTrendStatus");
    if (!status) return;
    status.textContent = message;
    status.style.color = error
      ? "var(--danger, #ff7b72)"
      : "var(--muted, #a9a39a)";
  }

  function savePastedTrends(rows) {
    const existing = load(RESULTS_KEY, []);
    const existingIds = new Set(existing.map(item => clean(item.trendId)));
    const existingTitles = new Set(
      existing.map(item => clean(item.title).toLowerCase()).filter(Boolean)
    );

    const imported = [];
    const skipped = [];
    const invalid = [];

    rows.forEach((row, index) => {
      const trend = normalizeTrend(row, index);

      if (!trend.title || !trend.sources.length) {
        invalid.push({
          index: index + 1,
          title: trend.title,
          reason: !trend.title
            ? "Missing title."
            : "At least one evidence source is required."
        });
        return;
      }

      const titleKey = trend.title.toLowerCase();
      if (existingIds.has(trend.trendId) || existingTitles.has(titleKey)) {
        skipped.push({
          index: index + 1,
          title: trend.title,
          reason: "Duplicate trend ID or title."
        });
        return;
      }

      imported.push(trend);
      existingIds.add(trend.trendId);
      existingTitles.add(titleKey);
    });

    if (imported.length) {
      save(RESULTS_KEY, [...imported, ...existing]);
    }

    return {
      rowsRead: rows.length,
      imported: imported.length,
      skipped: skipped.length,
      invalid: invalid.length,
      skippedRows: skipped,
      invalidRows: invalid
    };
  }

  function exportTrends() {
    const trends = load(RESULTS_KEY, []);
    if (!trends.length) {
      setTrendStatus("No trend records are available to export.", true);
      return;
    }

    const blob = new Blob(
      [JSON.stringify({ exportedAt: new Date().toISOString(), trends }, null, 2)],
      { type: "application/json" }
    );
    const href = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = href;
    link.download = `axis-trends-${new Date().toISOString().slice(0, 10)}.json`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(href), 500);
    setTrendStatus(`${trends.length} trend records exported.`);
  }

  function buildPlatformsHtml() {
    return PLATFORM_OPTIONS.map(
      platform => `
        <label class="axis-trend-platform">
          <input type="checkbox" name="axisTrendPlatform" value="${platform}">
          <span>${platform}</span>
        </label>`
    ).join("");
  }

  function createTrendWorkspace() {
    if ($("axisTrendWorkspace")) return;

    const section = document.createElement("details");
    section.id = "axisTrendWorkspace";
    section.className = "card full tool-drawer axis-trend-workspace";
    section.innerHTML = `
      <summary>
        <span>
          <small>TREND INTELLIGENCE</small>
          <strong>Trend analysis workspace</strong>
        </span>
        <em>Build research prompt</em>
      </summary>

      <div class="tool-content">
        <p class="section-subtitle">
          Build a current-research prompt, run it in ChatGPT, paste the structured JSON result, and retain the strongest evidence-backed opportunities.
        </p>

        <form id="axisTrendForm" class="axis-trend-form">
          <label>
            Market or niche
            <input id="axisTrendMarket" maxlength="180" required>
          </label>

          <label>
            Location or market scope
            <input id="axisTrendLocation" maxlength="180" required>
          </label>

          <label>
            Audience
            <input id="axisTrendAudience" maxlength="180" required>
          </label>

          <label class="axis-trend-wide">
            Business objective
            <textarea id="axisTrendObjective" rows="2" maxlength="500" required></textarea>
          </label>

          <label>
            Research window
            <select id="axisTrendTimeframe">
              <option value="7">Most recent 7 days</option>
              <option value="30">Most recent 30 days</option>
              <option value="60">Most recent 60 days</option>
              <option value="90">Most recent 90 days</option>
              <option value="365">Most recent 12 months</option>
            </select>
          </label>

          <label>
            Number of trends
            <select id="axisTrendCount">
              <option value="5">5 trends</option>
              <option value="10">10 trends</option>
              <option value="15">15 trends</option>
              <option value="20">20 trends</option>
            </select>
          </label>

          <fieldset class="axis-trend-platforms axis-trend-wide">
            <legend>Platforms and evidence environments</legend>
            <div>${buildPlatformsHtml()}</div>
          </fieldset>

          <label class="axis-trend-wide">
            Operating notes
            <textarea id="axisTrendNotes" rows="3" maxlength="700"></textarea>
          </label>

          <div class="axis-trend-wide actions">
            <button class="primary" type="submit">Build trend prompt</button>
            <button id="axisTrendReset" class="text-button" type="button">Reset defaults</button>
          </div>
        </form>

        <label for="axisTrendPrompt">Trend-research prompt</label>
        <textarea id="axisTrendPrompt" class="prompt-output" rows="15" readonly></textarea>

        <div class="actions">
          <button id="axisTrendCopyPrompt" class="secondary" type="button">Copy prompt</button>
          <button id="axisTrendOpenChatGPT" class="secondary" type="button">Open ChatGPT</button>
        </div>

        <label for="axisTrendJson">Paste trend-analysis JSON</label>
        <textarea id="axisTrendJson" rows="12" placeholder='Paste the JSON array or {"trends":[...]} response here.'></textarea>

        <div class="actions">
          <button id="axisTrendImport" class="primary" type="button">Save trend analysis</button>
          <button id="axisTrendClearPaste" class="text-button" type="button">Clear pasted JSON</button>
          <button id="axisTrendExport" class="secondary" type="button">Export saved trends</button>
        </div>

        <p id="axisTrendStatus" class="status" role="status"></p>
        <label for="axisTrendFilter">Search saved intelligence</label><input id="axisTrendFilter" type="search" placeholder="Search evidence, market, action or source"><div id="axisTrendResults" class="axis-trend-results"></div>
      </div>
    `;

    const style = document.createElement("style");
    style.textContent = `
      .axis-trend-workspace { margin-top: 18px; }
      .axis-trend-form {
        display: grid;
        grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 14px;
      }
      .axis-trend-wide { grid-column: 1 / -1; }
      .axis-trend-platforms {
        margin: 0;
        padding: 14px;
        border: 1px solid rgba(196, 155, 75, .24);
        border-radius: 12px;
      }
      .axis-trend-platforms > div {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 8px;
        margin-top: 10px;
      }
      .axis-trend-platform {
        display: flex;
        align-items: center;
        gap: 8px;
        font-size: .88rem;
      }
      .axis-trend-results {
        display: grid;
        gap: 14px;
        margin-top: 18px;
      }
      .axis-trend-card {
        display: grid;
        gap: 12px;
        padding: 16px;
        border: 1px solid rgba(196, 155, 75, .2);
        border-radius: 14px;
        background: rgba(255,255,255,.02);
      }
      .axis-trend-card__top {
        display: flex;
        justify-content: space-between;
        gap: 12px;
        align-items: center;
      }
      .axis-trend-score {
        display: inline-flex;
        padding: 5px 9px;
        border-radius: 999px;
        background: rgba(196,155,75,.18);
        font-weight: 800;
      }
      .axis-trend-confidence,
      .axis-trend-meta {
        color: var(--muted, #a9a39a);
        font-size: .86rem;
      }
      .axis-trend-confidence { margin-left: 8px; }
      .axis-trend-card h3,
      .axis-trend-card p { margin: 0; }
      .axis-trend-grid {
        display: grid;
        grid-template-columns: repeat(2, minmax(0,1fr));
        gap: 12px;
      }
      .axis-trend-grid > div {
        padding: 12px;
        border-radius: 10px;
        background: rgba(255,255,255,.025);
      }
      .axis-trend-grid strong,
      .axis-trend-angles strong { display: block; margin-bottom: 5px; }
      .axis-trend-angles {
        display: grid;
        gap: 8px;
      }
      .axis-trend-sources {
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
      }
      .axis-trend-sources a {
        font-size: .82rem;
        color: var(--gold-light, #e6c981);
      }
      .axis-trend-empty {
        color: var(--muted, #a9a39a);
      }
      @media (max-width: 760px) {
        .axis-trend-form,
        .axis-trend-grid { grid-template-columns: 1fr; }
        .axis-trend-wide { grid-column: auto; }
        .axis-trend-platforms > div { grid-template-columns: 1fr 1fr; }
      }
    `;
    document.head.appendChild(style);

    const target =
      $("prospectSearchSection")?.parentElement ||
      document.querySelector("main");

    if (!target) return;
    target.appendChild(section);
    section.open = true;
    $("axisTrendFilter").addEventListener("input", renderResults);

    const workspace = load(WORKSPACE_KEY, DEFAULT_WORKSPACE);
    setWorkspaceForm(workspace);
    renderResults();

    $("axisTrendForm").addEventListener("submit", event => {
      event.preventDefault();
      const next = getWorkspaceFromForm();
      save(WORKSPACE_KEY, next);
      $("axisTrendPrompt").value = buildPrompt(next);
      setTrendStatus("Trend-research prompt built.");
    });

    $("axisTrendReset").addEventListener("click", () => {
      save(WORKSPACE_KEY, DEFAULT_WORKSPACE);
      setWorkspaceForm(DEFAULT_WORKSPACE);
      $("axisTrendPrompt").value = "";
      setTrendStatus("Trend workspace reset to defaults.");
    });

    $("axisTrendCopyPrompt").addEventListener("click", () => {
      const prompt = clean($("axisTrendPrompt").value);
      if (!prompt) {
        setTrendStatus("Build the trend prompt first.", true);
        return;
      }
      copyText(prompt, setTrendStatus);
    });

    $("axisTrendOpenChatGPT").addEventListener("click", () => {
      window.open("https://chatgpt.com/", "_blank", "noopener,noreferrer");
    });

    $("axisTrendClearPaste").addEventListener("click", () => {
      $("axisTrendJson").value = "";
      setTrendStatus("Pasted trend JSON cleared.");
    });

    $("axisTrendImport").addEventListener("click", () => {
      try {
        const rows = parsePastedTrends($("axisTrendJson").value);
        const report = savePastedTrends(rows);
        renderResults();
        setTrendStatus(
          `${report.imported} trends saved, ${report.skipped} duplicates skipped, ${report.invalid} invalid.`
        );
      } catch (error) {
        setTrendStatus(
          error instanceof Error ? error.message : "Trend import failed.",
          true
        );
      }
    });

    $("axisTrendExport").addEventListener("click", exportTrends);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", createTrendWorkspace, {
      once: true
    });
  } else {
    createTrendWorkspace();
  }

  globalThis.AxisTrendIntelligence = {
    buildPrompt,
    parsePastedTrends,
    savePastedTrends,
    getWorkspace: () => load(WORKSPACE_KEY, DEFAULT_WORKSPACE),
    getTrends: () => load(RESULTS_KEY, []),
    version: "1.0.0"
  };
})();