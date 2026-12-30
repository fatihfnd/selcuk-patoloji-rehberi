# Selçuk Patoloji Rehberi — Claude Code çalışma notları

Bu depo, Selçuk Üniversitesi Tıp Fakültesi Tıbbi Patoloji AD için raporlama şablonları ve tanısal rehberden oluşan
statik bir web sitesidir. İçerik YAML'dadır; `build.py` doğrular ve `site/` klasörüne tek sayfalık uygulamayı üretir.
GitHub Actions `main`'e her push'ta derleyip GitHub Pages'e yayınlar.

## Komutlar

- `pip install pyyaml` (docx için isteğe bağlı: `pandoc`)
- `python build.py` → doğrulama + `dist/` (json, txt, docx) + `site/` (index.html, indir/)
- Yerel önizleme: `python -m http.server -d site 8000`

Derleme hata verirse commit atma; hatayı düzelt. Derleyicinin yakaladığı tipik hatalar: virgül / iki nokta içeren
etiketin tırnaksız yazılması, tanınmayan anahtar, ASCII olmayan `id`, metinde geçip alan listesinde olmayan `{token}`.

## Yapı

- `sablonlar/<id>.yaml` — her şablon (tanı, epikriz, makroskopi, isteğe bağlı mikroskopi ve `rehber:` paragrafları)
- `moduller/ortak.yaml`, `biyobelirtec.yaml`, `makro.yaml` — paylaşılan alanlar (`- modul: ortak.lvi`)
- `siniflama.yaml` — her şablonun organ sistemi ve grubu (N / NN / K / S / E); yeni şablon buraya da eklenmeli
- `kodlar.yaml` — basılı formdaki şablon kodları; `katalog.yaml` — yol haritası; `site.yaml` — site adı
- `gonderim/_genel.yaml`, `gonderim/<ad>.yaml` — klinik ekiplere dönük "Materyal gönderimi" bölümü (aşağıda)
- `app/index.template.html` — arayüz (veri derlemede `/*__DATA__*/null` yerine gömülür)

## Üyelik (isteğe bağlı, Supabase)

- `site.yaml`'da `supabase_url` + `supabase_anon_key` varsa derleme supabase-js'i ekler; yoksa site üyeliksiz çalışır.
- Şema ve güvenlik kuralları: `supabase/schema.sql`; kurulum adımları: `docs/UYELIK.md`. `service_role` anahtarı asla depoya girmez.
- Kişisel şablonlar `sablon_surumleri` tablosunda (`paylasim`='kisisel'); `bolum_uyeleri`'ndeki kullanıcılar 'bolum' paylaşabilir.

## Rehber içerikleri

- `rehber/<şablon id>.yaml`: `makroskopi` (adım listesi), `notlar` (her biri `baslik` + `metin`), `sik_hatalar`, isteğe bağlı `giris`.
- `rehber/_genel.yaml`: tüm materyaller için genel makroskopi ilkeleri (sitede "Makroskopi ilkeleri").
- Metinler kaynak protokollerden kopyalanmaz; Türkçe, özgün ve kısa yazılır. Emin olunmayan sayısal eşik yazılmaz.
- Rehberi yazılmış şablonlar: meme (rezeksiyon, iğne), kolorektal, mide, prostat (iğne, radikal), tiroidektomi,
  endometrium karsinomu, akciğer rezeksiyonu, nefrektomi. Kalanlar aynı biçimde tamamlanacak.

## Materyal gönderimi (klinik ekipler için)

- Şablonlardan ve makroskopi ilkelerinden ayrı bölüm; sitede üst menüde "Materyal gönderimi" (`#/gonderim`, `#/gonderim/<ad>`).
- `gonderim/_genel.yaml`: `baslik`, `giris`, `sayfalar` (organ sayfalarının sırası; klasördeki dosyalarla aynı olmalı),
  `bolumler`, `kaynaklar`, `formlar` (`ad` + `dosya`, dosya depoda bulunmalı).
- `gonderim/<ad>.yaml`: `baslik`, `giris`, `sablonlar` (ilgili şablon id'leri; şablon rehberinden bu sayfaya bağlantı verilir),
  `bolumler`, `kaynaklar`. Dosya adı küçük ASCII harf, rakam ve `-`.
- Her bölüm: `baslik`, `maddeler`; isteğe bağlı `yerel` (sitede "Selçuk uygulaması" kutusu: kuruma özgü kararlar,
  genel kuraldan ayrı tutulur) ve `kanit` (her biri `metin` + `kaynak`; varsayılan kapalı "Kanıt" kutusu, yazdırırken açılır).
- Dil klinisyene dönük, kısa ve pratik; literatür sayıları yalnız `kanit` içinde, özgün cümleyle ve kaynak adıyla.
- Kılavuz şekilleri (ör. Federasyon 2010) herkese açık siteye konmaz; yalnız açık lisanslı ya da özgün görsel.
- İstem formu: `assets/istem-formu-uroloji.html` (A4, yazdırılabilir; başlık yazı tipi `assets/fonts/`, OFL).

## İHK rehberi

- Sitede `#/ihk` (genel ilkeler, panel kartları, aranabilir antikor listesi), `#/ihk/p/<panel>`, `#/ihk/a/<antikor id>`.
- `ihk/_genel.yaml`: `baslik`, `giris`, `paneller` (sıra; klasördeki dosyalarla aynı olmalı), `bolumler` (gönderimle aynı
  biçim: `baslik`, `maddeler`, isteğe bağlı `yerel`, `kanit`), `kaynaklar`.
- `ihk/antikorlar.yaml`: `gruplar` (id + ad) ve `antikorlar` (`id`, `ad` bölüm yazımıyla, `grup`, `yer` N/S/M,
  `kullanim`, isteğe bağlı `klon`, `kontrol`, `katalogda`, `not`). Ad, klon ve kontrol dokusu istem sistemindeki
  `test_katalog`tan alındı; katalog kullanım sayıları yalnız sıralamada kullanıldı, siteye konmaz.
- `ihk/paneller/<ad>.yaml`: `baslik`, `giris`, `antikorlar` (antikor id'leri), `istem_seti` (bölüm istem seti adı),
  `sablonlar`, `tablo` (`sutunlar` + `satirlar`; değer hücreleri `+`, `−`, `±` ile başlar; yalnız ilk hücresi
  `**…**` olan satır grup başlığıdır), `bolumler`, `kaynaklar`.
- Yazılmış paneller: keratinler, CK7/CK20, akciğer adeno/skuamöz, prostat bazal hücre, MMR. Sıradakiler için içerik
  kuralları rehberle aynı (özgün Türkçe, emin olunmayan sayısal eşik yok).

## Boş / özel şablonlar

- `sablonlar/serbest.yaml` listede görünmeyen temel şablondur; "Boş şablon oluştur" bunun üzerine sürüm üretir ve sürümdeki
  `sistem` alanına göre ana sayfada "Özel" etiketiyle listelenir.

## Rapor editörüne aktarım (fatihfnd/rapor-editoru)

- `build.py` → `dist/rapor-editoru.json` ve sitede `indir/rapor-editoru.json`: editörün kendi içe aktarma biçimi
  (`{tur: "rapor-editoru-sablon", surum: 1, sablonlar}`); editörde Şablonlar → İçe aktar ile her sekmede yüklenir.
- Epikriz satırları: `seviye: 1` alan `yildiz: true` alır (editörde yalnız işaret, zorunluluk değil). `kosul` / `kosul_alan`
  derlemede `[{alan, deger: [seçenekler]}]` biçimine çözülür; seçenekle eşleşmeyen koşul derlemeyi durdurur. Bağlı alan
  yoksa ya da `gizli` ise koşul aktarılmaz, satır editörde hep görünür.
- Her şablon için: epikriz → sinoptik form (`type: epikriz`, seviye ≤ 2, gizli alanlar hariç); makroskopi varyantı →
  metin şablonu (`makro`); mikroskopi → `mikro`; tam rapor (`_rapor`: klinik, makro, [mikro], tanı, epikriz; çok varyantlı
  şablonda varyant başına bir tane). Ek materyal modülleri bir kez yazılır. `serbest` aktarılmaz.
- Tanı satırı "Tanı; [taraf] yer, alınma şekli" son virgülden bölünür (dx / loc / proc); taraf ve tek boşluktan ibaret
  alınma şekli boş bırakılır (editör kendi listesini önerir). Şablon cümle düzenindedir, editörde "Aa dönüştür" Başlık
  Düzenine çevirir. Boşluk `…` editörde Tab ile doldurulur; "…" içeren seçenekte `other` açılır.
- Tanı satırında `sab` (cümle kalıbı + etiketli alanlar, `tani_alanlari()`), `latAlan` / `locAlan` / `procAlan`, epikriz satırında `alan`: editör
  aynı bilgiyi iki kez sordurmasın diye. Etiketi cümleden çıkarılamayan boşluklar `TANI_ETIKET`te. `dx` eski editör sürümleri için tam cümledir.
- Şablon kodları `kodlar.yaml`da (üç hane, tekil; verilmiş kod değişmez, çünkü basılı formlar dolaşımda). Boş form baskısında kod + karekod
  (`…/editor/#/k/<kod>`) çıkar; dördüncü hane makroskopi varyantı × 3 + seviye. Yeni şablon eklerken kod da yazılır, yoksa derleme durur.
  Karekod kitaplığı `app/qrcode.min.js` (qrcode-generator, MIT), derlemede sayfaya gömülür.
- Her kayıtta `kaynak: selcuk-patoloji-rehberi` ve `kaynak_id` var (ileride güncelleme / temizleme için).
- Editörün kendi kuralları: rapor metni sunucuya gitmez, çıktı tek HTML ve `file://` ile çalışır; aktarım yalnız
  herkese açık şablon verisidir.

## Rapor editörünün GitHub Pages kopyası

- `editor/index.html`: rapor editörünün derlenmiş tek dosyası; sitede `…/selcuk-patoloji-rehberi/editor/` adresinde.
  `rapor-editoru.pages.dev` bazı operatörlerde açılmadığı için konuldu. Ortak eşitleme (bölüm şablonları, sözlük,
  hekim listesi) bu projenin Supabase'indeki `editor_ortak` tablosundadır (yalnız `editor_ortak_oku` / `editor_ortak_yaz`
  RPC'leri anon'a açık; doğrudan tablo erişimi kapalı; günlük yedek `editor_ortak_yedek`, 30 gün). Rehberin
  `sablon_surumleri` / `bolum_uyeleri` tablolarıyla ilgisi yoktur.
- Güncelleme: editör deposunda `npm run build`, çıkan `dist/index.html` buraya `editor/index.html` olarak kopyalanır.
  Bu dosya elle düzenlenmez.

## Arayüz notları

- Giriş sayfası `#/` (kareler: Editör, Şablonlar, Makroskopi, İHK, Moleküler, Gönderim); şablon listesi `#/sablonlar`.
  `#/molekuler` şimdilik "hazırlanıyor" sayfası. Üst menü iki uygulamada aynı; editördeki menü
  rapor-editoru deposunda `src/main.js` (boot) ve `src/style.css` (#site-nav). Renkler ve yazı tipi rehberinkidir.
- Şablon ve rehber sayfasında "Editörde aç" → `editor/#/rehber/<şablon id>` (editör o şablonun tam rapor şablonunu
  açar, birden çok varyant varsa seçtirir). Editörde rehber şablonundan açılan raporda "Rehberde gör" → `#/r/<id>`.
- Telefonda (≤820px) şablon listesindeki kategori / organ filtreleri iki açılır menüye dönüşür.

- Önizlemede "Rapor metni" ve "Sarı boşluklu" görünüm (rapor editörüyle ileride eşlenecek; boşluk = `…`).
- Yazdır menüsü: makroskopi ve tanı-epikriz ayrı sayfa, istenen bölümü basma, sayfaya sığdırma (en az %80 ölçek).

## Şablon sürümleri (hekime özgü / kısa / konsültasyon)

- Paylaşılan sürümler `sablonlar/varyant/<temel>--<ad>.yaml`; yalnız temel şablondan farkları içerir
  (`alanlar`: gizle/etiket/seviye/secenekler, `sira`, `ekle` (id `x_` ile başlar), `tani`, `mikroskopi`, `varsayilanlar`,
  `makro`: alanlar/secenekler, varyantlar.<n>.metin/tekrar/ornekleme, yapilacaklar).
- Sitede şablon sayfasındaki sürüm listesinden oluşturulur; "Bu tarayıcıya kaydet" localStorage'a yazar,
  "YAML indir" / "GitHub'da paylaş" depoya eklenecek dosyayı üretir. Gelen dosyayı `python build.py` ile doğrula.
- Oluşturucuda temel alan "Sil" ile çıkarılır (sürümde `gizle: true`; "Temel şablondan çıkarılan alanlar" listesinden geri
  eklenir). Yeni alan tipleri: seçim, çoklu, metin, ölçüm, sayı, başlık (tipsiz) ve etiketsiz serbest metin
  (`tip: metin`, `etiketsiz: true`; raporda "- Etiket:" olmadan paragraf olarak yazılır). Yeni alanlar `sira` ile temel
  alanların arasına konabilir. Makroskopiye eklenen doldurulabilir alanlar `makro.ekle_alanlar` (id `x_`).
- Temel şablonda bir alanın `id`'si değişirse o temele bağlı sürümleri de güncelle (derleyici bilinmeyen alanda durur).

## İçerik kuralları (bölüm standardı — değiştirmeden önce sor)

- Tanı satırı: `Tanı, lütfen epikrizi okuyunuz; alındığı yer, alınma şekli`. Çoklu materyal numaralı (`1-`, `2-`);
  "-" ile başlayan satır üstteki tanıya bağlı (rezeksiyon + lenf nodu birleşik yazımı).
- Sitolojide kategori parantez içinde: `Foliküler nodüler hastalık ile uyumlu (Bethesda kategori II — benign)`.
  Benign kategorilerde "lütfen epikrizi okuyunuz" yazılmaz.
- Dil: "Görüldü / Görülmedi / Belirlenemedi"; tanıda cümle düzeni (her kelime büyük harf değil).
- Makroskopi: mesafeler tek cümlede; lenf nodları "en büyüğü … cm, en küçüğü … cm çapında … adet".
- Kaset yazımı iki biçimde üretilir (uzun / kısa kod "3P3K"); metinde elle yazılmaz.
- Seviye: 0 gizli (tanı satırını besler), 1 çekirdek (ICCR core / CAP required), 2 standart, 3 geniş.
  Malignite riski (ROM) her zaman seviye 3.
- `id` yalnız küçük ASCII harf, rakam, alt çizgi.
- Kaynak protokollerden metin kopyalanmaz; alanlar Türkçe ve özgün yazılır, kaynak adı `kaynaklar:` altında verilir.
  Emin olunmayan sayısal değer (eşik, ROM) yazılmaz; "kurum tablosuna göre" kalıbı kullanılır.
- Hasta verisi, olgu fotoğrafı ya da kimlik bilgisi depoya hiçbir biçimde girmez.

## Gözden geçirme bekleyenler

- `anal-kanal`, `distal-pankreatektomi`, `karaciger-rezeksiyon`: kaynağı belirsiz; tıbbi içerik satır satır kontrol edilecek.
- Yaklaşık ROM değerleri (Milan, ISRSFC, Yokohama); akciğer TNM 8/9 baskı seçimi; FIGO 2023 endometrium alt evreleri;
  TUR-P örnekleme kuralı.
- Histoloji şablonlarına mikroskopi kalıbı eklenip eklenmeyeceği (karar bekliyor).
- Bulgu dili alana göre değişecek ("Görüldü / Görülmedi" ya da "Saptandı / Saptanmadı"); alan listesi birlikte
  belirlenecek, o zamana kadar mevcut ifadeler korunur.
- Editör aktarımında kaset yazımı: rehber bölge kodlarıyla ("MB (meme başı): … parça … kasette"), editör "A1:" ve
  "2P, 1B, 1K, 1L" biçimiyle çalışıyor; çeviri kararı pilottan sonra.

## Yol haritası

`ROADMAP.md`'ye bak. Yeni bölüm eklerken arayüzü büyütmeden önce içerik biçimini (YAML şeması) netleştir ve
derleyiciye doğrulamasını ekle.
