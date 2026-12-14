PINGER - kurulum / derleme dosyalari
====================================
Iki surum, tek kod tabani:
  Pinger (normal)        src/main.py     - ping, kesinti gecmisi, ag puani, hiz testi
  Pinger for Manager     src/manager.py  - agdaki cihazlari izler (ARP + ping)

src/        Uygulama kaynak kodu (girisler: main.py ve manager.py)
windows/    build.bat    -> dist\windows\pinger.exe + pinger-manager.exe
                           ve (Inno Setup 6 kuruluysa) dist\pinger-setup.exe
            setup.iss    -> tek kurulum: iki programi kurar, hangi surumun
                            varsayilan olacagini sorar (kisayol + otomatik baslatma)
linux/      build.sh     -> dist/linux/pinger + dist/linux/pinger-manager
            install.sh   -> ~/.local altina kurar + uygulama menusu girdisi (./install.sh --kaldir ile kaldirilir)
portable/   portable.bat -> dist\pinger-portable-windows.zip + dist\pinger-manager-windows.zip
            portable.sh  -> dist/pinger-portable-linux.tar.gz + dist/pinger-manager-linux.tar.gz
            Portable pakette portable.txt bulunur: kayitlar exe'nin yanindaki
            "pinger-veri" / "pinger-manager-veri" klasorunde tutulur,
            kayit defterine/sisteme dokunulmaz.

Kaynaktan calistirmak icin: pip install PySide6 ; python src/main.py
Manager: python src/manager.py   (portable icin: --portable)

Veri klasorleri ayridir (%LOCALAPPDATA%\Pinger ve %LOCALAPPDATA%\PingerManager);
tek kopya soketleri de ayridir, iki surum ayni anda calisabilir.

Indirme hizi testi (normal surum)
---------------------------------
- Ayarlar penceresinden acilip kapatilir: olcum araligi 10/15/30 dk, test basina
  veri 2/5/10 MB, test suresi en fazla 6 sn (sure dolunca baglanti kapanir).
- Cloudflare'in herkese acik indirme ucu kullanilir; baska veri gonderilmez.
- Test sirasinda kullanici trafigi varsa (>~400 KB/s) test atlanir; boylece sonuc
  bozulmaz ve kota korunur.
- Test sirasinda 1.1.1.1'e ping atilir; "yuk altinda gecikme" (bufferbloat) kaydedilir.
- Sonuclar SQLite'taki hiz_testi tablosunda tutulur, ana ekrandaki "INDIRME HIZI"
  kartinda gosterilir.

Veri tasarrufu modu
-------------------
- Acikken hiz testi hic calismaz; yalnizca ping (cok kucuk veri) surer.
- Windows'ta "olculu baglanti" (metered) algilanirsa otomatik acilabilir.
- Tasarruf modunda ana ekran kartinda pasif kullanim hizi gosterilir:
  psutil ag sayaclarindan okunur, hic veri harcamaz (kapasite degil kullanim).

Pinger for Manager
------------------
- Once yerel /24 agindaki adreslere paralel ping atilir, sonra ARP/komsu tablosu
  okunur. Ping'e yanit vermeyen telefonlar da ARP'de gorunur.
- Varsayilan tarama araligi 30 sn; 15 sn secilebilir. Bir cihaz 3 tarama ust uste
  gorunmezse cevrimdisi sayilir.
- Cihaz adi DNS/NetBIOS ile cozulur; OUI'den uretici tahmini yapilir. Rastgele MAC
  (ozel Wi-Fi adresi) kullanan telefonlar ayri satir gorunebilir; cifte tiklayip
  kalici ad verilebilir.
- Sadece kendi aginizda kullanin; misafir/okul aglarinda istemci izolasyonu
  nedeniyle liste eksik olabilir.

Ag (Wi-Fi) takibi
-----------------
- Olcumler bagli Wi-Fi adina (SSID) gore siniflanir. Wi-Fi yokken ama internet varsa "Kablolu (Wi-Fi disi)" sayilir.
- Cihaz Wi-Fi'ye bagli degilken (ve internet yokken) 2 olcum (~6 sn) sonra "Wi-Fi baglantisi koptu"
  kesintisi kirmizi olarak kaydedilir; kopma son bagli olunan aga yazilir.
- Her ag icin <veri-klasoru>/aglar/<ag-adi>.json dosyasi tutulur: kopuk saat, ortalama ping, en yuksek ping,
  jitter, paket kaybi, kesinti ve Wi-Fi kopma sayisi, son kesintiler ve 10 uzerinden puan.
  Sayaclar birikimlidir (30 gunluk ham olcum temizligi bunlari silmez).
- Olcum puani (0-10): kesinti, paket kaybi, medyan ve p95 gecikme, jitter alt skorlarinin agirlikli
  geometrik ortalamasi. Kisa kesintiler daha az sayilir (10 sn: 0.3, 30 sn: 0.6).
- Gunluk deneyim puani (ag detayindan, 0-10) sonucu %30 etkiler; bugun tam, dun yarim agirliklidir.
- Yerel/Wi-Fi, ISP, aksam (17-23) ve gece (00-12) puanlari ayrica gosterilir.
- Son 24 saatte 2 saatten az olcum varsa pencere gecmise genisler; yine azsa puan 5'e dogru cekilir.
- Arayuzde alttaki "Kesintiler / Aglar" sekmesinden ag puanlari gorulur; tepsi menusunde "Ag dosyalarini ac" vardir.
- "Kesintiler" veya "Aglar" listesinde bir satira tiklayinca detay sayfasi acilir:
  kesintide sure, neden, ag ve kesinti oncesi/sonrasi olcumler; agda puan kirilimi,
  olcum istatistikleri, o agin kesinti gecmisi ve kullanim uygunlugu (oyun, gorusme,
  4K video, gunluk kullanim) gosterilir. "100 dakikalik film" tahmini, kesinti
  oranina gore toplam izleme suresini hesaplar. "‹ Geri" ya da Esc ile donulur.
- Detay sayfalarindaki "Disa aktar" menusuyle tek bir ag veya tek bir kesinti
  CSV, JSON ya da HTML olarak kaydedilir; CSV dosyasi Excel icin UTF-8 BOM ile yazilir.
- Liste ustundeki filtre cubugunda metin aramasi (ag, neden, tarih), neden ve tarih
  araligi filtresi ile siralama (en yeni/eski/uzun; aglarda puan ve son gorulme) vardir.
  Aglar sekmesinde neden filtresi, o nedenle kesinti yasamis aglari gosterir.
- Kesinti detayinda o kesintiye not eklenebilir ("ISS kaynakli", "modem resetlendi" gibi);
  not kesinti listesinde de gorunur ve disa aktarima dahil edilir.
- Kesinti detayinda "Kesinti kaynagi (nerde koptu?)" cubugu, kesinti sirasindaki olcumlere
  bakarak sorunun yerel agda (modem yanit vermedi) mi yoksa internette mi oldugunu gosterir.
- Tepsi menusundeki "Haftalik ozeti goster" son 7 gunun kesinti ve ag ozetini acar.
  "Haftalik ozet bildirimi" acikken her pazartesi 09:00'den sonra ilk calismada
  kisa bir tepsi bildirimi gosterilir; ayar ayarlar.json icinde saklanir.
- Ag listesinde her satirda 7 gunluk puan sparkline'i gorunur. Ag detayinda gunluk
  puan trendi grafigi ve "Aglari karsilastir" penceresi (tum aglarin puani, kesinti
  sayisi ve trendi) vardir.
- Tepsi menusundeki "Ag puanlari" alt menusu en iyi 8 agi puaniyla listeler; bir aga
  tiklayinca detay sayfasi acilir. Kesinti bildirimine tiklamak da o kesintinin
  detayini acar.

Guncelleme
----------
- Pinger acilistan 15 sn sonra ve sonra her 6 saatte GitHub'daki en son release'i kontrol eder
  (src/surum.py'deki SURUM ile karsilastirir; yalnizca GitHub'a istek atar, baska veri gondermez).
- Yeni surum varsa tepsi bildirimi gelir ve 3 asamali guncelleme sihirbazi acilir:
  1) surum notlari + karar ("Guncelleye devam et", "Daha sonra hatirlat" (24 saat) veya
  "Bu surumu atla"), 2) indirme ilerlemesi (hata olursa "Tekrar dene"), 3) yeniden baslatma
  onayi ("Simdi yeniden baslat" / "Daha sonra baslat"). Tepsi menusunde "Guncelleme var" ve
  "Guncellemeleri denetle" girdileri vardir.
- Guncelle: Windows kurulumunda pinger-setup.exe sessizce calistirilir ve Pinger tepside yeniden baslar;
  Windows portable ve Linux'ta ikili dosya degistirilip yeniden baslatilir. Indirilen dosyanin SHA-256 degeri
  release'in "digest" bilgisiyle dogrulanir. Kaynaktan calistirirken sadece release sayfasi acilir.
- Yeni surum yayinlamak icin: git tag v1.1.0 && git push --tags  (build.yml surumu etiketten alir,
  iki surumu derleyip tek kurulum dosyasi + dort portable arsivi ekler ve release notlarini uretir).

Release cikarma
---------------
PowerShell'de depo klasorunden: .\release.ps1 -Mesaj "aciklama"
(son release/etiketin bir ustunu hesaplar, src\surum.py'yi gunceller, commit + push + tag + push tag yapar;
-Artis minor|major, -Surum 2.0.0 ve -Evet [onay sorma] secenekleri vardir)
