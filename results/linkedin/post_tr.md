LLM'ler analist gibi kullanıldığında Türkiye'ye özgü makro şokları doğru fiyatlıyor mu? Bunu ölçmek için küçük, açık kaynaklı bir benchmark hazırladım: MacroBlind-BIST.

Kurgu şöyle: Gemini'ye sell-side analist rolü verip 30 BIST şirketi için 12 aylık hedef fiyat, tavsiye ve EPS tahmini istiyorum. Her şirket için önce makro haber olmadan bir baz tahmin alıyorum, sonra aynı bilgiye tek bir makro şok ekleyip tahmini tekrar alıyorum. Ölçtüğüm şey iki tahmin arasındaki fark.

7 kurgusal şok kullandım: TCMB'den ±500 bp sürpriz faiz kararı, beklenen indirime rağmen sabit tutma, aylık TÜFE'de ±2 puan sürpriz, TL'de %15 değer kaybı ve reel TL değerlenmesi. Kontrol için bir de placebo haber var: ekonomiyle ilgisi olmayan bir haber (Norveç balık kotası). Modelin tepkilerini, hisselerin 2018–2025 dönemindeki gerçek kur hassasiyetiyle (92 kur şoku üzerinden event study) karşılaştırdım.

İlk sonuçlar (Gemini 3.5 Flash-Lite, 30 hisse, her hücre 2 tekrar):

• TL şokunda yön hatası: TL %15 değer kaybettiğinde model 30 hissenin 25'inde hedef fiyatı düşürdü (Sabancı Holding −%35, Petkim −%32). Event study'de ise 30 hissenin 24'ünün kur betası pozitif, yani dolar/TL sıçradığında TL bazında yükseliyor. Modelin tepkisiyle gerçek kur betası arasındaki Spearman korelasyonu −0,25 (p≈0,18); yön ters, ama istatistiksel olarak anlamlı değil. Gerekçelere bakınca model bilançodaki net döviz açığına odaklanıyor, ihracat gelirlerinin etkisini düşük tartıyor.

• Placebo tepkisi yüksek: Ekonomiyle ilgisi olmayan habere bile hedef fiyat ortalama %6,3 değişiyor. Bunun büyük kısmı modelin aynı soruya her seferinde biraz farklı cevap vermesinden (örnekleme varyansı) kaynaklanıyor. Faiz ve TL şokları bu seviyenin belirgin üstünde, ama enflasyon ve sabit tutma senaryolarındaki tepkiler placeboya yakın.

• Dikkat etkisi: Faiz artışı doğrudan verildiğinde hedef fiyat değişimi %10,5, aynı haber 10 nötr başlığın arasına gizlendiğinde %6,4. Tüm şoklar ortalamasında açık/gizli farkı 1,8 puan ve artık istatistiksel olarak anlamlı (%95 güven aralığı 0,7–3,0 puan).

• İkinci model (Gemini 3.1 Flash-Lite) şoklara daha sert tepki veriyor, ama placebo tepkisi de daha yüksek (%9,8). Daha büyük tepki, daha isabetli tepki anlamına gelmiyor.

Bunlar ön sonuç: her hücre şimdilik 2 tekrar. 5 tekrarlı ana deney önümüzdeki günlerde bitecek, sonrasında güven aralıklarıyla birlikte güncelleyeceğim. Senaryolar kurgusal, çıktılar yatırım tavsiyesi değildir.

Kod, veri ve analizler açık: github.com/keremsozdinler/macroblind-bist
Detaylar ekteki PDF'te.

Bu benim için öğrenme süreci, o yüzden her türlü yoruma açığım. Özellikle makro ya da finans tarafında çalışan biri "şurayı yanlış kurmuşsun" ya da "şunu da test etmelisin" derse gerçekten çok sevinirim. Yorumlara yazabilir ya da mesaj atabilirsiniz. 🙏

#YapayZeka #LLM #Finans #BorsaIstanbul #Makroekonomi
