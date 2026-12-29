# -*- coding: utf-8 -*-
"""Uzmanlari cok calisandan az calisana dogru yan yana dizer. Hicbir sayi degismez, sadece yerleri degisir.

python diz.py model.gguf dizili.gguf                    hazir siralamayla (Gemma 4 26B A4B)
python diz.py model.gguf dizili.gguf baska.json         kendi siralamanla: her katman icin uzman numaralari

Neden: isletim sistemi dosyayi 4 KB'lik sayfalar hâlinde RAM'e alir. Cok calisanlar yan yana durunca
ayni RAM'e daha cok is sigar. Ayni katmanin secici satirlari ve olcekleri de birlikte tasinir.
"""
import json, os, re, shutil, struct, sys, time

SAYI = {0: 'B', 1: 'b', 2: 'H', 3: 'h', 4: 'I', 5: 'i', 6: 'f', 7: '?', 10: 'Q', 11: 'q', 12: 'd'}
# GGUF tipi: (bloktaki sayi adedi, blogun bayt boyu)
BLOK = {0: (1, 4), 1: (1, 2), 2: (32, 18), 3: (32, 20), 6: (32, 22), 7: (32, 24), 8: (32, 34), 10: (256, 84), 11: (256, 110), 12: (256, 144), 13: (256, 176),
        14: (256, 210), 16: (256, 66), 17: (256, 74), 18: (256, 98), 19: (256, 50), 20: (32, 18), 21: (256, 110), 22: (256, 82), 23: (256, 136), 29: (256, 56), 30: (1, 2)}
TASINAN = re.compile(r'blk\.(\d+)\.(ffn_\w*_exps\.\w+|ffn_gate_inp\.(weight|bias))$')


def baslik(f):
    """Dosyanin basini okur: ayarlar, tablolar (ad, boyutlar, tip, yer) ve verinin basladigi yer."""
    oku = lambda k: struct.unpack('<' + k, f.read(struct.calcsize('<' + k)))[0]
    yazi = lambda: f.read(oku('Q')).decode('utf-8', 'replace')

    def deger(t):
        if t == 8:
            return yazi()
        if t == 9:
            e, n = oku('I'), oku('Q')
            return [deger(e) for _ in range(n)]
        return oku(SAYI[t])
    if f.read(4) != b'GGUF':
        sys.exit('Bu bir GGUF dosyası değil.')
    oku('I'); nt, na = oku('Q'), oku('Q')
    ayar = {}
    for _ in range(na):
        ad = yazi(); ayar[ad] = deger(oku('I'))
    tablo = []
    for _ in range(nt):
        ad = yazi(); boy = [oku('Q') for _ in range(oku('I'))]; tablo.append((ad, boy, oku('I'), oku('Q')))
    h = ayar.get('general.alignment', 32)
    return ayar, tablo, -(-f.tell() // h) * h


def diz(girdi, cikti, sira):
    with open(girdi, 'rb') as g:
        ayar, tablo, bas = baslik(g)
        mim = ayar['general.architecture']; n = ayar.get(f'{mim}.expert_count', 0); k = ayar[f'{mim}.block_count']
        if len(sira) != k or any(sorted(s) != list(range(n)) for s in sira):
            sys.exit(f'Sıralama bu modele uymuyor: modelde {k} katman ve katman başına {n} uzman var, sıralamada {len(sira)} katman var.')
        isler = []
        for ad, boy, tip, yer in tablo:
            m = TASINAN.match(ad)
            if m and boy[-1] == n:
                adet, bayt = BLOK[tip]; dilim = boy[0] // adet * bayt if len(boy) > 1 else bayt
                for x in boy[1:-1]:
                    dilim *= x
                isler.append((bas + yer, dilim, sira[int(m[1])]))
        if not isler:
            sys.exit('Bu modelde dizilecek uzman bulunamadı.')
        bos = shutil.disk_usage(os.path.dirname(os.path.abspath(cikti))).free
        if bos < os.path.getsize(girdi) * 1.02:
            sys.exit(f'Diskte yer yok: {os.path.getsize(girdi) / 2**30:.1f} GB lazım, {bos / 2**30:.1f} GB var.')
        print('Model kopyalanıyor...', flush=True); shutil.copyfile(girdi, cikti)
        print(f'{len(isler)} tablo diziliyor...', flush=True)
        with open(cikti, 'r+b') as c:
            for yer, dilim, s in isler:
                g.seek(yer); veri = g.read(dilim * n); c.seek(yer)
                c.write(b''.join(veri[e * dilim:(e + 1) * dilim] for e in s))
            print('Kontrol ediliyor...', flush=True)
            for yer, dilim, s in isler:
                for j in (0, 1, n // 2, n - 1):
                    g.seek(yer + s[j] * dilim); c.seek(yer + j * dilim)
                    if g.read(dilim) != c.read(dilim):
                        sys.exit('Kontrol tutmadı, çıkan dosyayı kullanma.')


if __name__ == '__main__':
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    if os.path.abspath(sys.argv[1]) == os.path.abspath(sys.argv[2]):
        sys.exit('Çıktı, girdinin üstüne yazılamaz. Başka bir ad ver.')
    t = time.time()
    with open(sys.argv[3] if len(sys.argv) > 3 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'siralama_gemma4_26b_a4b.json'), encoding='utf-8') as f:
        s = json.load(f)
    diz(sys.argv[1], sys.argv[2], s['sira'] if isinstance(s, dict) else s)
    print(f'Bitti, {time.time() - t:.0f} saniye. ayarlar.json içinde "model" satırına bu yolu yaz: {os.path.abspath(sys.argv[2])}')
