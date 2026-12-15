import os

masaustu = os.path.join(os.path.expanduser("~"), "Desktop")

toml_icerik = """[project]
name = "dwg-goruntuleyici"
version = "2.2.0"
description = "Mobil CAD ve DWG Goruntuleyici"
requires-python = ">=3.10"
dependencies = ["flet", "ezdxf"]

[tool.flet.android]
package_name = "com.mobilcad.dwgviewer"

[tool.flet.android.manifest.application.activity]
launchMode = "singleTask"

[[tool.flet.android.manifest.application.activity.intent-filter]]
action = ["android.intent.action.VIEW"]
category = ["android.intent.category.DEFAULT", "android.intent.category.BROWSABLE"]

[[tool.flet.android.manifest.application.activity.intent-filter.data]]
scheme = "content"
mimeType = "*/*"

[[tool.flet.android.manifest.application.activity.intent-filter.data]]
scheme = "file"
mimeType = "*/*"

[[tool.flet.android.manifest.application.activity.intent-filter]]
action = ["android.intent.action.SEND"]
category = ["android.intent.category.DEFAULT"]

[[tool.flet.android.manifest.application.activity.intent-filter.data]]
mimeType = "*/*"
"""

dosya_yolu = os.path.join(masaustu, "pyproject.toml")
with open(dosya_yolu, "w", encoding="utf-8") as f:
    f.write(toml_icerik)

print("TAMAMDIR! Guncel pyproject.toml masaustune kaydedildi.")
