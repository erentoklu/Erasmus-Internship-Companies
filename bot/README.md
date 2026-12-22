# internErasmus botu

Her salı sabahı (Türkiye saatiyle 06:23) kendiliğinden çalışır, sitede olmayan yeni şirketleri
bulur ve her birini kendi web sitesinde kontrol eder. Bulduğu her şirketi önce koleksiyona, yani
tablodaki **Bot İnceleme** sekmesine yazar; güveni yüksek ve orta olanları oradan ana tabloya (siteye)
geçirir. Site zaten o tablodan beslendiği için yeni şirketler "Recently Added" sekmesinde görünür.
Ayrıca sitede zaten olan şirketlerin eksiklerini kapatır: linki bir dizin sayfasına giden şirketlere
kendi sitesini, iletişim bilgisi boş olanlara kendi sitesindeki genel e-postayı yazar.
Sitenin kendi dosyalarına (index.html, script.js, style.css) dokunmaz.

## Nasıl çalışır

1. **Bakım** (yapay zekâ yok, `bot/scripts/upkeep.py`): sitedeki şirketlerden linki bir dizin sayfasına
   (High Tech Campus, Dutch Digital Agencies, Photo London, UPTEC, PPNT profil sayfaları) gidenlerin
   kendi sitesini o profil sayfasından bulur ve sitenin gerçekten o şirkete ait olduğunu kontrol eder.
   İletişim bilgisi boş olan şirketlerin kendi sitesinde `careers@`, `jobs@`, `info@` gibi ortak
   e-postaları arar. Her çalışmada en fazla 80 link ve 80 iletişim.
2. **Kaşif** (`scout`): öncelikli ülkelerde (`bot/config.yaml`, şimdi İspanya, İtalya, Fransa, İrlanda)
   teknoloji parkı, küme (cluster), kuluçka merkezi, tasarım derneği gibi şirket listesi yayınlayan
   sayfaları bulur. Her çalışmada bu ülkelerden sitede en az şirketi olan üçüne odaklanır.
3. **Toplayıcı** (`harvester`): bu listelerden şirket adlarını ve web sitelerini çeker, sitede zaten
   olanları eler, kalanları kuyruğa (`bot/state/backlog.jsonl`) koyar. Kuyruktan önce odak ülkelerin
   şirketleri alınır.
4. **Zenginleştirici** (`enricher`, aynı anda 4 tane): kuyruktaki her şirketin kendi sitesini okur;
   şehir, ülke, kategori, açıklama, uygun bölümler, `info@` gibi ortak e-posta, telefon ve linki yazar.
5. **Düzeltici** (`fixer`): bakım adımının bulamadığı linkleri (profil sayfasında site yazmayan şirketler,
   linki hiç olmayanlar) web'de arayarak bulur. Her çalışmada en fazla 15 şirket.
6. **Doğrulama** (yapay zekâ yok, `bot/scripts/validate.py` ve `upkeep.py gate`): HTML ve script temizliği,
   ülke ve kategori kontrolü, dizin ya da sosyal medya linklerini reddetme, kişisel e-postaları silme,
   tekrar kontrolü. Düzeltmelerde ayrıca: şirket adı sitedekiyle aynı mı, e-posta şirketin kendi alan
   adında mı, iki şirkete aynı site verilmiş mi.
7. **Denetçi** (`checker`): reddedilen ama düzeltilebilen kayıtları düzeltir, birkaç kaydı yeniden kontrol eder.
8. **Yayıncı** (yapay zekâ yok, `bot/scripts/publish.py`): yeni şirketlerin hepsini koleksiyona (Bot İnceleme)
   yazar, güveni `high` ya da `medium` olanların `onay` kutusunu işaretler ve onları siteye taşır. Düzeltmeleri
   de tabloya yazar. Tabloya Apps Script üzerinden ve Google servis hesabıyla (kurulumun 5. adımı) yazar.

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
| `GOOGLE_SERVICE_ACCOUNT_JSON` | servis hesabının anahtar dosyası (5. adım) |
| `SHEET_SPREADSHEET_URL` | sitenin verisinin olduğu tablonun adresi (5. adım) |

### 4. İlk çalıştırma

1. Repo → **Actions** → soldan **internErasmus bot** → **Run workflow**.
2. İlk sefer için **max_new** kutusuna `5` yaz ve **Deneme** kutusunu işaretle. Bu turda tabloya hiçbir şey
   yazılmaz; bulunan şirketler çalışmanın özet sayfasında listelenir (30-60 dakika sürer).
3. Sonuç hoşuna giderse kutuyu işaretlemeden bir kez daha çalıştır. Bundan sonra bot her salı kendisi çalışır.

### 5. Google servis hesabı (bir kez, yaklaşık 10 dakika)

Servis hesabı, botun tabloya Apps Script'i güncellemene gerek kalmadan yazabilmesi için Google'da açılan
ayrı bir "robot" hesaptır. Yalnızca onunla paylaştığın dosyalara erişebilir. Bot onunla koleksiyondaki
`onay` kutularını işaretler ve sitedeki şirketlerin düzeltmelerini yazar. Kurmazsan bot yine çalışır:
yeni şirketleri Apps Script tek adımda yazar, düzeltmeler ise bekler.

**Google Cloud**

1. https://console.cloud.google.com/projectcreate adresini tablonun sahibi olan Google hesabınla aç.
   Şartları kabul etmeni isterse kutuyu işaretleyip **Kabul et ve devam et**'e bas.
2. **Proje adı**na `internErasmus bot` yaz, **Oluştur**'a bas. Sağ üstteki bildirimde **Projeyi seç**'e bas.
3. https://console.cloud.google.com/apis/library/sheets.googleapis.com adresini aç. Üstte seçili projenin
   `internErasmus bot` olduğuna bak, **Etkinleştir**'e bas.
4. https://console.cloud.google.com/iam-admin/serviceaccounts/create adresini aç. Ada `internerasmus-bot` yaz,
   **Oluştur ve devam et**'e bas. Sonraki iki bölümü boş bırakıp **Bitti**'ye bas. (Bitti'ye basmadan
   çıktıysan sorun yok, hesap "Oluştur ve devam et"le oluştu.)
5. Hizmet hesapları listesinde ilk sütun **E-posta**. Oradaki mavi `internerasmus-bot@….iam.gserviceaccount.com`
   adresini kopyala (7. madde için), sonra adrese tıkla.
6. Üstteki **Anahtarlar** sekmesi → **Anahtar ekle** → **Yeni anahtar oluştur** → **JSON** → **Oluştur**.
   Bilgisayarına bir `.json` dosyası iner.

**Google Sheets**

7. Sitenin verisinin olduğu tabloyu aç → sağ üstte **Paylaş** → 5. maddedeki adresi yapıştır → yetki
   **Düzenleyen** → **Kişileri bilgilendir** işaretini kaldır → **Paylaş**. "Bot İnceleme" bu tablonun bir
   sekmesi değil de ayrı bir dosyaysa onu da aynı şekilde paylaş.

**GitHub** (Settings → Secrets and variables → Actions → **New repository secret**)

8. **Name**: `GOOGLE_SERVICE_ACCOUNT_JSON`. **Secret**: indirilen `.json` dosyasını Not Defteri ile aç,
   **Ctrl+A** ile hepsini seç, kopyalayıp yapıştır. **Add secret**.
9. Tekrar **New repository secret**. **Name**: `SHEET_SPREADSHEET_URL`. **Secret**: tablonun adres
   çubuğundaki link. **Add secret**.
10. İndirilen `.json` dosyasını bilgisayarından sil. O bir anahtardır; kimseyle paylaşma, sohbete yapıştırma.

Bir sonraki çalışmanın raporunda düzeltmeler "düzeltildi" diye görünür. Erişim sorunu olursa rapor
hangi adresle paylaşman gerektiğini yazar.

## Günlük kullanım

- **Ne eklendi?** Her çalışmanın raporu `bot/runs/TARİH.md` dosyasında ve Actions'taki çalışma sayfasında.
- **Koleksiyon (Bot İnceleme sekmesi):** botun bulduğu her şirket burada. `durum` sütunu: `yayında` = sitede
  (`site_id` sitedeki numarası), `bekliyor` = koleksiyonda, siteye eklenmedi (güveni düşük ya da toplama
  çalışmasında bulundu), `zaten sitede` = siteye taşınırken aynısı bulundu.
- **Koleksiyondan siteye eklemek için** satırın `onay` kutusunu işaretle; bir sonraki çalışmada siteye taşınır.
  Beklemek istemezsen Apps Script'te `ieBot_publishApprovedNow` fonksiyonunu çalıştır.
- **Beğenmediğin bir şirket mi var?** Ana tablodan satırını silmen yeterli. Bot onu hatırlar, tekrar eklemez.
- **Ayarlar** `bot/config.yaml` dosyasında: her turda kaç şirket, öncelikli ülkeler, hariç ülkeler,
  model, bütçe. GitHub'da dosyayı açıp kalem simgesiyle düzenleyebilirsin.
- **Hiçbir şirket sana sormadan siteye geçmesin istersen** `bot/config.yaml` içinde `publish_mode: review`
  yap. O zaman bot her şeyi koleksiyona yazar, siteye yalnızca senin işaretlediklerin geçer.
- **Bulunan bütün şirketler Excel olarak:** tabloda **Bot İnceleme** sekmesini aç, **Dosya → İndir →
  Microsoft Excel (.xlsx)**. Sekme her çalışmada güncellenir, yani her indirdiğinde en güncel hâlini alırsın.
  Her çalışmanın Actions günlüğünde de "List the companies the bot has found" adımı bu şirketleri
  (`excel-row` satırları) yazar.
- **Kategoriler** `bot/taxonomy.yaml` dosyasında. Bot yalnızca bu listedeki ana kategorileri kullanır.
- **Ülkeler** de `bot/taxonomy.yaml` dosyasında (`countries`). Sitedeki konum filtresi bu listeden üretilir
  (aşağıdaki "Filtre ayarları"). İngiltere ve İsviçre 2027'de Erasmus+'a geri döndüğü için listede.

## Kullanım bitene kadar toplama

Bot birkaç çalışmayı arka arkaya yapabilir, örneğin Claude haftalık kullanımın bitene kadar:

1. **Actions → internErasmus bot → Run workflow**.
2. **Toplama: en fazla kaç çalışma arka arkaya** kutusuna bir sayı yaz (örneğin `40`). "Deneme" kutusu boş kalsın.
3. **Run workflow** düğmesine bas.

- Her çalışma bitince bir sonraki kendiliğinden başlar. Listede "internErasmus bot (toplama, 39 kaldı)"
  gibi görünür.
- Bu çalışmalar bütün zamanı yeni şirketlere ayırır: sitedeki şirketlerin bakımı yapılmaz.
- Claude kullanım sınırına gelince bot bekler, saatte bir küçük bir istekle sınırın açılıp açılmadığına
  bakar ve açılınca devam eder. Sınır yaklaşık 5,5 saatte açılmazsa ya da mesajda "weekly" geçerse
  (haftalık sınır) toplama biter. Başka bir hata olursa da durur.
- Toplama sürerken Claude'u sen de kullanırsan aynı kullanım hakkından harcanır.
- **Durdurmak için:** Actions sekmesinde çalışan ya da bekleyen "internErasmus bot (toplama ...)" satırını aç,
  sağ üstteki **Cancel workflow** düğmesine bas. İptal edilen çalışma yenisini başlatmaz.
- Toplama çalışmaları yeni şirketleri yalnızca koleksiyona (Bot İnceleme) yazar, `publish_mode` ne olursa olsun
  siteye eklemez. Beğendiklerinin `onay` kutusunu işaretlersen bir sonraki çalışmada siteye geçerler.
- Toplama çalışmalarından sonra ülke ve alan sayfaları yeniden üretilmez (siteye yeni şirket girmediği için);
  Netlify kredisi harcanmaz.

## Sitedeki şirketlerin düzeltilmesi

- **Senin yazdığın hiçbir değer değişmez.** Link yalnızca hücrede hâlâ eski dizin linki duruyorsa, iletişim
  yalnızca hücre boşsa yazılır. Bot çalışırken sen o hücreyi değiştirdiysen dokunmaz ve raporda söyler.
- **Ne değişti?** Her değişiklik, eski değeriyle birlikte tablodaki **Bot Güncellemeler** sekmesine yazılır
  (tarih, site_id, şirket, alan, eski, yeni, kanıt sayfası). Raporun "Mevcut şirketlerin bakımı" bölümünde
  sayılar ve bu sekmenin linki var.
- **Bir düzeltmeyi geri almak için** Bot Güncellemeler'deki `eski` değeri kopyalayıp ana tablodaki aynı
  hücreye yapıştır. Bot o şirketin o alanına bir daha dokunmaz.
- **Ayarlar** `bot/config.yaml` dosyasında: `upkeep_links_per_run` ve `upkeep_contacts_per_run` (bir
  çalışmada en fazla kaç link ve iletişim, şimdi 80), `upkeep_agent_per_run` (düzelticiye en fazla kaç
  şirket, şimdi 15; Claude kullanımından düşer). 0 yazarsan o iş yapılmaz.
- `publish_mode: review` iken düzeltmeler ana tabloya yazılmaz, yalnızca Bot Güncellemeler'e `öneri`
  olarak listelenir.
- Düzeltmeleri bot, Google servis hesabıyla (kurulumun 5. adımı) kendisi yazar; aynı kurallarla: yazmadan
  hemen önce hücreleri tekrar okur, değişmişse dokunmaz. Servis hesabı yoksa düzeltmeler
  `bot/state/pending_updates.jsonl` dosyasında bekler ve rapor "Kurulum gerekiyor" der.

### Servis hesabı kurmak istemezsen: Apps Script'i güncelle

Servis hesabı yerine Apps Script'teki `BotWebhook` dosyasının yeni sürümü de düzeltmeleri yazabilir:

1. GitHub'da repoyu aç → `bot` klasörü → `apps_script` → `BotWebhook.gs` dosyasına tıkla.
2. Dosyanın sağ üstündeki **Copy raw file** düğmesine bas (üst üste iki kare simgesi). Bütün dosya kopyalanır.
3. Sitenin verisinin olduğu Google Sheets dosyasını aç → üst menüden **Uzantılar** → **Apps Script**.
4. Soldaki **Dosyalar** listesinde **BotWebhook.gs** dosyasına tıkla.
5. Kodun içine tıkla, **Ctrl+A** ile hepsini seç, **Delete** ile sil, **Ctrl+V** ile yeni kodu yapıştır.
6. Üstteki **Projeyi kaydet** (disket simgesi) düğmesine bas ya da **Ctrl+S**.
7. Sağ üstteki mavi **Dağıt** düğmesi → **Dağıtımları yönet**.
8. Açılan pencerede solda mevcut web uygulaması seçili olur; üstteki **kalem simgesine (Düzenle)** bas.
9. **Sürüm** kutusunu aç → **Yeni sürüm** seç → alttaki **Dağıt** düğmesine bas → **Bitti**.
   **Yeni dağıtım** oluşturma; o yeni bir adres verir ve site bozulur.

`ieBot_setup`'ı yeniden çalıştırmana gerek yok: anahtar aynı kalır, yeni izin istenmez.

## Ülke ve alan sayfaları (Google için)

Site şirketleri sayfa açıldıktan sonra JavaScript ile yüklediği için Google ana sayfada şirket göremez.
Bu yüzden `bot/scripts/build_pages.py` aynı tablodan sade HTML sayfalar üretir:

| Adres | İçerik |
|---|---|
| `internerasmus.com/internships/` | bütün ülkeler ve alanlar |
| `internerasmus.com/internships/germany/` | bir ülkedeki bütün şirketler |
| `internerasmus.com/internships/germany/software/` | bir ülkede bir alan |
| `internerasmus.com/internships/software/` | bir alan, bütün ülkeler |

Ayrıca `sitemap.xml`, `robots.txt`, ana sayfanın altındaki "Browse internships by country / field"
bağlantılarını, ana sayfanın Google açıklamasını ve ana sayfadaki ülke ve alan filtresinin ayarlarını da o
yazar. Filtre bu sayfalarla aynı kuralları kullanır: "Software & IT" seçince ana sayfada da
`/internships/software/` sayfasındaki şirketler çıkar.

- **Ne zaman güncellenir?** Her salı bot bittikten sonra **internErasmus pages** iş akışı kendiliğinden
  çalışır: canlı listeyi indirir, sayfaları yeniden üretir ve değişiklik varsa repoya kaydeder; Netlify bu
  kaydı yayınlar. Tabloda elle değişiklik yaptıysan ve hemen yansısın istiyorsan: **Actions → internErasmus
  pages → Run workflow**. Değişiklik yoksa hiçbir şey kaydedilmez ve Netlify yeni yayın yapmaz.
- **Netlify kredisi:** Netlify hesabın krediye dayalı ücretsiz plandaysa (Eylül 2025'ten sonra açılan
  hesaplar) her canlı yayın 15 kredi harcar, ayda 300 kredi vardır ve bitince site durur. Sayfalar haftada
  en fazla bir kez yayınlanır (ayda yaklaşık 60-75 kredi). Repoya yaptığın her kayıt da bir yayın sayılır.
- **Ayarlar** `bot/pages.yaml` dosyasında: bir sayfa için en az kaç şirket gerektiği
  (`min_companies_per_page`, şimdi 5) ve 25 alanın hangi kategori yazımlarını topladığı (`fields`).
  Çalışma özetinde "Hiçbir alana girmeyen kategori yazımları" görürsen o yazımı uygun alanın
  `categories` listesine ekle.
- **Ana sayfanın Google açıklaması** (arama sonucunda başlığın altındaki satırlar): metin `bot/pages.yaml`
  içindeki `home_description` ayarında. `{companies}` yerine şirket sayısı aşağı yuvarlanarak yazılır
  (1.773 şirket → "1,700+"), sayı yüzlük basamak atlayınca açıklama kendiliğinden güncellenir. Google
  yaklaşık 155 karakterden sonrasını keser; daha uzun yazarsan çalışma özeti uyarır. Google yeni açıklamayı
  sayfayı tekrar taradığında gösterir; hızlandırmak için Search Console'da üstteki arama kutusuna
  `https://internerasmus.com/` yaz → **Dizine eklenmesini iste**.
- **Filtre ayarları:** `bot/pages.yaml` içindeki alanları ya da `bot/taxonomy.yaml` içindeki ülkeleri
  değiştirirsen ana sayfadaki filtre bir sonraki üretimde güncellenir. Hemen güncellemek için
  `python3 bot/scripts/build_pages.py --filters-only` çalıştır (şirket listesi gerekmez); testler de
  bunu ister.
- `internships/` klasörünü, `sitemap.xml`, `robots.txt` dosyalarını ve `index.html` içindeki
  `internerasmus-pages`, `internerasmus-meta` ve `internerasmus-filters` işaretleri arasını elle
  düzenleme; bir sonraki üretimde üzerine yazılır.
  `index.html`'i bilgisayarındaki eski bir kopyayla değiştirirsen işaretler silinir ve ana sayfadaki
  bağlantılar güncellenmez (çalışma özeti bunu "UYARI" ile söyler).

### Google Search Console

Site, Search Console'a `https://internerasmus.com/` (URL öneki) olarak eklendi. Sahiplik, ana klasördeki
`google96b74d28b3bbc6f6.html` dosyasıyla doğrulanır. Google bu dosyayı ara ara yeniden kontrol eder:
**dosyayı silme, adını ya da içeriğini değiştirme**, yoksa doğrulama düşer. (`bot/tests/test_site.py`
dosyanın yerinde durduğunu kontrol eder.)

1. Dosya yayına girince Search Console'da **Doğrula**'ya bas.
2. Soldaki **Site haritaları** → `sitemap.xml` yaz → **Gönder**. Bir kez yeterli, Google sonra kendisi okur.
3. İstersen üstteki arama kutusuna `https://internerasmus.com/internships/` yaz →
   **Dizine eklenmesini iste**.

Sayfaların Google'da görünmesi birkaç hafta ile birkaç ay sürer; Search Console'daki **Sayfalar** raporu
kaç sayfanın dizine girdiğini gösterir.

## Güvenlik

- Yapay zekânın çalıştığı işin repoya yazma izni, Google Sheets anahtarı ve servis hesabı anahtarı yoktur.
  Sadece `bot/scripts` içindeki yardımcıları çalıştırabilir, web'de arama yapıp sayfa okuyabilir ve
  `bot/work/` klasörüne yazabilir.
- Tabloya yazan ikinci iş yapay zekâ kullanmaz; yalnızca doğrulamadan geçen satırları gönderir.
- Bot sadece `info@`, `jobs@`, `hr@` gibi ortak e-postaları yazar, kişilere ait e-postaları siler.
  Sitedeki bir şirkete e-posta eklerken yalnızca şirketin kendi alan adındaki ortak adresleri kullanır.
- Web sayfası okurken `robots.txt` kurallarına uyar ve aynı siteye arka arkaya istek atmaz.
- `SHEET_BOT_TOKEN` sızdıysa Apps Script'te `ieBot_rotateToken` çalıştır ve GitHub'daki secret'ı yeni anahtarla değiştir.
- Servis hesabının anahtarı sızdıysa: Google Cloud → hizmet hesapları → `internerasmus-bot` → **Anahtarlar** →
  eski anahtarın yanındaki çöp kutusu → sil. Sonra kurulumun 6. ve 8. maddeleriyle yenisini ekle. Servis
  hesabının erişimini tamamen kesmek için tablonun **Paylaş** penceresinden adresini kaldırman yeterli.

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
| Raporda "Kurulum gerekiyor" | Google servis hesabı (kurulumun 5. adımı) kurulmamış. |
| Raporda "no access" ve bir `…iam.gserviceaccount.com` adresi | Tablo (ve ayrıysa Bot İnceleme dosyası) o adresle **Düzenleyen** olarak paylaşılmamış (5. adımın 7. maddesi). |
| Raporda "Google Sheets API is not enabled" | 5. adımın 3. maddesi yapılmamış: Google Sheets API'yi servis hesabının projesinde etkinleştir. |
| Raporda "the main spreadsheet is unknown" | `SHEET_SPREADSHEET_URL` secret'ı eksik (5. adımın 9. maddesi). |
| Raporda "no sheet with id, company and link columns" | `SHEET_SPREADSHEET_URL` başka bir dosyayı gösteriyor; sitenin verisinin olduğu tablonun adresini yaz. |
| Raporda "is not valid JSON" | `GOOGLE_SERVICE_ACCOUNT_JSON` secret'ına anahtar dosyasının tamamı yapıştırılmamış. Dosyayı Not Defteri ile açıp hepsini kopyala. |
| Raporda "iletişim (contacts) sütunu yok" | O şirketin satırı `contacts` sütunu olmayan bir sekmede. İstersen o sekmeye `contacts` başlıklı bir sütun ekle. |
| Salı 06:23'te çalışma başlamadı | GitHub zamanlanmış çalışmaları yoğun saatlerde geciktirebiliyor (21 Aralık 2026'da 7,5 saat). Bir saat sonra hâlâ başlamadıysa **Actions → internErasmus bot → Run workflow** ile elle başlat. Zamanlanmış çalışma, bot son 20 saatte zaten çalıştıysa (örneğin elle başlattıysan) hiçbir şey yapmadan biter, böylece bot iki kez çalışmaz. Deneme çalışmaları sayılmaz; elle başlattığın çalışma hiç durdurulmaz. |
| Web uygulamasının adresi değişti | Repo → Settings → Secrets and variables → Actions → **Variables** → `SHEET_WEBAPP_URL` = yeni adres (sitedeki `script.js` de güncellenmeli). |

## Elle çalıştırma (isteğe bağlı)

```bash
pip install -r bot/requirements.txt
python3 bot/scripts/fetch_live.py          # canlı listeyi indir
python3 bot/scripts/upkeep.py auto         # sitedeki şirketlerin linki ve iletişimi (yapay zekâ yok)
bash bot/run_agents.sh                      # ajanlar (ANTHROPIC_API_KEY ya da CLAUDE_CODE_OAUTH_TOKEN gerekir)
python3 bot/scripts/validate.py gate        # doğrulama
python3 bot/scripts/publish.py append       # koleksiyona, oradan siteye yaz (SHEET_BOT_TOKEN, GOOGLE_SERVICE_ACCOUNT_JSON, SHEET_SPREADSHEET_URL)
python3 bot/scripts/upkeep.py gate          # düzeltmelerin kontrolü
python3 bot/scripts/publish.py update       # düzeltmeleri tabloya yaz (aynı anahtarlar)
python3 bot/scripts/finalize.py             # rapor
python3 bot/scripts/build_pages.py          # ülke ve alan sayfaları (--check: sadece rapor)
python3 -m unittest discover -s bot/tests   # testler
```
