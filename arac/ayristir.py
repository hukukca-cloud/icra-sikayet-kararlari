"""İcra Hukukunda Şikâyete İlişkin Emsal Kararlar PDF'sini konu dosyalarına ve dizine ayırır.
Kullanım: python3 arac/ayristir.py kaynak.pdf cikti/
Gerekli: poppler-utils (pdftotext)."""
import re, sys, os, csv, json, subprocess, unicodedata, collections
pdf, cik = sys.argv[1], sys.argv[2]
metin = subprocess.run(['pdftotext', '-layout', pdf, '-'], capture_output=True, check=True).stdout.decode('utf-8')
L = metin.replace('\f', '\n').split('\n')
SAYFA0 = re.compile(r'^\s*Sayfa \d+ / \d+\s*$')
# Sayfa altlığını ve çevresindeki boş satırları at: sayfa sonunda bölünen paragraf birleşsin
temiz, j = [], 0
while j < len(L):
    if SAYFA0.match(L[j]):
        while temiz and not temiz[-1].strip(): temiz.pop()
        j += 1
        while j < len(L) and not L[j].strip(): j += 1
        continue
    temiz.append(L[j]); j += 1
L = temiz
SAYFA = re.compile(r'^\s*Sayfa \d+ / \d+\s*$')
BASLIK = re.compile(r'^(§\d+\.|[IVX]+\.|\d+\.)\s+\S')
GIRIS = re.compile(r'^\s*\s*(.{3,160}?):\s*(.*)$')
def slug(s):
    s = s.replace('ı', 'i').replace('İ', 'I')
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-')[:60]
# İçindekiler: başlıkların tam listesi (gövdede yalnız bunlar başlık sayılır)
ilk = [i for i, l in enumerate(L) if l.startswith('§1.')]
bas = ilk[1] if len(ilk) > 1 else ilk[0]
norm = lambda t: re.sub(r'\s+', ' ', t).strip()
toc, buf = [], ''
for l in L[:bas]:
    t = l.strip()
    if not t or SAYFA.match(l) or t == 'İÇİNDEKİLER': continue
    buf = (buf + ' ' + t) if buf else t
    if re.search(r'\.{3,}\s*\d+$|\s\d+$', buf) and re.search(r'\.{2,}', buf):
        toc.append(norm(re.sub(r'\.{2,}\s*\d+$', '', buf))); buf = ''
    elif re.search(r'^\.+\s*\d+$', t):
        toc.append(norm(re.sub(r'\.{2,}\s*\d+$', '', buf))); buf = ''
TOC = set(re.sub(r'^.*?(§\d+\.)', r'\1', t) for t in toc)
yol = {'p': '', 'r': '', 'a': ''}; kod = {'p': 0, 'r': 0, 'a': 0}
bolumler = []; cur = None; giris = None
def bolum_ac():
    global cur
    cur = {'p': yol['p'], 'r': yol['r'], 'a': yol['a'], 'kod': (kod['p'], kod['r'], kod['a']), 'girisler': []}
    bolumler.append(cur)
def giris_kapat():
    global giris
    if giris and cur is not None:
        paras, buf = [], []
        for t in giris['satir']:
            t = t.strip()
            if not t:
                if buf: paras.append(' '.join(buf)); buf = []
                continue
            if t in ('…', '...'):
                if buf: paras.append(' '.join(buf)); buf = []
                paras.append('…'); continue
            buf.append(t)
        if buf: paras.append(' '.join(buf))
        while paras and paras[-1] == '': paras.pop()
        cur['girisler'].append({'kunye': giris['kunye'], 'metin': '\n\n'.join(p for p in paras if p)})
    giris = None
i = bas; son_baslik = None
while i < len(L):
    l = L[i]
    if SAYFA.match(l): i += 1; continue
    b = None
    if not l.startswith(' ') and BASLIK.match(l):
        aday = norm(l)
        for k in range(0, 3):
            if aday in TOC: b = aday; i += k; break
            if i + k + 1 < len(L): aday = norm(aday + ' ' + L[i + k + 1])
    if b:
        giris_kapat()
        if b.startswith('§'):
            kod['p'] += 1; kod['r'] = kod['a'] = 0; yol['p'] = b; yol['r'] = yol['a'] = ''
        elif re.match(r'^[IVX]+\.', b):
            kod['r'] += 1; kod['a'] = 0; yol['r'] = b; yol['a'] = ''
        else:
            kod['a'] += 1; yol['a'] = b
        cur = None; i += 1; continue
    m = GIRIS.match(l)
    if m:
        giris_kapat()
        if cur is None: bolum_ac()
        giris = {'kunye': m.group(1).strip(), 'satir': [m.group(2)] if m.group(2).strip() else []}
        i += 1; continue
    if giris is not None: giris['satir'].append(l)
    i += 1
giris_kapat()
bolumler = [b for b in bolumler if b['girisler']]
os.makedirs(os.path.join(cik, 'kararlar'), exist_ok=True)
dizin = collections.OrderedDict(); dosyalar = []
for b in bolumler:
    p, r, a = b['kod']
    baslik = b['a'] or b['r'] or b['p']
    ad = f"{p:02d}-{r:02d}-{a:02d}-{slug(re.sub(r'^(§\d+\.|[IVX]+\.|\d+\.)\s*', '', baslik))}.md"
    yolu = ' › '.join(x for x in (b['p'], b['r'], b['a']) if x)
    sat = [f"# {baslik}", '', f"**Bölüm:** {yolu}  ", f"**Karar sayısı:** {len(b['girisler'])}  ",
           "**Kaynak:** Av. Hakan Dimdik (derleyen), *İcra Hukukunda Şikâyete İlişkin Emsal Kararlar*, 27.11.2026. Karar metinleri derlemedeki alıntılardır; tam metin için kararın aslına bakın.", '']
    for g in b['girisler']:
        sat += [f"## {g['kunye']}", '', g['metin'], '']
        d = dizin.setdefault(g['kunye'], {'kunye': g['kunye'], 'dosyalar': []})
        if ad not in d['dosyalar']: d['dosyalar'].append(ad)
    open(os.path.join(cik, 'kararlar', ad), 'w', encoding='utf-8').write('\n'.join(sat))
    dosyalar.append({'dosya': ad, 'bolum': yolu, 'karar': len(b['girisler'])})
KUN = re.compile(r'^(?P<mahkeme>Yargıtay|(?P<il>[A-ZÇĞİÖŞÜ][a-zçğıöşü]+) BAM)\s+(?P<daire>HGK|İBK|\d+\. HD)?.*?(?:(?P<esas>\d{4}/\d+) E\.,\s*)?(?P<karar>\d{4}/\d+) K\.$')
with open(os.path.join(cik, 'dizin.csv'), 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.writer(f); w.writerow(['kunye', 'mahkeme', 'daire', 'esas_no', 'karar_no', 'karar_yili', 'gectigi_bolum_sayisi', 'dosyalar'])
    for d in dizin.values():
        m = KUN.match(d['kunye']); g = m.groupdict() if m else {}
        mah = ('Yargıtay' if g.get('mahkeme') == 'Yargıtay' else (g.get('il', '') + ' BAM')) if m else ''
        w.writerow([d['kunye'], mah, g.get('daire') or '', g.get('esas') or '', g.get('karar') or '', (g.get('karar') or '')[:4], len(d['dosyalar']), ' | '.join(d['dosyalar'])])
json.dump(dosyalar, open(os.path.join(cik, 'bolumler.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('bölüm', len(dosyalar), 'giriş', sum(x['karar'] for x in dosyalar), 'benzersiz karar', len(dizin))
