# Copyright (c) 2019, Frappe Technologies and Contributors
# License: MIT. See LICENSE
from unittest.mock import patch

import frappe
from frappe.tests import IntegrationTestCase

from offsite_backups.offsite_backups.doctype.dropbox_settings import dropbox_settings


class TestDropboxSettings(IntegrationTestCase):
	def test_only_system_managers_take_backups(self):
		with patch.object(dropbox_settings, "enqueue") as enqueue:
			with self.set_user("test2@example.com"):
				self.assertRaises(frappe.PermissionError, dropbox_settings.take_backup)
			enqueue.assert_not_called()

			dropbox_settings.take_backup()
			enqueue.assert_called_once()
