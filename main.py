import flet as ft
import flet.canvas as cv
import ezdxf

def main(sayfa: ft.Page):
    sayfa.title = "Android CAD Açıcı"
    sayfa.theme_mode = ft.ThemeMode.LIGHT
    sayfa.padding = 10

    sayfa.appbar = ft.AppBar(
        title=ft.Text("Mobil CAD Görüntüleyici", color="white"),
        bgcolor="#1565C0",
    )

    durum = ft.Text("Çizim dosyanızı seçin (DXF)", size=14)
    cizim_tuvali = cv.Canvas(shapes=[], width=1000, height=1000)

    dokunmatik_alan = ft.InteractiveViewer(
        min_scale=0.2,
        max_scale=20.0,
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
        cizgiler = []

        for varlik in msp:
            if varlik.dxftype() == "LINE":
                x1, y1 = varlik.dxf.start.x, varlik.dxf.start.y
                x2, y2 = varlik.dxf.end.x, varlik.dxf.end.y
                cizgiler.append((x1, y1, x2, y2))
                min_x, min_y = min(min_x, x1, x2), min(min_y, y1, y2)
                max_x, max_y = max(max_x, x1, x2), max(max_y, y1, y2)

        if not cizgiler:
            durum.value = "Çizimde görüntülenecek çizgi bulunamadı."
            sayfa.update()
            return

        genislik = max(max_x - min_x, 1)
        yukseklik = max(max_y - min_y, 1)
        olcek = 800 / max(genislik, yukseklik)
        boya = ft.Paint(stroke_width=1.5, color="#1565C0", style=ft.PaintingStyle.STROKE)

        for x1, y1, x2, y2 in cizgiler:
            sx1 = (x1 - min_x) * olcek + 50
            sy1 = 850 - ((y1 - min_y) * olcek)
            sx2 = (x2 - min_x) * olcek + 50
            sy2 = 850 - ((y2 - min_y) * olcek)
            sekiller.append(cv.Line(sx1, sy1, sx2, sy2, paint=boya))

        cizim_tuvali.shapes = sekiller
        dokunmatik_alan.visible = True
        durum.value = f"{len(cizgiler)} çizgi yüklendi. Parmağınızla yakınlaştırabilirsiniz."
        sayfa.update()

    async def dosya_sec(e):
        dosyalar = await ft.FilePicker().pick_files(
            file_type=ft.FilePickerFileType.CUSTOM,
            allowed_extensions=["dxf", "dwg"]
        )
        if not dosyalar:
            return

        dosya = dosyalar[0]
        if dosya.name.lower().endswith(".dwg"):
            durum.value = "Lütfen DXF formatında dosya seçin."
            sayfa.update()
            return

        durum.value = f"Yükleniyor: {dosya.name}..."
        sayfa.update()
        try:
            cizimi_isle(dosya.path)
        except Exception as err:
            durum.value = f"Hata: {err}"
            sayfa.update()

    sec_butonu = ft.Button(
        content="Çizim Dosyası Seç",
        icon=ft.Icons.FOLDER_OPEN,
        height=50,
        width=250,
        on_click=dosya_sec
    )

    sayfa.add(sec_butonu, durum, ft.Divider(), dokunmatik_alan)

ft.run(main)
