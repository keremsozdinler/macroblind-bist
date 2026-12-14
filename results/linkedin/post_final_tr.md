Bitti! 🎉 Günlerdir uğraştığım MacroBlind-BIST deneyi sonunda tamamlandı.

Merak ettiğim şey şuydu: Yapay zekâya "analist" rolü verip Türkiye'ye özgü bir makro haber verince, hisseler hakkındaki fikrini doğru yönde değiştiriyor mu?

Bunu test etmek için Gemini'ye 30 BIST şirketi için hedef fiyat sordum. Önce hiçbir haber vermeden, sonra tek bir kurgusal haberle: sürpriz faiz kararı, enflasyon sürprizi, TL'de %15 değer kaybı gibi. Bir de kontrol amaçlı, ekonomiyle hiç alakası olmayan bir haber ekledim (Norveç balık kotası 🐟). Her şeyi 5 kez tekrarladım, toplamda 2.700 cevap çıktı. Hepsi ücretsiz API ile, günde 500 soru sınırına takıla takıla. 😅

Beni en çok şaşırtan üç şey:

📉 TL'yi ters okuyor. TL %15 değer kaybettiğinde model 30 hissenin 24'ünde hedef fiyatı düşürdü. Oysa 2018–2025 verisine göre bu hisselerin 24'ü kur sıçradığında TL bazında yükseliyor. Model borç tarafına bakıyor, ihracat gelirlerini pek hesaba katmıyor. (Korelasyon −0,27; yön ters, ama 30 hisseyle istatistiksel olarak kesin değil.)

🙈 Haberi gizleyince daha az tepki veriyor. Aynı haberi 10 sıradan başlığın arasına saklayınca tepki ortalama 1,7 puan küçülüyor. Yani bir insan analist gibi o da "gözden kaçırabiliyor".

🎲 Gürültü düşündüğümden büyük. Balık kotası haberine bile hedef fiyat ortalama %6,6 oynuyor. Enflasyon gibi bazı şoklara verdiği tepki bu seviyeden pek farklı değil. Tek bir yapay zekâ cevabını "analiz" diye okumak bu yüzden riskli.

Tabii sınırları var: senaryolar kurgusal, tek model ailesi, 30 hisse. Yatırım tavsiyesi değildir. 🙂

Kod, veri, her şey açık: github.com/keremsozdinler/macroblind-bist

Benim için baştan sona bir öğrenme süreciydi ve buraya kadar getirebildiğim için gerçekten mutluyum. Makro ya da finans tarafında çalışan biri "şurayı yanlış kurmuşsun" ya da "şunu da dene" derse çok sevinirim, yorumlara yazın ya da mesaj atın. Sırada bunu kısa bir makaleye dökmek var. 🙏

#YapayZeka #LLM #Finans #BorsaIstanbul #Makroekonomi
