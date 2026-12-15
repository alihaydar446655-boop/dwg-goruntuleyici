import os

masaustu = os.path.join(os.path.expanduser("~"), "Desktop")

icerik = (
    "name: Android APK Uretici\n\n"
    "on:\n"
    "  push:\n"
    "    branches: [ main ]\n"
    "  workflow_dispatch:\n\n"
    "jobs:\n"
    "  build:\n"
    "    runs-on: ubuntu-latest\n"
    "    env:\n"
    "      FLET_CLI_NO_PROMPT: 'true'\n"
    "      CI: 'true'\n"
    "    steps:\n"
    "      - uses: actions/checkout@v4\n"
    "      - uses: actions/setup-java@v4\n"
    "        with:\n"
    "          distribution: 'temurin'\n"
    "          java-version: '17'\n"
    "      - uses: actions/setup-python@v5\n"
    "        with:\n"
    "          python-version: '3.12'\n"
    "      - uses: subosito/flutter-action@v2\n"
    "        with:\n"
    "          flutter-version: '3.47.9'\n"
    "      - run: pip install flet\n"
    "      - run: yes | flet build apk -v\n"
    "      - uses: actions/upload-artifact@v4\n"
    "        with:\n"
    "          name: Mobil-CAD-Android-APK\n"
    "          path: build/apk/*.apk\n"
)

with open(os.path.join(masaustu, "apk.yml"), "w", encoding="utf-8") as f:
    f.write(icerik)

print("KUSURSUZ! Masaustundeki apk.yml dosyasi sifir hatayla hazirlandi.")
