const $ = (id) => document.getElementById(id);

const i18n = {
  vi: {
    scan: "Cập nhật kèo ngay",
    scanning: "Đang quét kèo live",
    ready: "Đang live",
    error: "Có lỗi",
    eyebrow: "Chế độ chơi liền",
    title: "Tìm kèo đáng vào cho trận đang đá và trận sắp đá.",
    subtitle: "Bot tự chỉnh bộ lọc phía sau, tự tính stake theo vốn, rồi chia kèo thành Vào ngay, Cân nhắc hoặc Theo dõi.",
    liveData: "Trạng thái dữ liệu",
    setup: "Thiết lập nhanh",
    compact: "Ẩn",
    expand: "Hiện thiết lập",
    bankroll: "Tổng vốn muốn phân bổ",
    riskProfile: "Kiểu chơi",
    safe: "Ít rủi ro",
    balanced: "Cân bằng",
    aggressive: "Mạo hiểm hơn",
    windowHours: "Trận cần soi",
    refresh: "Tự cập nhật",
    demoOnError: "Dùng dữ liệu demo nếu mạng lỗi",
    hint: "Bot không tự đặt tiền. Hãy dùng các kèo này như danh sách cần kiểm tra ngay trên Polymarket trước khi quyết định.",
    instantPicks: "Kèo vào ngay",
    lastUpdated: "Cập nhật lúc",
    nextRefresh: "Lần quét tới",
    mode: "Chế độ",
    reviewOnly: "Phân tích, không tự cược",
    kickoff: "Giờ đá",
    statusLabel: "Trạng thái",
    venue: "Sân",
    research: "Research nhanh",
    recentForm: "Phong độ gần đây",
    scorerCandidates: "Cầu thủ có thể ghi bàn",
    noScorers: "Chưa có dữ liệu cầu thủ nổi bật cho đội này.",
    action: "Hành động",
    outcome: "Cửa",
    stake: "Nên bỏ",
    gross: "Nếu đúng thu về",
    profit: "Lãi nếu đúng",
    price: "Giá",
    model: "Xác suất bot tính",
    market: "Xác suất thị trường",
    risk: "Rủi ro",
    confidence: "Độ tự tin",
    recommendation: "Nhận định",
    token: "Token",
    copy: "Copy token",
    copied: "Đã copy",
    noStrongPick: "Chưa thấy market Polymarket đúng trận đủ tốt; xem kèo đáng tìm ở trên để kiểm tra thủ công.",
    prediction: "Dự đoán nhanh",
    scorePrediction: "Tỉ số dự đoán",
    lean: "Nghiêng về",
    betAngles: "Kèo đáng tìm",
    watchOnly: "Kèo liên quan cần theo dõi",
    emptyTitle: "Chưa có trận phù hợp trong khung giờ này",
    emptyBody: "Hãy thử mở rộng khung giờ hoặc chờ lịch/tỉ số cập nhật.",
    demoMode: "Demo",
    demoNotice: "Đang hiển thị dữ liệu demo vì server không gọi được API live trong môi trường hiện tại.",
    networkHelp: "Hãy chạy app từ PowerShell trên máy bạn hoặc deploy lên host có internet.",
    liveWarning: "Tỉ số và odds có thể trễ vài giây. Luôn kiểm tra lại trên Polymarket trước khi dùng tiền thật.",
  },
  en: {
    scan: "Update live picks",
    scanning: "Scanning live markets",
    ready: "Live",
    error: "Error",
    eyebrow: "Instant-pick mode",
    title: "Find actionable markets for live and upcoming matches.",
    subtitle: "The bot tunes filters internally, sizes stake from bankroll, then labels picks as Enter now, Consider, or Watch.",
    liveData: "Data status",
    setup: "Quick setup",
    compact: "Hide",
    expand: "Show setup",
    bankroll: "Bankroll to allocate",
    riskProfile: "Play style",
    safe: "Lower risk",
    balanced: "Balanced",
    aggressive: "More aggressive",
    windowHours: "Match window",
    refresh: "Auto refresh",
    demoOnError: "Use demo data if network fails",
    hint: "The bot never places trades. Treat these as markets to verify on Polymarket before deciding.",
    instantPicks: "Enter-now picks",
    lastUpdated: "Updated",
    nextRefresh: "Next scan",
    mode: "Mode",
    reviewOnly: "Analysis only",
    kickoff: "Kickoff",
    statusLabel: "Status",
    venue: "Venue",
    research: "Quick research",
    recentForm: "Recent form",
    scorerCandidates: "Likely scorers",
    noScorers: "No scorer data for this team yet.",
    action: "Action",
    outcome: "Outcome",
    stake: "Stake",
    gross: "Gross if right",
    profit: "Profit if right",
    price: "Price",
    model: "Bot probability",
    market: "Market probability",
    risk: "Risk",
    confidence: "Confidence",
    recommendation: "Read",
    token: "Token",
    copy: "Copy token",
    copied: "Copied",
    noStrongPick: "No direct Polymarket match market is strong enough yet; check the angles above manually.",
    prediction: "Quick prediction",
    scorePrediction: "Projected score",
    lean: "Lean",
    betAngles: "Angles to check",
    watchOnly: "Related markets to watch",
    emptyTitle: "No matching games in this window",
    emptyBody: "Try a wider match window or wait for schedule/score updates.",
    demoMode: "Demo",
    demoNotice: "Showing demo data because this environment cannot reach live APIs.",
    networkHelp: "Run the app from your own PowerShell or deploy it to an internet-enabled host.",
    liveWarning: "Scores and odds can lag by a few seconds. Always verify on Polymarket before using real money.",
  },
};

const fields = {
  bankroll: $("bankroll"),
  riskProfile: $("riskProfile"),
  refreshEvery: $("refreshEvery"),
  windowHours: $("windowHours"),
  demoOnError: $("demoOnError"),
};

let lang = localStorage.getItem("pm_lang") || "vi";
let refreshTimer = null;
let countdownTimer = null;
let nextRefreshAt = null;
let lastData = null;

function t(key) {
  return i18n[lang][key] || i18n.en[key] || key;
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  })[c]);
}

function pct(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return lang === "vi" ? "Chưa đủ dữ liệu" : "Not enough data";
  }
  return `${(Number(value) * 100).toFixed(1)}%`;
}

function money(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "--";
  }
  return `$${Number(value).toFixed(2)}`;
}

function shortTime(date) {
  return date.toLocaleTimeString(lang === "vi" ? "vi-VN" : "en-US", {
    hour: "2-digit",
    minute: "2-digit",
  });
}

function translateAction(label) {
  const normalized = {
    "VÀO NGAY": "VÀO NGAY",
    "VÃ€O NGAY": "VÀO NGAY",
    "CÂN NHẮC": "CÂN NHẮC",
    "CÃ‚N NHáº®C": "CÂN NHẮC",
    "THEO DÕI": "THEO DÕI",
    "THEO DÃ•I": "THEO DÕI",
  }[label] || label || "THEO DÕI";
  if (lang === "vi") return normalized;
  return {
    "VÀO NGAY": "ENTER NOW",
    "CÂN NHẮC": "CONSIDER",
    "THEO DÕI": "WATCH",
  }[normalized] || "WATCH";
}

function translateRisk(label) {
  const normalized = {
    "Thấp": "Thấp",
    "Tháº¥p": "Thấp",
    "Vừa": "Vừa",
    "Vá»«a": "Vừa",
    "Cao": "Cao",
  }[label] || label || "--";
  if (lang === "vi") return normalized;
  return {
    "Thấp": "Low",
    "Vừa": "Medium",
    "Cao": "High",
  }[normalized] || normalized || "--";
}

function actionClass(label) {
  const normalized = translateAction(label);
  if (normalized === "VÀO NGAY" || normalized === "ENTER NOW") return "enter";
  if (normalized === "CÂN NHẮC" || normalized === "CONSIDER") return "consider";
  return "watch";
}

function setLanguage(nextLang) {
  lang = nextLang;
  localStorage.setItem("pm_lang", lang);
  document.documentElement.lang = lang;
  $("langVi").classList.toggle("active", lang === "vi");
  $("langEn").classList.toggle("active", lang === "en");
  document.querySelectorAll("[data-i18n]").forEach((node) => {
    node.textContent = t(node.dataset.i18n);
  });
  document.querySelectorAll("[data-i18n-option]").forEach((node) => {
    node.textContent = t(node.dataset.i18nOption);
  });
  if (lastData) renderLiveBoard(lastData);
  else renderEmpty();
}

function params() {
  const p = new URLSearchParams();
  p.set("bankroll", fields.bankroll.value || "100");
  p.set("risk_profile", fields.riskProfile.value || "balanced");
  p.set("window_hours", fields.windowHours.value || "24");
  p.set("max_per_match", "3");
  p.set("fetch_limit", "260");
  p.set("query", "world cup");
  p.set("no_books", "true");
  return p;
}

function metric(label, value) {
  return `<div class="metric"><span class="label">${escapeHtml(label)}</span><b>${escapeHtml(value)}</b></div>`;
}

function renderEmpty() {
  $("pickCount").textContent = "0";
  $("results").innerHTML = `
    <div class="emptyState">
      <strong>${escapeHtml(t("emptyTitle"))}</strong>
      <span>${escapeHtml(t("emptyBody"))}</span>
    </div>
  `;
}

function renderLiveBoard(data) {
  const matches = data.matches || [];
  const totalEnterNow = matches.reduce((sum, match) => {
    return sum + (match.recommended_picks || []).filter((pick) => pick.action_label === "VÀO NGAY").length;
  }, 0);
  $("pickCount").textContent = totalEnterNow;
  if (!matches.length) {
    renderEmpty();
    return;
  }
  $("results").innerHTML = `
    <div class="notice">${escapeHtml(t("liveWarning"))}</div>
    ${matches.map(renderMatch).join("")}
  `;
}

function renderMatch(match) {
  const home = match.home || {};
  const away = match.away || {};
  const homeScore = home.score ?? "-";
  const awayScore = away.score ?? "-";
  const scoreText = (homeScore === "-" && awayScore === "-") ? "vs" : `${homeScore} - ${awayScore}`;
  const start = match.start_time ? new Date(match.start_time) : null;
  const kickoff = start ? start.toLocaleString(lang === "vi" ? "vi-VN" : "en-US", {
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  }) : "--";
  const picks = match.recommended_picks || [];
  const watch = match.watch_markets || [];
  return `
    <article class="matchCard">
      <div class="matchHeader">
        <div>
          <div class="matchMeta">${escapeHtml(t("kickoff"))}: ${escapeHtml(kickoff)} · ${escapeHtml(t("statusLabel"))}: ${escapeHtml(match.status_detail || match.status_state || "--")}</div>
          <div class="scoreLine">
            <span>${escapeHtml(home.name || "Home")}</span>
            <strong>${escapeHtml(scoreText)}</strong>
            <span>${escapeHtml(away.name || "Away")}</span>
          </div>
          <div class="matchMeta">${escapeHtml(t("venue"))}: ${escapeHtml(match.venue || "--")} ${match.note ? "· " + escapeHtml(match.note) : ""}</div>
        </div>
        <div class="liveBadge">${escapeHtml(match.status_state === "in" ? "LIVE" : (match.status_state || "PRE").toUpperCase())}</div>
      </div>
      <div class="researchGrid">
        ${renderResearch(match.home_research)}
        ${renderResearch(match.away_research)}
      </div>
      ${renderPrediction(match.prediction)}
      <div class="pickList">
        ${picks.length ? picks.map(renderLivePick).join("") : `<div class="noPicks">${escapeHtml(t("noStrongPick"))}</div>`}
        ${!picks.length && watch.length ? `<div class="watchTitle">${escapeHtml(t("watchOnly"))}</div>${watch.map(renderWatchMarket).join("")}` : ""}
      </div>
    </article>
  `;
}

function renderResearch(item) {
  if (!item) return "";
  const players = (item.key_players || []).map((line) => `<li>${escapeHtml(line)}</li>`).join("");
  const form = (item.form_sequence || []).map(renderFormBadge).join("");
  const scorers = (item.scorer_candidates || []).map(renderScorer).join("");
  return `
    <div class="researchBox">
      <span class="label">${escapeHtml(t("research"))}</span>
      <strong>${escapeHtml(item.team || "--")}${item.strength !== null && item.strength !== undefined ? ` · ${escapeHtml(item.strength)}` : ""}</strong>
      ${form ? `<div class="formBlock"><span>${escapeHtml(t("recentForm"))}</span><div class="formBadges">${form}</div></div>` : ""}
      <div class="scorerBlock">
        <span class="label">${escapeHtml(t("scorerCandidates"))}</span>
        ${scorers ? `<div class="scorerGrid">${scorers}</div>` : `<p class="mutedLine">${escapeHtml(t("noScorers"))}</p>`}
      </div>
      <p>${escapeHtml(item.summary || "")}</p>
      ${players ? `<ul>${players}</ul>` : ""}
    </div>
  `;
}

function renderFormBadge(item) {
  const code = String(item.code || "").toUpperCase();
  const cls = code === "W" ? "win" : code === "L" ? "loss" : "draw";
  const label = lang === "vi" ? (code === "W" ? "Thắng" : code === "L" ? "Thua" : "Hòa") : (code === "W" ? "Win" : code === "L" ? "Loss" : "Draw");
  return `<span class="formBadge ${cls}" title="${escapeHtml(label)}">${escapeHtml(code || "-")}</span>`;
}

function renderScorer(item) {
  return `
    <article class="scorerCard">
      <strong>${escapeHtml(item.player || "--")}</strong>
      <span>${escapeHtml(item.role || "")}</span>
      <p>${escapeHtml(item.tag || "")}</p>
    </article>
  `;
}

function renderPrediction(prediction) {
  if (!prediction) return "";
  const angles = (prediction.bet_angles || []).map(renderBetAngle).join("");
  return `
    <section class="predictionBox">
      <div class="predictionTop">
        <div>
          <span class="label">${escapeHtml(t("prediction"))}</span>
          <strong>${escapeHtml(prediction.lean || "--")}</strong>
        </div>
        <div class="scorePrediction">
          <span>${escapeHtml(t("scorePrediction"))}</span>
          <b>${escapeHtml(prediction.score_prediction || "--")}</b>
        </div>
      </div>
      <div class="predictionMeta">
        ${metric(t("confidence"), `${Number(prediction.confidence_score || 0).toFixed(0)}/100`)}
        ${metric(t("risk"), translateRisk(prediction.risk_level))}
      </div>
      <p>${escapeHtml(prediction.risk_note || "")}</p>
      ${angles ? `<div class="watchTitle">${escapeHtml(t("betAngles"))}</div><div class="angleGrid">${angles}</div>` : ""}
    </section>
  `;
}

function renderBetAngle(angle) {
  return `
    <article class="angleCard">
      <strong>${escapeHtml(angle.label || "--")}</strong>
      <span>${escapeHtml(translateRisk(angle.risk_level))} · ${Number(angle.confidence_score || 0).toFixed(0)}/100</span>
      <p>${escapeHtml(angle.rationale || "")}</p>
    </article>
  `;
}

function renderLivePick(pick) {
  const token = escapeHtml(pick.token_id);
  const pickClass = actionClass(pick.action_label);
  const edgeText = pick.estimated_edge === null || pick.estimated_edge === undefined ? "SOI NHỎ" : `+${pct(pick.estimated_edge)}`;
  return `
    <article class="pick livePick ${pickClass}">
      <div class="pickTop">
        <div>
          <span class="actionPill">${escapeHtml(translateAction(pick.action_label))}</span>
          <div class="market">${escapeHtml(pick.market)}</div>
          <div class="outcome">${escapeHtml(t("outcome"))}: ${escapeHtml(pick.outcome)}</div>
        </div>
        <div class="edgeBadge">${escapeHtml(edgeText)}</div>
      </div>
      <div class="metrics">
        ${metric(t("stake"), money(pick.suggested_stake))}
        ${metric(t("gross"), money(pick.gross_payout_if_win))}
        ${metric(t("profit"), money(pick.profit_if_win))}
        ${metric(t("model"), pct(pick.model_probability))}
        ${metric(t("risk"), `${escapeHtml(translateRisk(pick.risk_level))} · ${Number(pick.risk_score).toFixed(0)}/100`)}
        ${metric(t("confidence"), `${Number(pick.confidence_score).toFixed(0)}/100`)}
      </div>
      <div class="analysis"><span class="label">${escapeHtml(t("recommendation"))}</span>${escapeHtml(pick.analysis || "")}</div>
      <div class="metaRow">
        <div class="token">${escapeHtml(t("token"))}: ${token}</div>
        <button class="copyBtn" type="button" data-token="${token}">${escapeHtml(t("copy"))}</button>
      </div>
    </article>
  `;
}

function renderWatchMarket(item) {
  const token = escapeHtml(item.token_id);
  return `
    <article class="watchMarket">
      <div>
        <strong>${escapeHtml(item.market)}</strong>
        <p>${escapeHtml(t("outcome"))}: ${escapeHtml(item.outcome)} · ${escapeHtml(t("price"))}: ${Number(item.price).toFixed(4)}</p>
        <p>${escapeHtml(item.reason || "")}</p>
      </div>
      <button class="copyBtn" type="button" data-token="${token}">${escapeHtml(t("copy"))}</button>
    </article>
  `;
}

function demoPicks() {
  return {
    matches: [{
      start_time: new Date(Date.now() + 20 * 60 * 1000).toISOString(),
      status_state: "pre",
      status_detail: "Sắp diễn ra",
      venue: "Demo Stadium",
      note: "World Cup Group Stage",
      home: { name: "Norway", score: "-" },
      away: { name: "Senegal", score: "-" },
      home_research: {
        team: "Norway",
        strength: 49.2,
        summary: "Phong độ tấn công tốt, có tiền đạo chủ lực, nhưng cần kiểm tra đội hình ra sân trước khi vào kèo bàn thắng.",
        key_players: ["Haaland: available, impact 5"],
        form_sequence: [{ code: "W" }, { code: "W" }, { code: "D" }, { code: "L" }, { code: "W" }],
        scorer_candidates: [
          { player: "Erling Haaland", role: "ST", tag: "Kèo ghi bàn chính, nguy hiểm trong vòng cấm." },
          { player: "Martin Ødegaard", role: "AM", tag: "Sút xa, chọc khe, đá phạt." },
        ],
      },
      away_research: {
        team: "Senegal",
        strength: 42.1,
        summary: "Thể lực và tranh chấp tốt, nhưng có thể chịu áp lực nếu bị dẫn trước.",
        key_players: [],
        form_sequence: [{ code: "W" }, { code: "D" }, { code: "W" }, { code: "L" }, { code: "D" }],
        scorer_candidates: [
          { player: "Sadio Mané", role: "FW", tag: "Chạy sau lưng hàng thủ, penalty nếu được giao." },
          { player: "Nicolas Jackson", role: "ST", tag: "Dứt điểm nhanh, pressing cao." },
        ],
      },
      prediction: {
        score_prediction: "2-1",
        lean: "Nghiêng Norway",
        confidence_score: 61,
        risk_level: "Vừa",
        risk_note: "Demo cách bot trình bày nhận định nhanh. Khi chạy live, bot sẽ dùng scoreboard và market thật.",
        bet_angles: [{
          label: "Tổng bàn thắng trên 1.5",
          risk_level: "Vừa",
          confidence_score: 66,
          rationale: "Hai đội có khả năng tạo bàn, nên đây là kèo cần kiểm tra đầu tiên nếu odds còn hợp lý.",
        }, {
          label: "Norway thắng hoặc hòa",
          risk_level: "Vừa",
          confidence_score: 63,
          rationale: "Norway đang nhỉnh hơn trên hồ sơ tấn công, nhưng vẫn nên giữ stake nhỏ.",
        }],
      },
      recommended_picks: [{
        action_label: "CÂN NHẮC",
        risk_level: "Vừa",
        risk_score: 52,
        confidence_score: 61,
        market: "Norway over 2.5 goals",
        outcome: "Yes",
        token_id: "DEMO-NORWAY-OVER-25",
        suggested_stake: 2.5,
        gross_payout_if_win: 7.14,
        profit_if_win: 4.64,
        price: 0.35,
        model_probability: 0.45,
        market_probability: 0.35,
        estimated_edge: 0.10,
        analysis: "Bot thấy cửa này có upside tốt nhưng vẫn rủi ro vì đây là kèo bàn thắng. Với vốn $100, stake demo khoảng $2.50 để giữ rủi ro vừa phải. Đây là dữ liệu demo, cần kiểm tra lại odds live.",
      }],
      watch_markets: [],
    }],
  };
}

function isNetworkError(message) {
  return /network error|unreachable network|WinError 10051|urlopen error/i.test(message);
}

function scheduleRefresh() {
  clearTimeout(refreshTimer);
  clearInterval(countdownTimer);
  const seconds = Number(fields.refreshEvery.value);
  if (!seconds) {
    nextRefreshAt = null;
    $("nextRefresh").textContent = "--";
    return;
  }
  nextRefreshAt = Date.now() + seconds * 1000;
  refreshTimer = setTimeout(scan, seconds * 1000);
  countdownTimer = setInterval(updateCountdown, 1000);
  updateCountdown();
}

function updateCountdown() {
  if (!nextRefreshAt) return;
  const seconds = Math.max(0, Math.ceil((nextRefreshAt - Date.now()) / 1000));
  const min = Math.floor(seconds / 60);
  const sec = String(seconds % 60).padStart(2, "0");
  $("nextRefresh").textContent = `${min}:${sec}`;
}

async function scan() {
  const btn = $("scanBtn");
  const error = $("error");
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 45000);
  error.hidden = true;
  btn.disabled = true;
  $("status").textContent = t("scanning");
  try {
    const res = await fetch(`/api/live-board?${params().toString()}`, {
      signal: controller.signal,
    });
    const data = await res.json();
    if (!res.ok || data.error) {
      throw new Error(data.error || `HTTP ${res.status}`);
    }
    lastData = data;
    renderLiveBoard(data);
    $("status").textContent = t("ready");
    $("lastUpdated").textContent = shortTime(new Date());
  } catch (err) {
    if (fields.demoOnError.checked && isNetworkError(err.message || "")) {
      lastData = { ...demoPicks(), demo: true };
      renderLiveBoard(lastData);
      $("status").textContent = t("demoMode");
      $("lastUpdated").textContent = shortTime(new Date());
      error.hidden = false;
      error.textContent = `${t("demoNotice")} ${t("networkHelp")}`;
      return;
    }
    $("status").textContent = t("error");
    error.hidden = false;
    error.textContent = err.name === "AbortError" ? "Request timed out. Try a smaller match window." : `${err.message} ${isNetworkError(err.message || "") ? t("networkHelp") : ""}`;
  } finally {
    clearTimeout(timeout);
    btn.disabled = false;
    scheduleRefresh();
  }
}

function toggleCompact() {
  const shell = document.querySelector(".shell");
  shell.classList.toggle("compact");
  $("compactBtn").textContent = shell.classList.contains("compact") ? t("expand") : t("compact");
}

fields.refreshEvery.addEventListener("change", scheduleRefresh);
fields.riskProfile.addEventListener("change", scan);
fields.windowHours.addEventListener("change", scan);
$("scanBtn").addEventListener("click", scan);
$("langVi").addEventListener("click", () => setLanguage("vi"));
$("langEn").addEventListener("click", () => setLanguage("en"));
$("compactBtn").addEventListener("click", toggleCompact);
$("results").addEventListener("click", async (event) => {
  const btn = event.target.closest(".copyBtn");
  if (!btn) return;
  await navigator.clipboard.writeText(btn.dataset.token);
  btn.textContent = t("copied");
  setTimeout(() => {
    btn.textContent = t("copy");
  }, 1200);
});

setLanguage(lang);
scan();
