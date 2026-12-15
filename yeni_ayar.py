import os

masaustu = os.path.join(os.path.expanduser("~"), "Desktop")

toml_icerik = """[project]
name = "dwg-goruntuleyici"
version = "2.1.0"
description = "Mobil CAD ve DWG Goruntuleyici"
requires-python = ">=3.10"
dependencies = ["flet", "ezdxf"]

[tool.flet.android]
package_name = "com.mobilcad.dwgviewer"

[[tool.flet.android.intent_filter]]
action = "android.intent.action.VIEW"
category = ["android.intent.category.DEFAULT", "android.intent.category.BROWSABLE"]
data = [
    { scheme = "content", mimeType = "*/*" },
    { scheme = "file", mimeType = "*/*" }
]

[[tool.flet.android.intent_filter]]
action = "android.intent.action.SEND"
category = ["android.intent.category.DEFAULT"]
data = [
    { mimeType = "*/*" }
]
"""

with open(os.path.join(masaustu, "pyproject.toml"), "w", encoding="utf-8") as f:
    f.write(toml_icerik)

print("TAMAMDIR! Tum dosya menulerinde gorunmeyi saglayan pyproject.toml hazirlandi.")
