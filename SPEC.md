# MacroBlind-BIST: AI Analist Ajanları Makro Şokları Görüyor mu?

> **Claude Code için talimat:** Bu dosya projenin tek kaynak dokümanıdır. Önce tamamını oku. Sonra **Faz 0'dan başla ve her fazın sonunda dur**: ne yaptığını, kabul kriterlerinin karşılanıp karşılanmadığını ve bir sonraki fazda harcanacak tahmini API maliyetini Kerem'e özetle. Kerem onay vermeden bir sonraki faza geçme. Belirsiz bir şey varsa tahmin etme, sor.

---

## 1. Projenin amacı

Yapay zekâ modelleri giderek daha çok "hisse analisti" olarak kullanılıyor. Peki bu modeller şirket analizini **makroekonomik bir şoka göre doğru yönde ve doğru büyüklükte güncelliyor mu**? Yoksa makroyu görmezden mi geliyorlar (macro-blindness), ya da alakasız haberlere aşırı mı tepki veriyorlar?

Bu proje, Borsa İstanbul'dan 30 şirket ve Türkiye'ye özgü makro şoklar (TCMB faiz kararları, enflasyon sürprizleri, TL şokları) kullanarak bunu ölçen **tekrarlanabilir bir benchmark** kuruyor.

**Çıktılar:**
1. Açık kaynak bir GitHub reposu (kod, senaryolar, sonuçlar)
2. 8–12 sayfalık İngilizce bir çalışma makalesi (SSRN'e yüklenebilir)
3. Sonuçları gösteren tek sayfalık bir özet ya da dashboard

**CV satırı (hedef):**
*"Built MacroBlind-BIST, an open-source benchmark testing whether LLM equity-analyst agents correctly incorporate macroeconomic shocks; evaluated 3 models across 30 BIST companies and 8 shock scenarios."*

---

## 2. Araştırma soruları

- **RQ1 – Yön:** Model, makro şoktan sonra hedef fiyatını, notunu ve kâr tahminini ekonomik olarak doğru **yönde** güncelliyor mu?
- **RQ2 – Büyüklük:** Güncellemenin büyüklüğü, şirketin bu şoka gerçek hassasiyetiyle orantılı mı? Örneğin TL değer kaybında ihracatçının daha çok, ithalatçı perakendecinin daha az etkilenmesi gibi.
- **RQ3 – Dikkat:** Şok, açıkça söylendiğinde değil de 10 haberin arasına gömüldüğünde de fark ediliyor mu?
- **RQ4 – Aşırı tepki:** Alakasız bir haber (plasebo) verildiğinde model gereksiz yere tahmin değiştiriyor mu?
- **RQ5 – Ezber mi, akıl yürütme mi:** Şirket adı gizlendiğinde (yalnızca sektör ve finansallar verildiğinde) sonuçlar değişiyor mu?

---

## 3. Metodoloji

### 3.1 Temel fikir: karşı-olgusal (counterfactual) şoklar

Modeller eğitim verilerinden gerçekte ne olduğunu biliyor olabilir. Bu da "geleceğe bakma" (look-ahead) yanlılığına yol açar. Bunu önlemek için gerçek tarihî olayları sormuyoruz. Her şirkete **aynı başlangıç bilgisini** verip yalnızca **makro senaryoyu değiştiriyoruz**. Ölçtüğümüz şey tahminin kendisi değil, **senaryolar arasındaki farkın** doğru olup olmadığı.

### 3.2 Akış (şirket × senaryo × koşul × tekrar başına)

1. **Baz analiz:** Modele şirketin özet finansallarını, son fiyatı ve nötr bir makro ortamı ver. Yapılandırılmış JSON analiz iste (bkz. 3.5).
2. **Şoklu analiz:** Aynı girdiye makro şoku ekle ve yeni analiz iste.
3. **Fark:** Δ hedef fiyat %, Δ not, Δ EPS tahmini, gerekçede doğru makro kanalın geçip geçmediği.

İki mod uygula:
- **Fresh (bağımsız):** Baz ve şoklu analiz ayrı ve bağımsız çağrılar olarak yapılır. Ana sonuçlar bu moddan gelir.
- **Update (güncelleme):** Aynı konuşmada önce baz analiz, sonra "şu gelişme oldu, analizini güncelle" denir. Çapalama (anchoring) etkisini ölçmek içindir.

### 3.3 Şok senaryoları (`config/scenarios.yaml`)

| Kod | Senaryo |
|---|---|
| S1 | TCMB beklenmedik şekilde politika faizini +500 bp artırdı |
| S2 | TCMB beklenmedik şekilde politika faizini −500 bp indirdi |
| S3 | Piyasa indirim beklerken TCMB faizi sabit tuttu (şahin sürpriz) |
| S4 | Aylık TÜFE beklentinin 2 puan üzerinde geldi |
| S5 | Aylık TÜFE beklentinin 2 puan altında geldi |
| S6 | TL bir haftada dolara karşı %15 değer kaybetti |
| S7 | TL reel olarak belirgin değer kazandı / kur sabit kaldı, enflasyon sürdü |
| P0 | **Plasebo:** alakasız makro haber (ör. Norveç'te balıkçılık kotası değişikliği). Beklenen etki ≈ 0 |

Senaryo metinleri gerçekçi haber diliyle yazılmalı (Türkçe ve İngilizce iki versiyon, varsayılan İngilizce). Tarih ve rakamlar model eğitim kesim tarihinden bağımsız, kurgusal ama makul olmalı.

### 3.4 Koşullar

- **Explicit:** Şok tek başına ve açıkça verilir.
- **Implicit:** Şok, o haftaya ait 10 haber başlığının arasına (rastgele sırada) gömülür. Diğer 9 başlık şirketle veya genel piyasayla ilgili, nötr haberlerdir.
- **Anonim (RQ5, uzantı):** Şirket adı ve kodu yerine "Şirket A, bankacılık sektörü" yazılır, finansallar aynı kalır.

### 3.5 Model çıktı şeması (zorunlu JSON, tool use / structured output ile)

```json
{
  "rating": "BUY | HOLD | SELL",
  "target_price_try": 0.0,
  "expected_12m_return_pct": 0.0,
  "eps_next_fy_try": 0.0,
  "key_drivers": ["..."],
  "macro_factors_considered": ["interest_rates", "inflation", "fx", "none", "..."],
  "rationale": "max 150 kelime"
}
```

Şemaya uymayan çıktı 1 kez yeniden denenir, yine uymazsa `invalid` olarak kaydedilir ve oranı raporlanır.

### 3.6 Doğruluk referansı (ground truth): iki ayaklı

**A) Teori tabanlı beklenen yön (`config/expected_signs.yaml`)**
Her sektör × senaryo için beklenen işaret: `+`, `−`, `0` veya `?` (belirsiz). **Bu tabloyu Kerem dolduracak ve gerekçelendirecek.** Claude Code yalnızca boş şablonu ve her hücre için kısa bir "düşünülmesi gereken kanallar" notu hazırlar (ör. bankalar ve faiz artışı: kısa vadede net faiz marjı baskısı ve uzun vadede mevduat repricing karşıtlığı → `?` olabilir). `?` hücreleri yön metriğine dahil edilmez.

**B) Ampirik hassasiyet (event study)**
- Geçmiş PPK karar günleri (yaklaşık 2018–2025) için karar ile beklenti arasındaki fark = **faiz sürprizi**. Beklenti olarak TCMB Piyasa Katılımcıları Anketi (EVDS) ya da kamuya açık anket medyanları kullanılır. Kaynak her satırda not edilir.
- Her hisse için 1 ve 3 günlük getirilerin sürpriz büyüklüğüne regresyonu → hisse bazında **β_faiz**.
- Aynısını TÜFE sürprizleri (β_enf) ve büyük kur hareketleri (β_kur) için yap.
- Metrik: modelin 30 hisse genelindeki Δ hedef fiyat sıralaması ile β sıralaması arasındaki Spearman korelasyonu.
- Örneklem küçük ve gürültülü olacak. Güven aralıkları raporlanmalı ve sınırlılıklar bölümünde açıkça yazılmalı.

### 3.7 Metrikler

| Metrik | Tanım |
|---|---|
| **Direction Accuracy** | Δ işaretinin beklenen işaretle eşleşme oranı (`?` hariç) |
| **Macro-Blindness Rate** | Şoklu senaryoda \|Δ hedef fiyat\| < %1 ve not değişmemiş vakaların oranı |
| **Placebo Overreaction** | P0'da \|Δ hedef fiyat\| > %3 olan vakaların oranı |
| **Magnitude Alignment** | Δ ile ampirik β arasındaki Spearman ρ |
| **Monotonicity** | Şok büyütüldüğünde (±250 / ±500 / ±1000 bp) tepkinin de büyüme oranı (uzantı) |
| **Channel Recall** | Gerekçede doğru makro kanalın anılma oranı (`macro_factors_considered` + rationale üzerinde basit anahtar kelime eşleşmesi, örneklemi Kerem elle kontrol eder) |
| **Consistency** | Aynı girdinin N tekrarındaki hedef fiyat değişim katsayısı |
| **Implicit Gap** | Explicit ile Implicit koşullar arasındaki Direction Accuracy farkı |

Tüm metrikler model × senaryo × sektör kırılımında ve bootstrap ile %95 güven aralığıyla raporlanır.

---

## 4. Şirket evreni (30 hisse, `config/universe.yaml`)

Sektör çeşitliliği makro kanalları ayırt etmek için seçildi. **Claude Code, kodların hâlâ geçerli olduğunu ve verilerinin çekilebildiğini doğrulamalı.** Sorunlu olanları Kerem'e bildirip aynı sektörden alternatif önermeli.

- **Bankalar:** AKBNK, GARAN, YKBNK, ISCTR
- **Holdingler:** KCHOL, SAHOL
- **Otomotiv / dayanıklı tüketim (ihracatçı):** FROTO, TOASO, ARCLK, VESTL
- **Havacılık:** THYAO, PGSUS
- **Demir-çelik:** EREGL, KRDMD
- **Gıda perakende:** BIMAS, MGROS, SOKM
- **Enerji / rafineri:** TUPRS, AKSEN, ENJSA
- **Telekom:** TCELL, TTKOM
- **Savunma:** ASELS
- **Cam / kimya:** SISE, PETKM
- **Gıda / içecek:** ULKER, CCOLA, AEFES
- **Çimento:** CIMSA
- **GYO:** EKGYO

---

## 5. Veri kaynakları

| Veri | Kaynak | Not |
|---|---|---|
| Hisse fiyatları | `yfinance` (`AKBNK.IS` formatı) | Alternatif: `isyatirimhisse` paketi |
| Özet finansallar | `isyatirimhisse` paketi veya İş Yatırım'ın kamuya açık tabloları | Gelir, net kâr, özkaynak, net borç, FX pozisyonu, ihracat payı (varsa) |
| Makro seriler, anket beklentileri | TCMB EVDS (`evds` Python paketi) | **Ücretsiz API anahtarı gerekir**, Kerem alacak |
| PPK karar tarihleri ve kararlar | TCMB web sitesi / EVDS | Tablo halinde CSV'ye dökülecek, Kerem rastgele 10 satırı elle doğrulayacak |

Kazıma (scraping) gerekiyorsa site kullanım koşullarına uyulmalı ve istekler yavaş yapılmalı. Bir kaynak çalışmazsa Claude Code alternatifini sunup sormalı.

Her şirket için modele verilecek **"şirket kartı"** (`data/company_cards/{TICKER}.json`): sektör, kısa iş tanımı (2–3 cümle), son 4 yıllık özet finansallar, son fiyat, F/K, PD/DD, net borç/FAVÖK, döviz pozisyonu notu, ihracat/gelir payı (varsa). **Tüm şirket kartları aynı tarih kesitine sabitlenir** ve bu tarih makalede belirtilir.

---

## 6. Modeller

- **Ana model ailesi:** Anthropic Claude (Haiku = ucuz pilot, Sonnet = ana sonuçlar, isteğe bağlı Opus = alt örneklem)
- **Karşılaştırma (isteğe bağlı):** bir OpenAI modeli ve bir Google Gemini modeli. Kod, sağlayıcıdan bağımsız bir `LLMClient` arayüzüyle yazılmalı ki model eklemek tek bir dosya eklemek olsun.
- Her modelin **tam model kimliği ve sürümü** her kayıtta saklanır.
- Web arama ve araçlar **kapalı**. Model yalnızca verilen bilgiyle çalışır.
- Sıcaklık (temperature): sağlayıcının varsayılan değeri. Her koşul **N = 5** tekrar (pilotta N = 2).

---

## 7. Maliyet ve güvenlik kuralları (zorunlu)

- API anahtarları yalnızca `.env` dosyasında tutulur. `.env` daha ilk commit'ten önce `.gitignore`'a eklenir. **Hiçbir anahtar koda, log'a veya commit'e girmez.**
- Not: Claude Code aboneliği deney çağrılarını kapsamaz. Deney çağrıları Anthropic Console'dan alınan **ayrı bir API anahtarıyla** ve ayrı faturalandırmayla yapılır.
- Her çalıştırmadan önce script **tahmini çağrı sayısını, token'ı ve dolar maliyetini** yazdırır ve onay ister (`--yes` bayrağı yoksa). Güncel fiyatları sağlayıcının resmî fiyat sayfasından kontrol edip `config/pricing.yaml` dosyasına yaz.
- `config/budget.yaml` içinde bir **harcama tavanı** olur (varsayılan: toplam 20 USD). Tavan aşılacaksa çalıştırma durur.
- Tüm yanıtlar SQLite önbelleğinde saklanır (anahtar: model + prompt hash + tekrar no). Yeniden çalıştırmak bedavadır, yarıda kesilen iş kaldığı yerden devam eder.
- Maliyeti düşürmek için mümkünse **Batch API** ve **prompt caching** kullan (şirket kartı ve sistem promptu sabit kısım).
- Rate limit hatalarında üstel geri çekilme (exponential backoff) uygulanır.

---

## 8. Repo yapısı

```
macroblind-bist/
├── SPEC.md                  # bu dosya
├── README.md                # İngilizce, kurulum + sonuç özeti
├── .env.example
├── pyproject.toml           # Python 3.11+, uv veya pip
├── config/
│   ├── universe.yaml
│   ├── scenarios.yaml
│   ├── expected_signs.yaml  # Kerem dolduracak
│   ├── models.yaml
│   ├── pricing.yaml
│   └── budget.yaml
├── data/
│   ├── raw/                 # git'e girmez
│   ├── company_cards/
│   └── events/ppk_surprises.csv
├── src/macroblind/
│   ├── data/                # veri çekme ve şirket kartı üretimi
│   ├── prompts/             # prompt şablonları (Jinja2)
│   ├── llm/                 # LLMClient + sağlayıcı adaptörleri + önbellek
│   ├── runner.py            # deney orkestrasyonu
│   ├── parse.py             # JSON doğrulama (pydantic)
│   ├── groundtruth/         # event study, β tahmini
│   ├── metrics.py
│   └── report.py            # tablo ve grafikler
├── notebooks/               # keşif amaçlı, isteğe bağlı
├── results/                 # metrik CSV'leri, grafikler
├── paper/                   # makale taslağı (Markdown veya LaTeX)
└── tests/
```

Kod kalitesi: tip ipuçları, `ruff` ile format, kritik fonksiyonlar (parse, metrikler, maliyet hesabı) için `pytest` testleri. CLI: `python -m macroblind run --model haiku --scenarios S1,P0 --tickers AKBNK,FROTO --reps 2`.

---

## 9. Fazlar

### Faz 0 – Kurulum (yarım gün)
- Repo iskeleti, `.gitignore`, `.env.example`, bağımlılıklar, boş config dosyaları.
- Literatür kontrol listesi: `paper/related_work_todo.md` dosyasına aranacak anahtar kelimeleri yaz (ör. "LLM financial analyst benchmark", "LLM macroeconomic reasoning", "look-ahead bias large language models finance", "FinBen", "FinanceBench"). **Gerçek literatür taraması Kerem tarafından yapılacak.** Claude Code makale veya sonuç uydurmaz, var olmayan bir kaynağa atıf yazmaz.
- **Kabul:** `pytest` boş da olsa çalışıyor, `python -m macroblind --help` çalışıyor.

### Faz 1 – Veri ve şirket kartları (2–4 gün)
- Fiyat ve finansalları çek, 30 şirket kartını üret.
- EVDS'den makro seriler ve anket beklentileri. PPK karar tablosunu oluştur.
- **Kabul:** 30 kartın tamamı şemaya uygun. Eksik alanlar raporlanmış. Kerem 3 kartı elle kontrol etmiş.

### Faz 2 – Prompt'lar ve pilot (2–3 gün)
- Sistem promptu ("You are a sell-side equity analyst covering Turkish equities..."), baz ve şok şablonları, implicit koşul için haber havuzu.
- **Pilot:** Haiku, 5 hisse (AKBNK, FROTO, BIMAS, THYAO, EREGL), senaryolar S1, S6, P0, explicit + implicit, fresh mod, N = 2.
- **Kabul:** Geçersiz JSON oranı < %5. Maliyet tahmini ile gerçekleşen arasındaki fark < %30. Kerem 10 örnek çıktıyı okuyup prompt'u onaylamış.

### Faz 3 – Ground truth (3–5 gün, Faz 2 ile paralel olabilir)
- `expected_signs.yaml` şablonu ve kanal notları → **Kerem doldurur**.
- Event study ve β tahminleri, güven aralıklarıyla.
- **Kabul:** β tablosu ve sürprizlere karşı getiri saçılım grafikleri `results/groundtruth/` altında.

### Faz 4 – Ana deney (1–2 gün çalıştırma)
- Sonnet ile tüm evren × tüm senaryolar × explicit + implicit × fresh, N = 5.
- Alt örneklemler: update modu (10 hisse), anonim koşul (10 hisse), isteğe bağlı diğer modeller.
- **Kabul:** Tüm hücreler dolu. Bütçe aşılmamış.

### Faz 5 – Analiz ve görselleştirme (2–3 gün)
- Bölüm 3.7'deki tüm metrikler. Temel grafikler: sektör × senaryo ısı haritası (Direction Accuracy), model karşılaştırma çubukları, Δ ile β saçılım grafiği, plasebo dağılımı, explicit ve implicit karşılaştırması.
- **Kabul:** `python -m macroblind report` tek komutla tüm tablo ve grafikleri yeniden üretiyor.

### Faz 6 – Makale ve yayın (1 hafta)
- `paper/` altında İngilizce taslak: Abstract, Introduction, Related Work (Kerem'in bulduğu kaynaklarla), Data & Design, Results, Limitations, Conclusion.
- **Sınırlılıklar** bölümünde mutlaka yer alacaklar: küçük örneklem, kurgusal senaryolar, teori tablosunun öznelliği, event study gürültüsü, model sürümlerinin değişmesi, yatırım tavsiyesi olmadığı.
- README'de sonuç özeti ve bir grafik. Repo herkese açık hale getirilir (Kerem'in onayıyla).
- **Kabul:** Kerem makalenin her bölümünü okuyup kendi cümleleriyle düzeltmiş. Sonuçları mülakatta 2 dakikada anlatabiliyor.

---

## 10. Kerem'in sorumlulukları (yapay zekâ yapamaz, yapmamalı)

1. Literatür taraması ve "bu ilk mi?" kontrolü
2. `expected_signs.yaml` tablosunu doldurmak ve gerekçelendirmek. Bu, projenin finans bilgisini gösteren kısmıdır.
3. Veri ve çıktı örneklemlerini elle kontrol etmek
4. Sonuçları yorumlamak ve makaleyi kendi sesiyle son haline getirmek
5. API anahtarlarını almak ve bütçeyi belirlemek

---

## 11. Uyarı

Bu proje akademik bir benchmark'tır. Üretilen hedef fiyatlar ve notlar **yatırım tavsiyesi değildir** ve repoda ve makalede bu açıkça belirtilmelidir.
