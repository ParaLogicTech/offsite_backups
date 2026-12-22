# Copyright (c) 2019, Frappe Technologies and Contributors
# License: MIT. See LICENSE
from contextlib import contextmanager
from unittest.mock import MagicMock, patch

import frappe
from frappe.tests import IntegrationTestCase
from frappe.utils import add_days, get_datetime, now_datetime
from googleapiclient.errors import HttpError

from offsite_backups.offsite_backups.doctype.google_drive import google_drive

MODULE = "offsite_backups.offsite_backups.doctype.google_drive.google_drive"
OLD_BACKUP = "2026-01-01 00:00:00"


class TestGoogleDrive(IntegrationTestCase):
	def setUp(self):
		frappe.db.set_single_value(
			"Google Drive",
			{
				"backup_folder_id": "folder",
				"last_backup_on": OLD_BACKUP,
				"auto_delete_old_backups": 1,
				"delete_db_backups_older_than_days": 30,
				"delete_file_backups_older_than_days": 3,
			},
		)
		self.drive = MagicMock()

	@contextmanager
	def fake_drive(self):
		account = frappe.get_doc("Google Drive")
		backup = MagicMock(backup_path_db="db.sql.gz", backup_path_conf="config.json")
		with (
			patch(f"{MODULE}.get_google_drive_object", return_value=(self.drive, account)),
			patch(f"{MODULE}.check_for_folder_in_google_drive"),
			patch(f"{MODULE}.validate_file_size"),
			patch(f"{MODULE}.new_backup", return_value=backup),
			patch(f"{MODULE}.MediaFileUpload"),
			patch(f"{MODULE}.send_email") as send_email,
			patch.dict(frappe.flags, create_new_backup=True),
		):
			yield send_email

	def set_drive_files(self, *files):
		"""Files on the fake Drive, as (name, age in days)."""
		self.drive.files().list().execute.return_value = {
			"files": [
				{"id": name, "name": name, "createdTime": f"{add_days(now_datetime(), -age).isoformat()}Z"}
				for name, age in files
			]
		}

	def get_deleted_files(self):
		return [call.kwargs["fileId"] for call in self.drive.files().delete.call_args_list]

	def test_only_system_managers_take_backups(self):
		with patch(f"{MODULE}.enqueue") as enqueue:
			with self.set_user("test2@example.com"):
				self.assertRaises(frappe.PermissionError, google_drive.take_backup)
			enqueue.assert_not_called()

			google_drive.take_backup()
			enqueue.assert_called_once()

	def test_authorize_access_requires_write_permission(self):
		with self.set_user("test2@example.com"):
			self.assertRaises(frappe.PermissionError, google_drive.authorize_access, reauthorize=True)
		self.assertEqual(frappe.db.get_single_value("Google Drive", "backup_folder_id"), "folder")

		with patch(f"{MODULE}.GoogleOAuth"):
			google_drive.authorize_access(reauthorize=True)
		self.assertFalse(frappe.db.get_single_value("Google Drive", "backup_folder_id"))

	def test_successful_upload(self):
		self.set_drive_files(("old.sql.gz", 40))
		with self.fake_drive() as send_email:
			google_drive.upload_system_backup_to_google_drive()

		self.assertEqual([call.args[0] for call in send_email.call_args_list], [True])
		self.assertGreater(
			frappe.db.get_single_value("Google Drive", "last_backup_on"), get_datetime(OLD_BACKUP)
		)
		self.assertEqual(self.get_deleted_files(), ["old.sql.gz"])

	def test_failed_upload_is_not_reported_as_success(self):
		self.set_drive_files(("old.sql.gz", 40))
		self.drive.files().create().execute.side_effect = HttpError(MagicMock(status=403), b"")
		with self.fake_drive() as send_email:
			google_drive.upload_system_backup_to_google_drive()

		self.assertEqual([call.args[0] for call in send_email.call_args_list], [False])
		self.assertEqual(
			frappe.db.get_single_value("Google Drive", "last_backup_on"), get_datetime(OLD_BACKUP)
		)
		self.assertEqual(self.get_deleted_files(), [])

	def test_old_backups_are_deleted_by_age_and_type(self):
		self.set_drive_files(
			("today.sql.gz", 0),
			("recent.sql.gz", 28),
			("old.sql.gz", 32),
			("old-site_config_backup.json", 32),
			("recent-files.tar", 1),
			("old-files.tar", 5),
		)
		with self.fake_drive():
			google_drive.delete_older_backups()
		self.assertCountEqual(
			self.get_deleted_files(), ["old.sql.gz", "old-site_config_backup.json", "old-files.tar"]
		)

	def test_zero_days_keeps_that_type(self):
		frappe.db.set_single_value("Google Drive", "delete_db_backups_older_than_days", 0)
		self.set_drive_files(("old.sql.gz", 400), ("old-files.tar", 5))
		with self.fake_drive():
			google_drive.delete_older_backups()
		self.assertEqual(self.get_deleted_files(), ["old-files.tar"])

	def test_nothing_is_deleted_when_turned_off(self):
		frappe.db.set_single_value("Google Drive", "auto_delete_old_backups", 0)
		self.set_drive_files(("old.sql.gz", 400), ("old-files.tar", 400))
		with self.fake_drive():
			google_drive.delete_older_backups()
		self.assertEqual(self.get_deleted_files(), [])
