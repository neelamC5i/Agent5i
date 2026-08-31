from django.contrib.auth.models import Group
from django.core.mail import send_mail
from django.template.loader import get_template
from django.utils.encoding import smart_str, force_bytes, DjangoUnicodeDecodeError
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from rest_framework import serializers

from config.settings import FRONTEND_HOST, ADMIN_EMAIL
from .models import UserAccess, User, Notification, TokenUsageHistory, Credentials  # Added Credentials import
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from recipes.serializers import RecipeSerializer, ExecutionSerializer


class RegisterSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'username', 'password', 'first_name', 'last_name')
        extra_kwargs = {
            'password': {'write_only': True},
        }

    def create(self, validated_data):
        user = User.objects.create_user(validated_data['username'], password=validated_data['password'],
                                        first_name=validated_data['first_name'], last_name=validated_data['last_name'])
        return user


# User serializer
class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = '__all__'


class UserAccessSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserAccess
        fields = '__all__'


class CustomUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = '__all__'
        extra_kwargs = {
            'password': {'write_only': True},
            'email': {'required': True},
        }

    def create(self, validated_data):
        password = validated_data.pop('password')
        validated_data['is_active'] = False
        user = super().create(validated_data)
        user.set_password(password)
        user.save()
        return user


class SendResetPasswordEmailSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=255)

    class Meta:
        fields = ['email']

    def validate(self, attrs):
        email = attrs.get('email')
        if User.objects.filter(email=email).exists():
            user = User.objects.get(email=email)
            if user.is_active:
                uid = urlsafe_base64_encode(force_bytes(user.id))
                token = PasswordResetTokenGenerator().make_token(user)
                link = "https://" + FRONTEND_HOST + '/resetpassword?' + "uid=" + uid + "&" + "token=" + token
                data_mail = {
                    "link": link,
                    "user_name": user.first_name + " " + user.last_name
                }
                html_content = get_template(
                    "reset_password_temp.html").render(data_mail)
                subject = "Agent5i Reset_Password"
                try:
                    send_mail(subject, 'Agent5i Reset Password', ADMIN_EMAIL, [
                              user.email], fail_silently=False, html_message=html_content)
                except Exception:
                    pass
        return attrs


class UserPasswordResetSerializer(serializers.Serializer):
    password = serializers.CharField(
        max_length=255, style={'input_type': 'password'}, write_only=True)
    password2 = serializers.CharField(
        max_length=255, style={'input_type': 'password'}, write_only=True)

    class Meta:
        fields = ['password', 'password2']

    def validate(self, attrs):
        try:
            password = attrs.get('password')
            password2 = attrs.get('password2')
            uid = self.context.get('uid')
            token = self.context.get('token')
            if password != password2:
                raise serializers.ValidationError(
                    "Password and Confirm Password doesn't match")
            id = smart_str(urlsafe_base64_decode(uid))
            user = User.objects.get(id=id)
            if not PasswordResetTokenGenerator().check_token(user, token):
                raise serializers.ValidationError(
                    'The reset password link is expired! Please try again with Forgot Password.')
            user.set_password(password)
            user.save()
            return attrs
        except DjangoUnicodeDecodeError as identifier:
            PasswordResetTokenGenerator().check_token(user, token)
            raise serializers.ValidationError(
                'The reset password link is expired! Please try again with Forgot Password.')


class CheckTokenResetPasswordSerializer(serializers.Serializer):
    def validate(self, attrs):
        uid = self.context.get('uid')
        token = self.context.get('token')
        id = smart_str(urlsafe_base64_decode(uid))
        user = User.objects.get(id=id)
        if not PasswordResetTokenGenerator().check_token(user, token):
            raise serializers.ValidationError('token_invalid')
        else:
            return attrs


class GroupSerializer(serializers.ModelSerializer):
    class Meta:
        model = Group
        fields = '__all__'


class UserDetailsSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'first_name', 'last_name')


class NotificationSerializer(serializers.ModelSerializer):
    receiver = UserDetailsSerializer()
    sender = UserDetailsSerializer()
    recipe = RecipeSerializer()

    class Meta:
        model = Notification
        fields = '__all__'


class SaveNotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = '__all__'


class UserGroupListSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ['id', 'first_name', 'last_name', 'email']


class UserPermissionsSerializer(serializers.Serializer):
    permissions = serializers.DictField()


class UserActivitySerializer(serializers.ModelSerializer):
    user = UserDetailsSerializer()

    class Meta:
        model = UserAccess
        fields = '__all__'


class TokenUsageHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = TokenUsageHistory()
        fields = '__all__'


class TokenUsageStatsSerializer(serializers.Serializer):
    total_tokens = serializers.IntegerField()
    total_cost = serializers.DecimalField(max_digits=20, decimal_places=18)
    execution_count = serializers.IntegerField()


class CredentialsSerializer(serializers.ModelSerializer):
    """
    Serializer for the Credentials model to handle API credential management
    """
    class Meta:
        model = Credentials
        fields = [
            'id', 'user', 'name', 'provider', 'api_key', 'api_version',
            'base_url', 'organization_id', 'project_id', 'region',
            'config_data', 'is_active', 'description', 'created_at', 'updated_at', "model_name",
        ]
        extra_kwargs = {
            'api_key': {'write_only': True},  # Don't return API key in responses
            'created_at': {'read_only': True},
            'updated_at': {'read_only': True},
        }

    def validate(self, data):
        """
        Validate the unique constraint for user and name
        """
        # Check for unique user-name pair on creation
        if self.instance is None:  # Creating new credential
            user = data.get('user')
            name = data.get('name')
            if Credentials.objects.filter(user=user, name=name).exists():
                raise serializers.ValidationError(
                    {"name": "A credential with this name already exists for this user"}
                )

        # For updates, the model's unique_together constraint will handle this
        return data

    def validate_api_key(self, value):
        """
        Validate the API key is not empty
        """
        if not value or value.strip() == '':
            raise serializers.ValidationError("API key cannot be empty")
        return value
