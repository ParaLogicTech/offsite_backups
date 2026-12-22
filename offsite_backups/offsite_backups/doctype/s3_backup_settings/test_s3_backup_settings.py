# Copyright (c) 2017, Frappe Technologies and Contributors
# License: MIT. See LICENSE
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from offsite_backups.offsite_backups.doctype.s3_backup_settings import s3_backup_settings


class TestS3BackupSettings(IntegrationTestCase):
	def test_only_system_managers_take_backups(self):
		with patch.object(s3_backup_settings, "enqueue") as enqueue:
			with self.set_user("test2@example.com"):
				self.assertRaises(frappe.PermissionError, s3_backup_settings.take_backup)
			enqueue.assert_not_called()

			s3_backup_settings.take_backup()
			enqueue.assert_called_once()
