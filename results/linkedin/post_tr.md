Yapay zekâ "analistler" Türkiye'nin makro şoklarını doğru okuyor mu? 🇹🇷📉

Açık kaynaklı küçük bir benchmark üzerinde çalışıyorum: MacroBlind-BIST.

Soru: Bir dil modeline sell-side analist rolü verip 30 BIST şirketi için hedef fiyat istediğimizde, faiz kararı, enflasyon sürprizi ya da TL şoku gibi bir haber geldiğinde tahminini doğru yönde ve doğru büyüklükte güncelliyor mu?

Nasıl test ediyorum:
• 30 BIST şirketi için gerçek finansallardan şirket kartları
• 7 kurgusal makro şok (faiz ±500 bp, beklenmedik sabit tutma, TÜFE ±2 puan, TL −%15, reel TL değerlenmesi) + 1 alakasız "placebo" haber
• Aynı şok iki şekilde: doğrudan söyleniyor ya da 10 sıradan haberin arasına gizleniyor
• Modelin tepkisi, hisselerin 2018–2025'teki gerçek kur hassasiyetiyle karşılaştırılıyor

İlk sonuçlar (Gemini 3.5 Flash-Lite, 30 hisse, 1 tekrar):

1️⃣ TL şokunu ters okuyor. TL %15 değer kaybettiğinde model 30 hissenin 21'inde hedef fiyatı düşürdü; Ford Otosan'da −%37, Petkim'de −%35. Oysa 2018–2025 verisinde bu hisselerin çoğu (30'da 24'ü) dolar/TL sıçradığı günlerde TL bazında yükseliyor. Modelin tepkisiyle gerçek kur hassasiyeti arasında ilişki yok (Spearman ρ = −0,10).

2️⃣ Gürültü büyük. Alakasız bir habere (Norveç balık kotası) bile hedef fiyatı ortalama %5,7 oynatıyor. Birçok gerçek makro şokun etkisi bu seviyenin çok az üstünde. Tek bir LLM cevabını "analiz" diye okumak riskli.

3️⃣ Haber akışına gizlenince tepki zayıflıyor, ama her şokta değil. 500 bp faiz artışında hedef fiyat değişimi doğrudan söylendiğinde %10,7, 10 haberin arasına gizlendiğinde %6,5 (neredeyse placebo seviyesi). Tüm şoklar ortalamasında fark henüz istatistiksel olarak sınırda.

4️⃣ İkinci model (Gemini 3.1 Flash-Lite) şoklara daha sert tepki veriyor, ama alakasız habere de daha sert (%9,8). Yani "daha çok tepki" ≠ "daha doğru tepki".

Dürüst not: Bunlar ön sonuç. Her hücre tek tekrar; 5 tekrarlı ana deney 11 Aralık civarında bitecek ve rakamlar değişebilir. Senaryolar kurgusal, hiçbir çıktı yatırım tavsiyesi değildir.

Kod açık kaynak: github.com/keremsozdinler/macroblind-bist
Makro/finans tarafından geri bildirime çok açığım. 🙏

#YapayZeka #LLM #Finans #BorsaIstanbul #Makroekonomi #AIResearch
