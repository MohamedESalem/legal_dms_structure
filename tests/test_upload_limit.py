import base64

from odoo import Command
from odoo.addons.base.tests.common import BaseCommon
from odoo.exceptions import ValidationError
from odoo.tests import new_test_user, tagged

LIMIT = "dms.binary_max_size"


@tagged("post_install", "-at_install")
class TestUploadLimit(BaseCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.params = cls.env["ir.config_parameter"].sudo()
        cls.storage = cls.env["dms.storage"].create(
            {"name": "Upload limit test", "save_type": "database"}
        )
        cls.params.set_param("legal_dms_structure.legal_dms_storage_id", cls.storage.id)
        cls.params.search([("key", "=", LIMIT)]).unlink()
        cls.partner = cls.env["res.partner"].create({"name": "Upload Limit Client"})

    def _matter(self, **values):
        return self.env["project.project"].create(
            {
                "name": "Upload Limit Matter",
                "partner_id": self.partner.id,
                "matter_type": "subject",
                **values,
            }
        )

    def _upload(self, directory, megabytes=0, user=None):
        return self.env["dms.file"].with_user(user or self.env.user).create(
            {
                "name": f"statement {megabytes}.txt",
                "directory_id": directory.id,
                "content": base64.b64encode(b"x" * (int(megabytes * 1024 * 1024) + 1)),
            }
        )

    def _save_settings(self):
        """Open the settings and save them without changing anything."""
        self.env["res.config.settings"].create({}).execute()

    def _shown(self):
        return self.env["res.config.settings"].default_get(["documents_binary_max_size"])[
            "documents_binary_max_size"
        ]

    def test_lawyer_uploads_after_the_settings_were_saved(self):
        role = self.env.ref("eslf_security_roles.role_lawyer", raise_if_not_found=False)
        if not role:
            self.skipTest("The firm's roles are not installed")
        lawyer = new_test_user(self.env, login="upload_limit_lawyer")
        role.line_ids = [Command.create({"user_id": lawyer.id})]
        matter = self._matter(lawyer_ids=[Command.set(lawyer.ids)])
        self.assertEqual(self._shown(), 25)
        self._save_settings()
        self.assertEqual(self.params.get_param(LIMIT), "25")
        self.assertTrue(self._upload(matter.dms_directory_id, user=lawyer))

    def test_unusable_limit_means_25_mb(self):
        for stored in ("0", "-5", "lots", " "):
            with self.subTest(stored=stored):
                self.params.set_param(LIMIT, stored)
                self.assertEqual(self.env["dms.file"]._get_binary_max_size(), 25)
                self.assertEqual(self._shown(), 25)
        directory = self._matter().dms_directory_id
        self.params.set_param(LIMIT, "0")
        self.assertTrue(self._upload(directory))
        # Saving the settings repairs the stored value.
        self._save_settings()
        self.assertEqual(self.params.get_param(LIMIT), "25")

    def test_real_limit_stays_and_is_enforced(self):
        self.params.set_param(LIMIT, "100")
        self.assertEqual(self._shown(), 100)
        self._save_settings()
        self.assertEqual(self.params.get_param(LIMIT), "100")
        self.assertEqual(self.env["dms.file"]._get_binary_max_size(), 100)

        self.params.set_param(LIMIT, "1")
        directory = self._matter().dms_directory_id
        self.assertTrue(self._upload(directory, 0.5))
        with self.assertRaisesRegex(ValidationError, "1 MB"):
            self._upload(directory, 1)
