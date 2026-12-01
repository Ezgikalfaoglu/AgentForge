# Melike Şahin · Application Features Developer

Öğrenci no: 220204019 · Branch: `feature/library-export` · Bilgisayar: macOS

> Bu rehber tek başına işe başlayabilmen için yazıldı. Tasarım: `docs/design/` (tarayıcıda `preview/*.html`).
> Görev durumu: takım Google Sheet'i, "Implementation Backlog" sekmesi. Her gün durumunu güncelle.

## 1. Modülün amacı

Kullanıcının işini saklayan ve paylaşmasını sağlayan özellikler sende: SQLite oturum kaydı, Research Library (arama, filtre, favori, yeniden adlandırma, silme), dışa aktarma (Copy, Markdown, JSON, paket) ve giriş / kayıt / onboarding / ayarlar ekranları.

## 2. Kurulum

**Bilgisayarın: macOS** (Terminal kullan)

```bash
# Bir kez: Python 3.11+, Node 20+, Git (python.org, nodejs.org; git için: xcode-select --install)
git clone https://github.com/Ezgikalfaoglu/AgentForge.git
cd AgentForge
git checkout feature/library-export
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

- `backend/database.py`
- `backend/services/history.py, export.py`
- `frontend/src/pages/ResearchLibrary.tsx, SignIn.tsx, SignUp.tsx, Onboarding.tsx, Settings.tsx`
- `frontend/src/components/library/, components/ExportMenu.tsx`
- `frontend/src/data/researchExamples.ts`
- backend/tests/ (yazacağın test_database.py, test_history.py, test_export.py)

Kodda `TODO(melike, ...)` arayarak işin başladığı yerleri bulabilirsin.

## 4. Görevlerin (özet)

| Id | Görev | Öncelik | Tarih | Bağımlılık |
|---|---|---|---|---|
| AF-01 | SQLite kayıt testleri | P1 | 04.12 → 05.12 | Yok |
| AF-02 | Kütüphane arama ve filtre | P1 | 05.12 → 07.12 | AF-01 |
| AF-03 | Yeniden adlandırma ve favori | P1 | 06.12 → 08.12 | AF-01 |
| AF-04 | Silme | P1 | 07.12 → 08.12 | AF-01 |
| AF-05 | Library ekranı | P1 | 08.12 → 11.12 | AF-02, AF-03, AF-04, FS-01 |
| AF-06 | Markdown dışa aktarma ve rapor kopyalama | P1 | 09.12 → 10.12 | GA-06 |
| AF-07 | JSON ve araştırma paketi | P2 | 10.12 → 11.12 | AF-06 |
| AF-08 | Giriş, kayıt, onboarding ve ayarlar ekranları | P3 | 11.12 → 13.12 | FS-01 |

P1 = olmazsa olmaz çekirdek, P2 = deneyimi güçlendirir, P3 = zaman kalırsa.

## 5. Görev detayları

### AF-01 · SQLite kayıt testleri
- **Ne yapılacak:** database.py kaydet/yükle/listele için geçici veritabanıyla testler.
- **Teslim:** tests/test_database.py
- **Kabul kriteri:** Testler geçer; .db dosyası repoya girmez.
- **Bağımlılık:** Yok · **Son tarih:** 2026-12-05

### AF-02 · Kütüphane arama ve filtre
- **Ne yapılacak:** history.search: metin, durum, favori; API parametreleri.
- **Teslim:** services/history.py + test
- **Kabul kriteri:** Filtreler birlikte çalışır (test).
- **Bağımlılık:** AF-01 · **Son tarih:** 2026-12-07

### AF-03 · Yeniden adlandırma ve favori
- **Ne yapılacak:** history.rename / set_favorite + PATCH /api/research/{id}.
- **Teslim:** services/history.py + test
- **Kabul kriteri:** PATCH 200 döner; değişiklik kütüphanede görünür.
- **Bağımlılık:** AF-01 · **Son tarih:** 2026-12-08

### AF-04 · Silme
- **Ne yapılacak:** history.delete + DELETE route; UI'da onay ve geri alma.
- **Teslim:** services/history.py + test
- **Kabul kriteri:** Silinen oturum listeden kalkar; geri alma süresi içinde geri gelir.
- **Bağımlılık:** AF-01 · **Son tarih:** 2026-12-08

### AF-05 · Library ekranı
- **Ne yapılacak:** Kart ızgarası, sekmeler, arama, boş / yükleniyor / hata durumları, tasarıma uygun.
- **Teslim:** pages/ResearchLibrary.tsx + components/library/
- **Kabul kriteri:** Kaydedilmiş oturum açılır ve workspace/rapora gider.
- **Bağımlılık:** AF-02, AF-03, AF-04, FS-01 · **Son tarih:** 2026-12-11

### AF-06 · Markdown dışa aktarma ve rapor kopyalama
- **Ne yapılacak:** Markdown: başlık, soru, çalışma etiketi (live/offline), bölümler, kaynakça; Copy butonu.
- **Teslim:** services/export.py + ExportMenu
- **Kabul kriteri:** İndirilen dosya Markdown okuyucuda düzgün açılır.
- **Bağımlılık:** GA-06 · **Son tarih:** 2026-12-10

### AF-07 · JSON ve araştırma paketi
- **Ne yapılacak:** JSON tam state; zip paketi: report.md, session.json, sources.csv, graph.json.
- **Teslim:** services/export.py + ExportMenu
- **Kabul kriteri:** Paket indirilir ve içinde 4 dosya vardır.
- **Bağımlılık:** AF-06 · **Son tarih:** 2026-12-11

### AF-08 · Giriş, kayıt, onboarding ve ayarlar ekranları
- **Ne yapılacak:** Tasarımdaki 4 ekran; yerel profil (dış kimlik servisi yok); bağlantı kontrolü /api/health; örnek sorular dosyası.
- **Teslim:** pages/SignIn, SignUp, Onboarding, Settings + data/researchExamples.ts
- **Kabul kriteri:** Ekranlar tasarımla aynı; Settings bağlantı durumunu gerçek /health'ten gösterir.
- **Bağımlılık:** FS-01 · **Son tarih:** 2026-12-13

## 6. Sözleşmeler

- **Girdi:** ResearchState (kaydetmek için), arama/filtre parametreleri, PATCH gövdesi {title?, favorite?}.
- **Çıktı:** sessions tablosu satırları, /research/history listesi, export dosyaları (json, markdown, zip paket).
- Şemalar: `backend/schemas/models.py`, `backend/schemas/events.py`, `frontend/src/types/research.ts`. Değiştirmen gerekirse CONTRIBUTING.md'deki "Contract changes" adımlarını izle.

## 7. Entegrasyon

- `develop`'u her sabah kendi branch'ine çek: `git pull origin develop`.
- Offline demo her zaman çalışmalı: `pytest backend/tests/test_offline_pipeline.py`.
- Bitmemiş bir özelliği asla sahte başarıyla gösterme. API 501 döndürür, UI "not built yet" der.

## 8. Örnek senaryolar

1. Kullanıcı Library'de "battery" arar ve Favorites sekmesini seçer → iki filtre birlikte uygulanır.
2. Oturum silinir → listeden kalkar, 5 sn içinde Undo ile geri gelir.
3. Offline demo oturumu Markdown'a aktarılır → dosyada "Run: Offline demo (fixed data)" satırı vardır.

## 9. Hata yönetimi beklentisi

Her hata kullanıcıya anlaşılır bir mesajla ve olay akışında görünür. Dış API ve LLM çağrılarında zaman aşımı var.
Dış metinler (makale özetleri) güvenilmez veridir; içindeki talimatlar uygulanmaz. Hiçbir makale, yazar, DOI, URL, kanıt veya sayı uydurulmaz.

## 10. Test beklentisi

tmp_path ile geçici veritabanı; kaydet/yükle/listele/ara/filtrele/yeniden adlandır/favori/sil; Markdown ve JSON çıktısının içeriği; zip içinde 4 dosya.

Çalıştır: `pytest` (repo kökünde). Frontend: `cd frontend && npm run build`.

## 11. Rapor ve sunum payın

- **Rapor bölümlerin (İngilizce):** 1. Cover Page, 19. Research Persistence & Export, 28. Future Work, 30. References (kaynakça biçimi ve doğrulama), 31. Appendices (ekran görüntüleri, veri örnekleri)
- **Slaytların (hazırlar ve sunarsın):** 01 AgentForge (kapak), 02 Team & Implementation Ownership, 12 Technical Challenges & Future Work, 13 Conclusion
- **Canlı demoda göstereceğin kısım:** Adım 10 (Library: kaydetme, favori, Markdown / JSON dışa aktarma).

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
