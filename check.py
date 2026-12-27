import html as html_lib, http.cookiejar, json, os, re, sys, time, urllib.parse, urllib.request, urllib.error

LINK = 'https://www.massimodutti.com/hu/100-kasmir-sal-l06300851?pelement=61729497&colorId=403'
STATE_FILE = 'state.json'
TOKEN = os.environ.get('TOKEN', '').strip()
CHAT = os.environ.get('CHAT_ID', '').strip()


HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36',
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
    'Accept-Language': 'hu-HU,hu;q=0.9,en;q=0.8',
}


def fetch():
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    url, code, body = LINK, 0, ''
    for _ in range(4):
        try:
            with opener.open(urllib.request.Request(url, headers=HEADERS), timeout=30) as r:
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
        st = {'state': s, 'errors': 0}
    if st != old:
        json.dump(st, open(STATE_FILE, 'w'))


main()
