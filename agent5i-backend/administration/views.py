from django.contrib.auth.models import Group, Permission
from django.core.mail import send_mail
from django.db.models import Sum, Count, Prefetch
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.template.loader import get_template
from django.utils.encoding import force_bytes, force_str, smart_str
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode

from rest_framework.views import APIView
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from config.settings import BACKEND_HOST, ADMIN_EMAIL, DEVELOPER_IDS, FRONTEND_HOST
from .models import (
    UserAccess,
    User,
    Notification,
    TokenUsageHistory,
    TokenUsage,
    PlannerUser,
    ConcurrencyPermission,
)
from .renderers import UserRenderer
from .serializers import *
from .token import account_activation_token
from recipes.models import Recipe, ExecutionHistory

from azure.identity import DefaultAzureCredential
from openai import AzureOpenAI


class RegisterApi(APIView):

    def post(self, request):
        data = request.data
        email = data.get('email')
        if User.objects.filter(email=email).exists():
            u = User.objects.get(email=email)
            if u.is_active == False:
                u.delete()
            else:
                return Response({'error': 'This Email already exists.'}, status=status.HTTP_400_BAD_REQUEST)
        serializer = CustomUserSerializer(data=request.data)
        if serializer.is_valid(raise_exception=True):
            allowed_domains = ["c5i.ai", "analytic-edge.com", "datavid.com"]
            email_domain = request.data["email"].split('@')[1]
            if email_domain not in allowed_domains:
               return Response({'error': 'Only C5i, analytic-edge, and datavid email addresses are allowed!'}, status=status.HTTP_400_BAD_REQUEST)
            user = serializer.save()
            group = Group.objects.get(name=data.get('group'))
            user.groups.add(group)
            UserAccess.objects.create(
                user=user,
                max_executions=100,
                max_tokens=100000,
                executions_used=0,
                tokens_used=0
            )
            message = f"https://{BACKEND_HOST}/api/administration/activate/{urlsafe_base64_encode(force_bytes(user.pk))}/{account_activation_token.make_token(user)}"
            data_mail = {
                "link": message,
                "user_name": user.first_name + " " + user.last_name
            }
            html_content = get_template("email_temp.html").render(data_mail)
            subject = "Agent5i User Verification"
            send_mail(subject, " Agent5i Activation Mail", ADMIN_EMAIL, [
                      user.email], fail_silently=False, html_message=html_content,)

            context = {'email': user.email}
            return Response({'message': 'Registration Success', ** context}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ActivateUserView(APIView):
    def get(self, request, uidb64, token, format=None):
        try:
            uid = force_str(urlsafe_base64_decode(uidb64))
            user = User.objects.get(pk=uid)
        except (TypeError, ValueError, OverflowError, User.DoesNotExist):
            return HttpResponse('Link has already expired')

        try:
            if user.is_active:
                return HttpResponse(f'Your account is already activated. Please login here: https://{FRONTEND_HOST}')

            if account_activation_token.check_token(user, token):
                user.is_active = True
                user.save(update_fields=['is_active'])
                return HttpResponse(f'Thank you for confirming your email. Please login here: https://{FRONTEND_HOST}')

            return HttpResponse(f'Activation link is expired or invalid. Please re-register on the portal: https://{FRONTEND_HOST}')

        except Exception as e:
            send_mail(
                "Agent5i exception error",
                e,
                ADMIN_EMAIL,
                DEVELOPER_IDS,
                fail_silently=False,
            )
            return HttpResponse('Oops! Something went wrong.')


class Groups(APIView):

    def get(self, request):
        try:
            all_groups = Group.objects.all()
            serializer = GroupSerializer(all_groups, many=True)
            return Response({"status": "success", "data": serializer.data}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"message": "Unsuccessful", "data": [], "errors": e}, status=status.HTTP_400_BAD_REQUEST)


class UserAccessAPI(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        serializer = UserAccessSerializer(data=request.data)
        if serializer.is_valid(raise_exception=True):
            userAccessData = serializer.save()
            return Response({'message': 'User Access Created Successfully', 'user_access_data': UserAccessSerializer(userAccessData, context=UserAccessSerializer).data}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def put(self, request, *args, **kwargs):
        try:
            UserAccess.objects.get(pk=self.kwargs['id'])
        except UserAccess.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)
        data = request.data
        up_data = UserAccess.objects.filter(
            id=self.kwargs['id']).update(**data)
        return Response({"status": "success", "data": up_data}, status=status.HTTP_200_OK)


class SendResetPasswordEmailView(APIView):
    renderer_classes = [UserRenderer]

    def post(self, request, format=None):
        serializer = SendResetPasswordEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response({'message': 'Password reset link has been sent. Please check your email.', "status": status.HTTP_200_OK}, status=status.HTTP_200_OK)


class UserPasswordResetView(APIView):
    renderer_classes = [UserRenderer]

    def post(self, request, format=None):
        uid = request.GET.get('uid')
        token = request.GET.get('token')
        serializer = UserPasswordResetSerializer(
            data=request.data, context={'uid': uid, 'token': token})
        serializer.is_valid(raise_exception=True)
        return Response({'message': 'Password Reset Successfully', "status": status.HTTP_200_OK}, status=status.HTTP_200_OK)


class UserPasswordResetTokenValidation(APIView):
    renderer_classes = [UserRenderer]

    def get(self, request, uid, token, format=None):
        try:
            id = smart_str(urlsafe_base64_decode(uid))
            if not User.objects.filter(id=id).exists():
                return Response({'token_status': 'Token Invalid', "status": status.HTTP_404_NOT_FOUND}, status=status.HTTP_404_NOT_FOUND)
        except Exception:
            return Response({'token_status': 'Token Invalid', "status": status.HTTP_404_NOT_FOUND}, status=status.HTTP_404_NOT_FOUND)

        serializer = CheckTokenResetPasswordSerializer(
            data=request.data, context={'uid': uid, 'token': token})
        if serializer.is_valid():
            return Response({'token_status': 'Token Valid', "status": status.HTTP_200_OK}, status=status.HTTP_200_OK)
        return Response({'token_status': 'Token Invalid', "status": status.HTTP_404_NOT_FOUND}, status=status.HTTP_404_NOT_FOUND)


class NotificationAPI(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        # user = request.GET.get('id')
        user = request.user
        notifications = Notification.objects.filter(
            receiver=user).order_by("-id")
        serializer = NotificationSerializer(notifications, many=True)
        return Response({"status": "success", "data": serializer.data},
                        status=status.HTTP_200_OK)

    def post(self, request, format=None):
        user = request.user
        request.data['sender'] = user.id
        serializer = SaveNotificationSerializer(data=request.data)
        if serializer.is_valid(raise_exception=True):
            notification = serializer.save()
            return Response({'message': 'Notification sent Successfully', 'data': SaveNotificationSerializer(notification, context=NotificationSerializer).data}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def put(self, request):
        id = request.GET.get('id')
        try:
            Notification.objects.get(pk=id)
        except Notification.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)
        data = request.data
        up_data = Notification.objects.filter(id=id).update(**data)
        if data.get("is_approved"):
            notification_data = Notification.objects.get(pk=id)
            execute_instance = notification_data.recipe
            execute_instance.pk = None
            execute_instance.author = Notification.objects.get(id=id).receiver
            new_name = f"clone {execute_instance.name}"
            recipe_name = new_name
            counter = 1
            while Recipe.objects.filter(name=recipe_name).exists():
                recipe_name = f"{new_name} {counter}"
                counter += 1
            execute_instance.name = recipe_name
            execute_instance.save()
        return Response({"status": "success", "data": up_data, "message": "Updated Successfully"}, status=status.HTTP_200_OK)


class UserGroupList(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            user = request.user
            group = user.groups.first()
            if not group:
                return Response(
                    {"status": "success", "data": []},
                    status=status.HTTP_200_OK,
                )
            user_list = User.objects.filter(
                groups=group, is_active=True
            ).only("id", "first_name", "last_name", "email")
            serializer = UserGroupListSerializer(user_list, many=True)
            return Response({"status": "success", "data": serializer.data}, status=status.HTTP_200_OK)
        except AssertionError as ae:
            return Response({"status": "error", "message": str(ae)}, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({serializer.errors}, status=status.HTTP_400_BAD_REQUEST)


class UserPermissionsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from collections import defaultdict
        from django.db.models import Q

        user = request.user

        all_permissions = (
            Permission.objects
            .filter(
                Q(user=user) | Q(group__user=user)
            )
            .select_related('content_type')
            .values_list('content_type__model', 'codename')
            .distinct()
        )

        permissions_dict = defaultdict(list)
        for model_name, codename in all_permissions:
            permissions_dict[model_name].append(codename)

        permissions_payload = dict(permissions_dict)
        permissions_payload["has_concurrency_permission"] = ConcurrencyPermission.objects.filter(
            user=user
        ).exists()

        serializer = UserPermissionsSerializer(
            {"permissions": permissions_payload})
        return Response(serializer.data)


class UserExecutionHistoryList(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            user = request.user
            # Prefetch execution history so the per-recipe loop hits no extra queries
            recipes = list(
                Recipe.objects
                .filter(author=user, is_deleted=False)
                .prefetch_related(
                    Prefetch(
                        'executionhistory_set',
                        queryset=ExecutionHistory.objects.only('executed_at', 'completed_at', 'status'),
                    )
                )
            )

            # Single aggregation query for token usage across all recipes
            recipe_ids = [r.id for r in recipes]
            token_by_recipe: dict = {}
            if recipe_ids:
                token_by_recipe = dict(
                    TokenUsage.objects
                    .filter(recipe_id__in=recipe_ids)
                    .values('recipe_id')
                    .annotate(total=Coalesce(Sum('token_count'), 0))
                    .values_list('recipe_id', 'total')
                )

            recipe_data = []
            for recipe in recipes:
                executions = list(recipe.executionhistory_set.all())
                exec_count = len(executions)
                execution_durations = []
                execution_statuses = []
                for execution in executions:
                    executed_at = execution.executed_at
                    completed_at = execution.completed_at
                    if executed_at and completed_at:
                        execution_durations.append((completed_at - executed_at).total_seconds())
                    else:
                        execution_durations.append(0)
                    execution_statuses.append('Completed' if execution.status == 'Completed' else 'failed')

                recipe_data.append({
                    "recipe_id": recipe.id,
                    "recipe_name": recipe.name,
                    "execution_count": exec_count,
                    "avg_recipe_execution_time": round(sum(execution_durations) / exec_count, 2) if exec_count > 0 else 0,
                    "failed_count": execution_statuses.count('failed'),
                    "completion_count": execution_statuses.count('Completed'),
                    "tokens_used": token_by_recipe.get(recipe.id, 0),
                })

            data = {
                "recipe_count": len(recipe_data),
                "recipe_data": recipe_data,
                "all_recipe": {
                    "total_recipes": len(recipe_data),
                    "total_executions": sum(r["execution_count"] for r in recipe_data),
                    "total_passed": sum(r["completion_count"] for r in recipe_data),
                    "total_failed": sum(r["failed_count"] for r in recipe_data),
                    "total_tokens": sum(r["tokens_used"] for r in recipe_data),
                },
            }
            return Response({"status": "success", "data": data}, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({"status": "error", "message": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class UserAccessActivityAPI(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            user_data = request.user
            user_access_data = UserAccess.objects.filter(user=user_data.id)
            serializer = UserActivitySerializer(user_access_data, many=True)
            user_history_access = TokenUsageHistory.objects.filter(
                user=user_data.id)
            serializer_user_history = TokenUsageHistorySerializer(
                user_history_access, many=True)
            data = {}
            data['user_token_usage_history'] = serializer_user_history.data
            data['user_access_data'] = serializer.data
            return Response({"status": "success", "data": data, "message": "Successfully Fetched"}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"status": "error", "message": str(e)}, status=status.HTTP_400_BAD_REQUEST)


class UserInfo(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            # Fetch user data
            from planner.services.chat_graph import resolve_user_domain

            user = request.user
            user_data = {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "is_staff": user.is_staff,
                "is_active": user.is_active,
                "date_joined": user.date_joined,
                # Planner domain derived from the user's group (authoritative).
                "domain": resolve_user_domain(user),
            }
            return Response(
                {"status": "success", "data": user_data,
                    "message": "Successfully Fetched"},
                status=status.HTTP_200_OK,
            )
        except Exception as e:
            return Response(
                {"status": "error", "message": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )


class TokenUsageStatsView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        try:
            recipe_id = request.data.get("recipe_id")
            execution_id = request.data.get("execution_id")
            agent_id = request.data.get("agent_id")
            user_id = request.data.get("user_id")

            if not any([recipe_id, execution_id, agent_id, user_id]):
                return Response(
                    {
                        "status": "error",
                        "message": "At least one filter (recipe_id, execution_id, agent_id, user_id) is required."
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            filters = {}
            if recipe_id:
                filters["recipe_id"] = recipe_id
            if execution_id:
                filters["execution_id"] = execution_id
            if agent_id:
                filters["agent_id"] = agent_id
            if user_id:
                filters["user_id"] = user_id

            data = TokenUsage.objects.filter(**filters).aggregate(
                total_tokens=Sum("token_count"),
                total_cost=Sum("cost"),
                execution_count=Count("execution", distinct=True)
            )

            # Ensure no None values in response
            response_data = {
                "total_tokens": data["total_tokens"] or 0,
                "total_cost": data["total_cost"] or 0,
                "execution_count": data["execution_count"] or 0,
            }

            return Response(
                {"status": "success", "data": response_data,
                    "message": "Successfully fetched"},
                status=status.HTTP_200_OK
            )

        except Exception as e:
            return Response(
                {"status": "error", "message": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )


class CredentialsAPI(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        """List all credentials for all users or get a specific credential by ID"""
        try:
            credential_id = request.GET.get('id')
            if credential_id:
                # Retrieve specific credential (accessible by all users)
                credential = Credentials.objects.get(id=credential_id)
                serializer = CredentialsSerializer(credential)
                return Response({"status": "success", "data": serializer.data}, status=status.HTTP_200_OK)
            else:
                credentials = list(Credentials.objects.filter(is_active=True))

                # Batch-load all restrictions and resolve access in Python to avoid
                # N per-credential DB queries from check_model_access.
                from administration.models import ModelAccessRestriction
                credential_names = {c.name for c in credentials if c.name}
                restrictions = {
                    r.model_id: r
                    for r in ModelAccessRestriction.objects
                    .filter(model_id__in=credential_names)
                    .prefetch_related('allowed_users', 'allowed_groups')
                }
                user_id = request.user.id
                user_group_ids = set(
                    Group.objects.filter(user=request.user).values_list('id', flat=True)
                )

                def _can_access(name: str) -> bool:
                    restriction = restrictions.get(name)
                    if restriction is None:
                        return True
                    if user_id in {u.id for u in restriction.allowed_users.all()}:
                        return True
                    return bool({g.id for g in restriction.allowed_groups.all()} & user_group_ids)

                filtered = [c for c in credentials if _can_access(c.name or "")]
                filtered.sort(key=lambda c: (c.name or "").lower())
                serializer = CredentialsSerializer(filtered, many=True)
                return Response({"status": "success", "data": serializer.data}, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({"status": "error", "message": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    def post(self, request):
        """Create a new credential for the authenticated user"""
        try:
            # Add the current user to the data
            request.data['user'] = request.user.id

            serializer = CredentialsSerializer(data=request.data)
            if serializer.is_valid(raise_exception=True):
                credential = serializer.save()
                return Response({
                    "status": "success",
                    "message": "Credential created successfully",
                    "data": CredentialsSerializer(credential).data
                }, status=status.HTTP_201_CREATED)

            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except Exception as e:
            return Response({"status": "error", "message": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    def put(self, request):
        """Update an existing credential"""
        try:
            credential_id = request.GET.get('id')
            if not credential_id:
                return Response({"status": "error", "message": "Credential ID is required"},
                                status=status.HTTP_400_BAD_REQUEST)

            # Ensure user can only update their own credentials
            credential = Credentials.objects.get(
                id=credential_id, user=request.user)

            # Don't allow changing the user
            if 'user' in request.data:
                del request.data['user']

            serializer = CredentialsSerializer(
                credential, data=request.data, partial=True)
            if serializer.is_valid(raise_exception=True):
                updated_credential = serializer.save()
                return Response({
                    "status": "success",
                    "message": "Credential updated successfully",
                    "data": CredentialsSerializer(updated_credential).data
                }, status=status.HTTP_200_OK)

            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
        except Credentials.DoesNotExist:
            return Response({"status": "error", "message": "Credential not found"},
                            status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({"status": "error", "message": str(e)},
                            status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request):
        """Delete a credential"""
        try:
            credential_id = request.GET.get('id')
            if not credential_id:
                return Response({"status": "error", "message": "Credential ID is required"},
                                status=status.HTTP_400_BAD_REQUEST)

            # Ensure user can only delete their own credentials
            credential = Credentials.objects.get(
                id=credential_id, user=request.user)
            credential.delete()

            return Response({
                "status": "success",
                "message": "Credential deleted successfully"
            }, status=status.HTTP_200_OK)

        except Credentials.DoesNotExist:
            return Response({"status": "error", "message": "Credential not found"},
                            status=status.HTTP_404_NOT_FOUND)
        except Exception as e:
            return Response({"status": "error", "message": str(e)},
                            status=status.HTTP_400_BAD_REQUEST)


class TestCredentials(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        """Test if the provided credentials are valid"""
        try:

            data = request.data

            def get_token():
                return DefaultAzureCredential().get_token("https://cognitiveservices.azure.com/.default").token

            client = AzureOpenAI(
                azure_endpoint=data["base_url"],
                azure_ad_token_provider=get_token,
                api_version=data["api_version"]
            )

            response = client.chat.completions.create(
                model=data["name"],
                messages=[
                    {"role": "user", "content": "Hello from a VM without a key!"}]
            )

            return Response({
                "message": response
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "message": str(e),
            }, status=status.HTTP_400_BAD_REQUEST)


class PlannerUserView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        username = request.user.username
        try:
            planner_user = PlannerUser.objects.get(username=username)
            return Response({
                "email": planner_user.email,
                "password": planner_user.password,
            }, status=status.HTTP_200_OK)
        except PlannerUser.DoesNotExist:
            return Response({
                "message": "User not found"
            }, status=status.HTTP_404_NOT_FOUND)
