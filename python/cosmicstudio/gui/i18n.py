"""English / Turkish text and number formatting."""
from __future__ import annotations

import re
from typing import Dict, List

from PySide6.QtCore import QLocale, QSettings

LANGS = ("en", "tr")
_lang = "en"


def detect() -> str:
    saved = QSettings("Kotan Tech", "CosmicStudio").value("lang")
    if saved in LANGS:
        return saved
    return "tr" if QLocale.system().language() == QLocale.Turkish else "en"


def set_lang(lang: str) -> None:
    global _lang
    _lang = lang if lang in LANGS else "en"


def lang() -> str:
    return _lang


def tr(text: str) -> str:
    return TR.get(text, text) if _lang == "tr" else text


def num(x: float, digits: int = 3) -> str:
    """Compact number with the decimal mark of the current language."""
    if x == 0:
        return "0"
    a = abs(x)
    if a >= 1e6 or a < 1e-3:
        m, e = f"{x:.2e}".split("e")
        s = f"{m} × 10{str(int(e)).translate(str.maketrans('-0123456789', '⁻⁰¹²³⁴⁵⁶⁷⁸⁹'))}"
    elif a >= 1000:
        s = f"{x:,.0f}".replace(",", "\u202f")
    else:
        s = f"{x:.{digits}g}"
    return s.replace(".", ",") if _lang == "tr" else s


def rich(text: str) -> str:
    """Superscript digits as real superscripts, for labels."""
    plain = str.maketrans("⁻⁰¹²³⁴⁵⁶⁷⁸⁹", "−0123456789")
    return re.sub("[⁻⁰¹²³⁴⁵⁶⁷⁸⁹]+(?= |$)", lambda m: f"<sup>{m.group().translate(plain)}</sup>", text)


def fixed(x: float, places: int) -> str:
    s = f"{x:.{places}f}"
    return s.replace(".", ",") if _lang == "tr" else s


def span(myr: float) -> str:
    """A duration in words: '11.0 billion years'."""
    y = myr * 1e6
    for size, unit in ((1e12, "trillion years"), (1e9, "billion years"), (1e6, "million years")):
        if y >= 0.9995 * size:
            return f"{num(y / size)} {tr(unit)}"
    return f"{num(round(y, -2) if y >= 1000 else round(y))} {tr('years')}"


def age(myr: float) -> str:
    if myr * 1e6 < 1:
        return tr("Just born")
    s = span(myr)
    if _lang == "tr":
        return s[: -len(" yıl")] + " yaşında"
    return s + " old"


TR: Dict[str, str] = {
    "trillion years": "trilyon yıl", "billion years": "milyar yıl", "million years": "milyon yıl", "years": "yıl",
    "Just born": "Yeni doğdu",
    # top bar and menu
    "Simple": "Sade", "Advanced": "Gelişmiş", "Look inside": "İçine bak", "Menu": "Menü",
    "Create shortcut": "Kısayol oluştur", "Remove shortcut": "Kısayolu kaldır",
    "Export track as CSV": "İzi CSV olarak kaydet", "Export track as JSON": "İzi JSON olarak kaydet",
    "Save picture": "Resim olarak kaydet", "Reduce motion": "Hareketi azalt", "Keyboard shortcuts": "Klavye kısayolları",
    "About the physics": "Fizik hakkında", "About CosmicStudio": "CosmicStudio hakkında", "Quit": "Çık",
    "Full screen": "Tam ekran", "Language": "Dil",
    # playback
    "Play": "Oynat", "Pause": "Duraklat", "Back to birth": "Doğuma dön", "Previous phase": "Önceki evre",
    "Next phase": "Sonraki evre", "Speed": "Hız", "True time scale": "Gerçek zaman ölçeği",
    "Each phase is given room to be seen; the strip is not to scale in time.":
        "Her evre görünsün diye genişletildi; şerit zamana göre ölçekli değil.",
    "The strip is to scale in time.": "Şerit zamana göre ölçekli.",
    "End tour": "Turu bitir", "Continue": "Devam et", "Tour": "Tur",
    # chooser
    "Mass at birth": "Doğum kütlesi", "Known stars": "Bilinen yıldızlar", "Guided tours": "Rehberli turlar",
    "The Sun's future": "Güneş'in geleceği", "A supernova": "Bir süpernova", "Birth of a black hole": "Bir kara deliğin doğuşu",
    "The most patient star": "En sabırlı yıldız",
    "times the Sun": "Güneş kütlesi", "Choose a star": "Yıldız seç",
    "Ends as": "Sonu", "Still burning when the simulation ends": "Simülasyon bittiğinde hâlâ yanıyor",
    # stage
    "the Sun": "Güneş", "Earth's orbit": "Dünya'nın yörüngesi", "Sizes are on a logarithmic scale": "Boyutlar logaritmik ölçekte",
    "The core is drawn larger than it is": "Çekirdek olduğundan büyük çizildi",
    "Glowing gas is drawn so the black hole can be seen; a lone one is dark":
        "Parlayan gaz, kara delik görülebilsin diye çizildi; tek başına olan karanlıktır",
    "convective envelope": "konvektif zarf", "radiative zone": "ışınımsal bölge", "hydrogen-burning core": "hidrojen yakan çekirdek",
    "convective hydrogen-burning core": "hidrojen yakan konvektif çekirdek", "hydrogen-burning shell": "hidrojen yakan kabuk",
    "helium core": "helyum çekirdek", "helium-burning core": "helyum yakan çekirdek", "helium layer": "helyum katmanı",
    "helium-burning shell": "helyum yakan kabuk", "carbon and oxygen core": "karbon ve oksijen çekirdek",
    "fully convective star": "tamamen konvektif yıldız",
    # simple facts
    "Width": "Genişlik", "Brightness": "Parlaklık", "Surface": "Yüzey", "Mass": "Kütle",
    "× the Sun": "× Güneş", "about the size of Earth": "yaklaşık Dünya kadar", "km across": "km çapında",
    "almost no light": "neredeyse hiç ışık yok", "no surface": "yüzeyi yok",
    "In the Sun's place it would swallow": "Güneş'in yerinde olsaydı şunları yutardı:",
    "Mercury": "Merkür", "Venus": "Venüs", "Earth": "Dünya", "Mars": "Mars", "Jupiter": "Jüpiter", " and ": " ve ",
    # advanced values and controls
    "Age": "Yaş", "Core mass": "Çekirdek kütlesi", "Luminosity": "Işıma gücü", "Radius": "Yarıçap",
    "Surface temperature": "Yüzey sıcaklığı", "Spectral type": "Tayf türü", "Surface gravity": "Yüzey çekimi",
    "Wind": "Rüzgâr", "Convective envelope": "Konvektif zarf", "yr": "yıl",
    "Metallicity Z": "Metal oranı Z", "Wind strength η": "Rüzgâr şiddeti η", "Keep for comparison": "Karşılaştırmaya ekle",
    "Remove": "Kaldır", "Compared stars": "Karşılaştırılan yıldızlar",
    "Six stars is the limit. Remove one first.": "En fazla altı yıldız olur. Önce birini kaldır.",
    # data tabs
    "H–R diagram": "H–R diyagramı", "Over time": "Zamanla", "Interior": "İç yapı", "Phases": "Evreler",
    "Whole life": "Tüm ömür", "Zoom with the wheel, double-click to reset": "Tekerlekle yakınlaştır, çift tıkla sıfırla",
    "Surface temperature (K), hotter to the left": "Yüzey sıcaklığı (K), sola doğru daha sıcak",
    "Luminosity (L☉)": "Işıma gücü (L☉)", "age": "yaş", "birth line": "doğum çizgisi",
    "Mass and core mass": "Kütle ve çekirdek kütlesi",
    "density": "yoğunluk", "temperature": "sıcaklık", "pressure": "basınç", "enclosed mass": "içerideki kütle",
    "fusion rate": "füzyon hızı", "each curve relative to its maximum": "her eğri kendi en büyük değerine göre",
    "Central temperature": "Merkez sıcaklığı", "Central density": "Merkez yoğunluğu", "Central pressure": "Merkez basıncı",
    "Gas pressure share": "Gaz basıncı payı", "Fusion luminosity": "Füzyon gücü",
    "Eddington's model (polytrope n = 3) scaled to the star's present mass and radius. Good to a factor of a few.":
        "Yıldızın bugünkü kütle ve yarıçapına ölçeklenmiş Eddington modeli (n = 3 politropu). Birkaç kat hata payı var.",
    "One polytrope cannot describe a star after the main sequence, so this is the star as it was at birth.":
        "Anakoldan sonra yıldızı tek bir politrop anlatamaz; bu yüzden yıldızın doğduğu andaki hâli gösteriliyor.",
    "Phase": "Evre", "Starts": "Başlangıç", "Lasts": "Süre", "forever": "sonsuza dek",
    # messages
    "Shortcut created in the application menu and on the desktop.": "Kısayol uygulama menüsüne ve masaüstüne eklendi.",
    "Shortcut removed.": "Kısayol kaldırıldı.", "Could not create the shortcut": "Kısayol oluşturulamadı",
    "There was no shortcut to remove.": "Kaldırılacak kısayol yoktu.", "Saved": "Kaydedildi",
    "Space  play or pause\nLeft, Right  step\n[ , ]  previous or next phase\nHome  back to birth\nI  look inside\nM  simple or advanced\nP  keep for comparison\nF11  full screen":
        "Boşluk  oynat ya da duraklat\nSol, Sağ  adım adım ilerle\n[ , ]  önceki ya da sonraki evre\nHome  doğuma dön\nI  içine bak\nM  sade ya da gelişmiş\nP  karşılaştırmaya ekle\nF11  tam ekran",
    "PHYSICS": "<p><b>Evrim.</b> İzler Hurley, Pols ve Tout'un (2000) Tek Yıldız Evrimi (SSE) formüllerinden hesaplanır. "
        "Formüller 0,1–100 M☉ ve 10⁻⁴ ≤ Z ≤ 0,03 aralığında ayrıntılı modellere oturtulmuştur. Rüzgârlar ve Belczynski ve "
        "arkadaşlarının (2002) kalıntı kütleleri dahildir.</p><p><b>İç yapı.</b> Lane–Emden politropları ve Eddington standart "
        "modeli; pp, CNO ve üçlü alfa tepkimeleri.</p><p><b>Görüntü.</b> Yıldızın rengi yüzey sıcaklığındaki karacisimden gelir "
        "ve ayırt edilsin diye biraz doygunlaştırılır. Yüzey hücreleri, lekeler ve bulutsular temsilidir. Kara deliğin çevresindeki "
        "ışık, Schwarzschild uzayında izlenen ışınlarla çizilir.</p>",
}
PHYSICS_EN = (
    "<p><b>Evolution.</b> Tracks use the Single Stellar Evolution (SSE) formulae of Hurley, Pols &amp; Tout (2000), fitted to "
    "detailed models for 0.1–100 M☉ and 10⁻⁴ ≤ Z ≤ 0.03, with winds and the remnant masses of Belczynski et al. (2002).</p>"
    "<p><b>Interior.</b> Lane–Emden polytropes and Eddington's standard model with pp, CNO and triple-alpha rates.</p>"
    "<p><b>Picture.</b> A star has the colour of a blackbody at its surface temperature, slightly saturated so that types can be "
    "told apart. Surface cells, spots and nebulae are illustrative. Light around the black hole is ray-traced in Schwarzschild "
    "spacetime.</p>"
)

# Milestone labels produced by the engine.
TR.update({
    "Core hydrogen exhausted": "Çekirdekte hidrojen bitti",
    "Base of the giant branch": "Dev kolunun başlangıcı",
    "Helium ignition": "Helyum tutuştu",
    "Core helium exhausted": "Çekirdekte helyum bitti",
    "Thermal pulses begin": "Termal atımlar başladı",
    "Envelope stripped — helium star": "Zarf sıyrıldı, helyum yıldızı kaldı",
    "Helium exhausted in the helium star": "Helyum yıldızında helyum bitti",
    "Helium giant": "Helyum devi",
    "Helium white dwarf formed": "Helyum beyaz cüce oluştu",
    "Planetary nebula — CO white dwarf": "Gezegenimsi bulutsu, CO beyaz cüce",
    "Super-AGB end — ONe white dwarf": "Süper AGB sonu, ONe beyaz cüce",
    "Core-collapse supernova — neutron star": "Çekirdek çöküşü süpernovası, nötron yıldızı",
    "Core collapse — black hole": "Çekirdek çöküşü, kara delik",
    "Thermonuclear disruption — no remnant": "Termonükleer parçalanma, kalıntı yok",
    "Accretion-induced collapse": "Kütle birikimiyle çöküş",
    "Neutron star collapses to a black hole": "Nötron yıldızı kara deliğe çöktü",
    "Phase change": "Evre değişimi",
})
# Famous stars.
TR.update({
    "The Sun": "Güneş", "Spica A": "Spika A", "Sirius A": "Sirius A",
    "α Centauri A": "Alfa Centauri A", "η Carinae A": "Eta Karina A",
})

# (plain name, two plain sentences) per stellar type, English then Turkish.
STORY: Dict[str, List] = {
    "en": [
        ("Red dwarf", "Small, cool and in no hurry. Its gas keeps stirring, so fresh fuel always reaches the centre, and it will shine for far longer than the universe has existed."),
        ("In its prime", "Hydrogen turns into helium in the core, and that energy holds the star up against its own weight. Stars spend almost nine tenths of their lives like this."),
        ("Leaving its prime", "The hydrogen in the centre is gone. The core shrinks and heats up while the outer layers swell and cool."),
        ("Red giant", "Hydrogen now burns in a thin shell around a small, dense helium core. The outer layers balloon, and the star becomes huge, red and bright."),
        ("Burning helium", "The centre has reached a hundred million degrees, hot enough to fuse helium into carbon and oxygen. Most of the carbon in your body was made this way."),
        ("Swelling again", "The helium in the centre has run out too. Two shells burn around a core of carbon and oxygen, and the star grows once more."),
        ("Last breaths", "The star pulses and throws its outer layers into space. In a short while only the bare core will remain."),
        ("Bare helium star", "Winds have torn away the hydrogen. What we see is the hot core, glowing blue as it burns helium."),
        ("Helium star, swelling", "The exposed core has used up the helium at its centre and begins to expand."),
        ("Helium giant", "A giant with no hydrogen left: helium burns in a shell around a core of carbon and oxygen."),
        ("White dwarf", "The leftover helium core. Nothing burns any more; it will cool and fade for ever."),
        ("White dwarf", "What remains is the star's core, squeezed to the size of Earth. A teaspoon of it weighs as much as an elephant or more. It no longer burns, it only cools."),
        ("White dwarf", "A heavy core of oxygen and neon, close to the limit that matter like this can bear. It cools from here on."),
        ("Neutron star", "The core collapsed in less than a second and blew the rest of the star apart. More mass than the Sun now fits inside a city, spinning and sweeping its beams like a lighthouse."),
        ("Black hole", "The core was too heavy for anything to stop its fall. Gravity is now so strong that light itself cannot leave."),
        ("Nothing left", "The explosion tore the whole star apart. Its atoms are on their way to new stars and planets."),
    ],
    "tr": [
        ("Kırmızı cüce", "Küçük, serin ve hiç acelesi yok. Gazı sürekli karıştığı için merkezine hep taze yakıt ulaşır; evrenin bugünkü yaşından çok daha uzun süre parlayacak."),
        ("Olgunluk çağı", "Çekirdekte hidrojen helyuma dönüşüyor ve çıkan enerji yıldızı kendi ağırlığına karşı ayakta tutuyor. Yıldızlar ömürlerinin onda dokuza yakınını böyle geçirir."),
        ("Olgunluktan çıkış", "Merkezdeki hidrojen bitti. Çekirdek büzülüp ısınırken dış katmanlar şişiyor ve soğuyor."),
        ("Kırmızı dev", "Hidrojen artık küçük ve yoğun bir helyum çekirdeğin çevresinde, ince bir kabukta yanıyor. Dış katmanlar balon gibi şişti; yıldız dev, kırmızı ve çok parlak."),
        ("Helyum yanıyor", "Merkez yüz milyon dereceye ulaştı; bu, helyumu karbon ve oksijene çevirmeye yeter. Vücudundaki karbonun çoğu böyle oluştu."),
        ("Yeniden şişiyor", "Merkezdeki helyum da tükendi. Karbon ve oksijen çekirdeğin çevresinde iki kabuk yanıyor ve yıldız bir kez daha büyüyor."),
        ("Son nefesler", "Yıldız atımlar hâlinde dış katmanlarını uzaya savuruyor. Kısa süre sonra geriye yalnız çıplak çekirdek kalacak."),
        ("Çıplak helyum yıldızı", "Rüzgârlar hidrojeni söküp attı. Gördüğümüz, helyum yakarken mavi parlayan sıcak çekirdeğin kendisi."),
        ("Şişen helyum yıldızı", "Açığa çıkan çekirdek, merkezindeki helyumu da bitirdi ve genişlemeye başladı."),
        ("Helyum devi", "Hidrojeni kalmamış bir dev: helyum, karbon ve oksijen çekirdeğin çevresindeki kabukta yanıyor."),
        ("Beyaz cüce", "Geriye kalan helyum çekirdek. Artık hiçbir şey yanmıyor; sonsuza dek soğuyup sönecek."),
        ("Beyaz cüce", "Geriye yıldızın Dünya boyutuna sıkışmış çekirdeği kaldı. Bir çay kaşığı en az bir fil kadar ağır. Artık yanmıyor, yalnızca soğuyor."),
        ("Beyaz cüce", "Oksijen ve neondan oluşan ağır bir çekirdek; böyle bir maddenin dayanabileceği sınıra çok yakın. Bundan sonra yalnız soğuyacak."),
        ("Nötron yıldızı", "Çekirdek bir saniyeden kısa sürede çöktü ve yıldızın geri kalanını patlattı. Güneş'ten fazla kütle şimdi bir şehrin içine sığıyor; dönerken ışınlarını deniz feneri gibi savuruyor."),
        ("Kara delik", "Çekirdek o kadar ağırdı ki düşüşünü hiçbir şey durduramadı. Kütle çekimi artık o kadar güçlü ki ışık bile kaçamıyor."),
        ("Geriye bir şey kalmadı", "Patlama yıldızın tamamını dağıttı. Atomları yeni yıldızlara ve gezegenlere doğru yola çıktı."),
    ],
}

# Technical descriptions; the English ones come from the engine.
DESC_TR = [
    "Kırmızı cüce: yıldızın tamamı konvektiftir, taze hidrojen çekirdeğe karışır ve yıldız hidrojeninin neredeyse tümünü trilyonlarca yılda yakar.",
    "Çekirdekte hidrojen helyuma kaynaşır (düşük kütlede pp zinciri, ~1,3 M☉ üzerinde CNO çevrimi); yıldız yavaşça parlaklaşır.",
    "Çekirdek hidrojeni tükendi; helyum çekirdek büzülürken zarf, ısıl zaman ölçeğinde şişip soğuyor.",
    "Hareketsiz helyum çekirdeği hidrojen yakan bir kabuk çevreliyor; derin konvektif zarf yıldızı parlak bir kırmızı dev yapıyor.",
    "Çekirdekte helyum, üçlü alfa süreciyle karbon ve oksijene kaynaşıyor (yatay kol / mavi ilmek).",
    "Çekirdekte helyum bitti; helyum kabuğunun yanması yıldızı asimptotik dev koluna çıkarıyor.",
    "Hidrojen ve helyum kabukları ısıl atımlarla sırayla tutuşuyor, güçlü rüzgârlar zarfı soyuyor.",
    "Hidrojen zarfı yok oldu; Wolf–Rayet benzeri yıldız, açıktaki çekirdeğinde helyum yakıyor.",
    "Açıktaki helyum yıldızı merkezindeki helyumu tüketti ve genişliyor.",
    "Açıktaki helyum yıldızı, kabukta helyum yakan bir dev.",
    "Helyumu hiç tutuşturamamış, yozlaşmış helyum çekirdek; sonsuza dek soğur.",
    "Yozlaşmış karbon–oksijen çekirdek; çoğu yıldızın sonu, yavaşça soğuyup söner.",
    "Süper AGB yıldızından kalan, kütleli ve yozlaşmış oksijen–neon çekirdek.",
    "Nötron yozlaşmış maddeden, süpernovada doğmuş çökmüş çekirdek; yaklaşık 20 km çapında.",
    "Çekirdek bilinen her basınç desteğini aşıp kara deliğe çöktü.",
    "Yıldız tümüyle dağıldı; geriye bir şey kalmadı.",
]


def phase_name(info) -> str:
    return info.name_tr if _lang == "tr" else info.name


def phase_desc(info) -> str:
    return DESC_TR[info.kw] if _lang == "tr" else info.description


def story(kw: int):
    return STORY[_lang][kw]


def event(label: str) -> str:
    return tr(label) if _lang == "tr" else label.replace(" — ", ", ")
