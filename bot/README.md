# internErasmus botu

Her pazartesi sabahı (İstanbul saatiyle 07:17) kendiliğinden çalışır, sitede olmayan yeni şirketleri
bulur, her birini kendi web sitesinde kontrol eder ve doğrudan Google Sheets'teki ana tabloya yazar.
Site zaten o tablodan beslendiği için yeni şirketler "Recently Added" sekmesinde görünür.
Sitenin kendi dosyalarına (index.html, script.js, style.css) dokunmaz.

## Nasıl çalışır

1. **Kaşif** (`scout`): sitede az şirket olan ülkelerde teknoloji parkı, küme (cluster), kuluçka merkezi,
   tasarım derneği gibi şirket listesi yayınlayan sayfaları bulur.
2. **Toplayıcı** (`harvester`): bu listelerden şirket adlarını ve web sitelerini çeker, sitede zaten
   olanları eler, kalanları kuyruğa (`bot/state/backlog.jsonl`) koyar.
3. **Zenginleştirici** (`enricher`, aynı anda 4 tane): kuyruktaki her şirketin kendi sitesini okur;
   şehir, ülke, kategori, açıklama, uygun bölümler, `info@` gibi ortak e-posta, telefon ve linki yazar.
4. **Doğrulama** (yapay zekâ yok, `bot/scripts/validate.py`): HTML ve script temizliği, ülke ve kategori
   kontrolü, dizin ya da sosyal medya linklerini reddetme, kişisel e-postaları silme, tekrar kontrolü.
5. **Denetçi** (`checker`): reddedilen ama düzeltilebilen kayıtları düzeltir, birkaç kaydı yeniden kontrol eder.
6. **Yayıncı** (`bot/scripts/publish.py`): kayıtları Apps Script üzerinden tabloya yazar.

Ajanların talimatları `.claude/agents/` klasöründe, veri kuralları `bot/DATA_RULES.md` dosyasında.

## Kurulum (bir kez, yaklaşık 15 dakika)

### 1. Apps Script'e webhook'u ekle

1. Sitenin verisinin olduğu Google Sheets dosyasını aç: **Uzantılar → Apps Script**.
   (Sitenin kullandığı `doGet` fonksiyonunun olduğu proje bu olmalı.)
2. Soldaki **Dosyalar** başlığının yanındaki **+** → **Komut dosyası**. Adını `BotWebhook` yap.
3. Bu repodaki `bot/apps_script/BotWebhook.gs` dosyasının tamamını kopyalayıp içine yapıştır, **Kaydet**.
4. Üstteki fonksiyon listesinden `ieBot_setup` seç, **Çalıştır**'a bas ve izin ver.
   Google "doğrulanmamış uygulama" uyarısı gösterirse **Gelişmiş → (proje adı)'na git → İzin ver**:
   bu senin kendi betiğin.
5. Alttaki **Yürütme günlüğü**nde uzun bir anahtar görünür. Kopyala; 3. adımda `SHEET_BOT_TOKEN` olacak.
   Günlükte ana tablonun adını ve "Bot İnceleme" sekmesinin linkini de görürsün.
6. **Dağıt → Dağıtımları yönet** → mevcut web uygulamasının yanındaki **kalem (Düzenle)** →
   **Sürüm: Yeni sürüm** → **Dağıt**. Adres değişmez, site aynen çalışmaya devam eder.
   **Yeni dağıtım** oluşturma; o yeni bir adres verir.

### 2. Claude erişimi (ikisinden biri yeter)

- **Claude aboneliği (Pro, Max)**: bilgisayarında Claude Code kuruluysa terminalde `claude setup-token`
  çalıştır ve verdiği uzun anahtarı kopyala. Ek ücret yok, aboneliğinin kullanım limitinden düşer.
- **API anahtarı**: console.anthropic.com → API Keys → Create Key. Kullandıkça ödersin
  (haftada 30 şirket için ayda yaklaşık 15-25 $; bir çalışmanın üst sınırı `bot/config.yaml` içindeki
  `max_budget_usd`).

### 3. Anahtarları GitHub'a ekle

Repo → **Settings → Secrets and variables → Actions → New repository secret**:

| Ad | Değer |
|---|---|
| `SHEET_BOT_TOKEN` | 1. adımın 5. maddesindeki anahtar |
| `CLAUDE_CODE_OAUTH_TOKEN` | abonelik anahtarı (2. adım), **ya da** |
| `ANTHROPIC_API_KEY` | API anahtarı (2. adım) |

### 4. İlk çalıştırma

1. Repo → **Actions** → soldan **internErasmus bot** → **Run workflow**.
2. İlk sefer için **max_new** kutusuna `5` yaz ve **Deneme** kutusunu işaretle. Bu turda tabloya hiçbir şey
   yazılmaz; bulunan şirketler çalışmanın özet sayfasında listelenir (30-60 dakika sürer).
3. Sonuç hoşuna giderse kutuyu işaretlemeden bir kez daha çalıştır. Bundan sonra bot her pazartesi kendisi çalışır.

## Günlük kullanım

- **Ne eklendi?** Her çalışmanın raporu `bot/runs/TARİH.md` dosyasında ve Actions'taki çalışma sayfasında.
  Eklenen her şirket ayrıca tablodaki **Bot İnceleme** sekmesine `yayında` durumu ve site numarasıyla kaydedilir.
- **Beğenmediğin bir şirket mi var?** Ana tablodan satırını silmen yeterli. Bot onu hatırlar, tekrar eklemez.
- **Ayarlar** `bot/config.yaml` dosyasında: her turda kaç şirket, öncelikli ülkeler, hariç ülkeler,
  model, bütçe. GitHub'da dosyayı açıp kalem simgesiyle düzenleyebilirsin.
- **Önce onay vermek istersen** `publish_mode: review` yap. O zaman bot şirketleri **Bot İnceleme**
  sekmesine yazar; `onay` kutusunu işaretlediklerini bir sonraki çalışmada siteye taşır. Beklemek
  istemezsen Apps Script'te `ieBot_publishApprovedNow` fonksiyonunu çalıştır.
- **Kategoriler** `bot/taxonomy.yaml` dosyasında. Bot yalnızca bu listedeki ana kategorileri kullanır.

## Güvenlik

- Yapay zekânın çalıştığı işin repoya yazma izni ve Google Sheets anahtarı yoktur. Sadece `bot/scripts`
  içindeki yardımcıları çalıştırabilir, web'de arama yapıp sayfa okuyabilir ve `bot/work/` klasörüne yazabilir.
- Tabloya yazan ikinci iş yapay zekâ kullanmaz; yalnızca doğrulamadan geçen satırları gönderir.
- Bot sadece `info@`, `jobs@`, `hr@` gibi ortak e-postaları yazar, kişilere ait e-postaları siler.
- Web sayfası okurken `robots.txt` kurallarına uyar ve aynı siteye arka arkaya istek atmaz.
- `SHEET_BOT_TOKEN` sızdıysa Apps Script'te `ieBot_rotateToken` çalıştır ve GitHub'daki secret'ı yeni anahtarla değiştir.

## Sorun giderme

| Hata | Çözüm |
|---|---|
| `unauthorized` | `SHEET_BOT_TOKEN` yanlış. `ieBot_setup` tekrar çalıştırıp günlükteki anahtarı kopyala. |
| `web app did not return JSON` | 1. adımın 6. maddesi (yeni sürümü dağıtma) yapılmamış. |
| `Main sheet not found` | Apps Script → **Proje Ayarları → Komut dosyası özellikleri** → `MAIN_SHEET_NAME` = ana sekmenin adı. |
| `not attached to a spreadsheet` | Aynı yere `SPREADSHEET_ID` = tablonun adresindeki uzun kimlik. |
| `Neither CLAUDE_CODE_OAUTH_TOKEN nor ANTHROPIC_API_KEY` | 3. adımdaki Claude anahtarı eksik. |
| `command sandbox is not usable` | Ajanların komut kutusu (bubblewrap ve socat) kurulamamış. Actions kaydında "Install the command sandbox" adımına bak. Bot bu durumda güvenlik için hiç çalışmaz. |
| Raporda "İzin verilmeyen komutlar" bölümü | Ajanlar bir komutu yazılışı yüzünden çalıştıramamış; komut bölümde yazılı. Bir kez görünmesi sorun değil, her hafta tekrar ederse ajan talimatı ya da `bot/run_agents.sh` içindeki izinler düzeltilmeli. |
| Web uygulamasının adresi değişti | Repo → Settings → Secrets and variables → Actions → **Variables** → `SHEET_WEBAPP_URL` = yeni adres (sitedeki `script.js` de güncellenmeli). |

## Elle çalıştırma (isteğe bağlı)

```bash
pip install -r bot/requirements.txt
python3 bot/scripts/fetch_live.py          # canlı listeyi indir
bash bot/run_agents.sh                      # ajanlar (ANTHROPIC_API_KEY ya da CLAUDE_CODE_OAUTH_TOKEN gerekir)
python3 bot/scripts/validate.py gate        # doğrulama
python3 bot/scripts/publish.py append       # tabloya yaz (SHEET_BOT_TOKEN gerekir)
python3 bot/scripts/finalize.py             # rapor
python3 -m unittest discover -s bot/tests   # testler
```
