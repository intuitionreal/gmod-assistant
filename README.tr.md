# GMod Asistanı – Garry's Mod addon, harita, model ve Lua için yapım ortağın

**Model, karakter, animasyon, doku, ses, efekt, harita, GLua, Helix, FPS ve Workshop. Ne yapmak istediğini ya da neyin bozuk olduğunu yaz. Claude gerçek dosyalarına bakar, seninle birlikte çözer.**

[English](README.md) · MIT lisansı · Python 3.9+, başka paket gerekmez

---

## Bu nedir?

Garry's Mod için model, harita, addon ya da sunucu yapanlara yardım eden bir eklenti. İçinde **10 skill** ve bir **komut satırı aracı** (`gmodkit`) var.

Claude Lua'yı zaten biliyor. Bilmediği şey, *senin* modelinin arkadaşında neden ERROR olduğu. Cevap dosyaların içinde: eksik bir kaplama, ters dönmüş bir üçgen, 511 karakterde kesilen bir yazı. `gmodkit` bu dosyaları okur, skill'ler de Claude'a sonucun ne demek olduğunu ve ne yapılacağını anlatır.

Bilgiler büyük bir Garry's Mod roleplay sunucusu yapılırken karşılaşılan sorunlardan çıktı: karakterler, kıyafetler, canavarlar, evler, büyük bir harita, kalabalık bot testleri ve Workshop yüklemeleri. Notların çoğunda ne kadar emin olunduğu yazar: **[seen]** oyunda görüldü, **[tool]** derleyici ya da ölçümle doğrulandı, **[guess]** doğrulanmadı.

## Neler sorabilirsin?

> Oyuncu modelim kırmızı ERROR ama kıyafetleri düzgün.

> Haritam bende düzgün, arkadaşım zemini mor görüyor. Neyi yüklemeyi unuttum?

> Hammer++ haritamı açarken kapanıyor.

> Blender'dan karakter çıkardım. Boyutunu ayarla, QC'sini yaz, derle.

> Bu Mixamo animasyonunu normal GMod modeline uyarla.

> 40 kişi olunca sunucu kasıyor. Nereden başlayalım?

> Eklenti kurduğumdan beri Helix sunucum açılışta takılıyor.

> Bu addon Workshop'a hazır mı? İçinde şifre ya da webhook kalmış mı?

## Kurulum

Claude Code içinde:

```
/plugin marketplace add intuitionreal/gmod-assistant
/plugin install gmod-assistant@gmod-assistant
```

Bu komutlar için [Git](https://git-scm.com) gerekir. Windows'ta: `winget install Git.Git`, sonra Claude Code'u yeniden başlat.

**Git olmadan:** Code > Download ZIP ile indir, silmeyeceğin bir klasöre çıkar, sonra:

```
/plugin marketplace add C:\klasor\gmod-assistant-main
/plugin install gmod-assistant@gmod-assistant
```

Yeni bir oturum aç ve sorununu yaz. Skill adı söylemen gerekmez.

Garry's Mod derleyicileri Windows programı olduğu için asıl hedef Windows'tur. `python` yazınca Microsoft Store açılıyorsa python.org'dan Python kur.

## Skill'ler

| Skill | Neye yarar |
|---|---|
| **gmod-doctor** | Başlangıç: belirtiden sebebe, güvenlik kuralları, kurulum hataları |
| **gmod-models** | ERROR, ters ya da görünmez yüzeyler, studiomdl, QC, sınırlar, çarpışma, görünmez duvar |
| **gmod-import** | Unreal, Unity, CryEngine, Source ya da Blender'dan karakter, kıyafet, silah, canavar, binek, evcil hayvan ve harita aktarma |
| **gmod-animation** | ValveBiped'e uyarlama, `$includemodel` paketleri, T-pozu, yan yürüme, kök hareketi, vuruş anı |
| **gmod-textures** | VTF/VMT, mor-siyah doku, PBR'den Source'a çevirme, saydamlık, normal haritası, bellek |
| **gmod-audio-fx** | WAV sorunları, döngüler, parçacık efektlerini Lua ile yeniden kurma |
| **gmod-maps** | Eksik içerik, BSP adını değiştirme, Hammer++ çökmesi, titreyen yüzeyler, prop sınırı, donuk ışık |
| **gmod-performance** | Botlarla ölçüm, LOD, ağır hook'lar, çok sayıda NextBot, ilk görünüşte takılma |
| **gmod-lua-helix** | GLua ve Helix tuzakları, HTML menüler, oyunu açmadan test ve menü önizleme |
| **gmod-workshop** | İzinli dosya hataları, büyük addon'u bölme, "sadece bende çalışıyor", güvenli güncelleme |

## Araç Claude olmadan da çalışır

```
python tools/gmodkit.py mdl check   <addon>    --game "C:\...\GarrysMod"    ERROR sebepleri, eksik dokular, sınırlar
python tools/gmodkit.py mdl winding <addon>                                 ters modeller, düzeltebilir
python tools/gmodkit.py vtf check   <addon>                                 bozuk ya da gereksiz büyük dokular
python tools/gmodkit.py bsp check   harita.bsp --game "C:\...\GarrysMod"    haritada eksik olan içerik
python tools/gmodkit.py bsp compare eski.bsp yeni.bsp                       iki derleme arasındaki fark
python tools/gmodkit.py bsp rename  eski.bsp yeni.bsp                       yeniden derlemeden ad değiştirme
python tools/gmodkit.py vmf check   harita.vmf --game "C:\...\GarrysMod"    sınırlar, kopyalar, Hammer belleği
python tools/gmodkit.py lua check   <addon>    --game "C:\...\GarrysMod"    yazım hataları ve bilinen tuzaklar
python tools/gmodkit.py addon check <addon>                                 Workshop'a hazır mı, sızan anahtar var mı
```

Bütün komutlar için `--help`. Pakette ayrıca `templates/lua` (ölçüm, hata kaydı, önceden yükleme, uzaktaki NextBot'ları uyutma) ve `tools/blender/make_lods.py` (LOD üretme) var.

## Güvenli mi?

- Denetimler sadece okur.
- Dosya değiştiren komutlar `--apply` yazmadan bir şey yapmaz, yazınca da önce aslını yedek klasörüne kopyalar. `safe restore` geri koyar.
- Skill'ler Claude'a silmeden, üzerine yazmadan ve yüklemeden önce sormasını söyler.
- `gmodkit` interneti kullanmaz, Workshop'a bir şey yüklemez.

## Sınırlar

- Oyununu göremez. "Araç bir şey bulmadı" ile "oyunda doğru görünüyor" aynı şey değildir.
- Lua test kipi GMod API'sinin bir bölümünü taklit eder. Menü önizlemesinde yazı genişlikleri tahminidir, dokular görünmez.
- Sürüm 0.1: `templates/lua` dosyaları oyun dışında denetlendi, canlı sunucuda denenmedi. LOD modelleri derleniyor, oyundaki görüntüleri henüz denenmedi.
- Şifreli oyunları açmaz, koruma aşmaz, içinde oyun dosyası yoktur. Aktardığın ve yayınladığın içeriğin hakları senin sorumluluğundadır.

## Birlikte iyi gidenler

Harita çizme ve derleme: hammer-mcp. Geri çözme: Crowbar ve BSPSource. Oyun dosyası açma: FModel (Unreal), AssetRipper (Unity).

## Katkı

Konsoldaki satır, bir ekran görüntüsü ve ilgili `check` komutunun çıktısıyla issue aç. Hakkı sende olmayan dosyaları ekleme. `python -m unittest discover tests` Garry's Mod olmadan çalışır.

Facepunch, Valve veya Anthropic ile bağlantısı yoktur.
