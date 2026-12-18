import hashlib, json, os, subprocess, tempfile
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import urlopen

import boto3

BUCKET = "zimplug-media-review"
PREFIX = "zimplug-review/v2/"
CAP = 2_000_000_000
MAX_FILE = 30_000_000
QUEUE = PREFIX + "approved-sources.json"

def run():
    s3 = boto3.client("s3", endpoint_url=os.environ["R2_ENDPOINT"],
        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"],
        aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"], region_name="auto")
    objects = [o for p in s3.get_paginator("list_objects_v2").paginate(Bucket=BUCKET)
               for o in p.get("Contents", [])]
    total = sum(o["Size"] for o in objects)
    existing = {o["Key"] for o in objects}
    if total >= CAP:
        print(f"QUOTA_REACHED {total}/{CAP}")
        return
    if QUEUE not in existing:
        print("No approved source queue. Collection paused.")
        return
    sources = json.loads(s3.get_object(Bucket=BUCKET, Key=QUEUE)["Body"].read())["sources"]
    for item in sources:
        if total >= CAP:
            break
        if not item.get("permission_reference") or item.get("permission_status") != "approved":
            continue
        url, kind = item["url"], item["kind"]
        if urlparse(url).scheme != "https" or kind not in ("video", "image"):
            continue
        fingerprint = hashlib.sha256(url.encode()).hexdigest()
        marker = PREFIX + "records/" + fingerprint + ".json"
        if marker in existing:
            continue
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            try:
                if kind == "video":
                    subprocess.run(["yt-dlp", "--no-playlist", "--no-progress", "--no-warnings",
                        "--max-filesize", str(MAX_FILE), "--socket-timeout", "20",
                        "--retries", "1", "-f", "bv*[height<=720][ext=mp4]+ba[ext=m4a]/b[height<=720][ext=mp4]",
                        "--merge-output-format", "mp4", "-o", str(path / "media.%(ext)s"),
                        "--", url], check=True, timeout=100)
                    file = path / "media.mp4"
                else:
                    from PIL import Image
                    import io
                    with urlopen(url, timeout=20) as response:
                        data = response.read(MAX_FILE + 1)
                    if len(data) > MAX_FILE:
                        continue
                    with Image.open(io.BytesIO(data)) as img:
                        img.thumbnail((1600,1600))
                        file = path / "media.webp"
                        img.convert("RGB").save(file, "WEBP", quality=85)
                if not file.is_file():
                    continue
                size = file.stat().st_size
                if not size or size > MAX_FILE:
                    continue
                digest = hashlib.sha256(file.read_bytes()).hexdigest()
                key = PREFIX + "media/" + digest + file.suffix
                record = json.dumps({"url":url, "business":item.get("business"),
                    "permission_reference":item["permission_reference"], "media_key":key,
                    "bytes":size,"sha256":digest,"publication":"review-only"}).encode()
                additional = (0 if key in existing else size) + len(record)
                if total + additional > CAP:
                    continue
                if key not in existing:
                    s3.upload_file(str(file), BUCKET, key, ExtraArgs={"ContentType":"video/mp4" if kind=="video" else "image/webp"})
                    total += size
                    existing.add(key)
                s3.put_object(Bucket=BUCKET,Key=marker,Body=record,ContentType="application/json")
                total += len(record)
                existing.add(marker)
                print(f"Stored authorised {kind}; usage {total}/{CAP}")
            except Exception as error:
                print("Source failed:", type(error).__name__)
    print(f"USAGE {total}/{CAP}")
    if total >= CAP - MAX_FILE:
        print("QUOTA_NEAR: review collection")

if __name__ == "__main__":
    run()
