# Ezginur Kalfaoğlu: PM rehberi

**Rol:** Project Manager. Slayt hazırlama görevi yok; açılış, demo sunuculuğu, kapanış ve soru-cevap moderasyonu.

### Branch yapısı

| Branch | Sahibi |
| --- | --- |
| `main` | Her zaman çalışır durumda; sadece PR ile değişir |
| `feature/nisa-orchestrator-ui` | Nisa Nur Aklan |
| `feature/azra-analyst-agent` | Azra Erbaş |
| `feature/melike-architect-agent` | Melike Şahin |
| `feature/eda-developer-agent` | Türkan Eda Uluçay |
| `feature/berfin-qa-evaluation` | Ayşe Berfin Özçelik |

### PM kontrol listesi

- [ ] Repo ayarları: ekip üyelerini collaborator olarak ekle; `main` için "Require a pull request before merging" kuralını aç.
- [ ] 3 Ara: herkes SET-01'i bitirdi (testler geçiyor, uygulama açılıyor).
- [ ] 4 Ara: LLM sağlayıcısı ve model belli, API anahtarı ekip içinde güvenli paylaşıldı (repoya değil).
- [ ] 8 Ara: feature freeze; açık PR'lar merge edildi.
- [ ] 12 ve 16 Ara: demo provaları, `docs/demo-script.md` sırasıyla, kronometreli.
- [ ] 17 Ara: rapor ve .pptx Teams'e yüklendi (kod ve demo yüklenmez).

### Demo sırası

`docs/demo-script.md` dosyasına bak. Toplam ~7 dakika; aksarsa `LLM_PROVIDER=mock` ile devam et ya da yedek videoyu aç.
