from django.contrib.auth.models import User
from django.db.models import Avg
from rest_framework import serializers
from .models import Order, OrderItem, Product, ProductReview, SelectedProduct


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)

    class Meta:
        model = User
        fields = ["id", "username", "email", "password"]

    def create(self, validated_data):
        return User.objects.create_user(
            username=validated_data["username"],
            email=validated_data.get("email", ""),
            password=validated_data["password"],
        )


class ProductReviewSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)

    class Meta:
        model = ProductReview
        fields = ["id", "product", "user", "username", "rating", "comment", "created_at", "updated_at"]
        read_only_fields = ["id", "product", "user", "username", "created_at", "updated_at"]

    def validate_rating(self, value):
        if not (1 <= value <= 5):
            raise serializers.ValidationError("შეფასება უნდა იყოს 1-დან 5 ქულამდე.")
        return value


class ProductSerializer(serializers.ModelSerializer):
    discounted_price = serializers.SerializerMethodField()
    average_rating = serializers.SerializerMethodField()
    reviews_count = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "description",
            "price",
            "discount_percent",
            "discounted_price",
            "stock",
            "average_rating",
            "reviews_count",
            "created_at",
        ]

    def get_discounted_price(self, obj):
        return str(obj.get_effective_price())

    def get_average_rating(self, obj):
        if hasattr(obj, "avg_rating") and obj.avg_rating is not None:
            return round(float(obj.avg_rating), 2)
        agg = obj.reviews.aggregate(avg=Avg("rating"))["avg"]
        return round(float(agg), 2) if agg is not None else None

    def get_reviews_count(self, obj):
        if hasattr(obj, "reviews_cnt"):
            return obj.reviews_cnt
        return obj.reviews.count()


class SelectedProductSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    unit_price = serializers.SerializerMethodField()
    subtotal = serializers.SerializerMethodField()

    class Meta:
        model = SelectedProduct
        fields = ["id", "product", "product_name", "unit_price", "quantity", "subtotal", "added_at"]

    def get_unit_price(self, obj):
        return str(obj.product.get_effective_price())

    def get_subtotal(self, obj):
        return str(obj.product.get_effective_price() * obj.quantity)


class CheckoutSerializer(serializers.Serializer):
    test_card_or_method = serializers.CharField(
        max_length=100,
        default="FREE_TEST_CARD_4242",
        help_text="Test card or method identifier (no real charge will be made)",
    )


class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = ["id", "product_name", "unit_price", "quantity"]


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = ["id", "total_amount", "payment_method", "status", "created_at", "items"]