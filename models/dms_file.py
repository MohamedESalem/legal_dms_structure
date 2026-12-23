from odoo import api, models

DEFAULT_MAX_SIZE_MB = 25


class DmsFile(models.Model):
    _inherit = "dms.file"

    @api.model
    def _get_binary_max_size(self):
        """Read a limit that nobody set as the default of the DMS, not as 0 MB.

        Saving any settings screen stores 0 for a number that was never set, and
        a limit of 0 refuses every file.
        """
        try:
            limit = super()._get_binary_max_size()
        except ValueError:
            limit = 0
        return limit if limit > 0 else DEFAULT_MAX_SIZE_MB
