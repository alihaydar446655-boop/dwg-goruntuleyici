import os
import tempfile

os.environ.setdefault("XDG_CACHE_HOME", tempfile.gettempdir())

import re
import time
import asyncio
import hashlib
import subprocess
import shutil
import traceback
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
    """content:// URI akisini güvenli Java byte[] tamponu ile onbellek dizinine kopyalar."""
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
        Array = autoclass("java.lang.reflect.Array")
        Byte = autoclass("java.lang.Byte")
        java_tampon = cast("[B", Array.newInstance(Byte.TYPE, 65536))
        File = autoclass("java.io.File")
        FileOutputStream = autoclass("java.io.FileOutputStream")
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

    if not os.path.exists(gecici_yol) or os.path.getsize(gecici_yol) == 0:
        raise RuntimeError("Kopyalanan dosya boş (0 bayt).")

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

    if temiz_yol.startswith("/item/") or temiz_yol.startswith("/"):
        intent_uri = _android_intent_uri_al(beklenen_yol=yol_str)
        if intent_uri:
            if intent_uri.startswith("content://"):
                return _content_uri_onbellege_kopyala(intent_uri, bilinen_ad=ad)
            if intent_uri.startswith("file://"):
                intent_dosya = urllib.parse.unquote(intent_uri[7:])
                return intent_dosya, ad or os.path.basename(intent_dosya)

    return temiz_yol, ad or os.path.basename(temiz_yol)


def _android_native_lib_dizini():
    try:
        _, context = _android_activity_ve_context()
        if context is not None:
            return str(context.getApplicationInfo().nativeLibraryDir)
    except Exception:
        pass
    return ""


def _android_native_lib_yolu(lib_adi="libdwg2dxf.so"):
    native_dir = _android_native_lib_dizini()
    if native_dir:
        yol = os.path.join(native_dir, lib_adi)
        if os.path.exists(yol):
            return yol
    try:
        import glob
        bulunanlar = glob.glob(f"/data/app/**/lib/arm64/{lib_adi}", recursive=True)
        if bulunanlar:
            return bulunanlar[0]
    except Exception:
        pass
    return ""


def dwg_to_dxf_donustur(dwg_yolu, durum_metni, sayfa):
    if not dwg_yolu or str(dwg_yolu).strip() in ("", "None") or not os.path.exists(str(dwg_yolu)):
        raise FileNotFoundError(f"Geçersiz veya bulunamayan DWG yolu: {dwg_yolu}")

