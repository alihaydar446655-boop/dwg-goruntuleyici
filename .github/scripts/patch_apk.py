import glob, zipfile, os, shutil, py_compile

py_compile.compile("main.py", cfile="main.pyc", doraise=True)

for p in glob.glob("unpacked_apk/**/main.py", recursive=True):
    shutil.copy("main.py", p)
    print("Guncellendi (py):", p)

for p in glob.glob("unpacked_apk/**/main.pyc", recursive=True):
    shutil.copy("main.pyc", p)
    print("Guncellendi (pyc):", p)

for zpath in glob.glob("unpacked_apk/**/*.zip", recursive=True):
    try:
        with zipfile.ZipFile(zpath, "r") as zin:
            names = zin.namelist()
        if "main.py" in names or "main.pyc" in names:
            tmp_z = zpath + ".tmp"
            with zipfile.ZipFile(zpath, "r") as zin, zipfile.ZipFile(tmp_z, "w", zipfile.ZIP_DEFLATED) as zout:
                for item in zin.infolist():
                    if item.filename == "main.py":
                        zout.write("main.py", "main.py")
                    elif item.filename == "main.pyc":
                        zout.write("main.pyc", "main.pyc")
                    else:
                        zout.writestr(item, zin.read(item.filename))
            shutil.move(tmp_z, zpath)
            print("ZIP guncellendi:", zpath)
    except Exception as e:
        print("ZIP atlandi:", zpath, e)
