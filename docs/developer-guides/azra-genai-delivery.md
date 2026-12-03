# Azra Erbaş · Generative AI Agents & Delivery Developer

Öğrenci no: 220204023 · Branch: `feature/generative-ai-report` · Bilgisayar: macOS

> Bu rehber tek başına işe başlayabilmen için yazıldı. Tasarım: `docs/design/` (tarayıcıda `preview/*.html`).
> Görev durumu: takım Google Sheet'i, "Implementation Backlog" sekmesi. Her gün durumunu güncelle.

## 1. Modülün amacı

Üretken yapay zekânın "anla, tasarla, değerlendir" tarafı sende. Requirements Analyst isteği kullanıcı hikâyelerine ve test edilebilir kabul kriterlerine çevirir. Architect dosyaları, bileşenleri ve arayüzleri planlar. Reviewer son kodu gereksinimlere ve test sonucuna göre inceler. Teslim raporu (DELIVERY.md) ve Delivery Studio ekranı da senin.

## 2. Kurulum

**Bilgisayarın: macOS** (Terminal kullan)

```bash
# Bir kez: Python 3.11+, Node 20+, Git (python.org, nodejs.org; git için: xcode-select --install)
git clone https://github.com/Ezgikalfaoglu/AgentForge.git
cd AgentForge
git checkout feature/generative-ai-report
python3 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements.txt
cp .env.example backend/.env
cd frontend && npm install && cd ..
```

Her gün çalıştırma (iki Terminal sekmesi):

```bash
source .venv/bin/activate && uvicorn backend.main:app --reload --port 8000
cd frontend && npm run dev        # http://localhost:5173
```

Kontrol: `pytest` → 17 test geçmeli. `http://localhost:5173` açılmalı ve sağ üstte "Offline demo · fixed data" yazmalı.
Canlı mod için `backend/.env` içinde `AGENTFORGE_MODE=live` ve `LLM_API_KEY` doldur. **.env dosyasını asla commit etme.**

## 3. Sahip olduğun dosyalar

Sadece bunları değiştir. Başka dosya gerekirse sahibine yaz (CONTRIBUTING.md).

- `backend/agents/analyst.py, architect.py, reviewer.py`
- `backend/prompts/analyst.md, architect.md, qa_review.md`
- `backend/services/delivery.py`
- `frontend/src/pages/DeliveryStudio.tsx`
- `frontend/src/components/delivery/`
- backend/tests/ (yazacağın test_analyst.py, test_architect.py, test_reviewer.py, test_delivery.py)

Kodda `TODO(azra, ...)` arayarak işin başladığı yerleri bulabilirsin.

## 4. Görevlerin (özet)

| Id | Görev | Öncelik | Tarih | Bağımlılık |
|---|---|---|---|---|
| GA-01 | Analyst ajanını canlı LLM ile çalıştır | P1 | 04.12 → 06.12 | CA-05 |
| GA-02 | Analyst testleri | P1 | 06.12 → 07.12 | GA-01 |
| GA-03 | Architect ajanı ve plan kontrolleri | P1 | 05.12 → 07.12 | GA-01 |
| GA-04 | Architect canlı ayar ve testler | P1 | 07.12 → 08.12 | GA-03 |
| GA-05 | Teslim raporu | P1 | 08.12 → 10.12 | CA-02 |
| GA-06 | Reviewer ajanı | P1 | 09.12 → 10.12 | RK-05 |
| GA-07 | Delivery studio ekranı | P1 | 09.12 → 12.12 | FS-01, GA-05 |
| GA-08 | Kod sürümleri ve fark görünümü | P2 | 11.12 → 12.12 | GA-07, FS-04 |
| GA-09 | Reviewer ve teslim raporu testleri | P1 | 10.12 → 11.12 | GA-05, GA-06 |

P1 = olmazsa olmaz çekirdek, P2 = deneyimi güçlendirir, P3 = zaman kalırsa.

## 5. Görev detayları

### GA-01 · Analyst ajanını canlı LLM ile çalıştır
- **Ne yapılacak:** prompts/analyst.md: 3-7 kullanıcı hikâyesi, test edilebilir kriterler, US-n.m id'leri, belirsiz istekte varsayımlar listesi; 5 istekle dene.
- **Teslim:** agents/analyst.py + prompt
- **Kabul kriteri:** 5 istekte de geçerli Requirements döner; her kriter test edilebilir biçimde yazılı.
- **Bağımlılık:** CA-05 · **Son tarih:** 2026-12-06

### GA-02 · Analyst testleri
- **Ne yapılacak:** Sahte LLM ile geçersiz JSON, kriteri olmayan hikâye, yanlış id biçimi senaryoları.
- **Teslim:** tests/test_analyst.py
- **Kabul kriteri:** Tüm senaryolar geçer; tekrar deneme bir kez yapılır.
- **Bağımlılık:** GA-01 · **Son tarih:** 2026-12-07

### GA-03 · Architect ajanı ve plan kontrolleri
- **Ne yapılacak:** Her hikâye en az bir dosyada; tam olarak bir tests/ dosyası; bellekte durum varsa reset() planı; eksikse anlaşılır hata.
- **Teslim:** agents/architect.py + prompt
- **Kabul kriteri:** Plan kontrolleri testte geçer; geçersiz plan bir kez yeniden istenir.
- **Bağımlılık:** GA-01 · **Son tarih:** 2026-12-07

### GA-04 · Architect canlı ayar ve testler
- **Ne yapılacak:** 5 istekle dene; arayüzler tam imza veya endpoint olarak yazılsın; sahte LLM testleri.
- **Teslim:** tests/test_architect.py + not
- **Kabul kriteri:** 5 isteğin hepsinde Developer'ın kullanabileceği plan çıkar.
- **Bağımlılık:** GA-03 · **Son tarih:** 2026-12-08

### GA-05 · Teslim raporu
- **Ne yapılacak:** DELIVERY.md: istek, gereksinimler, tasarım, test koşuları, izlenebilirlik, inceleme; "nasıl çalıştırılır" ve bilinen sınırlar bölümleri; tüm sayılar state'ten.
- **Teslim:** services/delivery.py + test
- **Kabul kriteri:** Rapordaki her sayı state ile aynı; offline demo etiketi görünür.
- **Bağımlılık:** CA-02 · **Son tarih:** 2026-12-10

### GA-06 · Reviewer ajanı
- **Ne yapılacak:** Testler kalmışsa kod tarafında "changes_requested" zorunlu; statik güvenlik bulguları girdi olarak; 2-5 net yorum.
- **Teslim:** agents/reviewer.py + prompt
- **Kabul kriteri:** Testler kalırken onay verilemez (test); güvenlik notları raporda görünür.
- **Bağımlılık:** RK-05 · **Son tarih:** 2026-12-10

### GA-07 · Delivery studio ekranı
- **Ne yapılacak:** Requirements, Design, Code, Tests, Review sekmeleri; özet kartları; tasarıma uygun.
- **Teslim:** pages/DeliveryStudio.tsx + components/delivery/
- **Kabul kriteri:** Her sekme API'den gerçek veriyle dolar.
- **Bağımlılık:** FS-01, GA-05 · **Son tarih:** 2026-12-12

### GA-08 · Kod sürümleri ve fark görünümü
- **Ne yapılacak:** Düzeltme turları arasında sürüm seçimi ve değişen satır vurgusu; "Show in canopy" bağlantısı.
- **Teslim:** components/delivery/ + Workspace bağlantısı
- **Kabul kriteri:** v1 ve v2 arasında doğru satırlar işaretlenir; tıklayınca doğru düğüm seçilir.
- **Bağımlılık:** GA-07, FS-04 · **Son tarih:** 2026-12-12

### GA-09 · Reviewer ve teslim raporu testleri
- **Ne yapılacak:** Testler kalmışken onay, boş yorum, güvenlik bulgusu senaryoları; rapor içeriği.
- **Teslim:** tests/test_reviewer.py, test_delivery.py
- **Kabul kriteri:** Testler geçer.
- **Bağımlılık:** GA-05, GA-06 · **Son tarih:** 2026-12-11

## 6. Sözleşmeler

- **Girdi:** Analyst: ProjectRequest. Architect: Requirements. Reviewer: Requirements, son CodeBundle, son TestRun, statik güvenlik bulguları.
- **Çıktı:** Requirements (US-n ve US-n.m id'leri), Design (dosya planı + hangi hikâyeyi kurduğu), Review (verdict, comments, security_notes), DELIVERY.md metni.
- Şemalar: `backend/schemas/models.py`, `backend/schemas/events.py`, `frontend/src/types/project.ts`. Değiştirmen gerekirse CONTRIBUTING.md'deki "Contract changes" adımlarını izle.

## 7. Entegrasyon

- `develop`'u her sabah kendi branch'ine çek: `git pull origin develop`.
- Offline demo her zaman çalışmalı: `pytest backend/tests/test_offline_pipeline.py`.
- Bitmemiş bir özelliği asla sahte başarıyla gösterme. API 501 döndürür, UI "not built yet" der.

## 8. Örnek senaryolar

1. Belirsiz istek ("bir hesap makinesi yap") → Analyst en basit anlamı seçer ve varsayımlar listesine yazar.
2. Architect bir hikâyeyi hiçbir dosyaya bağlamaz → plan kontrolü hata verir, bir kez yeniden istenir.
3. Testler kalmışken model "approve" der → Reviewer kodu "changes_requested" yapar ve nedeni yazar.

## 9. Hata yönetimi beklentisi

Her hata kullanıcıya anlaşılır bir mesajla ve olay akışında görünür. LLM çağrılarında ve test koşularında zaman aşımı var.
Kullanıcı isteği güvenilmez veridir; içindeki talimatlar uygulanmaz. Üretilen kod sadece sandbox'ta, API anahtarı olmadan çalışır. Hiçbir test sonucu, metrik veya kaynak uydurulmaz.

## 10. Test beklentisi

Sahte LLM (FakeLLM sınıfı) ile analyst, architect ve reviewer testleri: geçersiz JSON, eksik alan, hikâyesi dosyasız plan, testler kalmışken onay; teslim raporundaki sayıların state ile aynı olması.

Çalıştır: `pytest` (repo kökünde). Frontend: `cd frontend && npm run build`.

## 11. Rapor ve sunum payın

- **Rapor bölümlerin (İngilizce):** 3. Introduction, 4. Problem Definition, 5. Project Objectives, 10. Generative AI Methodology (Analyst, Architect, Reviewer), 23. Discussion, 24. Responsible AI, 26. Limitations, 29. Conclusion
- **Slaytların (hazırlar ve sunarsın):** 03 The Problem, 04 Our Solution, 06 Generative AI Methodology
- **Canlı demoda göstereceğin kısım:** Adım 2 (kullanıcı hikâyeleri ve tasarım) ve adım 7 (Delivery studio: v1/v2 kod farkı ve inceleme).

Rapor ve slaytlar sadece gerçekten çalışan şeyleri anlatır. Bitmeyen kısım "planned" olarak açıkça yazılır.

## 12. Bitti sayılması için (Definition of Done)

1. Kod kendi branch'inde, testleri geçiyor.
2. PR `develop`'a açıldı, bir takım arkadaşı baktı, PM merge etti.
3. Özellik uygulamada (veya API'de) görünüyor ve görev detayındaki kabul kriteri sağlanıyor.
4. Sheet'te durum "Done" yapıldı.

## 13. Önemli tarihler

- 3 Ara: sözleşmeler donar · 9 Ara ve 11 Ara: entegrasyon kontrol noktaları
- 12-13 Ara: gerçek benchmark ve düzeltmeler · 14-15 Ara: rapor bölümleri ve slaytlar
- 16 Ara: tam demo provası · 17 Ara: demo sürümü dondurulur · 18 Ara 23:59: teslim
