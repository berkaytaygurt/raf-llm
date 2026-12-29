# raf-llm

**26 milyar parametrelik bir yapay zekâyı, 4 GB ekran kartlı sıradan bir laptopta çalıştırır.** İnternetsiz de çalışır, ücretsizdir, 3 GB RAM kullanır. O sırada tarayıcını kullanmaya devam edebilirsin.

*English: run a 26B mixture-of-experts LLM on a 4 GB GPU laptop with the model capped at 3 GB of RAM. Hot experts live on the GPU, warm ones in RAM, cold ones on the SSD. [Summary below](#english).*

![Raf arayüzü](ekran.png)

## Ne işe yarıyor?

Gemma 4 26B'nin 3 bite sıkıştırılmış dosyası bile 12,7 GB. 4 GB'lık karta sığmaz, RAM'e koyunca da bilgisayar kilitlenir. Küçük modeller sığar ama daha çok yanılır.

Raf modeli küçültmez, **yerleştirir**:

| | Boyut | TurkishMMLU (900 lise sorusu) | Yazma hızı |
|---|---|---|---|
| Gemma 4 E4B (4 GB'a sığan küçük model) | 5,0 GB | %54,9 | 44 parça/sn |
| **Gemma 4 26B, Raf ile** | 12,7 GB | **%74,8** | 10 parça/sn, hızlı modda 13-14 |
| Gemma 4 26B, dizilmemiş | 12,7 GB | %74,0 | 8 parça/sn |

Son iki satır aynı modeldir. Aradaki 0,8 puan şans payı içindedir, yani uzmanları dizmek modeli bozmuyor.

## Nasıl çalışıyor?

Bu model her katmanda 128 küçük uzmandan oluşur ve her kelimede yalnızca 8'i çalışır. Üstelik iş eşit dağılmaz: **uzmanların %6'sı işin %42'sini yapar.** Raf buna göre üç raf kurar:

| Raf | Kim durur? | Neden? |
|---|---|---|
| **Ekran kartı** | son zamanlarda en çok çalışanlar | en hızlısı, yeri az |
| **RAM** | sık çağrılanlar | hızlı, sınırı sen koyarsın |
| **SSD** | modelin tamamı | yavaş ama yer bol |

Konu değişince karttaki raf da değişir.

1. **Dizme (`diz.py`):** uzmanlar dosyada çok çalışandan aza doğru yan yana konur. Sayılar değişmez, yerleri değişir. Böylece aynı RAM'e daha çok iş sığar.
2. **RAM sınırı (`raf.py`):** Windows'a "bu program en fazla 3 GB tutsun" denir.
3. **Kart rafı:** llama.cpp'nin hazır MoE önbelleği (`--moe-cache-mib`) açılır. Rafta olmayan uzmanı işlemci hesaplar, karta taşımak çok daha yavaştır.
4. **Sonraya bırakma (`yama/`):** işlemci, kart bir sonraki katmanı hesaplarken boş beklemesin diye önemsiz uzmanları o arada hesaplar. Geç gelen katkı, kendi katmanının ölçüsüyle eklenir. Fikir [KTransformers](https://github.com/kvcache-ai/ktransformers) makalesinden, uygulama Gemma 4 için yeniden yazıldı.

## Kurulum

Windows, NVIDIA ekran kartı (4 GB), 16 GB RAM, SSD ve [Python 3.9+](https://www.python.org/downloads/) gerekir. Ek Python paketi gerekmez. Diskte kurulum sırasında 26 GB yer lazım.

1. **İndir:** bu sayfada yeşil **Code** düğmesinden **Download ZIP** de, bir klasöre aç. Raf'ın motoru içinde gelir (`raf-motor-win-x64.zip`), ilk açılışta kendiliğinden kurulur.
2. **Model:** [unsloth/gemma-4-26B-A4B-it-GGUF](https://huggingface.co/unsloth/gemma-4-26B-A4B-it-GGUF) sayfasından `gemma-4-26B-A4B-it-UD-Q3_K_M.gguf` dosyasını indir (12,7 GB).
3. **Diz** (bir kere, birkaç dakika sürer):

   ```
   python diz.py gemma-4-26B-A4B-it-UD-Q3_K_M.gguf gemma-4-26B-A4B-dizili.gguf
   ```

   Bitince ilk dosyayı silebilirsin.
4. **Aç:** `baslat.bat` dosyasına çift tıkla. İlk açılışta dizilmiş modelin yolunu sorar. Yarım dakika sonra `http://localhost:8800` hazır olur.

## Modlar

| Mod | Modelin RAM'i | Yazma | Kartta boş kalan |
|---|---|---|---|
| **Sakin** | 3 GB | 10,1 parça/sn | 0,8 GB |
| **Normal** | 4,5 GB | 11,0 parça/sn | 0,8 GB |
| **Kendim** | sen seçersin | | |

Sakin ile Normal arasında geçiş anında olur, model yeniden açılmaz. "Kendim" modunda karttaki rafı da değiştirebilirsin.

**"Hızlı yazsın" kutucuğu** yazmayı dörtte bir kadar hızlandırır. Kapalı gelir, çünkü cevaplar çok az değişebilir (aşağıdaki ölçüme bak).

Yan taraftaki üç raf süs değil: her kitap 0,25 GB ve modelin o an gerçekten nerede durduğunu gösterir.

## İnternette arama

Yazma kutusundaki **"İnternette ara"** kutucuğunu işaretlersen Raf arar, bulduğu sayfaların ilgili yerini okur ve cevabın altına kaynaklarını yazar. Kapalı gelir. Hesap ya da anahtar istemez.

- **Nereye bakar?** Bing, Google Haberler ve Vikipedi. Hava sorularında Open-Meteo, dolar ve euro sorularında Merkez Bankası.
- **Dışarı ne gider?** Yalnızca arama kelimeleri ve açılan sayfaların isteği. Sohbetin kendisi gitmez.
- **Ne kadar bekletir?** Cevap yaklaşık yarım dakikada başlar, çünkü bulduklarını okuması gerekir. Hava ve döviz daha hızlıdır.
- Ücretsiz kaynaklar her konuda iyi sonuç vermez. Bulamazsa bunu söyler ve kendi bildiğiyle cevaplar.

## Ölçümler

Hepsi aynı laptopta yapıldı: RTX 3050 Laptop (4 GB), i7-11370H (4 çekirdek), 16 GB RAM, NVMe SSD, Windows 11.

**Adım adım kazanç**

| Adım | RAM | Yazma |
|---|---|---|
| Başlangıç | 9,3 GB | 8,4 |
| Dizme + 4,5 GB sınır | 4,5 GB | 8,4 |
| + 450 MB kart rafı | 4,5 GB | 11,0 |
| + 3 GB sınır (Sakin mod) | **3 GB** | **10,1** |
| + "Hızlı yazsın" | **3 GB** | **13-14** |

**Hızlı mod zekâyı düşürüyor mu?** (TurkishMMLU'dan 108 soru, üç cümle düşünerek, 4,5 GB RAM)

| | Doğru | Yazma |
|---|---|---|
| Normal | 93 | 12,7 |
| Hızlı | 92 | 16,2 |

100 soruda aynı şıkkı seçtiler. Daha hassas bir ölçümde (sohbet metninde şaşırma puanı, düşük iyi) normal 2,16-2,19, hızlı 2,26 çıktı: fark var ama küçük.

**Küçültmek zekâyı düşürüyor mu?** (aynı 899 soru, düşünmeden, yazdığı harfe göre)

| | Puan |
|---|---|
| Gemma 4 26B, Google'ın sunucusunda, sıkıştırılmamış | %71,9 |
| Bu dosya (3 bit, dizilmiş) | %74,4 |
| Gemma 4 E4B | %50,5 |

Bizimkinin yüksek çıkması "daha iyi" demek değildir, sunucudaki ayarlar farklı olabilir. Söyleyebildiğimiz: 3 bite inmenin ölçülebilir bir kaybını görmedik.

**Bilgisayar doluyken** (Sakin mod, RAM başka bir programla dolduruldu)

| Boş kalan RAM | Yazma |
|---|---|
| 5,0 GB | 9,7 |
| 2,5 GB | 8,7 |
| 1,3 GB | 6,5 |

**Aynı anda birkaç kişi sorunca**

| Kişi | Kişi başı | Toplam | 90 parçalık cevap için bekleme |
|---|---|---|---|
| 1 | 10,5 | 8,4 | 11 sn |
| 2 | 5,4 | 8,4 | 21 sn |
| 3 | 3,5 | 8,6 | 31 sn |

Toplam hız değişmez, soranlar bunu bölüşür. Çok kişinin ara sıra kullandığı bir ofise yeter, aynı anda onlarca kişiye yetmez. (Bu ölçüm motorla yapıldı. Raf'ın sayfası şimdilik soruları sıraya koyar.)

**Kalite**

- TurkishMMLU'nun 900 test sorusunda dizilmiş ve dizilmemiş model 871 soruda aynı şıkkı seçti. Düşünmeden ve örnek göstermeden soruldu. Bu sınav RAM sınırı ve kart rafı kapalıyken yapıldı.
- Sakin mod, tarayıcı açıkken 30 soruluk küçük bir mantık ve bilgi sınavında 30/30 aldı. Asıl model de 30/30 almıştı. O sırada ortalama hız 8,9 parça/sn oldu.

**Denenip bırakılanlar**

- **Uzman silmek:** yarısını silince dosya 7,2 GB'a indi ama kolay sınav %99'dan %82'ye düştü. Dörtte üçünü silince %61 oldu.
- **Yardımcı tahminci (MTP):** en iyi ayarında tahminlerin %70'i tuttu ama hız yerinde saydı, çünkü her tahmini yine işlemcideki uzmanlar kontrol ediyor.
- **Eksik uzmanı karta taşımak:** hız 12'den 3,3'e düştü.

## Benzer çalışmalar

Çok çalışan uzmanı hızlı belleğe koyma fikri yeni değil: [MoE-Infinity](https://arxiv.org/abs/2401.14361), [Fiddler](https://arxiv.org/abs/2402.07033), [KTransformers](https://github.com/kvcache-ai/ktransformers) ve [HOBBIT](https://arxiv.org/abs/2411.01433) bunu daha güçlü makineler için yapıyor. Raf'ın farkı: 4 GB kart ve 3 GB RAM'e göre ayarlanması, uzmanların model dosyasının içinde dizilmesi, Türkçe ölçüm ve çift tıkla açılan bir program olması.

## Bilinen sınırlar

- **Uzun metin yavaş okunur:** saniyede 35 parça kadar. İki sayfalık yazı yarım dakikayı bulur.
- **Sohbet belleği 4096 parça.** Sohbet uzarsa en eski mesajları unutur ve bunu altında yazar.
- **RAM sınırı yalnızca Windows'ta çalışır.** Sınırın dışında kalan parçaları Windows boş RAM'de önbellek olarak tutabilir. RAM dolunca bu yüzden yavaşlar, yukarıdaki tabloya bak.
- Yalnızca tek laptopta denendi. 8 GB RAM'li bilgisayarda çalışıp çalışmadığını bilmiyoruz.
- Model yanılabilir. Önemli bilgiyi başka yerden de doğrula.

## Gizlilik

Sayfa yalnızca kendi bilgisayarından açılır. "İnternette ara" kapalıyken hiçbir şey dışarı gitmez. Sohbetler tarayıcının kendi belleğinde durur, "Sil" deyince silinir.

## Teşekkür

- [llama.cpp](https://github.com/ggml-org/llama.cpp): modeli çalıştıran motor ve kart rafının kendisi
- [Gemma 4](https://huggingface.co/google/gemma-4-26B-A4B-it) (Google) ve [Unsloth](https://huggingface.co/unsloth/gemma-4-26B-A4B-it-GGUF)'un 3 bitlik hâli
- [TurkishMMLU](https://huggingface.co/datasets/AYueksel/TurkishMMLU): Türkçe sınav soruları

## Lisans

[MIT](LICENSE). Kodu istediğin gibi kullanabilirsin. Gemma modeli ve llama.cpp kendi lisanslarıyla gelir.

## English

**raf-llm** ("raf" is Turkish for *shelf*) runs Gemma 4 26B A4B on a laptop with a 4 GB GPU and 16 GB of RAM, while you keep using the laptop.

- `diz.py` reorders the experts inside the GGUF by how often they are used. Weights are moved, not changed.
- `raf.py` caps the working set of the model (3 GB by default, Windows only), turns on llama.cpp's built-in MoE cache for the hot experts, and serves a local chat page. Standard library only.
- `yama/` patches llama.cpp so that the CPU computes the least important experts while the GPU works on the next layer (expert deferral). Optional, off by default: 13-14 tokens/s, 92 vs 93 of 108 questions.
- Result: RAM 9.3 GB → 3 GB, 8.4 → 10.1 tokens/s, and the same TurkishMMLU score as the original order (74.8% vs 74.0% on 900 questions, within noise). The 4B model that fits on the same GPU scores 54.9%.

- Optional web search (off by default, no API key) with cited sources.

Tested on one machine only. Pages outside the cap may still sit in the Windows file cache: with only 1.3 GB of free RAM it drops to 6.5 tokens/s.
