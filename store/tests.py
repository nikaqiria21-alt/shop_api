from decimal import Decimal
from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Order, Product, ProductReview, SelectedProduct


class ShopAPITests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="buyer",
            email="buyer@example.com",
            password="StrongPassword123",
        )
        self.other_user = User.objects.create_user(
            username="reviewer",
            email="reviewer@example.com",
            password="StrongPassword123",
        )
        self.admin = User.objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="AdminPassword123",
        )

        self.product_discounted = Product.objects.create(
            name="Laptop Pro",
            description="High performance laptop",
            price=Decimal("1000.00"),
            discount_percent=20,  # ფასდაკლებული ფასი = 800.00
            stock=5,
        )
        self.product_regular = Product.objects.create(
            name="Wireless Mouse",
            description="Ergonomic mouse",
            price=Decimal("50.00"),
            discount_percent=0,
            stock=10,
        )

    def auth_client(self, user):
        login_url = reverse("token_obtain_pair")
        res = self.client.post(
            login_url,
            {"username": user.username, "password": "StrongPassword123" if user != self.admin else "AdminPassword123"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        token = res.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def test_register_and_jwt_login(self):
        url = reverse("register")
        res = self.client.post(
            url,
            {
                "username": "newuser",
                "email": "new@example.com",
                "password": "NewUserPass123",
            },
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)

        login_res = self.client.post(
            reverse("token_obtain_pair"),
            {"username": "newuser", "password": "NewUserPass123"},
            format="json",
        )
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)
        self.assertIn("access", login_res.data)
        self.assertIn("refresh", login_res.data)

    def test_only_admin_can_create_or_discount_product(self):
        url = reverse("product-list")

        # ჩვეულებრივ მომხმარებელს პროდუქტის შექმნა არ შეუძლია
        self.auth_client(self.user)
        res = self.client.post(url, {"name": "Keyboard", "price": "100.00", "stock": 3}, format="json")
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

        # ადმინს შეუძლია შექმნას და ფასდაკლება დაადოს
        self.auth_client(self.admin)
        create_res = self.client.post(
            url,
            {"name": "Mechanical Keyboard", "price": "200.00", "discount_percent": 15, "stock": 4},
            format="json",
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(create_res.data["discounted_price"], "170.00")

    def test_review_rating_validation_and_average_calculation(self):
        reviews_url = reverse("product-reviews", kwargs={"product_id": self.product_discounted.id})
        product_detail_url = reverse("product-detail", kwargs={"pk": self.product_discounted.id})

        # 1. არასწორი შეფასება (0 ან 6) უნდა დაბლოკოს
        self.auth_client(self.user)
        bad_res = self.client.post(reviews_url, {"rating": 6, "comment": "Too high"}, format="json")
        self.assertEqual(bad_res.status_code, status.HTTP_400_BAD_REQUEST)

        # 2. პირველი მომხმარებელი აფასებს 5 ქულით
        res1 = self.client.post(reviews_url, {"rating": 5, "comment": "Super fast"}, format="json")
        self.assertEqual(res1.status_code, status.HTTP_201_CREATED)

        # 3. მეორე მომხმარებელი აფასებს 3 ქულით -> საშუალო უნდა იყოს 4.0
        self.auth_client(self.other_user)
        res2 = self.client.post(reviews_url, {"rating": 3, "comment": "Good but pricey"}, format="json")
        self.assertEqual(res2.status_code, status.HTTP_201_CREATED)

        # 4. მეორე მომხმარებელი განაახლებს თავის შეფასებას 3-დან 1-ზე -> (5 + 1) / 2 = 3.0
        res2_update = self.client.post(reviews_url, {"rating": 1, "comment": "Updated rating"}, format="json")
        self.assertIn(res2_update.status_code, [status.HTTP_200_OK, status.HTTP_201_CREATED])
        self.assertEqual(ProductReview.objects.filter(product=self.product_discounted).count(), 2)

        self.auth_client(self.user)
        prod_res = self.client.get(product_detail_url)
        self.assertEqual(prod_res.status_code, status.HTTP_200_OK)
        self.assertEqual(prod_res.data["average_rating"], 3.0)
        self.assertEqual(prod_res.data["reviews_count"], 2)

    def test_filtering_search_and_pagination(self):
        self.auth_client(self.user)
        list_url = reverse("product-list")

        # ფასდაკლებული პროდუქტების ფილტრი
        discount_res = self.client.get(list_url, {"has_discount": "true"})
        self.assertEqual(discount_res.status_code, status.HTTP_200_OK)
        results = discount_res.data["results"]
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["name"], "Laptop Pro")

        # ძებნა
        search_res = self.client.get(list_url, {"search": "Mouse"})
        self.assertEqual(search_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(search_res.data["results"]), 1)
        self.assertEqual(search_res.data["results"][0]["name"], "Wireless Mouse")

        # პაგინაცია (PAGE_SIZE = 10; დავამატოთ კიდევ 10 პროდუქტი -> ჯამში 12)
        self.auth_client(self.admin)
        for i in range(10):
            Product.objects.create(name=f"Item {i}", price=Decimal("10.00"), stock=2)

        self.auth_client(self.user)
        page1 = self.client.get(list_url, {"page": 1})
        page2 = self.client.get(list_url, {"page": 2})
        self.assertEqual(page1.status_code, status.HTTP_200_OK)
        self.assertEqual(page2.status_code, status.HTTP_200_OK)
        self.assertEqual(len(page1.data["results"]), 10)
        self.assertEqual(len(page2.data["results"]), 2)

    def test_checkout_applies_discount_reduces_stock_and_creates_order(self):
        self.auth_client(self.user)

        # ვირჩევთ 1 ფასდაკლებულ ლეპტოპს (800.00) და 2 მაუსს (2 * 50.00 = 100.00) -> ჯამი = 900.00
        sel_url = reverse("selected-product-list")
        self.client.post(sel_url, {"product": self.product_discounted.id, "quantity": 1}, format="json")
        self.client.post(sel_url, {"product": self.product_regular.id, "quantity": 2}, format="json")

        checkout_res = self.client.post(
            reverse("test-checkout"),
            {"test_card_or_method": "FREE_TEST_CARD_4242"},
            format="json",
        )
        self.assertEqual(checkout_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Decimal(checkout_res.data["order"]["total_amount"]), Decimal("900.00"))
        self.assertEqual(checkout_res.data["order"]["status"], Order.Status.PAID)

        self.product_discounted.refresh_from_db()
        self.product_regular.refresh_from_db()
        self.assertEqual(self.product_discounted.stock, 4)
        self.assertEqual(self.product_regular.stock, 8)
        self.assertEqual(SelectedProduct.objects.filter(user=self.user).count(), 0)