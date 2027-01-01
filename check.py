import html as html_lib, http.cookiejar, json, os, re, sys, time, urllib.parse, urllib.request, urllib.error

LINK = 'https://www.massimodutti.com/hu/100-kasmir-sal-l06300851?pelement=61729497&colorId=403'
IT_LINK = 'https://www.massimodutti.com/it/foulard-100-cashmere-l06300851?pelement=61729500&colorId=403'
COS_LINK = 'https://www.cos.com/en-eu-e/women/womenswear/shirts/blouses/product/gathered-pima-cotton-blouse-berry-1318320002'
# Куртка COS (тёмно-красная), нужны размеры S или M. Чтобы добавить ещё сайт, допиши строку сюда.
JACKETS = [
    ('Венгрия', 'hu', 'https://www.cos.com/en-eu-e/women/womenswear/coatsjackets/jackets/product/gathered-quilted-down-jacket-dark-red-1323837003'),
    ('Италия', 'it', 'https://www.cos.com/it-it/women/womenswear/coatsjackets/jackets/product/gathered-quilted-down-jacket-dark-red-1323837003'),
]
# Если итальянская версия и после этого отвечает 403, её надо убрать из списка (строка выше): сайт не пускает скрипт.
JACKET_SIZES = ('s', 'm')
STATE_FILE = 'state.json'
TOKEN = os.environ.get('TOKEN', '').strip()
CHAT = os.environ.get('CHAT_ID', '').strip()


HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'hu-HU,hu;q=0.9,en;q=0.8',
}


def fetch(link=None):
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    url, code, body = link or LINK, 0, ''
    headers = dict(HEADERS)
    if '/it-it/' in url or '/it/' in url:  # итальянский сайт открываем с итальянским языком, как браузер в Италии
        headers['Accept-Language'] = 'it-IT,it;q=0.9,en;q=0.8'
    if 'cos.com/it-it/' in url:  # заголовки, которые браузер шлёт при открытии страницы по ссылке
        headers.update({
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Sec-Fetch-User': '?1',
        })
    for _ in range(4):
        try:
            with opener.open(urllib.request.Request(url, headers=headers), timeout=30) as r:
                code, body = r.status, r.read().decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode('utf-8', 'replace')
        except Exception as e:
            return 0, str(e)
        m = re.search(r'http-equiv="refresh"\s+content="(\d+);\s*URL=\'?([^\'"]+)', body, re.I)
        if not m:
            break
        time.sleep(int(m.group(1)) + 1)
        url = urllib.parse.urljoin(url, html_lib.unescape(m.group(2)))
    return code, body


def parse(html):
    t = re.sub(r'<(script|style|noscript)\b[^>]*>[\s\S]*?</\1>', ' ', html, flags=re.I)
    t = re.sub(r'<[^>]*>', ' ', t)
    t = re.sub(r'&nbsp;|\s+', ' ', t).lower()
    m = re.search(r'(?:szín|colou?r)\s*:?\s*(?:égszínkék|sky blue)[\s\S]{0,450}?6300/851', t)
    if not m or not re.search(r'\b(?:ft|huf)\b', t):
        return '?'
    s = m.group(0)
    if re.search(r'elfogyott|nincs (?:raktáron|készleten)|out of stock|sold out|nem elérhető', s):
        return 'no'
    if re.search(r'kosárba|hozzáadás a kosárhoz|add to (?:basket|bag|cart)', s):
        return 'yes'
    return '?'


def it_prices(html):
    """Кандидаты цены: сначала из данных страницы, потом из текста."""
    out = []
    for m in re.finditer(r'"price"\s*:\s*"?(\d+(?:[.,]\d+)?)', html):
        out.append(float(m.group(1).replace(',', '.')))
    return out


def it_price(html):
    p = it_prices(html)
    if p:
        return p[0]
    t = re.sub(r'<(script|style|noscript)\b[^>]*>[\s\S]*?</\1>', ' ', html, flags=re.I)
    t = re.sub(r'<[^>]*>', ' ', t)
    m = re.search(r'(\d+(?:[.,]\d+)?)\s*€', t)
    return float(m.group(1).replace(',', '.')) if m else None


def page_text(html):
    t = re.sub(r'<(script|style|noscript)\b[^>]*>[\s\S]*?</\1>', ' ', html, flags=re.I)
    t = re.sub(r'<[^>]*>', ' ', t)
    return re.sub(r'&nbsp;|\s+', ' ', t).lower()


def cos_size36(html):
    """'yes' если размер 36 можно купить, 'no' если стоит «Notify me», '?' если не разобрали."""
    t = page_text(html)
    m = re.search(r'select size(?:(?!\b44\b).){0,300}?\b36\b([^0-9]{0,60}?)\b38\b', t)
    if not m:
        return '?'
    return 'no' if 'notify me' in m.group(1) else 'yes'


def cos_sizes(html):
    """Размеры на странице COS: {'xs': False, 's': False, ...}, True = можно купить.
    Пустой словарь, если это не страница куртки или размеры не разобрали."""
    t = page_text(html)
    if 'gathered quilted' not in t and 'giacca in piumino' not in t and 'pehelydzseki' not in t:
        return {}
    start = 0
    h = re.search(r'select size|seleziona la taglia|v[aá]lassz m[eé]retet|m[eé]ret kiv[aá]laszt[aá]sa', t)
    if h:
        start = h.end()
    else:
        h = re.search(r'(?<![a-z])s(?:\s*notify me)?\s+m(?![a-z])', t)
        if not h:
            return {}
        start = h.start()
    block = re.split(r'style with|add to bag|add to basket|aggiungi', t[start:start + 400])[0]
    out = {}
    for m in re.finditer(r'(?<![a-z0-9])(xxs|xs|xxl|xl|s|m|l)(?=\s|notify|$)(\s*notify me)?', block):
        size = m.group(1)
        if size in out:
            break
        out[size] = m.group(2) is None
    return out


def jacket_state(html):
    """'yes' если S или M можно купить, 'no' если нет, '?' если не разобрали."""
    z = cos_sizes(html)
    if not all(s in z for s in JACKET_SIZES):
        return '?', z
    return ('yes' if any(z[s] for s in JACKET_SIZES) else 'no'), z


def send(text):
    data = json.dumps({'chat_id': CHAT, 'text': text, 'disable_web_page_preview': True}).encode()
    req = urllib.request.Request(f'https://api.telegram.org/bot{TOKEN}/sendMessage', data=data,
                                 headers={'Content-Type': 'application/json'})
    urllib.request.urlopen(req, timeout=30).read()


def main():
    code, html = fetch()
    s = parse(html) if code == 200 else '?'
    if '--test' in sys.argv:
        print('HTTP:', code, '| размер:', len(html), '| артикул:', '6300/851' in html,
              '| результат:', s)
        print(html[:300].replace('\n', ' '))
        c2, h2 = fetch(IT_LINK)
        print('ИТАЛИЯ HTTP:', c2, '| размер:', len(h2), '| цена:', it_price(h2),
              '| кандидаты:', it_prices(h2)[:6])
        c3, h3 = fetch(COS_LINK)
        t3 = page_text(h3)
        print('COS HTTP:', c3, '| размер:', len(h3), '| 36:', cos_size36(h3) if c3 == 200 else '?')
        for mm in list(re.finditer(r'\b36\b', t3))[:4]:
            print('  ...' + t3[max(0, mm.start() - 40):mm.end() + 70] + '...')
        for name, key, link in JACKETS:
            c4, h4 = fetch(link)
            if c4 == 200:
                js, z = jacket_state(h4)
            else:
                js, z = '?', {}
            print('КУРТКА', name, 'HTTP:', c4, '| размер:', len(h4), '| S/M:', js, '| размеры:', z)
            if c4 != 200:
                print('  ответ сайта:', re.sub(r'\s+', ' ', h4)[:300])
        return
    try:
        st = json.load(open(STATE_FILE))
    except Exception:
        st = {'state': 'no', 'errors': 0}
    old = dict(st)
    n = st.get('errors', 0)
    if s == '?':
        if n == 2:
            send('Три проверки подряд не дали результата. Наличие неизвестно. ' + LINK)
        st['errors'] = min(n + 1, 3)
    else:
        if s == 'yes' and (st.get('state') != 'yes' or n >= 3):
            send('🔔 Голубая кашемировая шаль Massimo Dutti Hungary 6300/851/403 доступна! ' + LINK)
        elif n >= 3:
            send('Проверки восстановлены. Шали пока нет.')
        st['state'] = s
        st['errors'] = 0
    try:
        c2, h2 = fetch(IT_LINK)
        p = it_price(h2) if c2 == 200 else None
        base = st.get('it_price')
        if p is not None:
            if base is None or p > base:
                st['it_price'] = p
            elif p < base - 0.01:
                send(f'🏷 Скидка на шаль в Италии: было {base:g} €, стало {p:g} €. ' + IT_LINK)
                st['it_price'] = p
    except Exception:
        pass
    try:
        c3, h3 = fetch(COS_LINK)
        z = cos_size36(h3) if c3 == 200 else '?'
        if z == '?':
            st['cos_err'] = min(st.get('cos_err', 0) + 1, 13)
            if st['cos_err'] == 12:
                send('COS: не удаётся проверить блузку (12 проверок подряд). ' + COS_LINK)
        else:
            if z == 'yes' and st.get('cos36') != 'yes':
                send('🔔 COS: блузка, размер 36 появилась в наличии! ' + COS_LINK)
            st['cos36'] = z
            st['cos_err'] = 0
    except Exception:
        pass
    for name, key, link in JACKETS:
        try:
            c4, h4 = fetch(link)
            js, z = jacket_state(h4) if c4 == 200 else ('?', {})
            if js == '?':
                st['jk_err_' + key] = min(st.get('jk_err_' + key, 0) + 1, 13)
                if st['jk_err_' + key] == 12:
                    send(f'COS: не удаётся проверить куртку ({name}), 12 проверок подряд. ' + link)
            else:
                if js == 'yes' and st.get('jk_' + key) != 'yes':
                    got = ', '.join(s.upper() for s in JACKET_SIZES if z.get(s))
                    send(f'🔔 COS ({name}): тёмно-красная куртка, размер {got} в наличии! ' + link)
                st['jk_' + key] = js
                st['jk_err_' + key] = 0
        except Exception:
            pass
    if st != old:
        json.dump(st, open(STATE_FILE, 'w'))


main()
