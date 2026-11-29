from django.urls import include, path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .views import (
    OrderListView,
    ProductReviewListCreateView,
    ProductViewSet,
    RegisterView,
    SelectedProductViewSet,
    TestCheckoutView,
)

router = DefaultRouter()
router.register("products", ProductViewSet, basename="product")
router.register("selected-products", SelectedProductViewSet, basename="selected-product")

urlpatterns = [
    path("auth/register/", RegisterView.as_view(), name="register"),
    path("auth/login/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("auth/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    path("products/<int:product_id>/reviews/", ProductReviewListCreateView.as_view(), name="product-reviews"),
    path("checkout/test/", TestCheckoutView.as_view(), name="test-checkout"),
    path("orders/", OrderListView.as_view(), name="order-list"),
    path("", include(router.urls)),
]