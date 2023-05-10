import requests

URL = "https://federation.lavasoftware.org"

# Grab latest version
ret = requests.get(f"{URL}/versions/latest/", allow_redirects=False)
assert ret.status_code == 302
version = ret.headers["Location"].split("/")[2]

version = "2021.04.0008.ge2fb60046"
print(f"version: {version}")

# Grab details
ret = requests.get(f"{URL}/api/v0.1/versions/{version}/")
assert ret.status_code == 200

# Parse the data
jobs = ret.json()
print(f"jobs   : {len(jobs)}")
assert len(jobs) > 4

for job in jobs:
    print(job)
