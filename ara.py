# -*- coding: utf-8 -*-
"""Internette arama. Yalnizca kullanici kutucugu isaretlerse calisir; hesap ya da anahtar istemez.

Disariya giden: arama kelimeleri (Bing, Google Haberler, Vikipedi; hava ve kur sorularinda Open-Meteo, TCMB) ve acilan sayfalarin istegi. Sohbetin kendisi gitmez.
Denemek icin:  python ara.py "asgari ücret net 2026"
"""
import concurrent.futures as cf, html, ipaddress, json, math, re, socket, sys, time, urllib.parse as up, urllib.request as ur
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser

BASLIK = {'User-Agent': 'Mozilla/5.0 (compatible; raf-llm; +https://github.com/berkaytaygurt/raf-llm)', 'Accept-Language': 'tr-TR,tr;q=0.9,en;q=0.6'}


def disarida_mi(adres):
    """Arama sonucu ya da yonlendirme bizi ev agina (modem, baska program) goturemesin."""
    p = up.urlsplit(adres)
    if p.scheme not in ('http', 'https') or not p.hostname:
        return False
    try:
        return all(ipaddress.ip_address(x[4][0]).is_global for x in socket.getaddrinfo(p.hostname, p.port or 443, type=socket.SOCK_STREAM))
    except (OSError, ValueError):
        return False


class Yonlendirme(ur.HTTPRedirectHandler):
    def redirect_request(self, istek, fp, kod, msg, basliklar, yeni):
        return super().redirect_request(istek, fp, kod, msg, basliklar, yeni) if disarida_mi(yeni) else None


acici = ur.build_opener(Yonlendirme)


def al(adres, sn=6, en_cok=1_500_000):
    if not disarida_mi(adres):
        raise OSError('adres uygun değil')
    with acici.open(ur.Request(adres, headers=BASLIK), timeout=sn) as c:
        return c.read(en_cok), c.headers


class Yazi(HTMLParser):
    """Sayfadan okunacak yaziyi ayiklar: menu, betik ve altlik disarida kalir."""
    ATLA = {'script', 'style', 'nav', 'footer', 'aside', 'form', 'noscript', 'svg', 'button', 'select', 'iframe', 'template'}
    SATIR = {'p', 'div', 'li', 'br', 'tr', 'h1', 'h2', 'h3', 'h4', 'section', 'article', 'table', 'ul', 'ol', 'dd', 'dt', 'blockquote'}

    def __init__(self):
        super().__init__(); self.derin, self.y = [], []

    def handle_starttag(self, ad, _):
        if ad in self.ATLA:
            self.derin.append(ad)
        elif ad in self.SATIR:
            self.y.append('\n')
        elif ad in ('td', 'th'):
            self.y.append(' | ')

    def handle_endtag(self, ad):
        if ad in self.derin:
            while self.derin and self.derin.pop() != ad:
                pass
        elif ad in self.SATIR:
            self.y.append('\n')

    def handle_data(self, d):
        if not self.derin:
            self.y.append(d)


def sayfa_oku(adres):
    b, h = al(adres)
    if 'html' not in (h.get('Content-Type') or 'html'):
        return []
    m = re.search(rb'charset=["\']?([\w-]+)', b[:3000]); k = h.get_content_charset() or (m[1].decode() if m else 'utf-8')
    try:
        t = b.decode(k, 'replace')
    except LookupError:
        t = b.decode('utf-8', 'replace')
    p = Yazi(); p.feed(t)
    satir = list(dict.fromkeys(re.sub(r'\s+', ' ', s).strip(' |') for s in ''.join(p.y).split('\n')))     # ayni satir iki kere okunmasin
    parca, b = [], ''
    for s in (s for s in satir if len(s) > 25 or re.search(r'\d', s) and len(s) > 6):      # kisa menu yazilari gider, rakamli satirlar kalir
        if len(b) + len(s) > 420 and b:
            parca.append(b); b = ''
        b += (' ' if b else '') + s[:900]
    return (parca + [b] if b else parca)[:160]


def kok(metin):
    """Turkce ekleri atmak icin sozcugun ilk 5 harfi."""
    return [w[:5] for w in re.findall(r'\w+', metin.replace('İ', 'i').replace('I', 'ı').lower()) if len(w) > 2 or w.isdigit()]


def sec(parcalar, soru, adet):
    """Soruyla en cok ortak sozcugu olan parcalar, sayfadaki sirasiyla."""
    q, P = set(kok(soru)), [set(kok(p)) for p in parcalar]
    agirlik = {w: math.log(1 + len(P) / (1 + sum(w in p for p in P))) for w in q}
    puan = [sum(agirlik[w] for w in q & p) for p in P]
    iyi = sorted(range(len(P)), key=lambda i: -puan[i])[:adet]
    return [parcalar[i] for i in sorted(iyi) if puan[i] > 0]


def sorgu_duzelt(q):
    """Bing yil ile baslayan aramada takvim getiriyor: yil sona gider."""
    q = re.sub(r'\s+', ' ', q.split('\n')[0].strip(' "\'`.*:')).strip()
    q = re.sub(r'^(arama( kelimeleri| sorgusu)?|sorgu)\s*:\s*', '', q, flags=re.I)[:140]
    m = re.match(r'^((?:19|20)\d\d)\s+(.+)$', q)
    return f'{m[2]} {m[1]}' if m else q


def bing(q):
    x = ET.fromstring(al('https://www.bing.com/search?' + up.urlencode({'q': q, 'format': 'rss', 'setlang': 'tr', 'cc': 'TR'}))[0])
    return [{'ad': i.findtext('title') or '', 'url': i.findtext('link') or '', 'ozet': re.sub(r'<[^>]+>', '', html.unescape(i.findtext('description') or ''))} for i in x.iter('item')][:6]


def bing_haber(q):
    """Haber ve yazi aramasi: sonuclari genel aramadan daha tutarli, sayfanin gercek adresini verir."""
    x, c = ET.fromstring(al('https://www.bing.com/news/search?' + up.urlencode({'q': q, 'format': 'rss', 'setlang': 'tr', 'cc': 'TR'}))[0]), []
    for i in list(x.iter('item'))[:6]:
        a = i.findtext('link') or ''; m = re.search(r'[?&]url=([^&]+)', a)
        try:
            t = f"{parsedate_to_datetime(i.findtext('pubDate')):%d.%m.%Y}"
        except (TypeError, ValueError):
            t = ''
        c.append({'ad': i.findtext('title') or '', 'url': up.unquote(m[1]) if m else a, 'ozet': re.sub(r'<[^>]+>', '', html.unescape(i.findtext('description') or '')), 'tarih': t})
    return c


def haber(q):
    x, c = ET.fromstring(al('https://news.google.com/rss/search?' + up.urlencode({'q': q, 'hl': 'tr', 'gl': 'TR', 'ceid': 'TR:tr'}))[0]), []
    for i in list(x.iter('item'))[:12]:
        try:
            c.append((parsedate_to_datetime(i.findtext('pubDate')), i.findtext('title') or ''))
        except (TypeError, ValueError):
            pass
    c = c[:10]; c.sort(reverse=True, key=lambda h: h[0].timestamp())
    return [f'{t:%d.%m.%Y}: {ad[:150]}' for t, ad in c]


def viki(q):
    c = json.loads(al('https://tr.wikipedia.org/w/api.php?' + up.urlencode({'action': 'query', 'format': 'json', 'generator': 'search', 'gsrsearch': q, 'gsrlimit': 2, 'prop': 'extracts|info', 'inprop': 'url',
                                                                          'exintro': 1, 'explaintext': 1, 'exchars': 700, 'exlimit': 2}))[0]).get('query', {}).get('pages', {})
    return [{'ad': p['title'], 'url': p['fullurl'], 'ozet': re.sub(r'\s+', ' ', p.get('extract', ''))} for p in sorted(c.values(), key=lambda p: p['index'])]


HAVA = {0: 'açık', 1: 'az bulutlu', 2: 'parçalı bulutlu', 3: 'kapalı', 45: 'sisli', 48: 'sisli', 51: 'çiseli', 53: 'çiseli', 55: 'çiseli', 56: 'buzlu çiseli', 57: 'buzlu çiseli', 61: 'hafif yağmurlu', 63: 'yağmurlu',
        65: 'kuvvetli yağmurlu', 66: 'buzlu yağmurlu', 67: 'buzlu yağmurlu', 71: 'hafif karlı', 73: 'karlı', 75: 'yoğun karlı', 77: 'kar taneli', 80: 'sağanak yağışlı', 81: 'sağanak yağışlı', 82: 'kuvvetli sağanaklı',
        85: 'kar sağanaklı', 86: 'kar sağanaklı', 95: 'gök gürültülü', 96: 'dolulu', 99: 'dolulu'}


def hazir_bilgi(sorgu):
    """Hava ve doviz icin sayfa gezmeye gerek yok: dogrudan kaynagindan tek satir."""
    k = sorgu.replace('İ', 'i').replace('I', 'ı').lower()
    if re.search(r'\bhava(sı|nın)?\b.*(durum|derece|sıcaklık|bugün|yarın|nasıl|hafta)|(bugün|yarın|hafta).*\bhava(sı)?\b|şemsiye|yağmur yağ|kar yağ|kaç derece', k):
        yer = re.sub(r"\b(hava\w*|durum\w*|bugün\w*|yarın\w*|nasıl|kaç|derece\w*|sıcaklı\w*|yağmur\w*|yağ\w*|kar|şemsiye\w*|almalı\w*|m[ıiuü]y[ıiuü]m|lazım|gerek\w*|haftalık|hafta\w*|sonu|saatlik|için|var|mı|20\d\d|\d+|ocak|şubat|mart|nisan|mayıs|haziran|temmuz|ağustos|eylül|ekim|kasım|aralık)\b", ' ', k)
        yer = re.sub(r"['’]\w+", '', yer).split()
        if yer:
            y = None
            for ad in dict.fromkeys((' '.join(yer[:2]), yer[0])):
                y = y or json.loads(al('https://geocoding-api.open-meteo.com/v1/search?' + up.urlencode({'name': ad, 'count': 1, 'language': 'tr'}))[0]).get('results')
            if y:
                y = y[0]; h = json.loads(al('https://api.open-meteo.com/v1/forecast?' + up.urlencode({'latitude': y['latitude'], 'longitude': y['longitude'], 'current': 'temperature_2m,apparent_temperature,weather_code,wind_speed_10m',
                    'daily': 'weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max', 'timezone': 'auto', 'forecast_days': 5}))[0]); c, g = h['current'], h['daily']
                adlar = ('Pazartesi', 'Salı', 'Çarşamba', 'Perşembe', 'Cuma', 'Cumartesi', 'Pazar'); t = [time.strptime(x, '%Y-%m-%d') for x in g['time']]
                gun = [f"{('BUGÜN, ', 'YARIN, ')[i] if i < 2 else ''}{time.strftime('%d.%m.%Y', t[i])} {adlar[t[i].tm_wday]}: {HAVA.get(g['weather_code'][i], '')}, {round(g['temperature_2m_min'][i])} ile {round(g['temperature_2m_max'][i])} derece arası, yağış ihtimali %{g['precipitation_probability_max'][i] or 0}" for i in range(len(g['time']))]
                return {'ad': f"{y['name']} hava durumu", 'url': 'https://open-meteo.com/', 'site': 'open-meteo.com', 'metin': f"Şu an {c['temperature_2m']:.0f} derece, hissedilen {c['apparent_temperature']:.0f}, {HAVA.get(c['weather_code'], '')}, rüzgâr {c['wind_speed_10m']:.0f} km/sa.\n" + '\n'.join(gun)}
    if re.search(r'\b(dolar|euro|avro|sterlin|döviz|usd|eur)\w*', k) and re.search(r'kaç|kur|ne kadar|\btl\b|lira|bugün', k):
        x, c = ET.fromstring(al('https://www.tcmb.gov.tr/kurlar/today.xml')[0]), []
        for kod, ad in (('USD', 'ABD doları'), ('EUR', 'euro'), ('GBP', 'sterlin')):
            b = x.find(f"Currency[@Kod='{kod}']"); c.append(f"1 {ad} = alış {float(b.findtext('ForexBuying')):.2f}, satış {float(b.findtext('ForexSelling')):.2f} lira")
        return {'ad': 'Merkez Bankası günlük kurları', 'url': 'https://www.tcmb.gov.tr/kurlar/today.xml', 'site': 'tcmb.gov.tr', 'metin': f"Kur tarihi {x.get('Tarih')}:\n" + '\n'.join(c)}


# her sayfada gecen sozcukler konuyu ayirt etmez
SIRADAN = set('son yeni eski iyi kaç nasıl neden niçin nedir kimdir hangi kadar için ile ve veya bir bugün yarın dün şimdi güncel ilk büyük net türkiye the and for what how'.split())


def alakali(s, sorgu):
    """Bing bazen konuyla ilgisi olmayan sayfa getiriyor: aranan sozcuklerin yaridan cogu baslikta, ozette ya da adreste gecmeli."""
    q = {w[:5] for w in re.findall(r'\w+', sorgu.replace('İ', 'i').replace('I', 'ı').lower()) if w not in SIRADAN and len(w) > 2 and not re.fullmatch(r'(19|20)\d\d', w)}
    m = set(kok(f"{s['ad']} {s['ozet']} {up.unquote(s['url'])}"))
    return not q or len(q & m) > len(q) / 2 or len(q) == len(q & m)


def kendi_sorgusu(soru):
    """Kisa ve tek basina anlasilan soruda arama kelimeleri icin modele sormaya gerek yok. Uygun degilse None."""
    w = re.sub(r"['’]\w+", '', re.sub(r'[?!.,;:"]', ' ', soru)).split()
    if len(w) > 9 or '\n' in soru.strip():
        return None
    at = set('ne nedir kim kimdir kaç nasıl neden niçin hangi kadar mi mı mu mü misin mısın oldu olur olacak var yok bana bir acaba lütfen söyle söyler anlat bul ara peki şu bu o onun bunun ve ya da de'.split())
    kalan = [x for x in w if x.lower() not in at]
    return sorgu_duzelt(' '.join(kalan)) if len(kalan) >= 2 else None


def ara(sorgu, soru='', yer=1500):
    """(modele verilecek metin, kaynak listesi). Hicbir sey bulunamazsa metin bos doner."""
    bitis = time.time() + 9
    with cf.ThreadPoolExecutor(8) as h:
        b, y, n, v, z = (h.submit(f, sorgu) for f in (bing, bing_haber, haber, viki, hazir_bilgi))

        def sonuc(f, yok):
            try:
                return f.result(timeout=max(.1, bitis - time.time()))
            except Exception:
                return yok
        bulunan, gorulen = [], set()
        hazir = sonuc(z, None)
        if hazir:
            return f"[1] {hazir['ad']} ({hazir['site']})\n{hazir['metin']}", [{k: hazir[k] for k in ('ad', 'url', 'site')}]
        genel, yazi, ansik = ([s for s in sonuc(f, []) if alakali(s, sorgu)] for f in (b, y, v))
        aday = genel[:2] + yazi[:2] + ansik[:1] + genel[2:] + yazi[2:]
        for s in aday:
            ev = (up.urlsplit(s['url']).hostname or '').removeprefix('www.')
            if ev and ev not in gorulen:                                  # ayni siteden bir sayfa yeter
                gorulen.add(ev); s['site'] = ev; bulunan.append(s)
        bulunan = bulunan[:4]; sayfa = [h.submit(sayfa_oku, s['url']) for s in bulunan]
        haberler, kaynak, metin = [x[:115] for x in sonuc(n, []) if alakali({'ad': x, 'ozet': '', 'url': ''}, sorgu)][:4], [], []
        for s, f in zip(bulunan, sayfa):
            p = ' … '.join(x[:460] for x in sec(sonuc(f, []), f'{sorgu} {soru}', 1)) or s['ozet'][:350]
            if p and len(kaynak) < 3 and sum(map(len, metin)) < yer - 200:
                kaynak.append({'ad': s['ad'][:110], 'url': s['url'], 'site': s['site']}); metin.append(f"[{len(kaynak)}] {s['ad'][:80]} ({s['site']}{', ' + s['tarih'] if s.get('tarih') else ''})\n{p}")
    if haberler:
        kaynak.append({'ad': 'Haber başlıkları', 'url': 'https://news.google.com/search?' + up.urlencode({'q': sorgu, 'hl': 'tr', 'gl': 'TR', 'ceid': 'TR:tr'}), 'site': 'Google Haberler'})
        metin.append(f'[{len(kaynak)}] Haber başlıkları (Google Haberler)\n' + '\n'.join(haberler))
    return '\n\n'.join(metin), kaynak


if __name__ == '__main__':
    sys.stdout.reconfigure(encoding='utf-8'); t = time.time(); m, k = ara(sorgu_duzelt(' '.join(sys.argv[1:]) or 'asgari ücret net 2026'))
    print(m); print(f'\n{len(m)} harf, {time.time() - t:.1f} sn'); [print(x['site'], x['url'][:90]) for x in k]
