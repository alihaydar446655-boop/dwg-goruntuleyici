import os
import subprocess
import shutil
import tempfile
import urllib.parse
import flet as ft
import flet.canvas as cv
import ezdxf

def dwg_to_dxf_donustur(dwg_yolu, durum_metni, sayfa):
    gecici_dizin = tempfile.gettempdir()
    dosya_adi = os.path.splitext(os.path.basename(dwg_yolu))[0]
    hedef_dxf = os.path.join(gecici_dizin, f"{dosya_adi}_converted.dxf")

    if os.path.exists(hedef_dxf):
        return hedef_dxf

    uygulama_dizini = os.path.dirname(os.path.abspath(__file__))
    olasi_yollar = [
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
    sayfa.title = "Mobil CAD v3.0"
    sayfa.theme_mode = ft.ThemeMode.DARK
    sayfa.bgcolor = "#121212"
    sayfa.padding = 8

    sayfa.appbar = ft.AppBar(
        title=ft.Text("Mobil CAD Görüntüleyici v3.0", color="white", size=17),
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

    def dosya_ac_kontrol(yol, ad=""):
        if not yol:
            return
        temiz_yol = urllib.parse.unquote(yol)
        if temiz_yol.startswith("file://"):
            temiz_yol = temiz_yol[7:]

        dosya_adi = ad or os.path.basename(temiz_yol)
        try:
            islenen_yol = temiz_yol
            if dosya_adi.lower().endswith(".dwg"):
                islenen_yol = dwg_to_dxf_donustur(temiz_yol, durum, sayfa)

            durum.value = f"Çizim yükleniyor: {dosya_adi}..."
            sayfa.update()
            cizimi_isle(islenen_yol)
        except Exception as err:
            durum.value = f"Hata ({dosya_adi}): {err}"
            sayfa.update()

    def disaridan_gelen_dosya(e):
        if sayfa.route and sayfa.route != "/":
            dosya_ac_kontrol(sayfa.route)

    sayfa.on_route_change = disaridan_gelen_dosya

    async def dosya_sec(e):
        dosyalar = await ft.FilePicker().pick_files(
            file_type=ft.FilePickerFileType.ANY
        )
        if dosyalar:
            dosya_ac_kontrol(dosyalar[0].path, dosyalar[0].name)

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

ft.run(main)
