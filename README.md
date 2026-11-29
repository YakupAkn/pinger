PINGER - kurulum / derleme dosyalari
====================================
src/        Uygulama kaynak kodu (giris: main.py)
windows/    build.bat    -> dist\windows\pinger.exe ve (Inno Setup 6 kuruluysa) dist\pinger-setup.exe
            setup.iss    -> kurulum sihirbazi betigi (kisayol, baslangic secenegi, kaldirma)
linux/      build.sh     -> dist/linux/pinger (tek dosya)
            install.sh   -> ~/.local altina kurar + uygulama menusu girdisi (./install.sh --kaldir ile kaldirilir)
portable/   portable.bat -> dist\pinger-portable-windows.zip
            portable.sh  -> dist/pinger-portable-linux.tar.gz
            Portable pakette portable.txt bulunur: kayitlar exe'nin yanindaki "pinger-veri" klasorunde
            tutulur, kayit defterine/sisteme dokunulmaz.

Kaynaktan calistirmak icin: pip install PySide6 ; python src/main.py   (portable icin: --portable)
