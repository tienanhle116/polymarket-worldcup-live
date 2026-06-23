#!/usr/bin/env python3
"""
Guarded Polymarket analyst and paper-trading bot.

This program reads public market/orderbook data and tracks simulated positions.
It intentionally does not sign or submit real-money orders.
"""

from __future__ import annotations

import argparse
import csv
import mimetypes
import json
import math
import os
import re
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urlparse
from urllib.request import Request, urlopen


DEFAULTS = {
    "gamma_host": "https://gamma-api.polymarket.com",
    "clob_host": "https://clob.polymarket.com",
    "default_limit": 25,
    "min_liquidity": 1000.0,
    "max_spread": 0.08,
    "take_profit": 0.50,
    "stop_loss": 0.50,
    "paper_state_file": "paper_positions.json",
    "team_research_file": "world_cup_team_research.csv",
    "player_research_file": "world_cup_player_notes.csv",
    "team_alias_file": "world_cup_team_aliases.csv",
    "web_host": "127.0.0.1",
    "web_port": 8765,
    "scoreboard_host": "https://site.api.espn.com/apis/site/v2/sports/soccer/fifa.world/scoreboard",
}

SCORER_SEEDS = {
    "algeria": [
        {"player": "Riyad Mahrez", "role": "RW / set pieces", "tag": "sút phạt, penalty, kiến tạo"},
        {"player": "Amine Gouiri", "role": "FW", "tag": "di chuyển trong vòng cấm"},
        {"player": "Mohamed Amoura", "role": "FW", "tag": "tốc độ, chạy sau lưng hàng thủ"},
    ],
    "jordan": [
        {"player": "Musa Al-Taamari", "role": "RW", "tag": "đột phá, sút xa"},
        {"player": "Ali Olwan", "role": "FW", "tag": "điểm chạm trong vòng cấm"},
        {"player": "Yazan Al-Naimat", "role": "FW", "tag": "sát thủ vòng cấm nếu đủ thể trạng"},
    ],
    "norway": [
        {"player": "Erling Haaland", "role": "ST", "tag": "kèo ghi bàn chính"},
        {"player": "Alexander Sørloth", "role": "FW", "tag": "không chiến, bóng hai"},
        {"player": "Martin Ødegaard", "role": "AM", "tag": "sút xa, kiến tạo"},
    ],
    "argentina": [
        {"player": "Lionel Messi", "role": "AM / set pieces", "tag": "penalty, sút phạt, kiến tạo"},
        {"player": "Lautaro Martínez", "role": "ST", "tag": "dứt điểm một chạm"},
        {"player": "Julián Álvarez", "role": "FW", "tag": "pressing, chạy chỗ"},
    ],
    "france": [
        {"player": "Kylian Mbappé", "role": "LW / ST", "tag": "tốc độ, penalty"},
        {"player": "Ousmane Dembélé", "role": "RW", "tag": "1v1, kiến tạo"},
        {"player": "Marcus Thuram", "role": "ST", "tag": "thể hình, bóng bổng"},
    ],
    "brazil": [
        {"player": "Vinícius Júnior", "role": "LW", "tag": "1v1, phản công"},
        {"player": "Rodrygo", "role": "FW", "tag": "sút xa, di chuyển thông minh"},
        {"player": "Endrick", "role": "ST", "tag": "vào sân tạo đột biến"},
    ],
}


@dataclass
class PaperPosition:
    token_id: str
    title: str
    outcome: str
    entry_price: float
    size: float
    opened_at: str

    @property
    def cost(self) -> float:
        return self.entry_price * self.size


@dataclass
class TeamResearch:
    team: str
    outright_probability: float | None = None
    fifa_rank: float = 80.0
    elo: float = 1500.0
    form_points_5: float = 7.0
    goals_for_5: float = 6.0
    goals_against_5: float = 6.0
    injury_penalty: float = 0.0
    rest_days: float = 4.0
    travel_penalty: float = 0.0
    notes: str = ""


def load_config(path: str | None) -> dict[str, Any]:
    config = dict(DEFAULTS)
    if path:
        with open(path, "r", encoding="utf-8") as f:
            config.update(json.load(f))
    return config


def config_path(config: dict[str, Any], key: str, override: str | None = None) -> str:
    configured = override or config[key]
    if os.path.isabs(configured):
        return configured
    return os.path.join(os.getcwd(), configured)


def http_json(url: str, method: str = "GET", body: Any | None = None) -> Any:
    data = None
    headers = {"User-Agent": "polymarket-guarded-bot/0.1"}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = Request(url, data=data, method=method, headers=headers)
    try:
        with urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except HTTPError as e:
        detail = e.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {e.code} for {url}: {detail}") from e
    except URLError as e:
        raise RuntimeError(f"Network error for {url}: {e}") from e


def as_float(value: Any, default: float = 0.0) -> float:
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def clean_name(value: str) -> str:
    value = value.lower().strip()
    value = re.sub(r"[^a-z0-9]+", " ", value)
    return re.sub(r"\s+", " ", value).strip()


def maybe_json_list(value: Any) -> list[Any]:
    if isinstance(value, list):
        return value
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, list) else []
        except json.JSONDecodeError:
            return []
    return []


def read_csv_dicts(path: str) -> list[dict[str, str]]:
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return [dict(row) for row in csv.DictReader(f)]


def load_aliases(path: str) -> dict[str, str]:
    aliases: dict[str, str] = {}
    for row in read_csv_dicts(path):
        team = (row.get("team") or "").strip()
        alias = (row.get("alias") or "").strip()
        if team:
            aliases[clean_name(team)] = team
        if team and alias:
            aliases[clean_name(alias)] = team
    return aliases


def load_team_research(path: str) -> dict[str, TeamResearch]:
    teams: dict[str, TeamResearch] = {}
    for row in read_csv_dicts(path):
        team = (row.get("team") or "").strip()
        if not team:
            continue
        teams[team] = TeamResearch(
            team=team,
            outright_probability=as_float(row.get("outright_probability"), None),
            fifa_rank=as_float(row.get("fifa_rank"), 80.0),
            elo=as_float(row.get("elo"), 1500.0),
            form_points_5=as_float(row.get("form_points_5"), 7.0),
            goals_for_5=as_float(row.get("goals_for_5"), 6.0),
            goals_against_5=as_float(row.get("goals_against_5"), 6.0),
            injury_penalty=as_float(row.get("injury_penalty"), 0.0),
            rest_days=as_float(row.get("rest_days"), 4.0),
            travel_penalty=as_float(row.get("travel_penalty"), 0.0),
            notes=row.get("notes") or "",
        )
    return teams


def load_player_notes(path: str) -> dict[str, list[dict[str, str]]]:
    notes: dict[str, list[dict[str, str]]] = {}
    for row in read_csv_dicts(path):
        team = (row.get("team") or "").strip()
        if team:
            notes.setdefault(team, []).append(row)
    return notes


def team_strength(team: TeamResearch, player_notes: list[dict[str, str]] | None = None) -> float:
    player_delta = 0.0
    for note in player_notes or []:
        status = clean_name(note.get("status") or "")
        impact = as_float(note.get("impact"), 0.0)
        if status in {"out", "suspended", "doubtful"}:
            player_delta -= abs(impact)
        elif status in {"fit", "available", "returning"}:
            player_delta += impact
    rank_score = max(0.0, 100.0 - team.fifa_rank) * 0.35
    elo_score = (team.elo - 1500.0) / 25.0
    form_score = (team.form_points_5 - 7.0) * 1.7
    goal_score = (team.goals_for_5 - team.goals_against_5) * 1.2
    rest_score = min(4.0, max(-4.0, team.rest_days - 4.0))
    return rank_score + elo_score + form_score + goal_score + rest_score + player_delta - team.injury_penalty - team.travel_penalty


def form_points(form: str | None) -> float:
    if not form:
        return 0.0
    points = 0.0
    for char in form.upper():
        if char == "W":
            points += 3.0
        elif char == "D":
            points += 1.0
    return points


def record_summaries(records: list[dict[str, Any]] | None) -> list[str]:
    summaries = []
    for record in records or []:
        summary = record.get("summary")
        record_type = record.get("type") or record.get("name")
        if summary:
            summaries.append(f"{record_type}: {summary}" if record_type else summary)
    return summaries


def form_sequence(form: str | None) -> list[dict[str, str]]:
    sequence = []
    labels = {"W": "Thắng", "D": "Hòa", "L": "Thua"}
    for char in (form or "").upper():
        if char in labels:
            sequence.append({"code": char, "label": labels[char]})
    return sequence


def scorer_candidates(team_name: str, notes: list[dict[str, str]], aliases: dict[str, str]) -> list[dict[str, str]]:
    candidates = []
    for note in notes:
        player = (note.get("player") or "").strip()
        if not player or player.lower().startswith("example"):
            continue
        status = (note.get("status") or "unknown").strip()
        impact = note.get("impact") or "0"
        detail = note.get("notes") or f"Tình trạng: {status}, impact {impact}"
        candidates.append({"player": player, "role": status, "tag": detail})
    canonical = canonical_team(team_name, aliases)
    for seed in SCORER_SEEDS.get(clean_name(canonical), []):
        if all(clean_name(seed["player"]) != clean_name(item["player"]) for item in candidates):
            candidates.append(seed)
    return candidates[:4]


def fallback_strength(competitor: dict[str, Any] | None) -> float:
    if not competitor:
        return 0.0
    strength = 0.0
    form = competitor.get("form")
    if form:
        strength += (form_points(form) - 5.0) * 1.8
    summaries = record_summaries(competitor.get("records"))
    if summaries:
        numbers = [as_float(part, 0.0) for part in re.findall(r"\d+", summaries[0])]
        if len(numbers) >= 2:
            strength += (numbers[0] - numbers[1]) * 1.2
    try:
        if competitor.get("winner"):
            strength += 1.5
    except AttributeError:
        pass
    return round(strength, 2)


def clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def implied_prob(price: float | None) -> float | None:
    if price is None or price <= 0.0 or price >= 1.0:
        return price
    return price


def infer_team(outcome: str, text: str, aliases: dict[str, str]) -> str | None:
    outcome_clean = clean_name(outcome)
    if outcome_clean in aliases:
        return aliases[outcome_clean]
    text_clean = clean_name(f"{outcome} {text}")
    matches = sorted(
        (alias for alias in aliases if re.search(rf"\b{re.escape(alias)}\b", text_clean)),
        key=len,
        reverse=True,
    )
    return aliases[matches[0]] if matches else None


def infer_market_team(text: str, aliases: dict[str, str]) -> str | None:
    text_clean = clean_name(text)
    matches = sorted(
        (alias for alias in aliases if re.search(rf"\b{re.escape(alias)}\b", text_clean)),
        key=len,
        reverse=True,
    )
    return aliases[matches[0]] if matches else None


def add_world_cup_research(
    rows: list[dict[str, Any]],
    team_research: dict[str, TeamResearch],
    player_notes: dict[str, list[dict[str, str]]],
    aliases: dict[str, str],
) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = {}
    for row in rows:
        grouped.setdefault(f"{row['event']}|{row['market']}", []).append(row)

    enriched: list[dict[str, Any]] = []
    for group_rows in grouped.values():
        strengths: dict[str, float] = {}
        row_team: dict[int, str] = {}
        row_model_prob: dict[int, float] = {}
        binary_outcomes = {clean_name(row["outcome"]) for row in group_rows}
        binary_team = None
        if binary_outcomes <= {"yes", "no"}:
            binary_team = infer_market_team(f"{group_rows[0]['event']} {group_rows[0]['market']}", aliases)
        for idx, row in enumerate(group_rows):
            outcome_clean = clean_name(row["outcome"])
            if binary_team and outcome_clean == "yes":
                team = binary_team
            elif binary_team and outcome_clean == "no":
                team = f"NOT {binary_team}"
            else:
                team = infer_team(row["outcome"], f"{row['event']} {row['market']}", aliases)
            if team:
                row_team[idx] = team
            if binary_team and binary_team in team_research:
                outright = team_research[binary_team].outright_probability
                if outright is not None:
                    row_model_prob[idx] = outright if outcome_clean == "yes" else 1.0 - outright
            if team and team in team_research:
                strengths[team] = team_strength(team_research[team], player_notes.get(team))
        exp_total = sum(math.exp(score / 10.0) for score in strengths.values())
        for idx, row in enumerate(group_rows):
            team = row_team.get(idx)
            model_prob = row_model_prob.get(idx)
            if model_prob is None and team and team in strengths and exp_total:
                model_prob = math.exp(strengths[team] / 10.0) / exp_total
            market_prob = implied_prob(row.get("best_buy_price") or row.get("gamma_price"))
            edge = None
            if model_prob is not None and market_prob is not None:
                edge = model_prob - market_prob
            research_notes = ""
            if team and team in team_research:
                research_notes = team_research[team].notes
            enriched.append({
                **row,
                "inferred_team": team,
                "model_probability": round(model_prob, 4) if model_prob is not None else None,
                "market_probability": round(market_prob, 4) if market_prob is not None else None,
                "estimated_edge": round(edge, 4) if edge is not None else None,
                "team_research_notes": research_notes,
            })
    enriched.sort(
        key=lambda x: (
            x.get("estimated_edge") if x.get("estimated_edge") is not None else -999.0,
            x.get("liquidity_score", 0.0),
        ),
        reverse=True,
    )
    return enriched


def fetch_events(config: dict[str, Any], args: argparse.Namespace) -> list[dict[str, Any]]:
    fetch_limit = getattr(args, "fetch_limit", args.limit)
    params: dict[str, Any] = {
        "active": "true",
        "closed": "false",
        "limit": fetch_limit,
        "offset": args.offset,
        "order": "volume_24hr",
        "ascending": "false",
    }
    if args.tag_id:
        params["tag_id"] = args.tag_id
        params["related_tags"] = "true"
    url = f"{config['gamma_host'].rstrip('/')}/events?{urlencode(params)}"
    events = http_json(url)
    if not isinstance(events, list):
        raise RuntimeError(f"Unexpected Gamma response shape: {type(events).__name__}")
    query = (args.query or "").lower().strip()
    if query:
        events = [
            e for e in events
            if query in json.dumps(e, ensure_ascii=False).lower()
        ]
    return events


def fetch_book(config: dict[str, Any], token_id: str) -> dict[str, Any] | None:
    url = f"{config['clob_host'].rstrip('/')}/book?{urlencode({'token_id': token_id})}"
    try:
        book = http_json(url)
        return book if isinstance(book, dict) else None
    except RuntimeError:
        return None


def best_bid_ask(book: dict[str, Any] | None) -> tuple[float | None, float | None, float | None]:
    if not book:
        return None, None, None
    bids = book.get("bids") or []
    asks = book.get("asks") or []
    bid = max((as_float(x.get("price")) for x in bids if isinstance(x, dict)), default=None)
    ask = min((as_float(x.get("price")) for x in asks if isinstance(x, dict)), default=None)
    spread = None if bid is None or ask is None else max(0.0, ask - bid)
    return bid, ask, spread


def liquidity_score(liquidity: float, volume_24h: float, spread: float | None) -> float:
    liq_part = min(50.0, math.log10(max(liquidity, 1.0)) * 12.0)
    vol_part = min(35.0, math.log10(max(volume_24h, 1.0)) * 8.0)
    spread_penalty = 20.0 if spread is None else min(35.0, spread * 300.0)
    return round(max(0.0, liq_part + vol_part - spread_penalty), 2)


def iter_market_outcomes(event: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    title = event.get("title") or event.get("question") or event.get("slug") or "Untitled event"
    for market in event.get("markets") or []:
        outcomes = maybe_json_list(market.get("outcomes"))
        token_ids = maybe_json_list(market.get("clobTokenIds"))
        prices = maybe_json_list(market.get("outcomePrices"))
        for idx, outcome in enumerate(outcomes):
            token_id = str(token_ids[idx]) if idx < len(token_ids) else ""
            rows.append({
                "event": title,
                "market": market.get("question") or title,
                "outcome": str(outcome),
                "token_id": token_id,
                "gamma_price": as_float(prices[idx], None) if idx < len(prices) else None,
                "liquidity": as_float(market.get("liquidity")),
                "volume_24h": as_float(market.get("volume24hr") or market.get("volume_24hr")),
                "end_date": market.get("endDate") or event.get("endDate"),
            })
    return rows


def collect_candidates(config: dict[str, Any], args: argparse.Namespace) -> list[dict[str, Any]]:
    config = load_config(args.config)
    events = fetch_events(config, args)
    candidates: list[dict[str, Any]] = []
    query = (args.query or "").lower().strip()
    candidate_limit = getattr(args, "candidate_limit", args.limit)
    for event in events:
        for row in iter_market_outcomes(event):
            if not row["token_id"]:
                continue
            if query and query not in json.dumps(row, ensure_ascii=False).lower():
                continue
            book = fetch_book(config, row["token_id"]) if not args.no_books else None
            bid, ask, spread = best_bid_ask(book)
            price_for_buy = ask if ask is not None else row["gamma_price"]
            score = liquidity_score(row["liquidity"], row["volume_24h"], spread)
            if row["liquidity"] < args.min_liquidity:
                continue
            if spread is not None and spread > args.max_spread:
                continue
            candidates.append({
                **row,
                "best_sell_price": bid,
                "best_buy_price": price_for_buy,
                "spread": spread,
                "liquidity_score": score,
                "manual_research_needed": True,
            })
            if args.sleep:
                time.sleep(args.sleep)

    candidates.sort(key=lambda x: (x["liquidity_score"], x["volume_24h"]), reverse=True)
    return candidates[: candidate_limit]


def enrich_world_cup_candidates(config: dict[str, Any], args: argparse.Namespace) -> tuple[list[dict[str, Any]], dict[str, str]]:
    if not args.query:
        args.query = "world cup"
    candidates = collect_candidates(config, args)
    team_path = config_path(config, "team_research_file", args.team_research)
    player_path = config_path(config, "player_research_file", args.player_notes)
    alias_path = config_path(config, "team_alias_file", args.team_aliases)
    team_research = load_team_research(team_path)
    player_notes = load_player_notes(player_path)
    aliases = load_aliases(alias_path)
    if not aliases:
        aliases = {clean_name(team): team for team in team_research}
    return add_world_cup_research(candidates, team_research, player_notes, aliases), {
        "teams": team_path,
        "players": player_path,
        "aliases": alias_path,
    }


def parse_iso_date(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        text = str(value).replace("Z", "+00:00")
        return datetime.fromisoformat(text)
    except ValueError:
        return None


def is_match_like_market(row: dict[str, Any]) -> bool:
    text = clean_name(f"{row.get('event', '')} {row.get('market', '')}")
    excluded = {
        "world cup winner", "win the 2026 fifa world cup", "golden boot",
        "top goalscorer", "group winner", "advance from group",
    }
    if any(term in text for term in excluded):
        return False
    return any(term in text for term in {" vs ", " v ", " defeat ", " beat ", "match", "game"})


def estimate_profit(stake: float, price: float | None) -> tuple[float | None, float | None]:
    if price is None or price <= 0.0 or price >= 1.0:
        return None, None
    gross_payout = stake / price
    profit = gross_payout - stake
    return round(gross_payout, 2), round(profit, 2)


def suggested_stake(row: dict[str, Any], bankroll: float, max_stake_pct: float) -> float:
    price = row.get("best_buy_price") or row.get("gamma_price")
    edge = row.get("estimated_edge")
    if price is None or edge is None or price <= 0.0 or price >= 1.0 or edge <= 0.0:
        return 0.0
    # Fractional Kelly-style sizing, capped hard for prediction-market volatility.
    b = (1.0 - price) / price
    q = 1.0 - row["model_probability"]
    kelly = max(0.0, ((b * row["model_probability"]) - q) / b)
    capped_fraction = min(max_stake_pct, kelly * 0.25)
    liquidity_cap = max(0.0, row.get("liquidity", 0.0) * 0.002)
    return round(max(0.0, min(bankroll * capped_fraction, liquidity_cap)), 2)


def pick_score(row: dict[str, Any]) -> float:
    edge = row.get("estimated_edge") or 0.0
    spread = row.get("spread")
    spread_penalty = 0.03 if spread is None else spread
    liquidity_bonus = min(0.04, math.log10(max(row.get("liquidity", 1.0), 1.0)) / 200.0)
    return round(edge + liquidity_bonus - spread_penalty, 5)


def fetch_scoreboard_matches(config: dict[str, Any], window_hours: int) -> list[dict[str, Any]]:
    now = datetime.now(timezone.utc)
    start = now - timedelta(hours=3)
    end = now + timedelta(hours=window_hours)
    dates = {
        (now + timedelta(days=offset)).strftime("%Y%m%d")
        for offset in range(-1, max(2, math.ceil(window_hours / 24) + 1))
    }
    matches: list[dict[str, Any]] = []
    for day in sorted(dates):
        url = f"{config['scoreboard_host']}?{urlencode({'dates': day})}"
        data = http_json(url)
        for event in data.get("events") or []:
            comp = (event.get("competitions") or [{}])[0]
            dt = parse_iso_date(comp.get("date") or event.get("date"))
            if not dt or dt < start or dt > end:
                continue
            status = comp.get("status") or {}
            status_type = status.get("type") or {}
            competitors = comp.get("competitors") or []
            teams = []
            for item in competitors:
                team = item.get("team") or {}
                teams.append({
                    "name": team.get("displayName") or team.get("name") or "",
                    "short": team.get("shortDisplayName") or team.get("abbreviation") or "",
                    "abbreviation": team.get("abbreviation") or "",
                    "homeAway": item.get("homeAway"),
                    "score": item.get("score"),
                    "form": item.get("form"),
                    "records": item.get("records") or [],
                    "logo": team.get("logo"),
                    "winner": item.get("winner"),
                })
            if len(teams) < 2:
                continue
            home = next((x for x in teams if x["homeAway"] == "home"), teams[0])
            away = next((x for x in teams if x["homeAway"] == "away"), teams[1])
            matches.append({
                "id": event.get("id"),
                "name": event.get("name"),
                "short_name": event.get("shortName"),
                "start_time": dt.isoformat(),
                "status_state": status_type.get("state"),
                "status_detail": status_type.get("detail") or status_type.get("shortDetail") or status_type.get("description"),
                "completed": bool(status_type.get("completed")),
                "clock": status.get("displayClock"),
                "venue": (comp.get("venue") or {}).get("fullName"),
                "note": comp.get("altGameNote"),
                "home": home,
                "away": away,
            })
    matches.sort(key=lambda x: x["start_time"])
    return matches


def canonical_team(name: str, aliases: dict[str, str]) -> str:
    key = clean_name(name)
    return aliases.get(key, name)


def market_matches_game(row: dict[str, Any], match: dict[str, Any], aliases: dict[str, str]) -> bool:
    text = clean_name(f"{row.get('event', '')} {row.get('market', '')} {row.get('outcome', '')}")
    teams = [
        clean_name(match["home"]["name"]),
        clean_name(match["away"]["name"]),
        clean_name(canonical_team(match["home"]["name"], aliases)),
        clean_name(canonical_team(match["away"]["name"], aliases)),
    ]
    teams = [team for team in teams if team]
    return any(team in text for team in teams)


def market_mentions_both_teams(row: dict[str, Any], match: dict[str, Any], aliases: dict[str, str]) -> bool:
    text = clean_name(f"{row.get('event', '')} {row.get('market', '')}")
    home_terms = [
        clean_name(match["home"]["name"]),
        clean_name(canonical_team(match["home"]["name"], aliases)),
        clean_name(match["home"].get("short") or ""),
        clean_name(match["home"].get("abbreviation") or ""),
    ]
    away_terms = [
        clean_name(match["away"]["name"]),
        clean_name(canonical_team(match["away"]["name"], aliases)),
        clean_name(match["away"].get("short") or ""),
        clean_name(match["away"].get("abbreviation") or ""),
    ]
    home_terms = [term for term in set(home_terms) if len(term) >= 3]
    away_terms = [term for term in set(away_terms) if len(term) >= 3]
    has_home = any(re.search(rf"\b{re.escape(term)}\b", text) for term in home_terms)
    has_away = any(re.search(rf"\b{re.escape(term)}\b", text) for term in away_terms)
    outright_terms = {"win the 2026 fifa world cup", "winner of the 2026 fifa world cup", "win world cup"}
    is_outright = any(term in text for term in outright_terms)
    return has_home and has_away and not is_outright


def research_snapshot(
    team_name: str,
    team_research: dict[str, TeamResearch],
    player_notes: dict[str, list[dict[str, str]]],
    aliases: dict[str, str],
    competitor: dict[str, Any] | None = None,
) -> dict[str, Any]:
    canonical = canonical_team(team_name, aliases)
    research = team_research.get(canonical)
    notes = player_notes.get(canonical, [])
    form = (competitor or {}).get("form")
    records = record_summaries((competitor or {}).get("records"))
    scorers = scorer_candidates(canonical, notes, aliases)
    live_bits = []
    if form:
        live_bits.append(f"phong độ gần đây {form}")
    if records:
        live_bits.append(f"record {', '.join(records[:2])}")
    if not research:
        live_note = ", ".join(live_bits) if live_bits else "chưa có form/record chi tiết từ scoreboard"
        return {
            "team": canonical,
            "has_research": False,
            "summary": (
                "Chưa có hồ sơ CSV riêng cho đội này, nên bot đang dùng dữ liệu live có sẵn: "
                f"{live_note}. Đây là nhận định tạm thời; nên bổ sung CSV nếu muốn soi sâu cầu thủ, chấn thương và lịch sử đối đầu."
            ),
            "strength": fallback_strength(competitor),
            "key_players": [],
            "form_sequence": form_sequence(form),
            "records": records,
            "scorer_candidates": scorers,
        }
    key_players = []
    for note in notes[:4]:
        player = note.get("player") or "Player"
        status = note.get("status") or "unknown"
        impact = note.get("impact") or "0"
        key_players.append(f"{player}: {status}, impact {impact}")
    summary = (
        f"FIFA rank {research.fifa_rank:g}, ELO {research.elo:g}, "
        f"5 trận gần nhất {research.form_points_5:g} điểm, hiệu số "
        f"{research.goals_for_5:g}-{research.goals_against_5:g}. "
        f"Phạt rủi ro chấn thương/di chuyển: {research.injury_penalty + research.travel_penalty:g}."
    )
    if research.notes:
        summary += f" Ghi chú: {research.notes}"
    if live_bits:
        summary += f" Dữ liệu live: {', '.join(live_bits)}."
    return {
        "team": canonical,
        "has_research": True,
        "summary": summary,
        "strength": round(team_strength(research, notes), 2),
        "key_players": key_players,
        "form_sequence": form_sequence(form),
        "records": records,
        "scorer_candidates": scorers,
    }


def score_int(value: Any) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def predict_match(match: dict[str, Any], home_research: dict[str, Any], away_research: dict[str, Any]) -> dict[str, Any]:
    home_strength = as_float(home_research.get("strength"), 0.0)
    away_strength = as_float(away_research.get("strength"), 0.0)
    diff = home_strength - away_strength
    home_current = score_int((match.get("home") or {}).get("score"))
    away_current = score_int((match.get("away") or {}).get("score"))
    live = match.get("status_state") == "in"

    expected_home = clamp(1.25 + diff / 18.0, 0.25, 3.6)
    expected_away = clamp(1.25 - diff / 18.0, 0.25, 3.6)
    pred_home = max(home_current if live else 0, int(round(expected_home)))
    pred_away = max(away_current if live else 0, int(round(expected_away)))
    if live and home_current + away_current >= pred_home + pred_away:
        if abs(diff) < 7:
            pred_home += 1 if home_current <= away_current else 0
            pred_away += 1 if away_current < home_current else 0
        elif diff > 0:
            pred_home += 1
        else:
            pred_away += 1

    home_name = (match.get("home") or {}).get("name") or "Home"
    away_name = (match.get("away") or {}).get("name") or "Away"
    stronger = home_name if diff >= 0 else away_name
    weaker = away_name if diff >= 0 else home_name
    abs_diff = abs(diff)
    confidence = round(clamp(48.0 + abs_diff * 2.2 + (4.0 if live else 0.0), 45.0, 76.0), 1)
    risk_level = "Thấp" if confidence >= 68 else "Vừa" if confidence >= 56 else "Cao"
    total_goals = pred_home + pred_away
    both_score = pred_home > 0 and pred_away > 0

    angles: list[dict[str, Any]] = []
    if total_goals >= 3:
        angles.append({
            "label": "Tổng bàn thắng trên 2.5",
            "risk_level": "Cao" if confidence < 60 else "Vừa",
            "confidence_score": round(clamp(confidence - 4.0, 42.0, 72.0), 1),
            "rationale": "Dự đoán trận có nhịp ghi bàn cao hơn trung bình. Chỉ nên vào nếu odds vẫn đủ đẹp, không mua quá đắt.",
        })
    angles.append({
        "label": "Tổng bàn thắng trên 1.5",
        "risk_level": "Vừa" if total_goals >= 2 else "Cao",
        "confidence_score": round(clamp(confidence + (6.0 if total_goals >= 2 else -5.0), 42.0, 78.0), 1),
        "rationale": "Kèo bàn thắng cơ bản hơn, phù hợp để kiểm tra đầu tiên khi hai đội có khả năng tạo cơ hội.",
    })
    if abs_diff >= 6:
        angles.append({
            "label": f"{stronger} thắng hoặc hòa",
            "risk_level": "Vừa" if abs_diff < 12 else "Thấp",
            "confidence_score": round(clamp(confidence + 5.0, 50.0, 80.0), 1),
            "rationale": f"{stronger} đang có điểm nền tốt hơn {weaker}; đây là hướng ít gắt hơn so với kèo thắng thẳng.",
        })
    if abs_diff >= 12:
        angles.append({
            "label": f"{stronger} thắng",
            "risk_level": "Vừa",
            "confidence_score": round(clamp(confidence - 2.0, 45.0, 74.0), 1),
            "rationale": "Chỉ cân nhắc nếu đội hình ra sân ổn và odds không bị thị trường đẩy xuống quá thấp.",
        })
    if both_score:
        angles.append({
            "label": "Hai đội cùng ghi bàn",
            "risk_level": "Cao" if confidence < 62 else "Vừa",
            "confidence_score": round(clamp(confidence - 6.0, 40.0, 70.0), 1),
            "rationale": "Dự đoán tỉ số có bàn cho cả hai bên, nhưng kèo này nhạy với đội hình và thế trận live.",
        })

    lean = f"Nghiêng {stronger}" if abs_diff >= 6 else "Khá cân bằng"
    return {
        "score_prediction": f"{pred_home}-{pred_away}",
        "lean": lean,
        "confidence_score": confidence,
        "risk_level": risk_level,
        "risk_note": "Dự đoán dựa trên dữ liệu đang có trong app; nếu thiếu CSV cầu thủ thì độ chắc chắn sẽ thấp hơn.",
        "bet_angles": angles[:4],
    }


def fallback_live_picks(
    watch_markets: list[dict[str, Any]],
    prediction: dict[str, Any],
    bankroll: float,
    max_count: int,
) -> list[dict[str, Any]]:
    picks = []
    stake = round(clamp(bankroll * 0.0125, 1.0, 2.5), 2)
    angle_text = " | ".join(angle["label"] for angle in prediction.get("bet_angles") or [])
    for item in watch_markets:
        price = item.get("price")
        if price is None or price <= 0.05 or price >= 0.95:
            continue
        gross, profit = estimate_profit(stake, price)
        if gross is None or profit is None:
            continue
        picks.append({
            "market": item.get("market"),
            "outcome": item.get("outcome"),
            "token_id": item.get("token_id"),
            "price": price,
            "model_probability": None,
            "market_probability": price,
            "estimated_edge": None,
            "suggested_stake": stake,
            "gross_payout_if_win": gross,
            "profit_if_win": profit,
            "spread": item.get("spread"),
            "liquidity": item.get("liquidity"),
            "action_label": "CÂN NHẮC",
            "confidence_score": max(48.0, as_float(prediction.get("confidence_score"), 50.0) - 8.0),
            "risk_score": 68.0,
            "risk_level": "Cao",
            "profit_pct_if_win": round(profit / stake, 4) if stake else 0.0,
            "analysis": (
                "Market này liên quan trực tiếp trận và có thể kiểm tra để vào nhỏ ngay, nhưng bot chưa đủ dữ liệu để nói là có lợi thế rõ. "
                f"Các hướng đáng soi trước: {angle_text or 'kèo bàn thắng và kèo đội không thua'}. Với vốn hiện tại, chỉ nên thử stake nhỏ."
            ),
        })
        if len(picks) >= max_count:
            break
    return picks


def explain_pick(pick: dict[str, Any], match: dict[str, Any], home_research: dict[str, Any], away_research: dict[str, Any]) -> str:
    edge = pick.get("estimated_edge")
    price = pick.get("price")
    parts = []
    if edge is not None:
        parts.append(f"Model đang cao hơn thị trường khoảng {edge * 100:.1f} điểm phần trăm. ")
    if price is not None:
        parts.append(f"Giá vào hiện tại khoảng {price:.3f}. ")
    if match.get("status_state") == "in":
        parts.append(f"Trận đang live ({match.get('clock') or match.get('status_detail')}); ưu tiên kiểm tra lại tỉ số và momentum trước khi vào lệnh. ")
    elif match.get("status_state") == "pre":
        parts.append("Trận chưa bắt đầu; phù hợp để chuẩn bị kèo trước giờ bóng lăn. ")
    stronger = None
    if home_research.get("strength") is not None and away_research.get("strength") is not None:
        stronger = home_research if home_research["strength"] >= away_research["strength"] else away_research
    if stronger:
        parts.append(f"Theo CSV research, {stronger['team']} đang có điểm nền tốt hơn. ")
    parts.append("Đây là tín hiệu để bạn kiểm tra ngay, không phải lệnh tự động.")
    return "".join(parts)


def risk_profile_settings(profile: str) -> dict[str, float]:
    if profile == "aggressive":
        return {
            "min_edge": 0.015,
            "max_stake_pct": 0.045,
            "min_stake": 1.0,
            "max_spread": 0.12,
            "min_liquidity": 250.0,
        }
    if profile == "safe":
        return {
            "min_edge": 0.04,
            "max_stake_pct": 0.015,
            "min_stake": 1.0,
            "max_spread": 0.05,
            "min_liquidity": 1500.0,
        }
    return {
        "min_edge": 0.025,
        "max_stake_pct": 0.025,
        "min_stake": 1.0,
        "max_spread": 0.08,
        "min_liquidity": 750.0,
    }


def decorate_pick_risk(pick: dict[str, Any], match: dict[str, Any]) -> dict[str, Any]:
    edge = pick.get("estimated_edge") or 0.0
    model_probability = pick.get("model_probability") or 0.0
    price = pick.get("price") or 0.0
    profit = pick.get("profit_if_win") or 0.0
    stake = pick.get("suggested_stake") or 0.0
    profit_pct = profit / stake if stake else 0.0
    spread = pick.get("spread")
    spread_penalty = 0.03 if spread is None else spread
    live_bonus = 0.04 if match.get("status_state") == "in" else 0.0
    confidence_score = max(0.0, min(100.0, (model_probability * 65.0) + (edge * 260.0) - (spread_penalty * 160.0)))
    risk_score = max(0.0, min(100.0, 100.0 - confidence_score + (price < 0.18) * 10.0 + (profit_pct > 2.0) * 8.0 - live_bonus * 100.0))
    if edge >= 0.055 and confidence_score >= 42 and risk_score <= 62:
        action = "VÀO NGAY"
    elif edge >= 0.025 and risk_score <= 78:
        action = "CÂN NHẮC"
    else:
        action = "THEO DÕI"
    pick["action_label"] = action
    pick["confidence_score"] = round(confidence_score, 1)
    pick["risk_score"] = round(risk_score, 1)
    pick["risk_level"] = "Thấp" if risk_score < 38 else "Vừa" if risk_score < 65 else "Cao"
    pick["profit_pct_if_win"] = round(profit_pct, 4)
    return pick


def build_live_board_output(args: argparse.Namespace) -> dict[str, Any]:
    config = load_config(args.config)
    profile_settings = risk_profile_settings(getattr(args, "risk_profile", "balanced"))
    args.min_edge = profile_settings["min_edge"]
    args.max_stake_pct = profile_settings["max_stake_pct"]
    args.min_stake = profile_settings["min_stake"]
    args.max_spread = profile_settings["max_spread"]
    args.min_liquidity = profile_settings["min_liquidity"]
    args.match_only = True
    args.no_books = True
    team_path = config_path(config, "team_research_file", args.team_research)
    player_path = config_path(config, "player_research_file", args.player_notes)
    alias_path = config_path(config, "team_alias_file", args.team_aliases)
    team_research = load_team_research(team_path)
    player_notes = load_player_notes(player_path)
    aliases = load_aliases(alias_path)
    if not aliases:
        aliases = {clean_name(team): team for team in team_research}

    matches = fetch_scoreboard_matches(config, args.window_hours)
    args.query = args.query or "world cup"
    args.candidate_limit = args.fetch_limit
    args.no_books = args.no_books
    enriched, research_files = enrich_world_cup_candidates(config, args)

    board = []
    for match in matches:
        home_research = research_snapshot(match["home"]["name"], team_research, player_notes, aliases, match.get("home"))
        away_research = research_snapshot(match["away"]["name"], team_research, player_notes, aliases, match.get("away"))
        prediction = predict_match(match, home_research, away_research)
        picks = []
        watch_markets = []
        for row in enriched:
            if not market_matches_game(row, match, aliases):
                continue
            if not market_mentions_both_teams(row, match, aliases):
                continue
            price = row.get("best_buy_price") or row.get("gamma_price")
            edge = row.get("estimated_edge")
            model_probability = row.get("model_probability")
            market_probability = row.get("market_probability")
            if price is not None:
                watch_markets.append({
                    "market": row["market"],
                    "outcome": row["outcome"],
                    "token_id": row["token_id"],
                    "price": price,
                    "liquidity": row.get("liquidity"),
                    "spread": row.get("spread"),
                    "reason": "Kèo liên quan trận này, nhưng model chưa đủ edge/dữ liệu để xếp vào khuyến nghị.",
                })
            if price is None or edge is None or model_probability is None or market_probability is None:
                continue
            if edge < args.min_edge:
                continue
            stake = suggested_stake(row, args.bankroll, args.max_stake_pct)
            if stake < args.min_stake:
                continue
            gross, profit = estimate_profit(stake, price)
            if gross is None or profit is None:
                continue
            pick = {
                "market": row["market"],
                "outcome": row["outcome"],
                "token_id": row["token_id"],
                "price": price,
                "model_probability": model_probability,
                "market_probability": market_probability,
                "estimated_edge": edge,
                "suggested_stake": stake,
                "gross_payout_if_win": gross,
                "profit_if_win": profit,
                "spread": row.get("spread"),
                "liquidity": row.get("liquidity"),
                "analysis": "",
            }
            pick["analysis"] = explain_pick(pick, match, home_research, away_research)
            pick = decorate_pick_risk(pick, match)
            picks.append(pick)
        picks.sort(key=lambda x: (x["action_label"] == "VÀO NGAY", x["confidence_score"], x["estimated_edge"], x["profit_if_win"]), reverse=True)
        watch_markets = sorted(watch_markets, key=lambda x: x.get("liquidity") or 0, reverse=True)[: args.max_per_match]
        if not picks and watch_markets:
            picks = fallback_live_picks(watch_markets, prediction, args.bankroll, min(2, args.max_per_match))
        board.append({
            **match,
            "home_research": home_research,
            "away_research": away_research,
            "prediction": prediction,
            "recommended_picks": picks[: args.max_per_match],
            "watch_markets": watch_markets,
        })

    return {
        "mode": "live_world_cup_board",
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "window_hours": args.window_hours,
        "bankroll": args.bankroll,
        "risk_profile": getattr(args, "risk_profile", "balanced"),
        "auto_settings": profile_settings,
        "research_files": research_files,
        "warning": "Review-only. Live scores and odds can lag; verify on Polymarket before placing real money.",
        "matches": board,
    }


def render_daily_picks(picks: list[dict[str, Any]]) -> str:
    if not picks:
        return "No standout picks found with the current filters."
    lines = []
    current_day = None
    for idx, pick in enumerate(picks, start=1):
        day = pick["date"]
        if day != current_day:
            current_day = day
            lines.append(f"\n=== {day} ===")
        lines.append(
            f"{idx}. {pick['market']} | {pick['outcome']}\n"
            f"   price={pick['price']:.4f} model={pick['model_probability']:.2%} "
            f"market={pick['market_probability']:.2%} edge={pick['estimated_edge']:.2%}\n"
            f"   stake~${pick['suggested_stake']:.2f} gross_return_if_win~${pick['gross_payout_if_win']:.2f} "
            f"profit_if_win~${pick['profit_if_win']:.2f}\n"
            f"   liquidity={pick['liquidity']:.2f} spread={pick['spread']} token_id={pick['token_id']}"
        )
    return "\n".join(lines).strip()


def cmd_scan(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    candidates = collect_candidates(config, args)
    print(json.dumps(candidates, indent=2, ensure_ascii=False))
    return 0


def cmd_world_cup_scan(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    enriched, research_files = enrich_world_cup_candidates(config, args)
    print(json.dumps({
        "mode": "world_cup_2026",
        "research_files": research_files,
        "warning": "Analysis-only. Estimated edge depends entirely on your research CSV quality.",
        "candidates": enriched[: args.limit],
    }, indent=2, ensure_ascii=False))
    return 0


def cmd_daily_picks(args: argparse.Namespace) -> int:
    output = build_daily_picks_output(args)
    if args.format == "text":
        print(render_daily_picks(output["picks"]))
    else:
        print(json.dumps(output, indent=2, ensure_ascii=False))
    return 0


def build_daily_picks_output(args: argparse.Namespace) -> dict[str, Any]:
    config = load_config(args.config)
    args.candidate_limit = args.fetch_limit
    enriched, research_files = enrich_world_cup_candidates(config, args)
    picks: list[dict[str, Any]] = []
    for row in enriched:
        if args.match_only and not is_match_like_market(row):
            continue
        price = row.get("best_buy_price") or row.get("gamma_price")
        edge = row.get("estimated_edge")
        model_probability = row.get("model_probability")
        market_probability = row.get("market_probability")
        if price is None or edge is None or model_probability is None or market_probability is None:
            continue
        if edge < args.min_edge:
            continue
        if row.get("liquidity", 0.0) < args.min_liquidity:
            continue
        if row.get("spread") is not None and row["spread"] > args.max_spread:
            continue
        stake = suggested_stake(row, args.bankroll, args.max_stake_pct)
        if stake < args.min_stake:
            continue
        gross, profit = estimate_profit(stake, price)
        if gross is None or profit is None:
            continue
        profit_pct = profit / stake if stake else 0.0
        if profit_pct < args.min_profit_pct:
            continue
        dt = parse_iso_date(row.get("end_date"))
        picks.append({
            "date": dt.date().isoformat() if dt else "unknown-date",
            "sort_time": dt.timestamp() if dt else 9999999999,
            "market": row["market"],
            "outcome": row["outcome"],
            "token_id": row["token_id"],
            "price": price,
            "model_probability": model_probability,
            "market_probability": market_probability,
            "estimated_edge": edge,
            "liquidity": row.get("liquidity", 0.0),
            "spread": row.get("spread"),
            "pick_score": pick_score(row),
            "suggested_stake": stake,
            "gross_payout_if_win": gross,
            "profit_if_win": profit,
            "profit_pct_if_win": round(profit_pct, 4),
            "notes": row.get("team_research_notes", ""),
        })

    picks.sort(key=lambda x: (x["sort_time"], -x["pick_score"], -x["suggested_stake"]))
    daily_counts: dict[str, int] = {}
    selected: list[dict[str, Any]] = []
    for pick in picks:
        day = pick["date"]
        if daily_counts.get(day, 0) >= args.max_per_day:
            continue
        selected.append(pick)
        daily_counts[day] = daily_counts.get(day, 0) + 1
        if len(selected) >= args.limit:
            break

    return {
        "mode": "daily_world_cup_picks",
        "bankroll": args.bankroll,
        "research_files": research_files,
        "filters": {
            "min_edge": args.min_edge,
            "min_liquidity": args.min_liquidity,
            "max_spread": args.max_spread,
            "max_stake_pct": args.max_stake_pct,
            "min_profit_pct": args.min_profit_pct,
            "match_only": args.match_only,
        },
        "warning": "Review-only picks. Stake and returns are estimates; orders may not fill at displayed prices.",
        "picks": selected,
    }


def namespace_from_web_params(config_path_value: str | None, params: dict[str, list[str]]) -> argparse.Namespace:
    def get_str(name: str, default: str | None = None) -> str | None:
        return params.get(name, [default])[0]

    def get_float(name: str, default: float) -> float:
        try:
            return float(params.get(name, [default])[0])
        except (TypeError, ValueError):
            return default

    def get_int(name: str, default: int) -> int:
        try:
            return int(params.get(name, [default])[0])
        except (TypeError, ValueError):
            return default

    def get_bool(name: str, default: bool = False) -> bool:
        value = str(params.get(name, [str(default)])[0]).lower()
        return value in {"1", "true", "yes", "on"}

    return argparse.Namespace(
        config=config_path_value,
        query=get_str("query", "world cup") or "world cup",
        tag_id=get_str("tag_id"),
        bankroll=get_float("bankroll", 100.0),
        limit=get_int("limit", 8),
        fetch_limit=get_int("fetch_limit", 300),
        offset=get_int("offset", 0),
        min_edge=get_float("min_edge", 0.02),
        min_liquidity=get_float("min_liquidity", DEFAULTS["min_liquidity"]),
        max_spread=get_float("max_spread", DEFAULTS["max_spread"]),
        max_stake_pct=get_float("max_stake_pct", 0.02),
        min_stake=get_float("min_stake", 1.0),
        min_profit_pct=get_float("min_profit_pct", 0.25),
        max_per_day=get_int("max_per_day", 3),
        match_only=get_bool("match_only", False),
        no_books=get_bool("no_books", False),
        sleep=get_float("sleep", 0.0),
        team_research=get_str("team_research"),
        player_notes=get_str("player_notes"),
        team_aliases=get_str("team_aliases"),
        format="json",
    )


def live_namespace_from_web_params(config_path_value: str | None, params: dict[str, list[str]]) -> argparse.Namespace:
    ns = namespace_from_web_params(config_path_value, params)
    ns.window_hours = int(params.get("window_hours", [24])[0] or 24)
    ns.max_per_match = int(params.get("max_per_match", [3])[0] or 3)
    ns.limit = int(params.get("fetch_limit", [180])[0] or 180)
    ns.fetch_limit = int(params.get("fetch_limit", [220])[0] or 220)
    ns.risk_profile = params.get("risk_profile", ["balanced"])[0] or "balanced"
    return ns


def cmd_app(args: argparse.Namespace) -> int:
    root_dir = os.path.dirname(os.path.abspath(__file__))
    web_dir = os.path.join(root_dir, "web")
    config = load_config(args.config)
    host = args.host or config["web_host"]
    port = args.port or int(os.environ.get("PORT", config["web_port"]))
    config_path_value = args.config

    class AppHandler(BaseHTTPRequestHandler):
        def log_message(self, fmt: str, *values: Any) -> None:
            print(f"[web] {self.address_string()} {fmt % values}")

        def send_json(self, status: int, payload: dict[str, Any]) -> None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/api/daily-picks":
                try:
                    ns = namespace_from_web_params(config_path_value, parse_qs(parsed.query))
                    self.send_json(200, build_daily_picks_output(ns))
                except Exception as e:
                    self.send_json(500, {"error": str(e)})
                return
            if parsed.path == "/api/live-board":
                try:
                    ns = live_namespace_from_web_params(config_path_value, parse_qs(parsed.query))
                    self.send_json(200, build_live_board_output(ns))
                except Exception as e:
                    self.send_json(500, {"error": str(e)})
                return
            if parsed.path == "/api/status":
                self.send_json(200, {
                    "ok": True,
                    "message": "Polymarket Guarded Bot app is running.",
                    "cwd": os.getcwd(),
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                })
                return

            rel_path = "index.html" if parsed.path in {"/", ""} else parsed.path.lstrip("/")
            safe_path = os.path.abspath(os.path.join(web_dir, rel_path))
            if not safe_path.startswith(os.path.abspath(web_dir)):
                self.send_error(403)
                return
            if not os.path.exists(safe_path) or os.path.isdir(safe_path):
                self.send_error(404)
                return
            mime = mimetypes.guess_type(safe_path)[0] or "application/octet-stream"
            with open(safe_path, "rb") as f:
                data = f.read()
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

    server = ThreadingHTTPServer((host, port), AppHandler)
    print(f"Polymarket Guarded Bot app: http://{host}:{port}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("Stopping app.")
    finally:
        server.server_close()
    return 0


def cmd_init_world_cup_research(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    team_path = config_path(config, "team_research_file", args.team_research)
    player_path = config_path(config, "player_research_file", args.player_notes)
    alias_path = config_path(config, "team_alias_file", args.team_aliases)

    if not os.path.exists(team_path) or args.force:
        with open(team_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([
                "team", "outright_probability", "fifa_rank", "elo", "form_points_5", "goals_for_5",
                "goals_against_5", "injury_penalty", "rest_days",
                "travel_penalty", "notes",
            ])
            writer.writerow(["Argentina", 0.12, 2, 1900, 11, 10, 4, 0, 5, 1, "Replace with current team news."])
            writer.writerow(["France", 0.11, 3, 1885, 10, 9, 4, 0, 4, 1, "Replace with current team news."])
    if not os.path.exists(player_path) or args.force:
        with open(player_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["team", "player", "status", "impact", "source", "notes"])
            writer.writerow(["Argentina", "Example Player", "available", 0, "manual", "Update before each match."])
    if not os.path.exists(alias_path) or args.force:
        with open(alias_path, "w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["team", "alias"])
            writer.writerow(["Argentina", "Argentina"])
            writer.writerow(["France", "France"])
            writer.writerow(["United States", "USA"])
            writer.writerow(["United States", "USMNT"])
            writer.writerow(["South Korea", "Korea Republic"])
            writer.writerow(["Cape Verde", "Cabo Verde"])
    print(json.dumps({
        "created_or_updated": [team_path, player_path, alias_path],
        "next_step": "Fill these CSV files with current World Cup team/player research, then run world-cup-scan.",
    }, indent=2, ensure_ascii=False))
    return 0


def state_path(config: dict[str, Any], override: str | None) -> str:
    if override:
        return override
    configured = config["paper_state_file"]
    if os.path.isabs(configured):
        return configured
    return os.path.join(os.getcwd(), configured)


def read_positions(path: str) -> list[PaperPosition]:
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    return [PaperPosition(**item) for item in raw]


def write_positions(path: str, positions: list[PaperPosition]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump([asdict(p) for p in positions], f, indent=2, ensure_ascii=False)


def cmd_paper_buy(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    path = state_path(config, args.state)
    positions = read_positions(path)
    positions.append(PaperPosition(
        token_id=args.token_id,
        title=args.title,
        outcome=args.outcome,
        entry_price=args.price,
        size=args.size,
        opened_at=datetime.now(timezone.utc).isoformat(),
    ))
    write_positions(path, positions)
    print(f"Saved paper position to {path}")
    return 0


def cmd_monitor(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    path = state_path(config, args.state)
    positions = read_positions(path)
    if not positions:
        print(f"No paper positions found at {path}")
        return 0

    take_profit = args.take_profit if args.take_profit is not None else config["take_profit"]
    stop_loss = args.stop_loss if args.stop_loss is not None else config["stop_loss"]
    report = []
    for pos in positions:
        book = fetch_book(config, pos.token_id)
        bid, ask, spread = best_bid_ask(book)
        mark = bid
        if mark is None:
            report.append({
                **asdict(pos),
                "status": "NO_BID",
                "message": "Khong co bid de uoc tinh cash-out.",
            })
            continue
        pnl_pct = (mark - pos.entry_price) / pos.entry_price if pos.entry_price else 0.0
        action = "HOLD"
        if pnl_pct >= take_profit:
            action = "CONSIDER_TAKE_PROFIT"
        elif pnl_pct <= -stop_loss:
            action = "CONSIDER_STOP_LOSS"
        report.append({
            **asdict(pos),
            "current_sell_price": mark,
            "current_buy_price": ask,
            "spread": spread,
            "cost": round(pos.cost, 4),
            "cashout_value_estimate": round(mark * pos.size, 4),
            "pnl_pct": round(pnl_pct, 4),
            "action": action,
        })
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Guarded Polymarket scanner and paper-trading bot.")
    parser.add_argument("--config", help="Path to config JSON.")
    sub = parser.add_subparsers(dest="command", required=True)

    scan = sub.add_parser("scan", help="Scan active markets and rank liquid/tight-spread outcomes.")
    scan.add_argument("--query", help="Text filter, e.g. nba, lakers, champions league.")
    scan.add_argument("--tag-id", help="Gamma tag ID for a sport/category.")
    scan.add_argument("--limit", type=int, default=DEFAULTS["default_limit"])
    scan.add_argument("--fetch-limit", type=int, help="Markets to fetch before local filtering. Defaults to --limit.")
    scan.add_argument("--offset", type=int, default=0)
    scan.add_argument("--min-liquidity", type=float, default=DEFAULTS["min_liquidity"])
    scan.add_argument("--max-spread", type=float, default=DEFAULTS["max_spread"])
    scan.add_argument("--no-books", action="store_true", help="Skip CLOB orderbook calls.")
    scan.add_argument("--sleep", type=float, default=0.0, help="Optional pause between orderbook calls.")
    scan.set_defaults(func=cmd_scan)

    wc = sub.add_parser("world-cup-scan", help="Scan World Cup markets and enrich with team/player research CSVs.")
    wc.add_argument("--query", default="world cup", help="Text filter, e.g. world cup, fifa world cup, argentina.")
    wc.add_argument("--tag-id", help="Gamma tag ID for a sport/category.")
    wc.add_argument("--limit", type=int, default=DEFAULTS["default_limit"])
    wc.add_argument("--fetch-limit", type=int, default=100, help="Markets to fetch before local World Cup filtering.")
    wc.add_argument("--offset", type=int, default=0)
    wc.add_argument("--min-liquidity", type=float, default=DEFAULTS["min_liquidity"])
    wc.add_argument("--max-spread", type=float, default=DEFAULTS["max_spread"])
    wc.add_argument("--no-books", action="store_true", help="Skip CLOB orderbook calls.")
    wc.add_argument("--sleep", type=float, default=0.0, help="Optional pause between orderbook calls.")
    wc.add_argument("--team-research", help="CSV with team-level research metrics.")
    wc.add_argument("--player-notes", help="CSV with player status and impact notes.")
    wc.add_argument("--team-aliases", help="CSV mapping market aliases to canonical team names.")
    wc.set_defaults(func=cmd_world_cup_scan)

    daily = sub.add_parser("daily-picks", help="Print a short day-by-day list of standout World Cup review picks.")
    daily.add_argument("--query", default="world cup", help="Text filter, e.g. world cup, argentina, france.")
    daily.add_argument("--tag-id", help="Gamma tag ID for a sport/category.")
    daily.add_argument("--bankroll", type=float, required=True, help="Total bankroll to size review picks against.")
    daily.add_argument("--limit", type=int, default=8, help="Maximum total picks to show.")
    daily.add_argument("--fetch-limit", type=int, default=300, help="Markets to fetch before filtering.")
    daily.add_argument("--offset", type=int, default=0)
    daily.add_argument("--min-edge", type=float, default=0.02, help="Minimum model edge, e.g. 0.02 = 2 percentage points.")
    daily.add_argument("--min-liquidity", type=float, default=DEFAULTS["min_liquidity"])
    daily.add_argument("--max-spread", type=float, default=DEFAULTS["max_spread"])
    daily.add_argument("--max-stake-pct", type=float, default=0.02, help="Hard cap per pick as bankroll fraction.")
    daily.add_argument("--min-stake", type=float, default=1.0, help="Hide picks below this suggested stake.")
    daily.add_argument("--min-profit-pct", type=float, default=0.25, help="Minimum profit/stake if the pick wins.")
    daily.add_argument("--max-per-day", type=int, default=3, help="Maximum picks to show per date.")
    daily.add_argument("--match-only", action="store_true", help="Hide outright/tournament markets and focus on match-like markets.")
    daily.add_argument("--no-books", action="store_true", help="Skip CLOB orderbook calls.")
    daily.add_argument("--sleep", type=float, default=0.0, help="Optional pause between orderbook calls.")
    daily.add_argument("--team-research", help="CSV with team-level research metrics.")
    daily.add_argument("--player-notes", help="CSV with player status and impact notes.")
    daily.add_argument("--team-aliases", help="CSV mapping market aliases to canonical team names.")
    daily.add_argument("--format", choices=["text", "json"], default="text")
    daily.set_defaults(func=cmd_daily_picks)

    app = sub.add_parser("app", help="Run the local web dashboard.")
    app.add_argument("--host", default=None, help="Host to bind. Defaults to config web_host.")
    app.add_argument("--port", type=int, default=None, help="Port to bind. Defaults to config web_port.")
    app.set_defaults(func=cmd_app)

    init_wc = sub.add_parser("init-world-cup-research", help="Create editable CSV templates for World Cup research.")
    init_wc.add_argument("--team-research", help="Output path for team research CSV.")
    init_wc.add_argument("--player-notes", help="Output path for player notes CSV.")
    init_wc.add_argument("--team-aliases", help="Output path for team aliases CSV.")
    init_wc.add_argument("--force", action="store_true", help="Overwrite existing CSV files.")
    init_wc.set_defaults(func=cmd_init_world_cup_research)

    buy = sub.add_parser("paper-buy", help="Record a simulated buy.")
    buy.add_argument("--state", help="Paper state JSON path.")
    buy.add_argument("--token-id", required=True)
    buy.add_argument("--title", required=True)
    buy.add_argument("--outcome", required=True)
    buy.add_argument("--price", type=float, required=True)
    buy.add_argument("--size", type=float, required=True, help="Number of shares.")
    buy.set_defaults(func=cmd_paper_buy)

    mon = sub.add_parser("monitor", help="Monitor paper positions and print cash-out alerts.")
    mon.add_argument("--state", help="Paper state JSON path.")
    mon.add_argument("--take-profit", type=float, help="Profit threshold as decimal, e.g. 0.5.")
    mon.add_argument("--stop-loss", type=float, help="Loss threshold as decimal, e.g. 0.5.")
    mon.set_defaults(func=cmd_monitor)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
