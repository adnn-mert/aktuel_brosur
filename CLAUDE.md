# Aktüel Broşür

Türkiye'deki marketlerin aktüel broşürlerini gösteren Flutter uygulaması + veriyi toplayan
Python kazıyıcı (GitHub Actions'ta zamanlanmış çalışır). Kararların ve ilerlemenin tamamı
`PLAN.md` dosyasındadır; işe başlamadan önce onu oku.

## Roller

- **Ana oturum (yönetici, Claude Opus 5.5):** kullanıcıyla konuşan ve planı yapan tek model; kod
  yazmaz. Görev tanımlar, uygun modele verir, çıktıyı denetler (farkı okur, testleri yeniden
  çalıştırır, emülatörde bakar), düzelttirir, kabul edince commit atar ve `PLAN.md` ilerleme
  günlüğünü günceller.
- **Model seçimi (kullanıcı kararı):** işi yapacak modeli her görevde yönetici kendisi seçer,
  kullanıcıya sormaz. Proje T3 Code'da açılır; üç sağlayıcı kullanılır ve yük aralarında dağıtılır ki
  hiçbirinin limiti dolmasın: Claude (yerel `Agent`), Codex (GPT-6.2 Sol / Astra) ve Antigravity
  (Gemini 4 Neon / Carbon / Hydrogen), son ikisi `delegate_task` ile. Başlangıç dağılımı:
  - Kazıyıcı, veri katmanı, iş akışları, testler: GPT-6.2 Sol.
  - Nedeni belirsiz teşhis, mimari karar: GPT-6.2 Astra (high) ya da `worker`.
  - Arayüz ve deneyim (`designer` rolü): Gemini 4 Neon (high).
  - Uzun dosya/log okuma, araştırma: Gemini 4 Carbon. Basit mekanik işler: Gemini 4 Hydrogen.
  - Kod incelemesi: kodu yazandan farklı bir sağlayıcı.
  Dağılım, hangi modelin hangi işte iyi çıktığı görüldükçe değişir. Fable ve Mythos kullanılmaz
  (kullanıcının planında yok).
- **Çaba seçimi (kullanıcı kararı):** alt ajanın çabasını her görevde yönetici seçer ve çağrıda verir
  (`effort` / `reasoningEffort` / `thought_level`). Varsayılan medium. High: nedeni belirsiz teşhis,
  mimari karar, fiyat/veri doğruluğunu etkileyen ince kurallar, medium'da takılmış iş. Xhigh/max
  yalnızca high'da da takılan iş.
- **`worker` rolü:** kodu yazar (kazıyıcı, veri katmanı, iş akışları, testler). Rol tanımı
  `.claude/agents/worker.md` içinde; başka sağlayıcıya verilen görevde de o dosyayı okuması söylenir.
  Dosyaları çakışmayan görevlerde birden fazlası paralel çalışabilir.
- **`designer` rolü:** arayüzü ve kullanıcı deneyimini tasarlar ve uygular. Rol tanımı
  `.claude/agents/designer.md` içinde (yerel yedek: Opus). Tasarım sistemi `app/DESIGN.md`
  dosyasında yaşar; arayüze dokunan herkes ona uyar.

## Kurallar

- Bot engeli dolanılmaz: sahte tarayıcı parmak izi, vekil sunucu döndürme, CAPTCHA çözme,
  şifreli içerik çözme yazılmaz. Engelleyen market web görünümüne alınır ya da listeden çıkar.
- Kazıyıcı kendini dürüst bir `User-Agent` ile tanıtır, alan adı başına saniyede en fazla 1 istek atar.
- Repoya gizli bilgi girmez (API anahtarı, servis hesabı dosyası, `.env`). Gizli bilgiler GitHub Secrets'ta durur.
- Bir kaynak bozulursa diğerleri etkilenmez; şemaya uymayan çıktı yayınlanmaz.
- Kod, tanımlayıcılar ve commit mesajları İngilizce; arayüz metinleri Türkçe ve çeviri dosyasında.
- Arayüz yaşlı kullanıcıya göre: dokunma hedefi en az 56 dp, yazı en az 18 sp, yüksek kontrast.

## Komutlar

Kazıyıcı (proje kökünden çalıştırılır; `scraper/` Python paketidir, sanal ortam kökteki `.venv`):

```bash
python -m pytest
```

```bash
python -m scraper run --only bim --dry-run
```

Uygulama (`app/` içinde):

```bash
flutter analyze
```

```bash
flutter test
```

```bash
flutter run -d emulator-5554
```

Emülatör: `flutter emulators --launch Medium_Phone`
