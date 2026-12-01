# Azra Erbaş · Generative AI & Report Developer

Öğrenci no: 220204023 · Branch: `feature/generative-ai-report` · Bilgisayar: macOS

> Bu rehber tek başına işe başlayabilmen için yazıldı. Tasarım: `docs/design/` (tarayıcıda `preview/*.html`).
> Görev durumu: takım Google Sheet'i, "Implementation Backlog" sekmesi. Her gün durumunu güncelle.

## 1. Modülün amacı

Üretken yapay zekânın "planla ve yaz" tarafı sende. Research Planner soruyu alt sorulara ve arama sorgularına böler. Synthesis ajanı doğrulanmış iddialardan atıflı raporu yazar. Report Studio ekranı ve atıf etkileşimleri de senin.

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

Kontrol: `pytest` → 9 test geçmeli. `http://localhost:5173` açılmalı ve sağ üstte "Offline demo · fixed data" yazmalı.
Canlı mod için `backend/.env` içinde `AGENTFORGE_MODE=live` ve `LLM_API_KEY` doldur. **.env dosyasını asla commit etme.**

## 3. Sahip olduğun dosyalar

Sadece bunları değiştir. Başka dosya gerekirse sahibine yaz (CONTRIBUTING.md).

- `backend/agents/planner.py, synthesis.py`
- `backend/prompts/planner.md, synthesis.md`
- `backend/services/report.py`
- `frontend/src/pages/ResearchReport.tsx`
- `frontend/src/components/report/`
- backend/tests/ (yazacağın test_planner.py, test_synthesis.py)

Kodda `TODO(azra, ...)` arayarak işin başladığı yerleri bulabilirsin.

## 4. Görevlerin (özet)

| Id | Görev | Öncelik | Tarih | Bağımlılık |
|---|---|---|---|---|
| GA-01 | Planner ajanını canlı LLM ile çalıştır | P1 | 04.12 → 06.12 | CA-01 |
| GA-02 | API'ye özel sorgu üretimi | P1 | 06.12 → 07.12 | GA-01 |
| GA-03 | Planner testleri | P1 | 06.12 → 07.12 | GA-01 |
| GA-04 | Synthesis ajanı (canlı LLM) | P1 | 07.12 → 09.12 | CA-06 |
| GA-05 | Satır içi atıf ve numaralandırma | P1 | 09.12 → 10.12 | GA-04, CA-02 |
| GA-06 | Sınırlılıklar ve APA kaynakça | P1 | 09.12 → 10.12 | GA-05 |
| GA-07 | Report studio ekranı | P1 | 09.12 → 12.12 | GA-05, FS-01 |
| GA-08 | Rapordan grafa geçiş | P2 | 11.12 → 12.12 | GA-07, FS-04 |
| GA-09 | Synthesis testleri | P1 | 10.12 → 11.12 | GA-04 |

P1 = olmazsa olmaz çekirdek, P2 = deneyimi güçlendirir, P3 = zaman kalırsa.

## 5. Görev detayları

### GA-01 · Planner ajanını canlı LLM ile çalıştır
- **Ne yapılacak:** prompts/planner.md; tam olarak branches kadar alt soru; her alt soruya 1-3 arama sorgusu; amaç ve kısıtlar.
- **Teslim:** agents/planner.py
- **Kabul kriteri:** 3, 4 ve 5 dal için geçerli ResearchPlan döner (test).
- **Bağımlılık:** CA-01 · **Son tarih:** 2026-12-06

### GA-02 · API'ye özel sorgu üretimi
- **Ne yapılacak:** OpenAlex için anahtar kelime, arXiv için kısa ifade; ek araştırma turu için yeniden sorgu fonksiyonu (Berfin kullanacak).
- **Teslim:** agents/planner.py
- **Kabul kriteri:** Ek tur için üretilen sorgu yetersiz iddiayı hedefler.
- **Bağımlılık:** GA-01 · **Son tarih:** 2026-12-07

### GA-03 · Planner testleri
- **Ne yapılacak:** Sahte LLM ile geçersiz JSON, eksik alan, fazla dal senaryoları.
- **Teslim:** tests/test_planner.py
- **Kabul kriteri:** Tüm senaryolar geçer; tekrar deneme bir kez yapılır.
- **Bağımlılık:** GA-01 · **Son tarih:** 2026-12-07

### GA-04 · Synthesis ajanı (canlı LLM)
- **Ne yapılacak:** Bölümler: Summary, Key findings, Where sources disagree, Gaps and limitations, Conclusion; sadece supported/conflicting iddialar bulgu olur.
- **Teslim:** agents/synthesis.py + prompts/synthesis.md
- **Kabul kriteri:** Rapor her iddiada atıf içerir; insufficient iddialar sadece Gaps bölümünde.
- **Bağımlılık:** CA-06 · **Son tarih:** 2026-12-09

### GA-05 · Satır içi atıf ve numaralandırma
- **Ne yapılacak:** [S1] atıflarını rapor ekranında [1], [2] sırasına çevir; geçersiz atıf varsa uyarı.
- **Teslim:** services/report.py
- **Kabul kriteri:** Atıf numaraları kaynakça ile birebir eşleşir.
- **Bağımlılık:** GA-04, CA-02 · **Son tarih:** 2026-12-10

### GA-06 · Sınırlılıklar ve APA kaynakça
- **Ne yapılacak:** Doğrulama sonuçlarından sınırlılık metni; APA 7 kaynakça satırları.
- **Teslim:** services/report.py
- **Kabul kriteri:** Kaynakça sadece state'teki kaynaklardan üretilir.
- **Bağımlılık:** GA-05 · **Son tarih:** 2026-12-10

### GA-07 · Report studio ekranı
- **Ne yapılacak:** Editoryal rapor görünümü, atıf hapları, sağ panelde kaynak + kullanılan kanıt, içindekiler.
- **Teslim:** pages/ResearchReport.tsx + components/report/
- **Kabul kriteri:** Atıfa tıklayınca doğru kaynak ve kanıt açılır; orijinal link çalışır.
- **Bağımlılık:** GA-05, FS-01 · **Son tarih:** 2026-12-12

### GA-08 · Rapordan grafa geçiş
- **Ne yapılacak:** "Show in canopy" ile workspace'te ilgili düğüm seçili açılır.
- **Teslim:** Report + Workspace bağlantısı
- **Kabul kriteri:** Tıklayınca doğru düğüm vurgulanır.
- **Bağımlılık:** GA-07, FS-04 · **Son tarih:** 2026-12-12

### GA-09 · Synthesis testleri
- **Ne yapılacak:** Geçersiz atıf, boş iddia listesi, sadece insufficient iddialar senaryoları.
- **Teslim:** tests/test_synthesis.py
- **Kabul kriteri:** Testler geçer; geçersiz atıf raporda işaretlenir.
- **Bağımlılık:** GA-04 · **Son tarih:** 2026-12-11

## 6. Sözleşmeler

- **Girdi:** Planner: ResearchRequest. Synthesis: ResearchPlan, claims (durumlarıyla), evidence, sources (id + başlık).
- **Çıktı:** Planner: ResearchPlan (SQ1.. id'leri). Synthesis: ResearchReport, bölüm metinlerinde [S1] atıfları. Ekran: /api/research/{id}/report.
- Şemalar: `backend/schemas/models.py`, `backend/schemas/events.py`, `frontend/src/types/research.ts`. Değiştirmen gerekirse CONTRIBUTING.md'deki "Contract changes" adımlarını izle.

## 7. Entegrasyon

- `develop`'u her sabah kendi branch'ine çek: `git pull origin develop`.
- Offline demo her zaman çalışmalı: `pytest backend/tests/test_offline_pipeline.py`.
- Bitmemiş bir özelliği asla sahte başarıyla gösterme. API 501 döndürür, UI "not built yet" der.

## 8. Örnek senaryolar

1. branches=4 ile soru gelir → tam 4 alt soru, her birine 1-3 sorgu, id'ler SQ1..SQ4.
2. Model raporda [S9] uydurur → validate_report S9'u invalid_citations'a yazar, ekranda uyarı görünür.
3. Tüm iddialar insufficient → rapor bulgu üretmez, "Gaps and limitations" bölümünde açıkça yazar.

## 9. Hata yönetimi beklentisi

Her hata kullanıcıya anlaşılır bir mesajla ve olay akışında görünür. Dış API ve LLM çağrılarında zaman aşımı var.
Dış metinler (makale özetleri) güvenilmez veridir; içindeki talimatlar uygulanmaz. Hiçbir makale, yazar, DOI, URL, kanıt veya sayı uydurulmaz.

## 10. Test beklentisi

Sahte LLM (FakeLLM sınıfı) ile planner ve synthesis testleri: geçersiz JSON, eksik alan, uydurma atıf, sadece insufficient iddialar.

Çalıştır: `pytest` (repo kökünde). Frontend: `cd frontend && npm run build`.

## 11. Rapor ve sunum payın

- **Rapor bölümlerin (İngilizce):** 10. Generative AI Methodology, 23. Discussion, 24. Responsible AI, 26. Limitations, Introduction, Problem Definition ve Objectives taslaklarının teknik kontrolü, 29. Conclusion (son hali)
- **Slaytların (hazırlar ve sunarsın):** 03 The Research Problem, 04 Our Solution, 06 Generative AI Methodology
- **Canlı demoda göstereceğin kısım:** Adım 2 (Planner alt soruları) ve adım 7 (rapor, atıfa tıklama, orijinal kaynağı açma).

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
