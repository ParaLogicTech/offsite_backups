# How this fork differs from upstream

Differences between ParaLogic's fork and upstream [frappe/offsite_backups](https://github.com/frappe/offsite_backups)
`version-16`. Until frappe v15 these backups were part of frappe; most of the changes come from ParaLogic's frappe fork.

```bash
git fetch https://github.com/frappe/offsite_backups version-16
git diff FETCH_HEAD...version-16
```

## Changes

- **Google Drive auto-delete** (new): after a successful upload, deletes database backups (`.sql`, `.sql.gz`, `.json`)
  and file backups in the backup folder once they are older than the days set for each. Zero days keeps that type.
  Fields `auto_delete_old_backups`, `delete_db_backups_older_than_days`, `delete_file_backups_older_than_days`.
- **Google Drive uploads** stop at the first file that fails. Upstream carries on, sends a success email and updates the
  last backup time.
- **Backup methods** (Google Drive, S3, Dropbox) match the ones in ParaLogic's frappe `version-15`. S3's Take Backup queues
  the backup and links to its job, instead of running it in the request.

## Backports

From upstream's `develop`:

- The last backup time is saved after reconnecting to the database
  ([#36](https://github.com/frappe/offsite_backups/pull/36)).
- `google-api-python-client` 2.x ([#37](https://github.com/frappe/offsite_backups/pull/37)).

From an open upstream pull request:

- `boto3` 1.x ([#43](https://github.com/frappe/offsite_backups/pull/43)).

Without the last two, installing the app moves packages out of the ranges frappe v16 requires.
