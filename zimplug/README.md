# ZimPlug media review collector

This isolated collector runs every 30 minutes, at :17 and :47 UTC, and supports manual runs. It uses the private R2 bucket `zimplug-media-review` and prefix `zimplug-review/v2/`. The total bucket storage ceiling is 2,000,000,000 bytes. It never publishes media to the live site.

## Activation

Create a bucket-scoped R2 read/write S3 API credential. Set these GitHub Actions repository secrets (never commit credentials):
- ZIMPLUG_R2_ENDPOINT
- ZIMPLUG_R2_ACCESS_KEY_ID
- ZIMPLUG_R2_SECRET_ACCESS_KEY

The private object `zimplug-review/v2/approved-sources.json` contains discovery channels and an initially empty sources array. Add each authorised media URL to sources with fields business, kind (video or image), url, permission_status (approved), and permission_reference (reference to evidence of reuse rights). Do not add access-restricted media or use circumvention. FindGlocal is a business discovery channel, not blanket permission to copy photos or videos. Facebook, TikTok and YouTube videos require authorised acquisition through permitted methods; extractor availability varies. Direct authorised image URLs are supported.

Run the workflow manually to verify connectivity and the initial upload. Inspect workflow summary and R2 records. The job skips existing source markers and uses content hashes to deduplicate files. It stops adding files that would exceed the cap and opens a quota review issue when within 30 MB of the cap. Only this collector should write media to the review bucket while quota enforcement is in use. Private queue and record objects count toward the cap.

The workflow and queue are configured; real uploads have not yet been verified.
