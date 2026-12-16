# Demo öncesi test sonucu · 16 Aralık 2026

Test edilen sürüm: `develop` · 4b93a9f (PR #36 dahil) · offline mod · 1280 px tarayıcı.
Testi yapan: Ezginur (PM). Canlı mod (Groq) bu testte denenmedi.

**16 Ara 23:40 kontrolü:** QA-01, 02, 04, 05, 06 develop'ta ve tekrar test edildi (745 test, tüm sayfalar hatasız). QA-03 demo bilgisayarında yapılacak, buradan doğrulanamaz.

Her görev bitince PR başlığına görev kodunu yazın (örn. `QA-01 ...`), bu dosyada durumunu ✅ yapın.

## Çalışanlar ✅

- Backend testleri: 704 geçti, 1 atlandı. Frontend build hatasız.
- Demo isteğiyle proje başlatma, 5 ajan, düzeltme turu (R1 4/6 → R2 6/6), review onayı.
- Graph (build, agents), code v1/v2, tests, traceability, warnings, review route'ları.
- Delivery Studio'dan Markdown ve JSON indirme (AF-06).
- Projects: arama, favori filtresi, yeniden adlandırma, silme ve geri alma.
- Benchmark Lab: bench_quick sonuçları, özet tablo, 10 istek.
- Geçersiz istek 422, bilinmeyen proje 404, 404 sayfası.
- Sayfaların hiçbirinde JavaScript hatası yok.

## Görevler

| Kod | Sahip | Öncelik | Görev | Son tarih |
|---|---|---|---|---|
| QA-01 | Berfin | P1 · demo için şart | ✅ Offline demo, kitap kütüphanesi isteğine to-do cevapları veriyor | 17 Ara 12:00 |
| QA-02 | Eda (Berfin, Azra ile) | P1 | ✅ Benchmark sayıları uygulamada, raporda ve slaytta farklı | 17 Ara 12:00 |
| QA-03 | Nisa | P1 | Demo bilgisayarına "Previously completed" canlı proje hazırla | 17 Ara 18:00 |
| QA-04 | Melike | P2 | ✅ ZIP dışa aktarma 501 dönüyor (AF-07) | 17 Ara 12:00 |
| QA-05 | Melike | P3 | ✅ Sign in, Sign up, Onboarding, Settings hâlâ "Not built yet" (AF-08) | 17 Ara 18:00 |
| QA-06 | Nisa | P3 | ✅ Font Google Fonts'tan yükleniyor, internet yoksa düşüyor | 17 Ara 18:00 |
| QA-07 | Melike (Nisa onayıyla) | P3 | Settings ve onboarding'de seçilen varsayılan mod Home ekranında uygulanmıyor | 17 Ara 18:00 |

### QA-01 · Offline demo yanlış projeyi gösteriyor (Berfin)

**Adımlar:** `AGENTFORGE_MODE=offline` → demo isteği: "Build a REST API for a book library: add a book, list books, find a book by ISBN."

**Sonuç:** Proje biter ama tüm ajan cevapları `backend/fixtures/offline_demo.json` dosyasından gelir ve bu dosya "Build a to-do list REST API" isteği için yazılmış. Başlıkta kitap kütüphanesi yazıyor; story'ler, kod (`TodoCreate`, `todo_api.py`) ve traceability (`POST /todos`) to-do listesi hakkında.

**Neden önemli:** `docs/demo/demo-script.md`'ye göre internet ya da model giderse offline demoya geçiyoruz. O zaman ekranda kitap isteği ve to-do kodu görünür.

**Bitti sayılır:** Offline demo ekrandaki istekten farklı bir projenin kodunu asla göstermez. İki yoldan biri:
- kitap kütüphanesi için ayrı bir offline fixture (story, tasarım, kod, düzeltme turu, test, review), ya da
- offline modda istek fixture isteğinden farklıysa çalıştırmadan net bir mesaj göstermek ve fixture isteğini önermek.

Bunun için bir test eklenmeli.

**Durum: ✅ bitti (Berfin, 16 Ara).** İkisi birden yapıldı: kitap kütüphanesi isteği için ikinci bir fixture (`backend/fixtures/offline_book_library.json`, `bench_quick` R4 takım koşusu 2'nin gerçek cevaplarından; ilk kod sürümüne iki hata eklendi, ilk koşu 7/9, düzeltme turundan sonra 9/9) ve offline modda fixture'ı olmayan istek için `POST /projects` 422 (mesaj desteklenen iki isteği listeler, hiçbir şey kaydedilmez). Fixture istek metnine göre seçilir (`match` ifadeleri); `/health` offline modda `offline_requests` döner; Home'daki örneklere kitap isteği eklendi. Testler: `backend/tests/test_offline_fixtures.py` (13 test).

### QA-02 · Benchmark sayıları her yerde aynı olmalı (Eda, Berfin ve Azra ile)

- Benchmark Lab ekranı ve `evaluation/results/summary.csv`: final pass rate Team %95, first-run %58 (0.953 / 0.5823).
- Raporun 2. ve 22. bölümleri ve slayt 10: %93.9 ve %57.4.
- Raporun 23. bölümü: %95.30 ve %58.23.

Tek bir tanım seçin (22. bölümdeki hesaplama yöntemi). Uygulama, rapor ve slayt aynı sayıyı göstersin. Farkın nedenini (durdurulan 3 koşunun sayılıp sayılmaması) 22. bölümde bir cümleyle yazın.

**Bitti sayılır:** Benchmark Lab, rapor (2, 22, 23, 29) ve slayt 10 aynı değerleri gösteriyor.

### QA-03 · Demo bilgisayarı hazırlığı (Nisa)

Demo planında kitap kütüphanesi isteğinin canlı olarak tamamlanmış bir projesi "Previously completed" olarak Projects ekranında hazır duruyor. Bu proje yalnızca demoyu yapacak bilgisayarın veritabanında olur, repoda olmaz.

- Demo bilgisayarında canlı modda (Berfin'in anahtarıyla) demo isteğini bir kez çalıştırın, proje Projects'te kalsın.
- Aynı bilgisayarda offline modun da açıldığını deneyin (QA-01 bittikten sonra).
- `.env` ve `.db` commit edilmeyecek.

**Bitti sayılır:** Demo bilgisayarında canlı proje kayıtlı, offline yedek denenmiş.

### QA-04 · ZIP dışa aktarma (Melike, AF-07)

`GET /api/projects/{id}/export?format=package` → 501 "Project package export is not implemented yet".

**Bitti sayılır:** ZIP içinde tüm kod dosyaları, `tests/`, `DELIVERY.md`, `session.json` ve pytest komutlu `README.md` var; açıp `python -m pytest` çalıştırınca uygulamadaki son koşuyla aynı sonuç çıkıyor. Yetişmezse menüde "Not built yet" kalsın ve raporda future work olarak yazılsın.

### QA-05 · Giriş ve ayar ekranları (Melike, AF-08)

`/sign-in`, `/sign-up`, `/welcome` ve `/settings` hâlâ iskelet sayfa ("Not built yet"). Demoda açılmayacak.

**Bitti sayılır:** Tasarımlara uygun dört ekran; yerel profil; Settings gerçek `/api/health` sonucunu gösteriyor. Yetişmezse raporda "planned" olarak yazılsın, demoda gösterilmesin.

### QA-06 · Font çevrimdışı çalışmıyor (Nisa)

Plus Jakarta Sans `fonts.googleapis.com`'dan yükleniyor. Sunum salonunda internet yoksa uygulama yedek fonta düşer ve tasarım farklı görünür.

**Bitti sayılır:** Font paket olarak (örn. `@fontsource/plus-jakarta-sans`) uygulamayla birlikte geliyor, internet kapalıyken de aynı görünüyor.

### QA-07 · Varsayılan mod Home'da kullanılmıyor (Melike, Nisa onayıyla)

**Adımlar:** Settings → Default mode → Deep → Save preferences (ya da onboarding 3. adımda Deep seç) → Home.

**Sonuç:** Tercih tarayıcıya kaydediliyor (`components/settings/preferences.ts`) ama Home her zaman Quick ile açılıyor. `pages/Overview.tsx` içinde mod `useState('quick')` ile başlıyor, `readPreferences()` okunmuyor.

**Bitti sayılır:** Home, kayıtlı varsayılan modla açılır; kullanıcı yine de Quick/Deep arasında geçiş yapabilir. Overview.tsx Nisa'nın dosyası, değişikliği o onaylasın. Demo bunu kullanmıyor; yetişmezse Settings'te "Home ekranında henüz uygulanmıyor" notu yeterli.

## 17 Aralık · tüm ekranların tarayıcı testi

Ortam: develop, offline mod, Chromium, 1280 ve 1440 px. 61 kontrol; QA-07 dışında hepsi geçti.

| Ekran | Denenenler | Sonuç |
|---|---|---|
| Home | 15 karakter kontrolü, örnek istekler, Quick/Deep, bilinmeyen istekte offline mesajı, backend kapalıyken mesaj | ✅ |
| Workspace | Canlı olay akışı, 5 adım, R1 7/9 → düzeltme → R2 9/9, sayfa yenileme, grafik filtreleri, düğüm seçimi, zoom/fit, Agent flow, üst linkler, `?node=` bağlantısı, Deep mod, iptal | ✅ (iptal API'den çalışıyor; arayüzde iptal butonu yok) |
| Traceability | Durum sayıları, R1/R2 seçimi, "Why Failing?" detayı, arama, File list | ✅ |
| Delivery | Özet kartlar, 5 sekme, v1/v2 ve diff (+3/−3), Show in canopy, Markdown/JSON/ZIP indirme, Refresh | ✅ ZIP açılıp pytest: 9 passed |
| Observatory | Çağrı listesi, girdi/çıktı, token, Export trace | ✅ |
| Benchmark Lab | Gerçek sonuçlar (%57 → %94), 3 grafik | ✅ |
| Projects | Arama, boş sonuç mesajı, durum filtresi, favori (yenilemeden sonra da), yeniden adlandırma, silme + geri alma, Open delivery | ✅ |
| Settings | Profil kaydı, backend bağlantısı (gerçek /api/health), reduce motion, API anahtarı görünmüyor | ✅ · varsayılan mod ❌ QA-07 |
| Sign up / Sign in / Onboarding | Boş form hataları, şifre gücü, şifre tarayıcıda saklanmıyor, Show, Forgot password, 3 adım → Home, demo linki | ✅ |
| Genel | 404, bilinmeyen proje id, 1280/1440 px'de yatay kayma yok, JavaScript hatası yok | ✅ |

Konsoldaki 404/422/500 kayıtları testin kendisinden: bilinmeyen proje id, offline'da tanımsız istek ve backend'i bilerek kapattığımız adım.
