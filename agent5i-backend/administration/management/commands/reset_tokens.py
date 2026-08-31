from django.core.management.base import BaseCommand
from administration.models import UserAccess, TokenUsageHistory
from django.contrib.auth.models import User


class Command(BaseCommand):
    help = 'Reset tokens used for each user back to 0 and log the action in TokenUsageHistory'

    def handle(self, *args, **kwargs):
        users = UserAccess.objects.all()
        for user_access in users:
            # Log the current token usage
            TokenUsageHistory.objects.create(
                user=user_access.user,
                tokens_used=user_access.tokens_used
            )
            # Reset the tokens used
            user_access.tokens_used = 0
            user_access.executions_used = 0
            user_access.save()

        self.stdout.write(self.style.SUCCESS('Successfully reset tokens used for all users and logged the action.'))
