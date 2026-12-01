# Türkan Eda Uluçay: çalışma rehberi

**Sorumluluk:** Developer ajanı
**Bilgisayar:** Windows
**Branch:** `feature/eda-developer-agent` (sadece bu branch'te çalış, `main`'e doğrudan push etme)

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
   git config --global user.name "Türkan Eda Uluçay"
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
git checkout feature/eda-developer-agent
powershell -ExecutionPolicy Bypass -File scripts\setup_windows.ps1
.\.venv\Scripts\Activate.ps1
python -m pytest          # 11 test geçmeli
streamlit run app.py      # tarayıcıda http://localhost:8501 açılır, durdurmak için Ctrl + C
```

"Running scripts is disabled" hatası alırsan bir kez şunu çalıştır: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.
VS Code'da açmak için: `code .` (çalışmazsa VS Code → File → Open Folder → `Documents\AgentForge`).
Her yeni PowerShell penceresinde önce `cd $HOME\Documents\AgentForge` ve `.\.venv\Scripts\Activate.ps1` çalıştır.

### 3. Sahip olduğun dosyalar (sadece bunlarda çalış)

- `devteam/agents/developer.py`
- `devteam/prompts/developer.md`

### 4. Koddaki işlerin

1. Gerçek LLM ile 3-4 istek çalıştır; "Code" sekmesinde üretilen kodun Architect'in dosya planına ve arayüzlerine uyduğunu kontrol et.
2. Fix loop'ta ajanın testleri değil kodu düzelttiğini kontrol et; gerekirse `prompts/developer.md` dosyasını netleştir.

### 5. Sheet'teki görevlerin

Durumu Google Sheet'teki **Görevler** sekmesinde kendin güncelle.

| ID | Görev | Teslim |
| --- | --- | --- |
| SET-01 | Repoyu kur ve çalıştır | 03.12 |
| ED-01 | Slayt 12: Future Work | 05.12 |
| ED-02 | Rapor: Related Work + Developer + Future Work (3., 9. ve 15. bölüm) | 07.12 |
| ED-03 | Demo adımı 4 (1:15) | 12.12 |

### 6. Demodaki rolün

4. adımda (1:15) "Code" sekmesini aç; üretilen dosyaları ve tasarıma nasıl uyduğunu göster.

### 7. Günlük çalışma (her gün aynı adımlar)

```bash
git checkout feature/eda-developer-agent
git pull origin main          # main'deki son değişiklikleri al
# ... kendi dosyalarında çalış ...
python -m pytest              # testler geçmeden push etme
git add .
git commit -m "Kısa ve İngilizce bir açıklama"
git push -u origin feature/eda-developer-agent
```

İşin bitince GitHub'da `feature/eda-developer-agent` → `main` için Pull Request aç. Başka birinin dosyasını değiştirmen gerekirse önce ona haber ver.
`.env` dosyasını asla commit etme (API anahtarı içerir).
