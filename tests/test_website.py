import base64

from odoo.tests import HttpCase, tagged

from .common import RealEstateCommon

PNG_1X1 = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)


@tagged("post_install", "-at_install")
class TestRealEstateWebsite(RealEstateCommon, HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        for index in range(1, 11):
            cls._create_property(
                name="Bulk Public Property %02d" % index,
                property_type="house",
                price=500.0 + index,
                bedrooms=3,
                state="available",
            )
        cls.available_apartment = cls._create_property(
            name="Public Available Apartment",
            property_type="apartment",
            price=1200.0,
            bedrooms=2,
            state="available",
            image=base64.b64encode(PNG_1X1),
        )
        cls.available_villa = cls._create_property(
            name="Public Available Villa",
            property_type="villa",
            price=3200.0,
            bedrooms=4,
            state="available",
        )
        cls.draft_property = cls._create_property(
            name="Public Hidden Draft",
            property_type="apartment",
            price=900.0,
            state="draft",
        )
        cls.rented_property = cls._create_property(
            name="Public Hidden Rented",
            property_type="villa",
            price=1500.0,
            state="rented",
        )

    def test_public_listing_visibility_and_filters(self):
        base_url = self.base_url()
        self.assertEqual(
            self.env.ref("website.default_website").homepage_url,
            "/properties",
        )
        homepage = self.opener.get(base_url + "/")
        self.assertEqual(homepage.status_code, 200)
        self.assertIn("Available Properties", homepage.text)
        self.assertIn("Public Available Apartment", homepage.text)
        self.assertNotIn("Public Hidden Draft", homepage.text)
        self.assertNotIn("Public Hidden Rented", homepage.text)

        homepage_filtered = self.opener.get(base_url + "/", params={"type": "villa"})
        self.assertEqual(homepage_filtered.status_code, 200)
        self.assertIn("Public Available Villa", homepage_filtered.text)
        self.assertNotIn("Public Available Apartment", homepage_filtered.text)

        response = self.opener.get(base_url + "/properties")
        self.assertEqual(response.status_code, 200)
        self.assertIn("Public Available Apartment", response.text)
        self.assertIn("Public Available Villa", response.text)
        self.assertNotIn("Public Hidden Draft", response.text)
        self.assertNotIn("Public Hidden Rented", response.text)
        self.assertIn("/properties/page/2", response.text)
        image_url = "/real_estate/property/%s/image" % self.available_apartment.id
        self.assertIn(image_url, response.text)
        image_response = self.opener.get(base_url + image_url)
        self.assertEqual(image_response.status_code, 200)
        self.assertEqual(image_response.headers["Content-Type"], "image/png")

        hidden_image_url = "/real_estate/property/%s/image" % self.draft_property.id
        hidden_image = self.opener.get(base_url + hidden_image_url)
        self.assertEqual(hidden_image.status_code, 404)

        page_two = self.opener.get(base_url + "/properties/page/2")
        self.assertEqual(page_two.status_code, 200)
        self.assertIn("Bulk Public Property 01", page_two.text)

        filtered = self.opener.get(base_url + "/properties", params={
            "type": "villa",
            "min_price": 3000,
            "max_price": 3500,
            "bedrooms": 4,
        })
        self.assertEqual(filtered.status_code, 200)
        self.assertIn("Public Available Villa", filtered.text)
        self.assertNotIn("Public Available Apartment", filtered.text)

        invalid = self.opener.get(base_url + "/properties", params={
            "type": "invalid",
            "min_price": "abc",
            "max_price": "xyz",
            "bedrooms": "nope",
        })
        self.assertEqual(invalid.status_code, 200)
        self.assertIn("Public Available Villa", invalid.text)

        empty = self.opener.get(base_url + "/properties", params={"min_price": 999999})
        self.assertEqual(empty.status_code, 200)
        self.assertIn("No properties found matching your criteria.", empty.text)

    def test_public_property_detail_visibility(self):
        base_url = self.base_url()
        detail = self.opener.get(
            base_url + "/property/%s" % self.available_apartment.id
        )
        self.assertEqual(detail.status_code, 200)
        self.assertIn("Public Available Apartment", detail.text)
        self.assertIn("Back to Properties", detail.text)

        slug_detail = self.opener.get(
            base_url + "/property/%s/public-available-apartment" % self.available_apartment.id
        )
        self.assertEqual(slug_detail.status_code, 200)
        self.assertIn("Public Available Apartment", slug_detail.text)

        hidden_draft = self.opener.get(
            base_url + "/property/%s" % self.draft_property.id
        )
        self.assertEqual(hidden_draft.status_code, 404)

        hidden_rented = self.opener.get(
            base_url + "/property/%s" % self.rented_property.id
        )
        self.assertEqual(hidden_rented.status_code, 404)

        missing = self.opener.get(base_url + "/property/999999999")
        self.assertEqual(missing.status_code, 404)
