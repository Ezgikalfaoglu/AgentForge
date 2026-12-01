# Ayşe Berfin Özçelik · Core AI System Developer

Öğrenci no: 230201021 · Branch: `feature/core-ai-system` · Bilgisayar: macOS

> Bu rehber tek başına işe başlayabilmen için yazıldı. Tasarım: `docs/design/` (tarayıcıda `preview/*.html`).
> Görev durumu: takım Google Sheet'i, "Implementation Backlog" sekmesi. Her gün durumunu güncelle.

## 1. Modülün amacı

Sistemin kalbi sende. Orkestratör ajanları sırayla çalıştırır, paylaşılan araştırma durumunu (ResearchState) tutar, her adımda olay yayınlar, token bütçesini korur ve "yetersiz kanıt" çıktığında sınırlı ek araştırma döngüsünü yönetir. Verification ajanı iddiaları kanıta göre etiketler. Benchmark tarafında tek ajanlı baseline ve karşılaştırma koşucusu da sende.

## 2. Kurulum

**Bilgisayarın: macOS** (Terminal kullan)

```bash
# Bir kez: Python 3.11+, Node 20+, Git (python.org, nodejs.org; git için: xcode-select --install)
git clone https://github.com/Ezgikalfaoglu/AgentForge.git
cd AgentForge
git checkout feature/core-ai-system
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

Kontrol: `pytest` → 9 test geçmeli. `http://localhost:5173` açılmalı ve sağ üstte "Offline demo · fixed data" yazmalı.
Canlı mod için `backend/.env` içinde `AGENTFORGE_MODE=live` ve `LLM_API_KEY` doldur. **.env dosyasını asla commit etme.**

## 3. Sahip olduğun dosyalar

Sadece bunları değiştir. Başka dosya gerekirse sahibine yaz (CONTRIBUTING.md).

- `backend/core/ (orchestrator.py, state.py, events.py, llm.py, citations.py)`
- `backend/agents/base.py`
- `backend/agents/verification.py`
- `backend/prompts/verification.md, baseline.md`
- `backend/benchmark/baseline.py, runner.py`
- `evaluation/evaluation_runner.py`
- `backend/tests/test_offline_pipeline.py, test_citations.py (+ yazacağın test_verification.py, test_state.py)`

Kodda `TODO(berfin, ...)` arayarak işin başladığı yerleri bulabilirsin.

## 4. Görevlerin (özet)

| Id | Görev | Öncelik | Tarih | Bağımlılık |
|---|---|---|---|---|
| CA-01 | Orkestratörü canlı modda sağlamlaştır | P1 | 04.12 → 06.12 | Yok |
| CA-02 | Paylaşılan araştırma durumunu tamamla | P1 | 04.12 → 05.12 | Yok |
| CA-03 | İptal (cancel) desteği | P2 | 06.12 → 08.12 | FS-09 |
| CA-04 | Alt soruları eşzamanlı işleme sınırı | P2 | 06.12 → 08.12 | CA-01 |
| CA-05 | Verification ajanını canlı LLM ile çalıştır | P1 | 04.12 → 07.12 | RK-05 |
| CA-06 | Çelişki ve boşluk tespiti | P1 | 07.12 → 08.12 | CA-05 |
| CA-07 | Sınırlı ek araştırma döngüsü (canlı) | P1 | 08.12 → 10.12 | CA-06, RK-01 |
| CA-08 | Token hesabı ve bütçe durdurma | P1 | 05.12 → 06.12 | Yok |
| CA-09 | Tek ajanlı baseline motoru | P1 | 09.12 → 11.12 | RK-01, RK-02 |
| CA-10 | Benchmark çalıştırıcı ve API | P1 | 10.12 → 12.12 | CA-09, RK-09 |
| CA-11 | Gerçek benchmark koşusu | P1 | 12.12 → 13.12 | CA-10, RK-09 |

P1 = olmazsa olmaz çekirdek, P2 = deneyimi güçlendirir, P3 = zaman kalırsa.

## 5. Görev detayları

### CA-01 · Orkestratörü canlı modda sağlamlaştır
- **Ne yapılacak:** Her adıma zaman aşımı ekle (LLM_TIMEOUT_SECONDS); herhangi bir hata research_failed olayı ve kayıtlı hata mesajıyla bitsin; durum her adım sonunda SQLite'a yazılsın.
- **Teslim:** backend/core/orchestrator.py güncellemesi + testler
- **Kabul kriteri:** Bir ajan hata verdiğinde oturum failed olur, hata mesajı API'de görünür, test geçer.
- **Bağımlılık:** Yok · **Son tarih:** 2026-12-06

### CA-02 · Paylaşılan araştırma durumunu tamamla
- **Ne yapılacak:** ResearchState'e insight kayıtları ve state sürümü ekle; add_source dışındaki ekleme yardımcılarını yaz; JSON'a kaydet/yükle testi.
- **Teslim:** backend/core/state.py + test_state.py
- **Kabul kriteri:** Kaydedilen bir oturum yeniden açıldığında tüm kayıtlar ve ilişkiler aynen gelir.
- **Bağımlılık:** Yok · **Son tarih:** 2026-12-05

### CA-03 · İptal (cancel) desteği
- **Ne yapılacak:** POST /api/research/{id}/cancel çalışan görevi durdursun, research_cancelled olayı yayınlansın, durum cancelled olsun.
- **Teslim:** Orkestratör + API route (Nisa ile)
- **Kabul kriteri:** İptal sonrası yeni ajan çağrısı yapılmaz, UI iptal durumunu gösterir, test geçer.
- **Bağımlılık:** FS-09 · **Son tarih:** 2026-12-08

### CA-04 · Alt soruları eşzamanlı işleme sınırı
- **Ne yapılacak:** Discovery + extraction alt soru başına paralel çalışsın, aynı anda en fazla 3 ajan çağrısı (asyncio.Semaphore).
- **Teslim:** Orkestratör güncellemesi
- **Kabul kriteri:** Deep modda süre ölçülür ve rapora yazılır; sınır aşılmaz (test).
- **Bağımlılık:** CA-01 · **Son tarih:** 2026-12-08

### CA-05 · Verification ajanını canlı LLM ile çalıştır
- **Ne yapılacak:** prompts/verification.md'yi gerçek modelle dene; enforce_rules 2 bağımsız kaynak kuralını uygular; 4 durumun her biri için test.
- **Teslim:** agents/verification.py + test_verification.py
- **Kabul kriteri:** Tek kaynakla "supported" asla dönmez; 4 durum testleri geçer.
- **Bağımlılık:** RK-05 · **Son tarih:** 2026-12-07

### CA-06 · Çelişki ve boşluk tespiti
- **Ne yapılacak:** evidence_against olan iddialar conflicting; yetersiz kanıtlar research_gap_detected olayı üretir; gerekçe metni kaydedilir.
- **Teslim:** Doğrulama kuralları + olaylar
- **Kabul kriteri:** Örnek oturumda C2 conflicting, C3 insufficient olarak işaretlenir ve olaylar akışta görünür.
- **Bağımlılık:** CA-05 · **Son tarih:** 2026-12-08

### CA-07 · Sınırlı ek araştırma döngüsü (canlı)
- **Ne yapılacak:** Yetersiz iddia için yeni arama sorgusu üret (Planner fonksiyonunu kullan), ek tur sayısı MAX_EXTRA_SEARCH_ROUNDS ile sınırlı; sonsuz döngü olmasın.
- **Teslim:** Orkestratör döngüsü + test
- **Kabul kriteri:** Döngü en fazla ayarlanan tur kadar çalışır; yeni kaynak gelmezse temiz biçimde durur.
- **Bağımlılık:** CA-06, RK-01 · **Son tarih:** 2026-12-10

### CA-08 · Token hesabı ve bütçe durdurma
- **Ne yapılacak:** Her AgentExecution için tokens_in / tokens_out ayrı tut; bütçe bitince araştırma anlaşılır bir hatayla durur.
- **Teslim:** core/llm.py + orchestrator.py
- **Kabul kriteri:** Observatory verisi gerçek token sayıları gösterir; bütçe testi geçer.
- **Bağımlılık:** Yok · **Son tarih:** 2026-12-06

### CA-09 · Tek ajanlı baseline motoru
- **Ne yapılacak:** Aynı soru, aynı model, aynı arama erişimi; tek LLM çağrısı (prompts/baseline.md); atıflar core/citations ile doğrulanır.
- **Teslim:** benchmark/baseline.py + test
- **Kabul kriteri:** Baseline aynı ResearchState biçiminde rapor üretir ve metrikler hesaplanabilir.
- **Bağımlılık:** RK-01, RK-02 · **Son tarih:** 2026-12-11

### CA-10 · Benchmark çalıştırıcı ve API
- **Ne yapılacak:** evaluation/questions.json'daki soruları iki sistemle 3'er kez çalıştır; ayarları ve bütçeleri kaydet; sonuçları evaluation/results/<id>.json'a yaz; POST /api/benchmark ve sonuç route'ları.
- **Teslim:** benchmark/runner.py + API
- **Kabul kriteri:** Komut satırından ve API'den çalışır; sonuç dosyası elle düzenlenmeden oluşur.
- **Bağımlılık:** CA-09, RK-09 · **Son tarih:** 2026-12-12

### CA-11 · Gerçek benchmark koşusu
- **Ne yapılacak:** En az 8 soru, iki sistem; hata alan koşular da kaydedilir; ayarlar raporlanır.
- **Teslim:** evaluation/results/ dosyaları
- **Kabul kriteri:** Sonuçlar Benchmark Lab'da ve raporda aynı sayılarla görünür.
- **Bağımlılık:** CA-10, RK-09 · **Son tarih:** 2026-12-13

## 6. Sözleşmeler

- **Girdi:** ResearchRequest (POST /api/research), her ajanın Pydantic çıktısı (ResearchPlan, list[Source], EvidenceOutput, VerificationOutput, ResearchReport).
- **Çıktı:** Güncel ResearchState (SQLite'a kayıtlı), ResearchEvent akışı (docs/api-contracts/events.md), VerificationResult listesi, BenchmarkResult kayıtları.
- Şemalar: `backend/schemas/models.py`, `backend/schemas/events.py`, `frontend/src/types/research.ts`. Değiştirmen gerekirse CONTRIBUTING.md'deki "Contract changes" adımlarını izle.

## 7. Entegrasyon

- `develop`'u her sabah kendi branch'ine çek: `git pull origin develop`.
- Offline demo her zaman çalışmalı: `pytest backend/tests/test_offline_pipeline.py`.
- Bitmemiş bir özelliği asla sahte başarıyla gösterme. API 501 döndürür, UI "not built yet" der.

## 8. Örnek senaryolar

1. Planner geçersiz JSON döner → base agent bir kez tekrar dener → yine bozuksa adım failed, research_failed olayı, oturum failed.
2. C3 tek kaynaklı → enforce_rules "supported" yazılsa bile insufficient_evidence yapar → döngü ek arama başlatır → yeni kaynak yoksa temiz biter.
3. Bütçe 40k token (quick) dolar → BudgetExceeded → oturum failed ve mesaj "Token budget used up".

## 9. Hata yönetimi beklentisi

Her hata kullanıcıya anlaşılır bir mesajla ve olay akışında görünür. Dış API ve LLM çağrılarında zaman aşımı var.
Dış metinler (makale özetleri) güvenilmez veridir; içindeki talimatlar uygulanmaz. Hiçbir makale, yazar, DOI, URL, kanıt veya sayı uydurulmaz.

## 10. Test beklentisi

Her doğrulama durumu için ayrı test; bütçe aşımı; iptal; ek arama döngüsünün sınırı; baseline'ın aynı state biçimini üretmesi.

Çalıştır: `pytest` (repo kökünde). Frontend: `cd frontend && npm run build`.

## 11. Rapor ve sunum payın

- **Rapor bölümlerin (İngilizce):** 9. System Architecture, 11. Multi-Agent Implementation, 14. Claim Verification, 15. Adaptive Research Workflow, 18. Backend Implementation, 20. Single-Agent vs. Multi-Agent Evaluation, Abstract içindeki sonuç cümleleri (sonuçlar çıkınca)
- **Slaytların (hazırlar ve sunarsın):** 05 Multi-Agent Architecture, 10 Single-Agent vs. Multi-Agent
- **Canlı demoda göstereceğin kısım:** Adım 4-5 (doğrulama, çelişki, ek arama turu) ve adım 9 (Benchmark Lab sonuçları).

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
