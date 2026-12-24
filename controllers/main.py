import base64

from odoo import http
from odoo.exceptions import AccessError
from odoo.http import request
from odoo.tools.mimetypes import guess_mimetype


def _parse_float(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _parse_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


class RealEstateWebsite(http.Controller):

    @http.route(['/properties', '/properties/page/<int:page>'], type='http', auth="public", website=True, methods=['GET'])
    def portal_property_listings(self, page=1, type=None, min_price=None, max_price=None, bedrooms=None, **kw):
        property_model = request.env['real_estate.property'].sudo()
        allowed_types = {key for key, _label in property_model._fields['property_type'].selection}

        domain = [('state', '=', 'available'), ('active', '=', True)]
        selected_type = type if type in allowed_types else None
        if selected_type:
            domain.append(('property_type', '=', selected_type))

        parsed_min_price = _parse_float(min_price)
        if parsed_min_price is not None:
            domain.append(('price', '>=', parsed_min_price))

        parsed_max_price = _parse_float(max_price)
        if parsed_max_price is not None:
            domain.append(('price', '<=', parsed_max_price))

        parsed_bedrooms = _parse_int(bedrooms)
        if parsed_bedrooms is not None:
            domain.append(('bedrooms', '=', parsed_bedrooms))

        total = property_model.search_count(domain)
        step = 9
        url_args = {}
        if selected_type:
            url_args['type'] = selected_type
        if parsed_min_price is not None:
            url_args['min_price'] = min_price
        if parsed_max_price is not None:
            url_args['max_price'] = max_price
        if parsed_bedrooms is not None:
            url_args['bedrooms'] = bedrooms
        pager = request.website.pager(
            url='/properties',
            total=total,
            page=page,
            step=step,
            url_args=url_args,
        )
        properties = property_model.search(
            domain,
            order='id desc',
            limit=step,
            offset=pager['offset'],
        )
        return request.render('real_estate.property_listings_page', {
            'properties': properties,
            'selected_type': selected_type,
            'min_price': min_price,
            'max_price': max_price,
            'bedrooms': bedrooms,
            'pager': pager,
        })

    def _can_view_property(self, prop):
        if prop.state == 'available':
            return True
        user = request.env.user
        if user._is_public():
            return False
        tenant = request.env['real_estate.tenant'].sudo().search([
            ('user_id', '=', user.id),
        ], limit=1)
        if tenant:
            properties = tenant.lease_ids.filtered(
                lambda lease: lease.state != 'cancelled'
            ).mapped('property_id')
            if prop in properties:
                return True
        try:
            return bool(request.env['real_estate.property'].with_user(user).search([
                ('id', '=', prop.id),
            ], limit=1))
        except AccessError:
            return False

    @http.route([
        '/property/<int:property_id>',
        '/property/<int:property_id>/<string:name>',
    ], type='http', auth="public", website=True, methods=['GET'])
    def property_detail(self, property_id, name=None, **kw):
        prop = request.env['real_estate.property'].sudo().browse(property_id)
        if not prop.exists() or not prop.active or not self._can_view_property(prop):
            raise request.not_found()
        return request.render('real_estate.property_detail_page', {
            'property': prop,
        })

    @http.route(
        '/real_estate/property/<int:property_id>/image',
        type='http',
        auth="public",
        website=True,
        methods=['GET'],
        sitemap=False,
    )
    def property_image(self, property_id, **kw):
        prop = request.env['real_estate.property'].sudo().browse(property_id)
        if not prop.exists() or not prop.active or not prop.image or not self._can_view_property(prop):
            raise request.not_found()
        image = base64.b64decode(prop.image)
        return request.make_response(image, [
            ('Content-Type', guess_mimetype(image, default='image/png')),
            ('Content-Length', len(image)),
            ('Cache-Control', 'public, max-age=3600'),
        ])
