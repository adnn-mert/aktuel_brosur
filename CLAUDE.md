# Aktüel Broşür

Türkiye'deki marketlerin aktüel broşürlerini gösteren Flutter uygulaması + veriyi toplayan
Python kazıyıcı (GitHub Actions'ta zamanlanmış çalışır). Kararların ve ilerlemenin tamamı
`PLAN.md` dosyasındadır; işe başlamadan önce onu oku.

## Roller

- **Ana oturum (yönetici):** kod yazmaz. Görev tanımlar, `worker` alt ajanına verir, çıktıyı
  denetler (farkı okur, testleri yeniden çalıştırır, emülatörde bakar), düzelttirir, kabul edince
  commit atar ve `PLAN.md` ilerleme günlüğünü günceller.
- **Çaba seçimi (kullanıcı kararı):** alt ajanın çabasını (`effort`) her görevde yönetici seçer ve
  Agent çağrısında verir. Varsayılan medium. High: nedeni belirsiz teşhis, mimari karar, fiyat/veri
  doğruluğunu etkileyen ince kurallar, medium'da takılmış iş. Xhigh/max yalnızca high'da da takılan iş.
- **`worker` (Opus 5.5, medium):** kodu yazar (kazıyıcı, veri katmanı, iş akışları, testler). Tanımı
  `.claude/agents/worker.md` içinde. Dosyaları çakışmayan görevlerde birden fazlası paralel çalışabilir.
- **`designer` (Fable 5.2, high):** arayüzü ve kullanıcı deneyimini tasarlar ve uygular. Tanımı
  `.claude/agents/designer.md` içinde. Tasarım sistemi `app/DESIGN.md` dosyasında yaşar; arayüze
  dokunan herkes ona uyar.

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
