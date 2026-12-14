# Pinger tanıtım sitesi

Statik, bağımlılıksız tanıtım sitesi. Tüm sayfalar `site/` klasöründedir.

## Sayfalar

| Dosya | İçerik |
| --- | --- |
| `index.html` | Ana sayfa: hero, öne çıkanlar, ekran görüntüleri, puan özeti, indirme çağrısı |
| `ozellikler.html` | Özelliklerin ekran görüntüleriyle ayrıntılı anlatımı ve karşılaştırma tablosu |
| `puanlama.html` | 0–10 puanın nasıl oluştuğu, ağırlıklar, güvenilirlik ve yorumlama |
| `ekranlar.html` | Uygulamanın gerçek ekran görüntüleri galerisi (büyütmeli) |
| `sss.html` | Kategorilere ayrılmış, aranabilir sık sorulan sorular |
| `indir.html` | Windows/Linux indirme seçenekleri, gereksinimler ve kurulum |
| `style.css` | Ortak tema ve tüm bileşenler |
| `app.js` | Mobil menü, galeri büyütme, SSS arama, sürüm bilgisi |

Görseller `site/img/` altındadır ve uygulamanın kendi arayüzünden alınmıştır.
İndirme bağlantıları GitHub'daki **en son sürüm** dosyalarını gösterir
(`releases/latest/download/...`); sürüm numarası GitHub API'den canlı çekilir,
API'ye ulaşılamazsa statik metin kalır.

## Yerel önizleme

```powershell
python -m http.server 8080 --directory site
```

Ardından <http://localhost:8080> adresini açın.

## GitHub Pages

Seçenek 1 — GitHub Actions (önerilen): depoya bir iş akışı ekleyip `site/`
klasörünü yayınlayın.

```yaml
name: Sayfa
on:
  push:
    branches: [main]
    paths: [site/**]
permissions:
  contents: read
  pages: write
  id-token: write
concurrency:
  group: pages
  cancel-in-progress: true
jobs:
  yayinla:
    runs-on: ubuntu-latest
    environment:
      name: github-pages
      url: ${{ steps.depo.outputs.page_url }}
    steps:
      - uses: actions/checkout@v4
      - uses: actions/configure-pages@v5
      - uses: actions/upload-pages-artifact@v3
        with:
          path: site
      - id: depo
        uses: actions/deploy-pages@v4
```

Depo **Settings → Pages → Source: GitHub Actions** olarak ayarlanmalıdır.

Seçenek 2 — `site/` içeriğini `docs/` klasörüne kopyalayıp
**Settings → Pages → Deploy from a branch → main /docs** seçin.
