import os
import re
import hashlib
import subprocess
import shutil
import tempfile
import urllib.parse
import flet as ft
import flet.canvas as cv
import ezdxf


def _android_activity_ve_context():
    """Pyjnius uzerinden Android Activity ve Context nesnelerini dondurur."""
    import jnius
    from jnius import autoclass, cast

    try:
        jnius.attach_thread()
    except Exception:
        pass

    activity = None
    context = None

    host_sinifi = os.getenv(
        "MAIN_ACTIVITY_HOST_CLASS_NAME",
        "com.flet.serious_python_android.PythonActivity",
    )
    for sinif_adi in (
        host_sinifi,
        "com.flet.serious_python_android.PythonActivity",
        "org.kivy.android.PythonActivity",
    ):
        try:
            PythonActivity = autoclass(sinif_adi)
            m_act = getattr(PythonActivity, "mActivity", None)
            if m_act is not None:
                activity = cast("android.app.Activity", m_act)
                context = cast("android.content.Context", activity.getApplicationContext())
                break
        except Exception:
            continue

    if context is None:
        try:
            ActivityThread = autoclass("android.app.ActivityThread")
            app = ActivityThread.currentApplication()
            if app is not None:
                context = cast("android.content.Context", app)
        except Exception:
            pass

    return activity, context


def _android_intent_uri_al(beklenen_yol=None):
    """Android Activity Intent icinden ACTION_VIEW/ACTION_SEND URI degerini cikarir."""
    try:
        from jnius import autoclass, cast
    except ImportError:
        return None

    activity, _ = _android_activity_ve_context()
    if activity is None:
        return None

    try:
        intent = activity.getIntent()
    except Exception:
        return None
    if intent is None:
        return None

    aday_uriler = []
    try:
        data_uri = intent.getData()
        if data_uri is not None:
            aday_uriler.append(data_uri.toString())
    except Exception:
        pass

    try:
        Intent = autoclass("android.content.Intent")
        stream_extra = intent.getParcelableExtra(Intent.EXTRA_STREAM)
        if stream_extra is not None:
            stream_uri = cast("android.net.Uri", stream_extra)
            aday_uriler.append(stream_uri.toString())
    except Exception:
        pass

    try:
        clip_data = intent.getClipData()
        if clip_data is not None and clip_data.getItemCount() > 0:
            item_uri = clip_data.getItemAt(0).getUri()
            if item_uri is not None:
                aday_uriler.append(item_uri.toString())
    except Exception:
        pass

    aday_uriler = [u for u in aday_uriler if u]
    if not aday_uriler:
        return None

    if beklenen_yol:
        temiz_beklenen = urllib.parse.unquote(beklenen_yol)
        for u in aday_uriler:
            if u.endswith(beklenen_yol) or temiz_beklenen in urllib.parse.unquote(u):
                return u

    return aday_uriler[0]


def _content_uri_dosya_adi_ve_uzantisi(resolver, uri, uri_str, bilinen_ad=""):
    """ContentResolver uzerinden gercek dosya adini ve (.dwg/.dxf) uzantisini bulur."""
    display_name = ""
    cursor = None
    try:
        cursor = resolver.query(uri, None, None, None, None)
        if cursor is not None and cursor.moveToFirst():
            idx = cursor.getColumnIndex("_display_name")
            if idx >= 0:
                display_name = cursor.getString(idx) or ""
    except Exception:
        display_name = ""
    finally:
        if cursor is not None:
            try:
                cursor.close()
            except Exception:
                pass

    last_segment = ""
    try:
        last_segment = uri.getLastPathSegment() or ""
    except Exception:
        last_segment = ""

    aday_isimler = [
        bilinen_ad,
        display_name,
        last_segment,
        urllib.parse.unquote(uri_str.rsplit("/", 1)[-1]),
    ]

    secilen_ad = ""
    uzanti = ""
    for aday in aday_isimler:
        if not aday:
            continue
        temiz_aday = os.path.basename(aday.strip())
        if not temiz_aday:
            continue
        if not secilen_ad:
            secilen_ad = temiz_aday
        _, ext = os.path.splitext(temiz_aday)
        if ext.lower() in (".dwg", ".dxf"):
            secilen_ad = temiz_aday
            uzanti = ext.lower()
            break

    if not uzanti:
        try:
            mime = (resolver.getType(uri) or "").lower()
            if "dxf" in mime:
                uzanti = ".dxf"
            elif "dwg" in mime or "acad" in mime or "autocad" in mime:
                uzanti = ".dwg"
        except Exception:
            pass

    return secilen_ad or "cad_dosyasi", uzanti


def _dosya_imzasindan_uzanti_bul(dosya_yolu):
    """Uzanti belirlenemezse dosya basligindan DWG/DXF turunu tespit eder."""
    try:
        with open(dosya_yolu, "rb") as f:
            onizleme = f.read(512)
        if onizleme.startswith(b"AC10"):
            return ".dwg"
        if b"SECTION" in onizleme or onizleme.startswith(b"AutoCAD Binary DXF"):
            return ".dxf"
    except Exception:
        pass
    return ".dwg"


def _content_uri_onbellege_kopyala(uri_str, bilinen_ad=""):
    """content:// URI akisini ContentResolver ile uygulamanin onbellek dizinine kopyalar."""
    from jnius import autoclass, cast

    activity, context = _android_activity_ve_context()
    if context is None:
        context = activity
    if context is None:
        raise RuntimeError("Android Context alınamadı; content:// URI okunamıyor.")

    resolver = context.getContentResolver()
    Uri = autoclass("android.net.Uri")
    uri = Uri.parse(uri_str)

    gorunen_ad, uzanti = _content_uri_dosya_adi_ve_uzantisi(
        resolver, uri, uri_str, bilinen_ad=bilinen_ad
    )

    try:
        cache_dir_obj = context.getCacheDir()
        onbellek_dizini = cache_dir_obj.getAbsolutePath() if cache_dir_obj is not None else tempfile.gettempdir()
    except Exception:
        onbellek_dizini = tempfile.gettempdir()

    os.makedirs(onbellek_dizini, exist_ok=True)

    taban_ad = os.path.splitext(gorunen_ad)[0]
    taban_ad = re.sub(r"[^A-Za-z0-9._-]", "_", taban_ad) or "cad_dosyasi"
    uri_hash = hashlib.md5(uri_str.encode("utf-8")).hexdigest()[:8]

    gecici_yol = os.path.join(onbellek_dizini, f"{taban_ad}_{uri_hash}{uzanti or '.tmp'}")

    input_stream = resolver.openInputStream(uri)
    if input_stream is None:
        raise RuntimeError(f"URI akışı açılamadı: {uri_str}")

    try:
        tampon = bytearray(65536)
        with open(gecici_yol, "wb") as cikti_dosyasi:
            try:
                while True:
                    okunan = input_stream.read(tampon)
                    if okunan == -1:
                        break
                    if okunan > 0:
                        cikti_dosyasi.write(memoryview(tampon)[:okunan])
            except Exception:
                # Pyjnius surumu bytearray yerine Java byte[] gerektirirse
                Array = autoclass("java.lang.reflect.Array")
                Byte = autoclass("java.lang.Byte")
                java_tampon = cast("[B", Array.newInstance(Byte.TYPE, 65536))
                File = autoclass("java.io.File")
                FileOutputStream = autoclass("java.io.FileOutputStream")
                cikti_dosyasi.close()
                fos = FileOutputStream(File(gecici_yol))
                try:
                    while True:
                        okunan = input_stream.read(java_tampon)
                        if okunan == -1:
                            break
                        if okunan > 0:
                            fos.write(java_tampon, 0, okunan)
                    fos.flush()
                finally:
                    fos.close()
    finally:
        try:
            input_stream.close()
        except Exception:
            pass

    if uzanti not in (".dwg", ".dxf"):
        uzanti = _dosya_imzasindan_uzanti_bul(gecici_yol)
        hedef_yol = os.path.join(onbellek_dizini, f"{taban_ad}_{uri_hash}{uzanti}")
        os.replace(gecici_yol, hedef_yol)
        gecici_yol = hedef_yol

    if not gorunen_ad.lower().endswith((".dwg", ".dxf")):
        gorunen_ad = f"{os.path.splitext(gorunen_ad)[0]}{uzanti}"

    return gecici_yol, gorunen_ad


def _yerel_dosya_yolunu_coz(yol, ad=""):
    """Gelen yol, file:// veya content:// (/item/...) URI bilgisini yerel dosya yoluna cevirir."""
    yol_str = str(yol).strip()
    if yol_str.startswith("content://"):
        return _content_uri_onbellege_kopyala(yol_str, bilinen_ad=ad)

    temiz_yol = urllib.parse.unquote(yol_str)
    if temiz_yol.startswith("file://"):
        temiz_yol = temiz_yol[7:]

    if os.path.exists(temiz_yol):
        return temiz_yol, ad or os.path.basename(temiz_yol)

    # Flutter deep-linking content://authority kismini kirpip sadece /item/... yolunu gecirebilir.
    if temiz_yol.startswith("/item/") or temiz_yol.startswith("/"):
        intent_uri = _android_intent_uri_al(beklenen_yol=yol_str)
        if intent_uri:
            if intent_uri.startswith("content://"):
                return _content_uri_onbellege_kopyala(intent_uri, bilinen_ad=ad)
            if intent_uri.startswith("file://"):
                intent_dosya = urllib.parse.unquote(intent_uri[7:])
                return intent_dosya, ad or os.path.basename(intent_dosya)

    return temiz_yol, ad or os.path.basename(temiz_yol)

def dwg_to_dxf_donustur(dwg_yolu, durum_metni, sayfa):
    gecici_dizin = tempfile.gettempdir()
    dosya_adi = os.path.splitext(os.path.basename(dwg_yolu))[0]
    if not dwg_yolu or str(dwg_yolu) == "None" or not os.path.exists(str(dwg_yolu)):
        intent_uri = ""
        try:
            intent_uri = _android_intent_uri_al()
        except Exception:
            pass
        if intent_uri:
            try:
                kopya = _content_uri_onbellege_kopyala(intent_uri)
                if kopya and os.path.exists(kopya):
                    dwg_yolu = kopya
            except Exception:
                pass
    if not dwg_yolu or str(dwg_yolu) == "None" or not os.path.exists(str(dwg_yolu)):
        raise FileNotFoundError(f"Gecersiz veya bulunamayan DWG yolu: {dwg_yolu}")

    hedef_dxf = os.path.join(gecici_dizin, f"{dosya_adi}_converted.dxf")

    if os.path.exists(hedef_dxf):
        return hedef_dxf

def _android_native_lib_yolu(lib_adi="libdwg2dxf.so"):
    try:
        from jnius import autoclass
        PythonActivity = autoclass("org.kivy.android.PythonActivity")
        activity = PythonActivity.mActivity
        if activity is None:
            for cls_name in ("com.flet.flet.MainActivity", "io.flutter.embedding.android.FlutterActivity"):
                try:
                    cls = autoclass(cls_name)
                    activity = getattr(cls, "mActivity", None) or getattr(cls, "currentActivity", None)
                    if activity:
                        break
                except Exception:
                    pass
        if activity is None:
            ActivityThread = autoclass("android.app.ActivityThread")
            app = ActivityThread.currentApplication()
            if app is not None:
                native_dir = app.getApplicationInfo().nativeLibraryDir
                yol = os.path.join(str(native_dir), lib_adi)
                if os.path.exists(yol):
                    return yol
        else:
            native_dir = activity.getApplicationInfo().nativeLibraryDir
            yol = os.path.join(str(native_dir), lib_adi)
            if os.path.exists(yol):
                return yol
    except Exception:
        pass
    try:
        import glob
        bulunanlar = glob.glob(f"/data/app/**/lib/arm64/{lib_adi}", recursive=True)
        if bulunanlar:
            return bulunanlar[0]
    except Exception:
        pass
    return ""

    uygulama_dizini = os.path.dirname(os.path.abspath(__file__))
    olasi_yollar = [
        _android_native_lib_yolu("libdwg2dxf.so"),
        os.path.join(uygulama_dizini, "libdwg2dxf.so"),
        os.path.join(uygulama_dizini, "dwg2dxf"),
        os.path.join(uygulama_dizini, "assets", "dwg2dxf"),
        os.path.join(uygulama_dizini, "dwg2dxf.exe"),
        shutil.which("dwg2dxf") or ""
    ]

    motor = next((y for y in olasi_yollar if y and os.path.exists(y)), None)
    if not motor:
        raise RuntimeError("Yerleşik CAD motoru bulunamadı.")

    try:
        os.chmod(motor, 0o755)
    except Exception:
        pass

    durum_metni.value = "İnternetsiz CAD motoru ile DWG açılıyor..."
    sayfa.update()

    startupinfo = None
    if os.name == "nt":
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

    subprocess.run([motor, dwg_yolu, "-o", hedef_dxf], check=True, startupinfo=startupinfo)

    if os.path.exists(hedef_dxf):
        return hedef_dxf

    raise RuntimeError("DWG dosyası dönüştürülemedi.")

def main(sayfa: ft.Page):
    sayfa.title = "Mobil CAD v4.0"
    sayfa.theme_mode = ft.ThemeMode.DARK
    sayfa.bgcolor = "#121212"
    sayfa.padding = 8

    sayfa.appbar = ft.AppBar(
        title=ft.Text("Mobil CAD Görüntüleyici v4.0", color="white", size=17),
        bgcolor="#1E1E1E",
    )

    durum = ft.Text("DWG veya DXF dosyanızı seçin ya da WhatsApp'tan paylaşın", size=13, color="#B0BEC5")
    cizim_tuvali = cv.Canvas(shapes=[], width=1200, height=1200)

    dokunmatik_alan = ft.InteractiveViewer(
        min_scale=0.1,
        max_scale=25.0,
        content=cizim_tuvali,
        expand=True,
        visible=False
    )

    def cizimi_isle(dosya_yolu):
        doc = ezdxf.readfile(dosya_yolu)
        msp = doc.modelspace()
        sekiller = []
        min_x, min_y = float("inf"), float("inf")
        max_x, max_y = float("-inf"), float("-inf")
        elemanlar = []

        for v in msp:
            tip = v.dxftype()
            if tip == "LINE":
                x1, y1 = v.dxf.start.x, v.dxf.start.y
                x2, y2 = v.dxf.end.x, v.dxf.end.y
                elemanlar.append(("LINE", x1, y1, x2, y2))
                min_x, min_y = min(min_x, x1, x2), min(min_y, y1, y2)
                max_x, max_y = max(max_x, x1, x2), max(max_y, y1, y2)
            elif tip == "LWPOLYLINE":
                noktalar = list(v.get_points("xy"))
                if v.closed and len(noktalar) > 1:
                    noktalar.append(noktalar[0])
                for i in range(len(noktalar) - 1):
                    x1, y1 = noktalar[i]
                    x2, y2 = noktalar[i + 1]
                    elemanlar.append(("LINE", x1, y1, x2, y2))
                    min_x, min_y = min(min_x, x1, x2), min(min_y, y1, y2)
                    max_x, max_y = max(max_x, x1, x2), max(max_y, y1, y2)
            elif tip == "CIRCLE":
                cx, cy, r = v.dxf.center.x, v.dxf.center.y, v.dxf.radius
                elemanlar.append(("CIRCLE", cx, cy, r))
                min_x, min_y = min(min_x, cx - r), min(min_y, cy - r)
                max_x, max_y = max(max_x, cx + r), max(max_y, cy + r)
            elif tip == "ARC":
                cx, cy, r = v.dxf.center.x, v.dxf.center.y, v.dxf.radius
                elemanlar.append(("CIRCLE", cx, cy, r))
                min_x, min_y = min(min_x, cx - r), min(min_y, cy - r)
                max_x, max_y = max(max_x, cx + r), max(max_y, cy + r)
            elif tip in ("TEXT", "MTEXT"):
                tx, ty = v.dxf.insert.x, v.dxf.insert.y
                metin = v.dxf.text if tip == "TEXT" else v.text
                elemanlar.append(("TEXT", tx, ty, metin))
                min_x, min_y = min(min_x, tx), min(min_y, ty)
                max_x, max_y = max(max_x, tx), max(max_y, ty)

        if not elemanlar:
            durum.value = "Çizimde görüntülenecek CAD elemanı bulunamadı."
            sayfa.update()
            return

        genislik = max(max_x - min_x, 1)
        yukseklik = max(max_y - min_y, 1)
        olcek = 900 / max(genislik, yukseklik)

        boya_cizgi = ft.Paint(stroke_width=1.4, color="#4FC3F7", style=ft.PaintingStyle.STROKE)
        boya_daire = ft.Paint(stroke_width=1.4, color="#81C784", style=ft.PaintingStyle.STROKE)

        for item in elemanlar:
            if item[0] == "LINE":
                _, x1, y1, x2, y2 = item
                sx1 = (x1 - min_x) * olcek + 50
                sy1 = 950 - ((y1 - min_y) * olcek)
                sx2 = (x2 - min_x) * olcek + 50
                sy2 = 950 - ((y2 - min_y) * olcek)
                sekiller.append(cv.Line(sx1, sy1, sx2, sy2, paint=boya_cizgi))
            elif item[0] == "CIRCLE":
                _, cx, cy, r = item
                scx = (cx - min_x) * olcek + 50
                scy = 950 - ((cy - min_y) * olcek)
                sekiller.append(cv.Circle(scx, scy, r * olcek, paint=boya_daire))
            elif item[0] == "TEXT":
                _, tx, ty, metin = item
                stx = (tx - min_x) * olcek + 50
                sty = 950 - ((ty - min_y) * olcek)
                sekiller.append(cv.Text(stx, sty, str(metin), style=ft.TextStyle(size=10, color="#FFD54F")))

        cizim_tuvali.shapes = sekiller
        dokunmatik_alan.visible = True
        durum.value = f"{len(elemanlar)} CAD nesnesi yüklendi. İki parmakla yakınlaştırın."
        sayfa.update()

    son_islenen_intent_uri = None

    def _dosya_adiyla_telefonda_ara(dosya_adi):
        if not dosya_adi:
            return ""
        aranan_klasorler = [
            "/storage/emulated/0/Download",
            "/storage/emulated/0/Documents",
            "/storage/emulated/0/Android/media/com.whatsapp/WhatsApp/Media/WhatsApp Documents",
            "/storage/emulated/0/WhatsApp/Media/WhatsApp Documents",
            "/storage/emulated/0/Telegram/Telegram Documents",
            "/storage/emulated/0"
        ]
        for kok in aranan_klasorler:
            if not os.path.exists(kok):
                continue
            dogrudan = os.path.join(kok, dosya_adi)
            if os.path.exists(dogrudan):
                return dogrudan
            for root, _, files in os.walk(kok):
                if dosya_adi in files:
                    return os.path.join(root, dosya_adi)
        return ""

    def dosya_ac_kontrol(yol, ad=""):
        if (not yol or str(yol) == "None") and ad:
            bulunan = _dosya_adiyla_telefonda_ara(ad)
            if bulunan:
                yol = bulunan
        if not yol or str(yol) == "None":
            durum.value = f"Dosya yolu alınamadı ({ad}). Lütfen Dosyalarım veya WhatsApp üzerinden 'Birlikte Aç' ile açın."
            sayfa.update()
            return
        dosya_adi = ad or os.path.basename(urllib.parse.unquote(str(yol)))
        try:
            yerel_yol, gercek_ad = _yerel_dosya_yolunu_coz(yol, ad=ad)
            dosya_adi = gercek_ad or dosya_adi

            islenen_yol = yerel_yol
            if yerel_yol.lower().endswith(".dwg") or dosya_adi.lower().endswith(".dwg"):
                islenen_yol = dwg_to_dxf_donustur(yerel_yol, durum, sayfa)

            durum.value = f"Çizim yükleniyor: {dosya_adi}..."
            sayfa.update()
            cizimi_isle(islenen_yol)
        except Exception as err:
            durum.value = f"Hata ({dosya_adi}): {err}"
            sayfa.update()

    def disaridan_gelen_dosya(e):
        nonlocal son_islenen_intent_uri
        if sayfa.route and sayfa.route != "/":
            dosya_ac_kontrol(sayfa.route)
            return
        intent_uri = _android_intent_uri_al()
        if intent_uri and intent_uri != son_islenen_intent_uri:
            son_islenen_intent_uri = intent_uri
            dosya_ac_kontrol(intent_uri)

    sayfa.on_route_change = disaridan_gelen_dosya

    def _android_native_dosya_sec(callback):
        try:
            from jnius import autoclass
            Intent = autoclass("android.content.Intent")
            PythonActivity = autoclass("org.kivy.android.PythonActivity")
            activity = PythonActivity.mActivity
            if activity is None:
                for cls_name in ("com.flet.flet.MainActivity", "io.flutter.embedding.android.FlutterActivity"):
                    try:
                        cls = autoclass(cls_name)
                        activity = getattr(cls, "mActivity", None) or getattr(cls, "currentActivity", None)
                        if activity:
                            break
                    except Exception:
                        pass
            if activity is None:
                return False
            intent = Intent(Intent.ACTION_OPEN_DOCUMENT)
            intent.addCategory(Intent.CATEGORY_OPENABLE)
            intent.setType("*/*")
            intent.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
            activity.startActivityForResult(intent, 44665)
            return True
        except Exception:
            return False

    async def dosya_sec(e):
        if _android_native_dosya_sec(lambda uri_str: dosya_ac_kontrol(uri_str)):
            return
        dosyalar = await ft.FilePicker().pick_files(
            file_type=ft.FilePickerFileType.ANY,
            with_data=True
        )
        if dosyalar:
            secilen = dosyalar[0]
            secilen_yol = getattr(secilen, "path", None)
            secilen_ad = getattr(secilen, "name", "") or "secilen_cizim.dwg"
            secilen_veri = getattr(secilen, "bytes", None)
            if (not secilen_yol or str(secilen_yol) == "None" or not os.path.exists(str(secilen_yol))) and secilen_veri:
                gecici_dizin = os.path.join(tempfile.gettempdir(), "mobil_cad_picker")
                os.makedirs(gecici_dizin, exist_ok=True)
                hedef_yol = os.path.join(gecici_dizin, secilen_ad)
                with open(hedef_yol, "wb") as out_f:
                    out_f.write(secilen_veri)
                secilen_yol = hedef_yol
            if not secilen_yol or str(secilen_yol) == "None":
                durum.value = "Lütfen DWG dosyasını WhatsApp veya Dosyalarım uygulamasından 'Birlikte Aç / Paylaş' ile açın."
                sayfa.update()
                return
            dosya_ac_kontrol(secilen_yol, secilen_ad)

    sec_butonu = ft.Button(
        content="Çizim Dosyası Seç (DWG / DXF)",
        icon=ft.Icons.FOLDER_OPEN,
        height=48,
        width=280,
        on_click=dosya_sec
    )

    sayfa.add(sec_butonu, durum, ft.Divider(color="#333333"), dokunmatik_alan)

    if sayfa.route and sayfa.route != "/":
        dosya_ac_kontrol(sayfa.route)
    else:
        baslangic_intent_uri = _android_intent_uri_al()
        if baslangic_intent_uri:
            son_islenen_intent_uri = baslangic_intent_uri
            dosya_ac_kontrol(baslangic_intent_uri)

ft.run(main)
