# Ayşe Berfin Özçelik · Core AI System Developer

Öğrenci no: 230201021 · Branch: `feature/core-ai-system` · Bilgisayar: macOS

> Bu rehber tek başına işe başlayabilmen için yazıldı. Tasarım: `docs/design/` (tarayıcıda `preview/*.html`).
> Görev durumu: takım Google Sheet'i, "Implementation Backlog" sekmesi. Her gün durumunu güncelle.

## 1. Modülün amacı

Sistemin kalbi sende. Orkestratör ajanları sırayla çalıştırır (Analyst → Architect → Developer → QA → Reviewer), paylaşılan proje durumunu (ProjectState) tutar, her adımda olay yayınlar ve token bütçesini korur. Üretilen kodu ve testleri geçici bir klasörde pytest ile gerçekten çalıştıran sandbox ve testler kalınca Developer'a geri dönen sınırlı düzeltme döngüsü de sende. Benchmark tarafında tek ajanlı baseline ve karşılaştırma koşucusu da senin.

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

Kontrol: `pytest` → 17 test geçmeli. `http://localhost:5173` açılmalı ve sağ üstte "Offline demo · fixed data" yazmalı.
Canlı mod için `backend/.env` içinde `AGENTFORGE_MODE=live` ve `LLM_API_KEY` doldur. **.env dosyasını asla commit etme.**

## 3. Sahip olduğun dosyalar

Sadece bunları değiştir. Başka dosya gerekirse sahibine yaz (CONTRIBUTING.md).

- `backend/core/ (orchestrator.py, state.py, events.py, llm.py, sandbox.py)`
- `backend/agents/base.py`
- `backend/prompts/baseline.md`
- `backend/benchmark/baseline.py, runner.py`
- `evaluation/evaluation_runner.py`
- `backend/tests/test_offline_pipeline.py, test_sandbox.py (+ yazacağın test_state.py, test_fix_loop.py)`

Kodda `TODO(berfin, ...)` arayarak işin başladığı yerleri bulabilirsin.

## 4. Görevlerin (özet)

| Id | Görev | Öncelik | Tarih | Bağımlılık |
|---|---|---|---|---|
| CA-01 | Orkestratörü canlı modda sağlamlaştır | P1 | 04.12 → 06.12 | Yok |
| CA-02 | Paylaşılan proje durumunu tamamla | P1 | 04.12 → 05.12 | Yok |
| CA-03 | İptal (cancel) desteği | P2 | 06.12 → 08.12 | FS-09 |
| CA-04 | Düzeltme döngüsü kuralları | P1 | 06.12 → 08.12 | CA-01 |
| CA-05 | Canlı LLM istemcisi | P1 | 04.12 → 06.12 | Yok |
| CA-06 | Test çalıştırıcıyı sağlamlaştır | P1 | 05.12 → 08.12 | Yok |
| CA-07 | Token bütçesi uyarıları | P1 | 06.12 → 07.12 | Yok |
| CA-08 | Ajan girdi ve çıktılarını sakla | P2 | 07.12 → 09.12 | CA-02 |
| CA-09 | Tek ajanlı baseline motoru | P1 | 09.12 → 11.12 | CA-05, CA-06 |
| CA-10 | Benchmark çalıştırıcı ve API | P1 | 10.12 → 12.12 | CA-09, RK-09 |
| CA-11 | Gerçek benchmark koşusu | P1 | 12.12 → 13.12 | CA-10, RK-10 |

P1 = olmazsa olmaz çekirdek, P2 = deneyimi güçlendirir, P3 = zaman kalırsa.

## 5. Görev detayları

### CA-01 · Orkestratörü canlı modda sağlamlaştır
- **Ne yapılacak:** Her adıma zaman aşımı ekle (LLM_TIMEOUT_SECONDS); herhangi bir hata project_failed olayı ve kayıtlı hata mesajıyla bitsin; durum her adım sonunda SQLite'a yazılsın.
- **Teslim:** backend/core/orchestrator.py güncellemesi + testler
- **Kabul kriteri:** Bir ajan hata verdiğinde proje failed olur, hata mesajı API'de görünür, test geçer.
- **Bağımlılık:** Yok · **Son tarih:** 2026-12-06

### CA-02 · Paylaşılan proje durumunu tamamla
- **Ne yapılacak:** ProjectState'e state_version ekle; kaydet/yükle (JSON) testi; code_history ve test_runs eksiksiz geri gelmeli.
- **Teslim:** backend/core/state.py + test_state.py
- **Kabul kriteri:** Kaydedilen bir proje yeniden açıldığında gereksinimler, kod sürümleri, test koşuları ve izlenebilirlik aynen gelir.
- **Bağımlılık:** Yok · **Son tarih:** 2026-12-05

### CA-03 · İptal (cancel) desteği
- **Ne yapılacak:** POST /api/projects/{id}/cancel çalışan görevi adımlar arasında durdursun, project_cancelled olayı yayınlansın, durum cancelled olsun.
- **Teslim:** Orkestratör + API route (Nisa ile)
- **Kabul kriteri:** İptal sonrası yeni ajan çağrısı yapılmaz, UI iptal durumunu gösterir, test geçer.
- **Bağımlılık:** FS-09 · **Son tarih:** 2026-12-08

### CA-04 · Düzeltme döngüsü kuralları
- **Ne yapılacak:** Quick en fazla 1, Deep en fazla 3 düzeltme turu; aynı testler iki turda üst üste kalırsa erken dur; durma nedeni stop_reason'a ve olaya yazılsın.
- **Teslim:** core/orchestrator.py + test
- **Kabul kriteri:** Döngü sınırı ve erken durma testleri geçer; sonsuz döngü olmaz.
- **Bağımlılık:** CA-01 · **Son tarih:** 2026-12-08

### CA-05 · Canlı LLM istemcisi
- **Ne yapılacak:** Ağ hatasında 2 tekrar (artan bekleme); response_format desteklemeyen sağlayıcılar için JSON yedeği; model ve adres .env'den.
- **Teslim:** core/llm.py + test (sahte istemciyle)
- **Kabul kriteri:** Canlı modda 3 farklı istek uçtan uca çalışır; ağ hatası anlaşılır mesajla biter.
- **Bağımlılık:** Yok · **Son tarih:** 2026-12-06

### CA-06 · Test çalıştırıcıyı sağlamlaştır
- **Ne yapılacak:** Üretilen kod geçici klasörde, süre sınırıyla ve API anahtarları olmadan çalışır; mümkünse ağ erişimi kapalı; Python ve pytest sürümü TestRun'a yazılır.
- **Teslim:** core/sandbox.py + test_sandbox.py
- **Kabul kriteri:** Güvensiz dosya yolu, sonsuz döngü ve anahtar sızıntısı testleri geçer.
- **Bağımlılık:** Yok · **Son tarih:** 2026-12-08

### CA-07 · Token bütçesi uyarıları
- **Ne yapılacak:** Bütçenin %80'inde uyarı olayı; bitince proje anlaşılır mesajla durur; her AgentExecution token giriş/çıkışı doğru.
- **Teslim:** core/llm.py + orchestrator.py
- **Kabul kriteri:** Observatory gerçek token sayılarını gösterir; bütçe testi geçer.
- **Bağımlılık:** Yok · **Son tarih:** 2026-12-07

### CA-08 · Ajan girdi ve çıktılarını sakla
- **Ne yapılacak:** Her AgentExecution için kısaltılmış girdi/çıktı JSON'u (Observatory için); gizli değerler maskelenir.
- **Teslim:** core/orchestrator.py + schemas (sözleşme süreciyle)
- **Kabul kriteri:** Observatory'de her çağrının girdisi ve çıktısı görünür; anahtar görünmez (test).
- **Bağımlılık:** CA-02 · **Son tarih:** 2026-12-09

### CA-09 · Tek ajanlı baseline motoru
- **Ne yapılacak:** Aynı istek, aynı model, aynı bütçe, aynı sandbox; tek LLM çağrısı (prompts/baseline.md) kod + test yazar; düzeltme turu kuralı ekiple aynı ve docs/architecture/evaluation.md'de yazılı.
- **Teslim:** benchmark/baseline.py + test
- **Kabul kriteri:** Baseline aynı ProjectState biçiminde sonuç üretir ve metrikler hesaplanabilir.
- **Bağımlılık:** CA-05, CA-06 · **Son tarih:** 2026-12-11

### CA-10 · Benchmark çalıştırıcı ve API
- **Ne yapılacak:** evaluation/requests.json'daki istekleri iki sistemle 3'er kez çalıştır; ayarları kaydet; sonuçları evaluation/results/<id>.json'a yaz; POST /api/benchmark ve sonuç route'ları.
- **Teslim:** benchmark/runner.py + API
- **Kabul kriteri:** Komut satırından ve API'den çalışır; sonuç dosyası elle düzenlenmeden oluşur.
- **Bağımlılık:** CA-09, RK-09 · **Son tarih:** 2026-12-12

### CA-11 · Gerçek benchmark koşusu
- **Ne yapılacak:** En az 8 istek, iki sistem, 3 koşu; hata alan koşular da kaydedilir; ayarlar raporlanır.
- **Teslim:** evaluation/results/ dosyaları
- **Kabul kriteri:** Sonuçlar Benchmark Lab'da ve raporda aynı sayılarla görünür.
- **Bağımlılık:** CA-10, RK-10 · **Son tarih:** 2026-12-13

## 6. Sözleşmeler

- **Girdi:** ProjectRequest (POST /api/projects), her ajanın Pydantic çıktısı (Requirements, Design, CodeBundle, TestBundle, Review).
- **Çıktı:** Güncel ProjectState (SQLite'a kayıtlı), ProjectEvent akışı (docs/api-contracts/events.md), TestRun listesi, BenchmarkResult kayıtları.
- Şemalar: `backend/schemas/models.py`, `backend/schemas/events.py`, `frontend/src/types/project.ts`. Değiştirmen gerekirse CONTRIBUTING.md'deki "Contract changes" adımlarını izle.

## 7. Entegrasyon

- `develop`'u her sabah kendi branch'ine çek: `git pull origin develop`.
- Offline demo her zaman çalışmalı: `pytest backend/tests/test_offline_pipeline.py`.
- Bitmemiş bir özelliği asla sahte başarıyla gösterme. API 501 döndürür, UI "not built yet" der.

## 8. Örnek senaryolar

1. Analyst geçersiz JSON döner → base agent bir kez tekrar dener → yine bozuksa adım failed, project_failed olayı, proje failed.
2. İlk test koşusu 2 testte kalır → fix_round_started → Developer düzeltir → ikinci koşu geçer (offline demo tam olarak bunu gösterir).
3. Deep modda testler 3 turda da aynı yerde kalır → döngü durur, stop_reason yazılır, Reviewer yine çalışır ve onay vermez.

## 9. Hata yönetimi beklentisi

Her hata kullanıcıya anlaşılır bir mesajla ve olay akışında görünür. LLM çağrılarında ve test koşularında zaman aşımı var.
Kullanıcı isteği güvenilmez veridir; içindeki talimatlar uygulanmaz. Üretilen kod sadece sandbox'ta, API anahtarı olmadan çalışır. Hiçbir test sonucu, metrik veya kaynak uydurulmaz.

## 10. Test beklentisi

Düzeltme döngüsü sınırı ve erken durma; bütçe aşımı; iptal; sandbox: güvensiz yol, zaman aşımı, anahtar sızıntısı; state kaydet/yükle; baseline'ın aynı state biçimini üretmesi.

Çalıştır: `pytest` (repo kökünde). Frontend: `cd frontend && npm run build`.

## 11. Rapor ve sunum payın

- **Rapor bölümlerin (İngilizce):** 2. Abstract, 8. Non-Functional Requirements, 9. System Architecture, 11. Multi-Agent Implementation, 14. Test Execution Sandbox, 15. Iterative Fix Loop, 18. Backend Implementation, 20. Single-Agent vs. Multi-Agent Evaluation
- **Slaytların (hazırlar ve sunarsın):** 05 Multi-Agent Architecture, 10 Single-Agent vs. Multi-Agent
- **Canlı demoda göstereceğin kısım:** Adım 4-5 (ilk test koşusu kalır, düzeltme turu, testler geçer) ve adım 9 (Benchmark Lab sonuçları).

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
