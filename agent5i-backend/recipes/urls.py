from django.urls import path
from .views import *

urlpatterns = [
    path("", RecipeView.as_view(), name="recipes"),
    path("schedule", RecipeScheduler.as_view(), name="schedule"),
    path("execute", ExecuteRecipe.as_view(), name="execute-recipe"),
    path("execute/workflow", ExecuteWorkflow.as_view(), name="execute-workflow"),
    path('history/search/', ExecutionHistorySearchView.as_view(), name='history-search'),
    path('history/<int:recipe_id>/', RecipeHistoryList.as_view(), name='history'),
    path('stepwise_op/', StepwiseOpView.as_view(), name='stepwise_op'),
    path('test', TestAPI.as_view(), name='test'),
    path('prefect-db', PrefectDatabaseBrowser.as_view(), name='prefect-db-browser'),
    path('prefect-db/', PrefectDatabaseBrowser.as_view(), name='prefect-db-browser-slash'),
    path('prefect-db/tables/', PrefectDatabaseTables.as_view(), name='prefect-db-tables'),
    path('prefect-db/table-data/', PrefectDatabaseTableData.as_view(), name='prefect-db-table-data'),
    path('prefect-db/query/', PrefectDatabaseQuery.as_view(), name='prefect-db-query'),
    path('webhook/prefect-failure/', PrefectFailureWebhook.as_view(), name='prefect-failure-webhook'),
    path('webhook/<str:action>/', view=webhook, name='webhook'),
]
