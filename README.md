# Polymarket Guarded Bot

Mot chuong trinh Python nho de quet market Polymarket, danh gia thanh khoan/spread, paper-trade, va canh bao cash-out theo nguong loi/lo. Ban nay khong tu dat lenh that va khong dung private key.

Ly do: dat lenh Polymarket can ky lenh bang private key/API credential. Day la tien that, co rui ro mat von, va Polymarket co gioi han theo khu vuc/phap ly. Hay dung chuong trinh nay nhu bo phan phan tich + paper-trading truoc khi tu quyet dinh.

Nguon tham khao chinh:

- Polymarket Market Data docs: `https://docs.polymarket.com/market-data/fetching-markets`
- Polymarket Trading overview: `https://docs.polymarket.com/trading/overview`
- Polymarket Orderbook docs: `https://docs.polymarket.com/trading/orderbook`

## Chay nhanh

```powershell
python .\polymarket_guarded_bot.py scan --query nba --limit 20
```

Quet theo tag neu ban biet tag ID:

```powershell
python .\polymarket_guarded_bot.py scan --tag-id 100381 --limit 50
```

Paper buy mot outcome:

```powershell
python .\polymarket_guarded_bot.py paper-buy --token-id "TOKEN_ID" --title "Team A vs Team B" --outcome "Team A" --price 0.42 --size 25
```

Monitor vi the paper va canh bao cash-out khi loi >= 50% hoac lo <= -50%:

```powershell
python .\polymarket_guarded_bot.py monitor
```

Neu muon doi nguong:

```powershell
python .\polymarket_guarded_bot.py monitor --take-profit 0.50 --stop-loss 0.50
```

## World Cup 2026 mode

Tao cac file CSV de nhap research:

```powershell
powershell -ExecutionPolicy Bypass -File .\run_with_codex_python.ps1 init-world-cup-research
```

Sau do sua 3 file CSV:

- `world_cup_team_research.csv`: rank, ELO, phong do 5 tran, ban thang, ban thua, chan thuong, ngay nghi, bat loi di chuyen.
- `world_cup_player_notes.csv`: cau thu quan trong, status, impact, nguon tin.
- `world_cup_team_aliases.csv`: alias ten doi trong market Polymarket.

Quet cac keo World Cup:

```powershell
powershell -ExecutionPolicy Bypass -File .\run_with_codex_python.ps1 world-cup-scan --limit 20 --fetch-limit 200
```

Quet mot doi/tran cu the:

```powershell
powershell -ExecutionPolicy Bypass -File .\run_with_codex_python.ps1 world-cup-scan --query argentina --limit 10
```

## Cach dung toi gian: daily picks

Sau khi cap nhat CSV research, chay mot lenh nay de bot tu loc keo noi bat theo ngay:

```powershell
powershell -ExecutionPolicy Bypass -File .\run_with_codex_python.ps1 daily-picks --bankroll 100 --limit 8 --fetch-limit 300
```

Chi xem keo giong theo tung tran, bo bot keo winner/outright:

```powershell
powershell -ExecutionPolicy Bypass -File .\run_with_codex_python.ps1 daily-picks --bankroll 100 --match-only --limit 8 --fetch-limit 300
```

Loc chat hon:

```powershell
powershell -ExecutionPolicy Bypass -File .\run_with_codex_python.ps1 daily-picks --bankroll 100 --min-edge 0.04 --max-spread 0.05 --max-per-day 2
```

Muon chi xem keo co upside cao hon, tang nguong loi neu thang:

```powershell
powershell -ExecutionPolicy Bypass -File .\run_with_codex_python.ps1 daily-picks --bankroll 100 --min-profit-pct 0.50
```

Y nghia output:

- `stake`: so tien goi y dung de review cho keo do, da bi cap theo bankroll.
- `gross_return_if_win`: tong tien ve neu thang, tinh theo gia hien tai.
- `profit_if_win`: loi nhuan uoc tinh neu thang.
- `profit_pct_if_win`: loi nhuan / stake neu thang.
- `edge`: chenhlech giua xac suat model va xac suat market.

Vi du price `0.25`, stake `$10`: neu thang gross return khoang `$40`, profit khoang `$30`. Neu thua co the mat toan bo stake.

## Web app

Chay dashboard local:

```powershell
powershell -ExecutionPolicy Bypass -File .\run_with_codex_python.ps1 app
```

Mo trinh duyet vao:

```text
http://127.0.0.1:8765
```

Trong app, nhap bankroll, chinh filter, bam `Scan markets`. App chi la review dashboard, khong login Polymarket va khong dat lenh that.

Ban web app moi co:

- Giao dien song ngu VI/EN.
- Che do don gian: chi can nhap tong von, kieu choi, khung gio tran va tan suat cap nhat.
- Bot tu chinh edge/spread/stake/scan depth o ben duoi, khong bat nguoi dung tu chinh.
- Tu scan khi mo trang.
- Tu cap nhat theo chu ky 20/30 giay hoac 1/5 phut.
- Bang live theo tung tran trong 6/12/24/36 gio sap toi.
- Ti so/trang thai tran tu public ESPN scoreboard neu host co internet.
- Ghep cac keo Polymarket lien quan voi tung tran.
- Phan biet `VAO NGAY`, `CAN NHAC`, va `THEO DOI`.
- Dashboard card hien stake goi y, tien ve neu dung, loi neu dung, xac suat bot tinh, muc do rui ro, do tu tin.
- Nut copy token id.
- Asset hinh nen nam trong `web/assets`, san sang dua len GitHub.

De nhan dinh sau hon, cap nhat cac file CSV:

- `world_cup_team_research.csv`: ELO, FIFA rank, phong do 5 tran, ban thang/thua, rui ro chan thuong/di chuyen, ghi chu lich su doi.
- `world_cup_player_notes.csv`: cau thu quan trong, tinh trang, impact.
- `world_cup_team_aliases.csv`: ten doi va alias de match voi Polymarket/scoreboard.

Neu muon dung moi luc moi noi, doc file:

```text
GITHUB_DEPLOY.md
```

Luu y: GitHub Pages chi host static files, khong chay duoc scanner Python. Hay deploy folder nay len Render/Railway/Fly.io/VPS/GitHub Codespaces neu muon web app cap nhat live.

Voi keo outright/winner dang `Will TEAM win...?`, dien `outright_probability` trong `world_cup_team_research.csv`. Vi du neu model rieng cua ban cho Argentina co 12% co hoi vo dich, dat `0.12`.

Ket qua them cac cot:

- `inferred_team`: doi duoc bot match tu outcome/market.
- `model_probability`: xac suat noi bo tinh tu CSV research.
- `market_probability`: xac suat ham y tu gia mua hien tai.
- `estimated_edge`: `model_probability - market_probability`. So duong moi dang xem tiep, khong phai dam bao co loi.
- `team_research_notes`: note ban da nhap.

Luu y: bot khong tu biet lich su cau thu, chan thuong, doi hinh ra san neu ban khong cap nhat CSV hoac noi them API du lieu bong da. Phan nay phai duoc cap nhat truoc moi tran.

## Cach doc ket qua

- `best_buy_price`: gia ask gan nhat neu muon mua outcome do.
- `best_sell_price`: gia bid gan nhat neu muon ban/cash-out.
- `spread`: do rong bid-ask; cang nho cang de vao/ra lenh.
- `liquidity_score`: diem noi bo dua tren liquidity, volume, spread. Day khong phai loi khuyen dau tu.
- `manual_research_needed`: chuong trinh khong tu biet chan thuong, doi hinh, lich thi dau, dong co thi dau, tin noi bo. Ban can nhap phan research rieng truoc khi dat tien that.

## Nguyen tac an toan

- Khong bo private key vao file nay.
- Khong trade bang tien that neu chua hieu spread, slippage, resolution criteria, va gioi han phap ly tai noi ban song.
- Prediction markets co the thua 100% stake. Nguong cash-out 50% khong dam bao khop lenh, vi orderbook co the mong hoac gia nhay nhanh.
