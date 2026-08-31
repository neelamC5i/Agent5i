from django.contrib import admin
from .models import Folder, Recipe, ExecutionHistory, ExecutionInterrupt


class FolderAdmin(admin.ModelAdmin):
    list_display = ('name', 'description', 'created_on', 'created_by')
    search_fields = ('name', 'description')
    list_filter = ('created_on', 'created_by')


class RecipeAdmin(admin.ModelAdmin):
    list_display = ('name', 'description', 'author', 'created_on', 'is_deleted', 'environment', 'folder', 'modified_on')
    search_fields = ('name', 'description', 'author__username')
    list_filter = ('created_on', 'is_deleted', 'environment', 'folder')


class ExecutionHistoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'recipe', 'status', 'executed_at', 'completed_at', 'tokens_used')
    search_fields = ('recipe__name', 'status')
    list_filter = ('executed_at', 'completed_at', 'status')


class ExecutionInterruptAdmin(admin.ModelAdmin):
    list_display = ('id', 'get_recipe', 'exec_history', 'output', )
    search_fields = ('id',)

    def get_recipe(self, obj):
        return obj.exec_history.recipe
    get_recipe.short_description = 'Recipe'


admin.site.register(Folder, FolderAdmin)
admin.site.register(Recipe, RecipeAdmin)
admin.site.register(ExecutionHistory, ExecutionHistoryAdmin)
admin.site.register(ExecutionInterrupt, ExecutionInterruptAdmin)
