MacroBlind-BIST deneyi tamamlandı. ✅

Kısaca soru şuydu: LLM'ler sell-side analist gibi kullanıldığında Türkiye'ye özgü makro şokları doğru fiyatlıyor mu?

Kurulum: Gemini 3.5 Flash-Lite'a 30 BIST şirketi için 12 aylık hedef fiyat sordum. Önce makro haber olmadan bir baz tahmin aldım, sonra aynı bilgiye tek bir kurgusal şok ekledim: ±500 bp faiz sürprizi, sürpriz sabit tutma, TÜFE'de ±2 puan sürpriz, TL'de %15 değer kaybı, reel TL değerlenmesi ve kontrol olarak ekonomiyle ilgisi olmayan bir placebo haber. Her şok hem doğrudan verildi hem de 10 nötr başlığın arasına gizlendi. Her hücre 5 kez tekrarlandı; toplam 2.700 model cevabı.

Final sonuçlar:

• TL şokunu ters okuyor. TL %15 değer kaybettiğinde model 30 hissenin 24'ünde hedef fiyatı düşürdü. 2018–2025 event study'sine göre (92 kur şoku) ise 30 hissenin 24'ünün kur betası pozitif; yani kur sıçradığında TL bazında yükseliyorlar. Model tepkisiyle gerçek beta arasındaki Spearman korelasyonu −0,27: yön ters, ama istatistiksel olarak anlamlı değil (p≈0,15).

• Gürültü büyük. Alakasız habere bile hedef fiyat ortalama %6,6 değişiyor. Enflasyon ve sabit tutma şoklarına verilen tepkiler bu seviyeye yakın; tek bir LLM cevabını "analiz" diye okumak riskli.

• Dikkat etkisi gerçek. Şok başlıkların arasına gizlendiğinde tepki ortalama 1,7 puan azalıyor (%95 güven aralığı 0,8–2,7 puan). Bu fark 1–2 tekrarlık ön sonuçlarda sınırdaydı; 5 tekrarla anlamlı hale geldi.

Sınırlar: Senaryolar kurgusal, kur betaları gürültülü, ikinci model (Gemini 3.1 Flash-Lite) karşılaştırması şimdilik tek tekrar. Tamamı ücretsiz Gemini API ile yapıldı. Çıktılar yatırım tavsiyesi değildir.

Kod, veri ve tüm analizler açık: github.com/keremsozdinler/macroblind-bist

Sırada faiz ve enflasyon şokları için gerçek hassasiyetler ve İngilizce çalışma makalesi var. Bu benim için bir öğrenme projesi; makro ya da finans tarafında çalışan biri "şurası eksik" ya da "şunu da test et" derse gerçekten çok sevinirim. Yorumlara yazabilir ya da mesaj atabilirsiniz. 🙏

#YapayZeka #LLM #Finans #BorsaIstanbul #Makroekonomi
