# GitHub / Deploy Guide

## Vietnamese

Day la web app co backend Python. Neu chi upload len GitHub Pages, trang static co the mo duoc nhung scanner Python se khong chay. De dung moi luc moi noi, deploy folder nay len mot host co Python server nhu Render, Railway, Fly.io, VPS, hoac GitHub Codespaces.

### Chay local

```powershell
cd "polymarket_guarded_bot"
python polymarket_guarded_bot.py app
```

Mo:

```text
http://127.0.0.1:8765
```

### Deploy len Render

1. Tao GitHub repo moi.
2. Upload toan bo folder `polymarket_guarded_bot`.
3. Vao Render, tao `Web Service` tu repo do.
4. Build command: de trong hoac dung `pip install -r requirements.txt`.
5. Start command:

```bash
python polymarket_guarded_bot.py app --host 0.0.0.0
```

Render se tu gan bien moi truong `PORT`; app da doc bien nay.

### Cap nhat research

Sua cac file:

- `world_cup_team_research.csv`
- `world_cup_player_notes.csv`
- `world_cup_team_aliases.csv`

Commit va push len GitHub, host se deploy lai theo cau hinh cua ban.

## English

This is a Python-backed web app. GitHub Pages can host static files, but it cannot run the Python scanner. For always-available use, deploy this folder to a Python-capable host such as Render, Railway, Fly.io, a VPS, or GitHub Codespaces.

### Local run

```bash
cd polymarket_guarded_bot
python polymarket_guarded_bot.py app
```

Open:

```text
http://127.0.0.1:8765
```

### Render deploy

1. Create a GitHub repo.
2. Upload this `polymarket_guarded_bot` folder.
3. In Render, create a `Web Service` from that repo.
4. Build command: blank, or `pip install -r requirements.txt`.
5. Start command:

```bash
python polymarket_guarded_bot.py app --host 0.0.0.0
```

Render provides `PORT`; the app reads it automatically.
