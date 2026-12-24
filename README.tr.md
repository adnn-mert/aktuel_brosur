<div align="center">

<img src="images/hero.png" alt="Çarşı Pazar: dört telefonda ana ekran, broşürdeki ürünler, alışveriş listesi ve broşür sayfası">

# Çarşı Pazar

**36 market ve mağaza zincirinin bu haftaki indirimleri, büyüklerimizin de rahatça kullanabileceği tek uygulamada.**

[English](README.md) · [Android için indir](https://github.com/adnn-mert/aktuel_brosur/releases/latest) · [Ekran görüntüleri](#ekran-görüntüleri)

</div>

Aktüel broşürler onlarca siteye dağılmış durumda ve çoğu küçük yazılı. Çarşı Pazar bunları bir araya
getirir, içindeki ürünlerde arama yaptırır ve hepsini büyük, okunaklı yazıyla gösterir.

## Neler yapabilirsiniz?

- **36 zincire tek yerden bakın:** market, kozmetik, ev ve elektronik. 27'sinin broşürleri uygulamada,
  dördünün internet mağazasındaki indirimli ürünleri var. Beşi (ebebek, Koçtaş, Madame Coco, Teknosa,
  Vatan Bilgisayar) uygulama içinde kendi sitesinde açılır.
- **Broşürleri okuyun:** bu hafta, gelecek hafta ve son dört hafta. Büyük yakınlaştırma ve sayfa
  düğmeleri her zaman ekranda. Ürünlere liste ya da ızgara olarak da bakabilirsiniz.
- **Yerel marketleri görün:** şehrinizi seçin, oradaki bölgesel marketler gelsin.
- **Ürün arayın:** "süt" yazın, hangi markette kaç lira olduğunu ucuzdan pahalıya görün. Yiyecek,
  içecek ve birçok ev ürünü kilo, litre, rulo ya da tane fiyatına göre sıralanır; farklı boylar da kıyaslanır.
- **Fiyatın koşulunu bilin:** kart fiyatı, alışveriş alt sınırı, çoklu alım ve KDV hariç fiyatlar
  açıkça yazılır, raf fiyatıyla karışmaz.
- **Alışveriş listesi yapın:** broşürden ekleyin ya da kendiniz yazın. Liste markete göre ayrılır,
  indirimleri hesaba katarak toplamı gösterir.
- **Geçmiş alışverişlerinize bakın:** biten alışverişler telefonunuzda saklanır. Daha önce aldığınız ürün
  yeniden listenizdeyse uygulama zam mı indirim mi geldiğini söyleyebilir.
- **Haberdar olun:** seçtiğiniz markete yeni broşür gelince telefonunuza bildirim gelir.
- **İnternetsiz kullanın:** bir kez açtığınız broşürler ve listeniz markette de açılır.

## Büyüklerimiz için tasarlandı

- Düğmeler en az 56 dp, yazılar en az 18 sp. Telefonun yazı boyu %200 olunca da düzen bozulmaz.
- Arayüz yazılarının kontrastı açık ve koyu temada WCAG AAA (7:1) düzeyindedir.
- Her hareketin görünen bir düğmesi vardır; hiçbir şey kaydırmanın ya da uzun basmanın arkasına saklanmaz.
- TalkBack ekran okuyucusuyla kullanılabilir. Dili gündelik Türkçedir.

## Kurulum

1. [Son sürüm](https://github.com/adnn-mert/aktuel_brosur/releases/latest) sayfasından **arm64** dosyasını
   indirin. Eski bir telefonda kurulmazsa **armv7** dosyasını deneyin.
2. Dosyayı açın. Telefon sorarsa bu kaynaktan yüklemeye izin verin.

## Ekran görüntüleri

<table>
  <tr>
    <td align="center"><img src="images/home.png" width="200" alt="Arama, liste, kategoriler ve market logolarıyla ana ekran"><br>Ana ekran</td>
    <td align="center"><img src="images/regional.png" width="200" alt="Seçilen şehirdeki bölgesel marketler"><br>Yerel marketler</td>
    <td align="center"><img src="images/chain.png" width="200" alt="Marketin broşürleri"><br>Broşürler</td>
    <td align="center"><img src="images/viewer.png" width="200" alt="Yakınlaştırma ve sayfa düğmeleriyle broşür sayfası"><br>Broşür</td>
  </tr>
  <tr>
    <td align="center"><img src="images/products.png" width="200" alt="Broşürdeki ürünler, liste görünümü"><br>Ürünler</td>
    <td align="center"><img src="images/products_grid.png" width="200" alt="Aynı ürünler, ızgara görünümü"><br>Izgara</td>
    <td align="center"><img src="images/compare.png" width="200" alt="Boyuna göre ayrılmış su, litresi en ucuz olan üstte"><br>Litre fiyatı</td>
    <td align="center"><img src="images/search.png" width="200" alt="Birkaç marketten yumurta, tanesi en ucuz olan üstte"><br>Arama</td>
  </tr>
  <tr>
    <td align="center"><img src="images/list.png" width="200" alt="Markete göre ayrılmış, zam ve indirim notlu alışveriş listesi"><br>Alışveriş listesi</td>
    <td align="center"><img src="images/history.png" width="200" alt="Tarihe göre geçmiş alışverişler"><br>Geçmiş alışverişler</td>
    <td align="center"><img src="images/home_dark.png" width="200" alt="Koyu temada ana ekran"><br>Koyu tema</td>
    <td align="center"><img src="images/home_large.png" width="200" alt="Yazı boyu %200 iken ana ekran"><br>Büyük yazı</td>
  </tr>
</table>

## Bilmeniz gerekenler

- Bazı marketler fiyatları yalnızca resim olarak yayınlar. Bu fiyatlar yapay zekâyla okunur ve
  aramada "Broşürden okundu" etiketi taşır. Emin olmak için ürüne dokunup okunduğu sayfaya bakabilirsiniz.
- Kendi sitesinde açılan beş zincir ürün aramasına dahil değildir.
- Çarşı Pazar bağımsız bir projedir, marketlerle bağlantısı yoktur. Broşür görselleri, ürün adları,
  fiyatlar ve logolar sahiplerine aittir. Bir marketi temsil ediyorsanız ve içeriğinizin kaldırılmasını
  istiyorsanız [buradan yazın](https://github.com/adnn-mert/aktuel_brosur/issues).

Teknik ayrıntılar [İngilizce sayfada](README.md#how-it-works). Kaynak kod özeldir, istek üzerine gösterilebilir.

© 2026 adnn-mert. Bütün hakları saklıdır. Bkz. [LICENSE](LICENSE).
