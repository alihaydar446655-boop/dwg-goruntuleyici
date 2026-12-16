import glob, zipfile, os, shutil

for p in glob.glob("unpacked_apk/**/main.py", recursive=True):
    shutil.copy("main.py", p)
    print("Guncellendi:", p)

for zpath in glob.glob("unpacked_apk/**/*.zip", recursive=True):
    try:
        with zipfile.ZipFile(zpath, "r") as zin:
            names = zin.namelist()
        if "main.py" in names:
            tmp_z = zpath + ".tmp"
            with zipfile.ZipFile(zpath, "r") as zin, zipfile.ZipFile(tmp_z, "w", zipfile.ZIP_DEFLATED) as zout:
                for item in zin.infolist():
                    if item.filename == "main.py":
                        zout.write("main.py", "main.py")
                    else:
                        zout.writestr(item, zin.read(item.filename))
            shutil.move(tmp_z, zpath)
            print("ZIP guncellendi:", zpath)
    except Exception as e:
        print("ZIP atlandi:", zpath, e)
