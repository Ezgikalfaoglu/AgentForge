# Nisa Nur Aklan: çalışma rehberi

**Sorumluluk:** Orchestrator, LLM bağlantısı ve arayüz
**Bilgisayar:** Windows
**Branch:** `feature/nisa-orchestrator-ui` (sadece bu branch'te çalış, `main`'e doğrudan push etme)

### 1. Sıfırdan kurulum (Windows, sadece bir kez)

1. **GitHub daveti:** E-postana gelen "Ezgikalfaoglu invited you to AgentForge" davetini kabul et. Repo private olduğu için bu adım şart.
2. **Python 3.11 veya 3.12:** https://www.python.org/downloads/ adresinden indir. Kurulumun ilk ekranında **"Add python.exe to PATH"** kutusunu mutlaka işaretle.
3. **Git:** https://git-scm.com/download/win adresinden indir, varsayılan ayarlarla kur.
4. **GitHub CLI (giriş için):** https://cli.github.com adresinden Windows installer'ı kur. Sonra **PowerShell**'i aç (Başlat → "PowerShell"):
   ```powershell
   gh auth login        # GitHub.com → HTTPS → "Login with a web browser" seç, tarayıcıda onayla
   ```
5. **Git kimliğin** (commit'lerinde görünecek ad ve GitHub e-postan):
   ```powershell
   git config --global user.name "Nisa Nur Aklan"
   git config --global user.email "github-hesabindaki-e-postan@ornek.com"
   git config --global core.autocrlf true
   ```
6. **Editör:** https://code.visualstudio.com adresinden VS Code'u kur, içinde "Python" eklentisini yükle.

Kurulumlardan sonra PowerShell'i kapatıp yeniden aç ki `python`, `git` ve `gh` komutları tanınsın.

### 2. Repoyu indir ve kendi branch'inde aç

```powershell
cd $HOME\Documents
gh repo clone Ezgikalfaoglu/AgentForge
cd AgentForge
git checkout feature/nisa-orchestrator-ui
powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1
.\.venv\Scripts\Activate.ps1
python -m pytest          # 11 test geçmeli
streamlit run app.py      # tarayıcıda http://localhost:8501 açılır, durdurmak için Ctrl + C
```

"Running scripts is disabled" hatası alırsan bir kez şunu çalıştır: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.
VS Code'da açmak için: `code .` (çalışmazsa VS Code → File → Open Folder → `Documents\AgentForge`).
Her yeni PowerShell penceresinde önce `cd $HOME\Documents\AgentForge` ve `.\.venv\Scripts\Activate.ps1` çalıştır.

### 3. Sahip olduğun dosyalar (sadece bunlarda çalış)

- `devteam/orchestrator.py`
- `devteam/state.py`
- `devteam/llm.py`
- `devteam/config.py`
- `app.py`

### 4. Koddaki işlerin

1. Ekiple tek bir LLM sağlayıcısı ve model seç (ör. Groq). `.env` içinde `LLM_PROVIDER=openai` yapıp demo isteğini gerçek modda çalıştır.
2. Seçilen modelin JSON modunu desteklediğini kontrol et; desteklemiyorsa `llm.py` zaten normal moda düşüyor, sonucu "Under the hood" sekmesinde gör.
3. Arayüzde demo sırasında okunabilirliği kontrol et (zoom %125); gerekirse metinleri ve sekme sırasını düzenle.
4. 8 Aralık'tan sonra main'e sadece hata düzeltmesi gir (feature freeze).

### 5. Sheet'teki görevlerin

Durumu Google Sheet'teki **Görevler** sekmesinde kendin güncelle.

| ID | Görev | Teslim |
| --- | --- | --- |
| SET-01 | Repoyu kur ve çalıştır | 03.12 |
| NN-07 | LLM sağlayıcısını seç ve bağla | 04.12 |
| NN-01 | Slayt 5: GenAI Approach | 05.12 |
| NN-02 | Slayt 6: System Architecture | 05.12 |
| NN-04 | Rapor: Architecture + GenAI Methodology (5. ve 6. bölüm) | 07.12 |
| NN-06 | Feature freeze | 08.12 |
| NN-03 | Slayt 8: demo penceresi | 09.12 |
| NN-05 | Demo sürücüsü + Under the hood (1:15) | 12.12 |

### 6. Demodaki rolün

Demo laptopunu sen kullanıyorsun. 6. adımda (1:15) "Under the hood" sekmesinden bir ajanın system prompt'unu, JSON cevabını, token sayısını ve toplam LLM çağrısı sayısını göster.

### 7. Günlük çalışma (her gün aynı adımlar)

```bash
git checkout feature/nisa-orchestrator-ui
git pull origin main          # main'deki son değişiklikleri al
# ... kendi dosyalarında çalış ...
python -m pytest              # testler geçmeden push etme
git add .
git commit -m "Kısa ve İngilizce bir açıklama"
git push -u origin feature/nisa-orchestrator-ui
```

İşin bitince GitHub'da `feature/nisa-orchestrator-ui` → `main` için Pull Request aç. Başka birinin dosyasını değiştirmen gerekirse önce ona haber ver.
`.env` dosyasını asla commit etme (API anahtarı içerir).
