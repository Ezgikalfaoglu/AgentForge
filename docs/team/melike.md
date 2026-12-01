# Melike Şahin: çalışma rehberi

**Sorumluluk:** Architect ajanı
**Bilgisayar:** macOS
**Branch:** `feature/melike-architect-agent` (sadece bu branch'te çalış, `main`'e doğrudan push etme)

### 1. Sıfırdan kurulum (macOS, sadece bir kez)

1. **GitHub daveti:** E-postana gelen "Ezgikalfaoglu invited you to AgentForge" davetini kabul et. Repo private olduğu için bu adım şart.
2. **Python 3.11 veya 3.12:** Terminal'i aç (`Cmd + Space` → "Terminal"), `python3 --version` yaz. Sürüm 3.10'dan eskiyse https://www.python.org/downloads/ adresinden macOS installer'ı indirip kur.
3. **Git:** `git --version` yaz. Git yoksa macOS "Command Line Tools" kurmayı önerir, onayla.
4. **GitHub CLI (giriş için):** https://cli.github.com adresinden macOS paketini indirip kur. Sonra:
   ```bash
   gh auth login        # GitHub.com → HTTPS → "Login with a web browser" seç, tarayıcıda onayla
   ```
5. **Git kimliğin** (commit'lerinde görünecek ad ve GitHub e-postan):
   ```bash
   git config --global user.name "Melike Şahin"
   git config --global user.email "github-hesabindaki-e-postan@ornek.com"
   ```
6. **Editör:** https://code.visualstudio.com adresinden VS Code'u kur, içinde "Python" eklentisini yükle.

### 2. Repoyu indir ve kendi branch'inde aç

```bash
cd ~/Documents
gh repo clone Ezgikalfaoglu/AgentForge
cd AgentForge
git checkout feature/melike-architect-agent
bash scripts/setup_mac.sh
source .venv/bin/activate
python -m pytest          # 11 test geçmeli
streamlit run app.py      # tarayıcıda http://localhost:8501 açılır, durdurmak için Ctrl + C
```

VS Code'da açmak için: `code .` (çalışmazsa VS Code → File → Open Folder → `Documents/AgentForge`).
Her yeni Terminal penceresinde önce `cd ~/Documents/AgentForge` ve `source .venv/bin/activate` çalıştır.

### 3. Sahip olduğun dosyalar (sadece bunlarda çalış)

- `devteam/agents/architect.py`
- `devteam/prompts/architect.md`

### 4. Koddaki işlerin

1. Gerçek LLM ile 3-4 istek çalıştır ve "Design" sekmesinde dosya planının ve arayüzlerin anlaşılır olduğunu kontrol et.
2. Gerekirse `prompts/architect.md` içindeki kuralları netleştir (ör. dosya sayısı, `reset()` fonksiyonu).

### 5. Sheet'teki görevlerin

Durumu Google Sheet'teki **Görevler** sekmesinde kendin güncelle.

| ID | Görev | Teslim |
| --- | --- | --- |
| SET-01 | Repoyu kur ve çalıştır | 03.12 |
| ME-01 | Slayt 7: Meet the Agents (IN/OUT teyitleri) | 05.12 |
| ME-02 | Slayt 10: Responsible AI teyidi | 05.12 |
| ME-03 | Slayt 11: Challenges teyidi | 05.12 |
| ME-04 | Rapor: Architect + Challenges (8. ve 14. bölüm) | 07.12 |
| ME-07 | Demo adımı 3 (1:00) | 12.12 |
| ME-05 | Rapor: References & Appendix | 13.12 |
| ME-06 | Yedek demo videosu | 13.12 |

### 6. Demodaki rolün

3. adımda (1:00) "Design" sekmesini aç; bileşenleri ve dosya tablosunu göster.

Yedek video için: macOS'ta `Cmd + Shift + 5` ile ekran kaydı al, demo akışının tamamını (7 dakikayı geçmeden) kaydet ve hem laptopa hem ekip Drive klasörüne koy.

### 7. Günlük çalışma (her gün aynı adımlar)

```bash
git checkout feature/melike-architect-agent
git pull origin main          # main'deki son değişiklikleri al
# ... kendi dosyalarında çalış ...
python -m pytest              # testler geçmeden push etme
git add .
git commit -m "Kısa ve İngilizce bir açıklama"
git push -u origin feature/melike-architect-agent
```

İşin bitince GitHub'da `feature/melike-architect-agent` → `main` için Pull Request aç. Başka birinin dosyasını değiştirmen gerekirse önce ona haber ver.
`.env` dosyasını asla commit etme (API anahtarı içerir).
