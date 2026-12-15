import os

masaustu = os.path.join(os.path.expanduser("~"), "Desktop")

apk_icerik = """name: Android APK Uretici

on:
  push:
    branches: [ main ]
  workflow_dispatch:

jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: 'temurin'
          java-version: '17'
      - uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - uses: subosito/flutter-action@v2
        with:
          flutter-version: '3.47.9'
      - run: pip install flet
      - run: yes | flet build apk -v
      - uses: actions/upload-artifact@v4
        with:
          name: Mobil-CAD-Android-APK
          path: build/apk/*.apk
"""

with open(os.path.join(masaustu, "apk.yml"), "w", encoding="utf-8") as f:
    f.write(apk_icerik)

print("TAMAMDIR! Tam uyumlu Flutter 3.47.9 ayarlı apk.yml masaüstüne yazıldı.")
