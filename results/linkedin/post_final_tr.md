MacroBlind-BIST deneyi tamamlandı. ✅

Soru basitti: LLM'ler sell-side analist gibi kullanıldığında Türkiye'ye özgü makro şokları doğru fiyatlıyor mu?

Kurgu: Gemini 3.5 Flash-Lite'a 30 BIST şirketi için 12 aylık hedef fiyat sordum. Önce makro haber olmadan baz tahmin aldım, sonra tek bir kurgusal şok ekleyip tahmini tekrar aldım: ±500 bp sürpriz faiz, sabit tutma, ±2 puan TÜFE sürprizi, TL'de %15 değer kaybı, reel TL değerlenmesi. Kontrol olarak bir de ekonomiyle ilgisiz bir placebo haber var. Her şok hem açıkça hem de 10 nötr başlığın arasına gizlenerek verildi, her hücre 5 kez tekrarlandı. Toplam 2.700 model cevabı.

Final sonuçlar:

• TL şokunu ters okuyor. TL %15 değer kaybettiğinde model 30 hissenin 24'ünde hedef fiyatı düşürdü. 2018–2025 event study'sinde ise 30 hissenin 24'ü dolar/TL sıçradığında TL bazında yükseliyor. Model tepkisi ile gerçek kur betası arasındaki Spearman korelasyonu −0,27 (p≈0,15): yön ters, ama 30 hisseyle istatistiksel olarak anlamlı değil. Gerekçelerde model net döviz açığına odaklanıyor, ihracat gelirlerini düşük tartıyor.

• Gizlenen haber daha az fiyatlanıyor. Aynı şok başlıklar arasına gizlendiğinde tepki ortalama 1,7 puan küçülüyor (%95 GA 0,8–2,7). Faiz artışında fark daha belirgin: %10,8'e karşı %7,8.

• Gürültü tabanı yüksek. Ekonomiyle ilgisiz habere bile hedef fiyat ortalama %6,6 değişiyor. Faiz ve TL şokları bu seviyenin belirgin üstünde, ama enflasyon ve sabit tutma senaryolarındaki tepkiler placeboya yakın; yani bu şoklarda "tepki" ile gürültüyü ayırt etmek zor.

Kısacası: model makro haberi fark ediyor ama yönünü her zaman doğru okumuyor, haber dikkat çekmediğinde daha az tepki veriyor ve tepkisinin bir kısmı zaten gürültü.

Sınırlar: Tek model ailesi, kurgusal senaryolar, 30 hisse. İkinci model (Gemini 3.1 Flash-Lite) karşılaştırması tek tekrarla sınırlı. Çıktılar yatırım tavsiyesi değildir.

Kod, veri ve tüm analizler açık: github.com/keremsozdinler/macroblind-bist

Bu benim için bir öğrenme projesiydi ve buraya kadar getirebildiğim için mutluyum. Makro ya da finans tarafında çalışan biri "şurayı yanlış kurmuşsun" ya da "şunu da test et" derse çok sevinirim. Sıradaki adım sonuçları kısa bir makaleye dökmek. 🙏

#YapayZeka #LLM #Finans #BorsaIstanbul #Makroekonomi
