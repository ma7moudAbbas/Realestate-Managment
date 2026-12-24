# -*- coding: utf-8 -*-

from odoo import http
from odoo.http import request

from .common import api_endpoint, success


class AuthApi(http.Controller):

    @http.route(
        "/api/v1/auth/check",
        type="http",
        auth="none",
        methods=["GET"],
        csrf=False,
    )
    @api_endpoint()
    def auth_check(self, **kwargs):
        user = request.env.user
        return success({
            "uid": user.id,
            "name": user.name,
            "login": user.login,
        })
