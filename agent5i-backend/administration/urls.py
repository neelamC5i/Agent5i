from django.conf import settings
from django.conf.urls.static import static
from django.urls import path
from rest_framework_simplejwt import views as jwt_views
from .views import *


urlpatterns = [
    path('login', jwt_views.TokenObtainPairView.as_view(), name='login'),
    path('token/refresh', jwt_views.TokenRefreshView.as_view(), name='token_refresh'),
    path('register', RegisterApi.as_view()),
    path('saveuseraccess', UserAccessAPI.as_view()),
    path('updateuseraccess/<int:id>', UserAccessAPI.as_view()),
    path('activate/<str:uidb64>/<str:token>',
         ActivateUserView.as_view(), name='activate'),
    path('sendresetpasswordemail', SendResetPasswordEmailView.as_view(),
         name='send-reset-password-email'),
    path('resetpassword', UserPasswordResetView.as_view(), name='reset-password'),
    path('check_token_resetpassword/<uid>/<token>',
         UserPasswordResetTokenValidation.as_view(), name='check-token-reset-password'),
    path('allgroups', Groups.as_view(), name='all_groups'),
    path('notification', NotificationAPI.as_view(), name='notifications'),
    path('user_grouplist', UserGroupList.as_view(),
         name="user_sharing_group_list"),
    path('user/permissions', UserPermissionsView.as_view(),
         name='user-permissions'),
    path('user_recipe_execution', UserExecutionHistoryList.as_view(),
         name="user-recipe-execution"),
    path('user_access', UserAccessActivityAPI.as_view(),
         name='user-access-activity'),
    path('user_data', UserInfo.as_view(), name="user-info"),
    path("tokenusage", TokenUsageStatsView.as_view(), name="token_usage_stats"),
    path("credential", CredentialsAPI.as_view(), name="credential_management"),
    path("test_credential", TestCredentials.as_view(), name="test_credentials"),
    path("planner_user", PlannerUserView.as_view(), name="planner_user"),

]
