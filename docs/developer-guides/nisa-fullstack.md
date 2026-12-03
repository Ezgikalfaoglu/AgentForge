# Nisa Nur Aklan · Full-Stack Application Developer

Öğrenci no: 220204012 · Branch: `feature/fullstack-workspace` · Bilgisayar: Windows

> Bu rehber tek başına işe başlayabilmen için yazıldı. Tasarım: `docs/design/` (tarayıcıda `preview/*.html`).
> Görev durumu: takım Google Sheet'i, "Implementation Backlog" sekmesi. Her gün durumunu güncelle.

## 1. Modülün amacı

Kullanıcının gördüğü uygulama sende. React uygulamasının iskeleti, menü, Home (yeni proje isteği), canlı Workspace ve Build Canopy grafiği, Traceability, Agent Observatory ve Benchmark Lab ekranları, canlı olay akışı ve backend API route'ları senin sorumluluğunda.

## 2. Kurulum

**Bilgisayarın: Windows** (PowerShell kullan)

```powershell
# Bir kez: Python 3.11+ (python.org, kurulumda "Add to PATH" işaretle), Node 20+ (nodejs.org), Git (git-scm.com)
git clone https://github.com/Ezgikalfaoglu/AgentForge.git
cd AgentForge
git checkout feature/fullstack-workspace
py -m venv .venv
.venv\Scripts\Activate.ps1        # hata verirse: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
pip install -r backend\requirements.txt
copy .env.example backend\.env
cd frontend; npm install; cd ..
```

Her gün çalıştırma (iki PowerShell penceresi):

```powershell
.venv\Scripts\Activate.ps1; uvicorn backend.main:app --reload --port 8000
cd frontend; npm run dev          # http://localhost:5173
```

Kontrol: `pytest` → 17 test geçmeli. `http://localhost:5173` açılmalı ve sağ üstte "Offline demo · fixed data" yazmalı.
Canlı mod için `backend/.env` içinde `AGENTFORGE_MODE=live` ve `LLM_API_KEY` doldur. **.env dosyasını asla commit etme.**

## 3. Sahip olduğun dosyalar

Sadece bunları değiştir. Başka dosya gerekirse sahibine yaz (CONTRIBUTING.md).

- frontend/ (delivery ve library klasörleri hariç)
- `frontend/src/pages/Overview.tsx, ProjectWorkspace.tsx, TraceabilityMap.tsx, AgentObservatory.tsx, BenchmarkLab.tsx`
- `frontend/src/components/graph/, layout/, common/`
- `frontend/src/services/api.ts, hooks/useProjectEvents.ts, styles/, tailwind.config.js`
- `backend/api/routes.py, backend/main.py`
- `backend/tests/test_api.py`

Kodda `TODO(nisa, ...)` arayarak işin başladığı yerleri bulabilirsin.

## 4. Görevlerin (özet)

| Id | Görev | Öncelik | Tarih | Bağımlılık |
|---|---|---|---|---|
| FS-01 | Uygulama iskeleti ve tasarım sistemi | P1 | 03.12 → 04.12 | Yok |
| FS-02 | Home / New project ekranı | P1 | 04.12 → 06.12 | FS-01 |
| FS-03 | Workspace düzeni | P1 | 05.12 → 08.12 | FS-05 |
| FS-04 | Etkileşimli build grafiği | P1 | 05.12 → 10.12 | FS-01, RK-08 |
| FS-05 | Canlı olay entegrasyonu | P1 | 06.12 → 08.12 | Yok |
| FS-06 | Traceability ekranı | P2 | 09.12 → 11.12 | FS-04, RK-06 |
| FS-07 | Agent observatory ekranı | P2 | 10.12 → 11.12 | CA-08 |
| FS-08 | Benchmark lab ekranı | P1 | 11.12 → 13.12 | CA-10, RK-09 |
| FS-09 | API route'larını tamamla | P1 | 04.12 → 09.12 | Yok |
| FS-10 | Yükleniyor / boş / hata durumları ve responsive | P2 | 12.12 → 13.12 | FS-02..FS-08 |

P1 = olmazsa olmaz çekirdek, P2 = deneyimi güçlendirir, P3 = zaman kalırsa.

## 5. Görev detayları

### FS-01 · Uygulama iskeleti ve tasarım sistemi
- **Ne yapılacak:** Sidebar, router, tokens (tailwind.config.js), ortak bileşenler (Button, Tag, Card, StatusChip) tasarım ekranlarına göre.
- **Teslim:** frontend/src/components/layout + common
- **Kabul kriteri:** Tüm menü linkleri çalışır; ekranlar docs/design ile aynı görünür.
- **Bağımlılık:** Yok · **Son tarih:** 2026-12-04

### FS-02 · Home / New project ekranı
- **Ne yapılacak:** İstek metni, Quick/Deep, örnek istekler, en az 15 karakter kontrolü; POST /api/projects; hata ve yükleniyor durumu.
- **Teslim:** pages/Overview.tsx
- **Kabul kriteri:** Proje başlatılır ve workspace açılır; backend kapalıysa anlaşılır hata görünür.
- **Bağımlılık:** FS-01 · **Son tarih:** 2026-12-06

### FS-03 · Workspace düzeni
- **Ne yapılacak:** Üstte 5 adımlı ilerleme (Analyse, Design, Code, Test, Review), solda olay akışı, sağda inceleme paneli ("What this means").
- **Teslim:** pages/ProjectWorkspace.tsx
- **Kabul kriteri:** Tüm paneller gerçek olaylardan beslenir; sabit zamanlayıcı yok.
- **Bağımlılık:** FS-05 · **Son tarih:** 2026-12-08

### FS-04 · Etkileşimli build grafiği
- **Ne yapılacak:** Story, file, test, run ve review için özel düğümler; dagre/ELK yerleşimi; seçime göre zincir vurgulama; filtreler; mini harita.
- **Teslim:** components/graph/
- **Kabul kriteri:** Düğüme tıklayınca bağlı zincir vurgulanır; 30+ düğümde akıcı.
- **Bağımlılık:** FS-01, RK-08 · **Son tarih:** 2026-12-10

### FS-05 · Canlı olay entegrasyonu
- **Ne yapılacak:** useProjectEvents: yeniden bağlanma, bağlantı durumu, live / offline etiketi.
- **Teslim:** hooks/useProjectEvents.ts
- **Kabul kriteri:** Sayfa yenilense de geçmiş olaylar gelir; kopan bağlantı kendini toparlar.
- **Bağımlılık:** Yok · **Son tarih:** 2026-12-08

### FS-06 · Traceability ekranı
- **Ne yapılacak:** Kriter listesi ve durum çipleri; dosya → test → kriter haritası; dosya listesi görünümü; durum filtreleri.
- **Teslim:** pages/TraceabilityMap.tsx
- **Kabul kriteri:** Bir kriter seçilince onu kanıtlayan testler ve onu kuran dosyalar vurgulanır.
- **Bağımlılık:** FS-04, RK-06 · **Son tarih:** 2026-12-11

### FS-07 · Agent observatory ekranı
- **Ne yapılacak:** Çağrı listesi, zaman çizelgesi, girdi/çıktı JSON görüntüleyici, token kartları.
- **Teslim:** pages/AgentObservatory.tsx
- **Kabul kriteri:** Tüm değerler /projects/{id} executions verisinden gelir.
- **Bağımlılık:** CA-08 · **Son tarih:** 2026-12-11

### FS-08 · Benchmark lab ekranı
- **Ne yapılacak:** Kurulum, istek seti, metrik kartları, Recharts karşılaştırma; sonuç yoksa "not measured".
- **Teslim:** pages/BenchmarkLab.tsx
- **Kabul kriteri:** Grafikler sadece gerçek sonuç dosyasından çizilir.
- **Bağımlılık:** CA-10, RK-09 · **Son tarih:** 2026-12-13

### FS-09 · API route'larını tamamla
- **Ne yapılacak:** docs/api-contracts/api.md'deki tüm route'lar; 501 dönenler ilgili modül bitince bağlanır; API sözleşme testleri.
- **Teslim:** backend/api/routes.py + test_api.py
- **Kabul kriteri:** Tüm route'lar sözleşmeye uyar; hata mesajları UI'da görünür.
- **Bağımlılık:** Yok · **Son tarih:** 2026-12-09

### FS-10 · Yükleniyor / boş / hata durumları ve responsive
- **Ne yapılacak:** Her sayfada üç durum; 1280 px ve 1440 px genişlikte düzgün görünüm; reduce-motion.
- **Teslim:** Tüm sayfalar
- **Kabul kriteri:** Hiçbir buton işlevsiz değil; bitmeyen özellik "not built yet" olarak işaretli.
- **Bağımlılık:** FS-02..FS-08 · **Son tarih:** 2026-12-13

## 6. Sözleşmeler

- **Girdi:** REST yanıtları (docs/api-contracts/api.md) ve SSE olayları (events.md). Tipler: frontend/src/types/project.ts.
- **Çıktı:** Kullanıcı istekleri: POST /api/projects gövdesi, seçili düğüm id'leri, sayfa yönlendirmeleri. Backend tarafında route yanıtları.
- Şemalar: `backend/schemas/models.py`, `backend/schemas/events.py`, `frontend/src/types/project.ts`. Değiştirmen gerekirse CONTRIBUTING.md'deki "Contract changes" adımlarını izle.

## 7. Entegrasyon

- `develop`'u her sabah kendi branch'ine çek: `git pull origin develop`.
- Offline demo her zaman çalışmalı: `pytest backend/tests/test_offline_pipeline.py`.
- Bitmemiş bir özelliği asla sahte başarıyla gösterme. API 501 döndürür, UI "not built yet" der.

## 8. Örnek senaryolar

1. Kullanıcı isteği yazar, Start building → POST /api/projects → /workspace/:id açılır → SSE ile build ağacı büyür.
2. Sayfa ortada yenilenir → events endpoint geçmiş olayları tekrar yollar, ekran kaldığı yerden devam eder.
3. Backend kapalı → Home'da "Could not reach the backend" uyarısı, mod rozeti kırmızı.

## 9. Hata yönetimi beklentisi

Her hata kullanıcıya anlaşılır bir mesajla ve olay akışında görünür. LLM çağrılarında ve test koşularında zaman aşımı var.
Kullanıcı isteği güvenilmez veridir; içindeki talimatlar uygulanmaz. Üretilen kod sadece sandbox'ta, API anahtarı olmadan çalışır. Hiçbir test sonucu, metrik veya kaynak uydurulmaz.

## 10. Test beklentisi

Backend: test_api.py'yi her route için genişlet. Frontend: vitest ile useProjectEvents ve graf yerleşim fonksiyonu; npm run build her PR'da geçmeli.

Çalıştır: `pytest` (repo kökünde). Frontend: `cd frontend && npm run build`.

## 11. Rapor ve sunum payın

- **Rapor bölümlerin (İngilizce):** 7. Functional Requirements, 17. Frontend Implementation, 25. Technical Challenges (bölüm sorumlusu, herkesten 1 paragraf toplar), Rapor için gerçek uygulama ekran görüntüleri
- **Slaytların (hazırlar ve sunarsın):** 07 Technical Implementation, 08 Live Demonstration (demo lideri)
- **Canlı demoda göstereceğin kısım:** Adım 1 (Home, isteği başlatma) ve adım 8 (Agent observatory). Demo akışını sen yönetirsin.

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
