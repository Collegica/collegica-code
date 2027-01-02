import hashlib, pathlib, subprocess, urllib.parse

base = "buildingsmart-community/Community-Sample-Test-Files/9246c02f479e39f928ce11545f89c9b53023a932/"
files = [
    "Duplex Apartment/Duplex_A_20110907",
    *[
        "Medical-Dental Clinic/Clinic_" + s
        for s in ("Architectural", "Structural", "HVAC")
    ],
    "Esplanades/1807_EP_AR_v18",
]
if __name__ == "__main__":
    for name in files:
        path = urllib.parse.quote(base + "IFC 2.3.0.1 (IFC 2x3)/" + name + ".ifc")
        dest = pathlib.Path(name.split("/")[-1] + ".ifc")

        def get(url):
            return subprocess.check_output(
                ["curl", "-fsSL", "--retry", "2", url + path]
            )

        oid = (
            get("https://raw.githubusercontent.com/")
            .decode()
            .split("sha256:")[1]
            .split()[0]
        )
        data = get("https://media.githubusercontent.com/media/")
        assert hashlib.sha256(data).hexdigest() == oid
        dest.write_bytes(data)
        print(oid, dest, flush=True)
