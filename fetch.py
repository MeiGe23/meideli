#!/usr/bin/env python3
# GitHub Actions 运行: 境外拉取 Polymarket/Kalshi + Google翻译 + 生成静态页面
import json, urllib.request, ssl, datetime, os, re, time

ctx = ssl.create_default_context()

def get(url, timeout=25, headers=None):
    h = {'User-Agent':'Mozilla/5.0'}
    if headers: h.update(headers)
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
        return r.read().decode()

# ---------- 真实翻译 (Google Translate, 境外可用) ----------
def translate_en_to_zh(text):
    if not text or not text.strip():
        return text
    try:
        from urllib.parse import quote
        url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=en&tl=zh-CN&dt=t&q={quote(text)}"
        raw = get(url, timeout=15)
        data = json.loads(raw)
        # data[0] 是分段翻译结果数组
        parts = data[0] or []
        zh = ''.join(p[0] for p in parts if p and p[0])
        return zh.strip() or text
    except Exception as e:
        print(f"  翻译失败 [{text[:30]}]: {e}")
        return text  # 失败回退原文

# ---------- 自动分类 ----------
CATEGORY_RULES = [
    ('体育赛事', ['vs.', ' vs ', 'win the', 'NBA', 'Super Bowl', 'championship', 'playoff',
                 'Lakers', 'Warriors', 'Suns', 'Knicks', 'Jazz', 'Rockets', 'Memphis',
                 'points', 'goals', 'over ', 'under ', 'finals', 'UFC', 'boxing', 'tennis',
                 'Grizzlies', '76ers', 'Miami', 'Utah', 'football', 'soccer', 'baseball',
                 'Kraken', 'Canucks', 'wins by', 'O/U', 'score']),
    ('政治选举', ['president', 'election', 'vote', 'senate', 'governor', 'democrat',
                  'republican', 'trump', 'biden', 'harris', 'nomination', 'congress']),
    ('地缘冲突', ['war', 'invade', 'ceasefire', 'iran', 'china', 'taiwan', 'russia',
                  'ukraine', 'cuba', 'israel', 'hamas', 'regime', 'nuclear', 'missile', 'xi jinping']),
    ('财经央行', ['fed', 'interest rate', 'rate cut', 'rate increase', 'bps', 'recession',
                  'gdp', 'inflation', 'economy', 'tariff', 'central bank', 'unemployment']),
    ('加密货币', ['bitcoin', 'btc', 'ethereum', 'eth', 'crypto', 'solana', 'satoshi', 'binance']),
    ('科技AI', ['openai', 'gpt', 'ai', 'artificial intelligence', 'nvidia', 'apple',
                'microsoft', 'google', 'amazon', 'tesla', 'spacex']),
    ('娱乐影视', ['movie', 'oscar', 'grammy', 'song', 'album', 'netflix', 'box office',
                  'celebrity', 'actor', 'actress']),
    ('天气灾害', ['hurricane', 'earthquake', 'storm', 'temperature', 'weather', 'tornado', 'flood']),
]

def auto_classify(title):
    t = (title or '').lower()
    for cat, kws in CATEGORY_RULES:
        for kw in kws:
            if kw.lower() in t:
                return cat
    return '其他'

def fetch_polymarket():
    try:
        data = json.loads(get("https://gamma-api.polymarket.com/markets?active=true&closed=false&order=volume24hr&ascending=false&limit=100"))
        out = []
        for m in (data if isinstance(data, list) else data.get('markets', [])):
            try:
                prices = m.get('outcomePrices')
                if isinstance(prices, str):
                    try: prices = json.loads(prices)
                    except: prices = []
                q = m.get('question') or ''
                out.append({
                    'question': q,
                    'category': auto_classify(q),
                    'probYes': float(prices[0]) if prices else 0.5,
                    'probNo':  float(prices[1]) if len(prices) > 1 else (1-float(prices[0]) if prices else 0.5),
                    'volume': float(m.get('volume') or 0),
                    'volume24h': float(m.get('volume24hr') or 0),
                    'endDate': m.get('endDate') or m.get('closeDate'),
                })
            except: continue
        return out, None
    except Exception as e:
        return [], str(e)

def fetch_kalshi():
    try:
        data = json.loads(get("https://api.elections.kalshi.com/trade-api/v2/markets?status=open&limit=100"))
        out = []
        for m in data.get('markets', []):
            try:
                lp = m.get('last_price')
                q = m.get('title') or ''
                out.append({
                    'question': q,
                    'category': auto_classify(q),
                    'probYes': (float(lp)/100.0) if lp else 0.5,
                    'probNo':  float(m.get('no_bid') or 0)/100.0,
                    'volume': float(m.get('volume') or 0),
                    'volume24h': float(m.get('volume_24h') or 0),
                    'endDate': m.get('close_time'),
                })
            except: continue
        return out, None
    except Exception as e:
        return [], str(e)

print("拉取 Polymarket / Kalshi ...")
pm, pm_err = fetch_polymarket()
ks, ks_err = fetch_kalshi()
print(f"  Polymarket: {len(pm)}, Kalshi: {len(ks)}")

# 批量翻译所有标题 (带简单缓存)
print("开始 Google 翻译 ...")
cache_zh = {}
def translate_cached(q):
    if q not in cache_zh:
        cache_zh[q] = translate_en_to_zh(q)
        time.sleep(0.1)  # 防限流
    return cache_zh[q]

for m in pm + ks:
    m['question_zh'] = translate_cached(m['question'])

result = {
    'updated': datetime.datetime.utcnow().isoformat() + 'Z',
    'polymarket': {'markets': pm, 'error': pm_err},
    'kalshi': {'markets': ks, 'error': ks_err},
}
os.makedirs('data', exist_ok=True)
with open('data/markets.json', 'w', encoding='utf-8') as f:
    json.dump(result, f, ensure_ascii=False)
print(f"翻译完成, 写入 data/markets.json")
print(f"示例: {pm[0]['question']} -> {pm[0]['question_zh']}" if pm else "无数据")
