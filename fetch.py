#!/usr/bin/env python3
# GitHub Actions 运行: 在境外拉取 Polymarket / Kalshi 数据, 存为 JSON 提交
import json, urllib.request, ssl, datetime, os

ctx = ssl.create_default_context()

def get(url, timeout=25):
    req = urllib.request.Request(url, headers={'User-Agent':'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
        return json.loads(r.read().decode())

def fetch_polymarket():
    try:
        data = get("https://gamma-api.polymarket.com/markets?active=true&closed=false&order=volume24hr&ascending=false&limit=100")
        out = []
        for m in (data if isinstance(data, list) else data.get('markets', [])):
            try:
                outcomes = m.get('outcomes')
                prices = m.get('outcomePrices')
                if isinstance(outcomes, str):
                    try: outcomes = json.loads(outcomes)
                    except: outcomes = []
                if isinstance(prices, str):
                    try: prices = json.loads(prices)
                    except: prices = []
                out.append({
                    'id': m.get('id'),
                    'question': m.get('question'),
                    'category': m.get('category') or m.get('marketSlug') or '其他',
                    'probYes': float(prices[0]) if prices else 0.5,
                    'probNo':  float(prices[1]) if len(prices) > 1 else (1-float(prices[0]) if prices else 0.5),
                    'volume': float(m.get('volume') or 0),
                    'volume24h': float(m.get('volume24hr') or 0),
                    'liquidity': float(m.get('liquidity') or 0),
                    'price': float(m.get('lastTradePrice') or 0),
                    'endDate': m.get('endDate') or m.get('closeDate'),
                })
            except: continue
        return out, None
    except Exception as e:
        return [], str(e)

def fetch_kalshi():
    try:
        data = get("https://api.elections.kalshi.com/trade-api/v2/markets?status=open&limit=100")
        out = []
        for m in data.get('markets', []):
            try:
                lp = m.get('last_price')
                out.append({
                    'id': m.get('ticker'),
                    'question': m.get('title'),
                    'category': m.get('category') or m.get('groupShortTitle') or '其他',
                    'probYes': (float(lp)/100.0) if lp else 0.5,
                    'probNo':  (float(m.get('no_bid') or 0)/100.0),
                    'volume': float(m.get('volume') or 0),
                    'volume24h': float(m.get('volume_24h') or 0),
                    'liquidity': float(m.get('liquidity') or 0),
                    'price': (float(lp)/100.0) if lp else 0.5,
                    'endDate': m.get('close_time') or m.get('expected_close_time'),
                })
            except: continue
        return out, None
    except Exception as e:
        return [], str(e)

pm, pm_err = fetch_polymarket()
ks, ks_err = fetch_kalshi()

result = {
    'updated': datetime.datetime.utcnow().isoformat() + 'Z',
    'polymarket': {'markets': pm, 'error': pm_err},
    'kalshi': {'markets': ks, 'error': ks_err},
}

os.makedirs('data', exist_ok=True)
with open('data/markets.json', 'w', encoding='utf-8') as f:
    json.dump(result, f, ensure_ascii=False)

print(f"Polymarket: {len(pm)} 条, Kalshi: {len(ks)} 条")
if pm_err: print(f"PM错误: {pm_err}")
if ks_err: print(f"KS错误: {ks_err}")
