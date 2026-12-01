# Ayşe Berfin Özçelik: çalışma rehberi

**Sorumluluk:** QA & Review ajanı, test çalıştırma ve değerlendirme
**Bilgisayar:** macOS
**Branch:** `feature/berfin-qa-evaluation` (sadece bu branch'te çalış, `main`'e doğrudan push etme)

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
   git config --global user.name "Ayşe Berfin Özçelik"
   git config --global user.email "github-hesabindaki-e-postan@ornek.com"
   ```
6. **Editör:** https://code.visualstudio.com adresinden VS Code'u kur, içinde "Python" eklentisini yükle.

### 2. Repoyu indir ve kendi branch'inde aç

```bash
cd ~/Documents
gh repo clone Ezgikalfaoglu/AgentForge
cd AgentForge
git checkout feature/berfin-qa-evaluation
bash scripts/setup_mac.sh
source .venv/bin/activate
python -m pytest          # 11 test geçmeli
streamlit run app.py      # tarayıcıda http://localhost:8501 açılır, durdurmak için Ctrl + C
```

VS Code'da açmak için: `code .` (çalışmazsa VS Code → File → Open Folder → `Documents/AgentForge`).
Her yeni Terminal penceresinde önce `cd ~/Documents/AgentForge` ve `source .venv/bin/activate` çalıştır.

### 3. Sahip olduğun dosyalar (sadece bunlarda çalış)

- `devteam/agents/qa_reviewer.py`
- `devteam/prompts/qa_tests.md`
- `devteam/prompts/qa_review.md`
- `devteam/sandbox.py`
- `eval/run_eval.py`
- `examples/requests.txt`

### 4. Koddaki işlerin

1. Demo isteğini gerçek LLM ile 3 kez baştan sona çalıştır; her seferinde kodun çalıştığını ve testlerin sonunda geçtiğini kontrol et.
2. Demoda fix loop'un görünmesi için ilk turda en az 1 testin kaldığı bir istek seç veya `examples/requests.txt` içinde demo isteğini buna göre ayarla.
3. `python eval/run_eval.py` ile 20 isteği gerçek LLM'le çalıştır. Çıkan CSV'den 9. slayttaki sayıları ve grafiği doldur, "SAMPLE DATA" etiketini sil.
4. Sonuçları rapordaki Testing & Evaluation bölümüne tablo olarak koy.

### 5. Sheet'teki görevlerin

Durumu Google Sheet'teki **Görevler** sekmesinde kendin güncelle.

| ID | Görev | Teslim |
| --- | --- | --- |
| SET-01 | Repoyu kur ve çalıştır | 03.12 |
| BE-03 | Demo isteğini sağlamlaştır (3/3) | 08.12 |
| BE-04 | Fix loop'u demoya hazırla | 09.12 |
| BE-05 | Rapor: QA agent + Testing & Evaluation (10. ve 11. bölüm) | 10.12 |
| BE-01 | Test çalıştırması (20 istek, sonuç tablosu) | 10.12 |
| BE-02 | Slayt 9: gerçek sonuçlar | 11.12 |
| BE-06 | Demo adımı 5 (1:30) | 12.12 |

### 6. Demodaki rolün

5. adımda (1:30) "Tests" sekmesini aç; 0. turdaki kalan testleri, Developer'a geri dönüşü ve son turda tüm testlerin geçtiğini göster, sonra "Review" sekmesine geç.

### 7. Günlük çalışma (her gün aynı adımlar)

```bash
git checkout feature/berfin-qa-evaluation
git pull origin main          # main'deki son değişiklikleri al
# ... kendi dosyalarında çalış ...
python -m pytest              # testler geçmeden push etme
git add .
git commit -m "Kısa ve İngilizce bir açıklama"
git push -u origin feature/berfin-qa-evaluation
```

İşin bitince GitHub'da `feature/berfin-qa-evaluation` → `main` için Pull Request aç. Başka birinin dosyasını değiştirmen gerekirse önce ona haber ver.
`.env` dosyasını asla commit etme (API anahtarı içerir).
