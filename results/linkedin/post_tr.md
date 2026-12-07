Yapay zekâ "analistler" Türkiye'nin makro şoklarını görüyor mu? 🇹🇷📉

Son günlerde açık kaynaklı küçük bir benchmark üzerinde çalışıyorum: MacroBlind-BIST.

Soru basit: Bir dil modeline sell-side analist rolü verip BIST şirketleri için hedef fiyat istediğimizde, Merkez Bankası faiz kararı, enflasyon sürprizi ya da TL şoku gibi bir haber geldiğinde tahminini doğru yönde ve doğru büyüklükte güncelliyor mu?

Nasıl test ediyorum:
• 30 BIST şirketi için gerçek finansallardan şirket kartları
• 7 kurgusal makro şok (faiz ±500 bp, beklenmedik sabit tutma, TÜFE ±2 puan, TL −%15, reel TL değerlenmesi) + 1 alakasız "placebo" haber
• Aynı şok iki şekilde: doğrudan söyleniyor ya da 10 sıradan haberin arasına gizleniyor
• Modelin tepkisi, hisselerin 2018–2025'teki gerçek kur hassasiyetiyle karşılaştırılıyor

İlk gözlemler (ön sonuç: 7 hisse, ~190 karşılaştırma, ana deney sürüyor):
1️⃣ Şok haber akışının içine gizlenince tepki zayıflıyor. 500 bp faiz artışında ortalama hedef fiyat değişimi doğrudan söylendiğinde %9,8, gizlendiğinde %6,2.
2️⃣ "Piyasa indirim beklerken faizi sabit tuttu" türü örtük şahin sürprize model neredeyse hiç tepki vermiyor; tepki placebo haber seviyesinin bile altında.
3️⃣ TL'nin %15 değer kaybetmesi en büyük tepkiyi alıyor. Ama pilotta model, kur şokunda ihracatçıların hedef fiyatını da düşürdü; gerçek veride bu hisseler kurdan olumlu etkileniyor. Model ihracat gelirinden çok bilançodaki döviz açığına odaklanıyor.
4️⃣ Model aynı soruya da her seferinde biraz farklı cevap veriyor; alakasız habere bile ortalama ~%3 oynuyor. Gürültüyü sinyalden ayırmak işin en zor kısmı.

Dürüst not: Bunlar erken sonuçlar. Gizli ve açık haber arasındaki fark henüz istatistiksel olarak anlamlı değil, 30 hisse ve 5 tekrarlı ana deney bitince güncelleyeceğim. Kurgusal senaryolar kullanılıyor ve hiçbir çıktı yatırım tavsiyesi değildir.

Kod ve veri hazırlığı açık kaynak olacak. Geri bildirime, özellikle makro/finans tarafından, çok açığım. 🙏

#YapayZeka #LLM #Finans #BorsaIstanbul #Makroekonomi #AIResearch
