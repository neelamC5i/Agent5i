from django.contrib import admin
from .models import Category, Agent, CustomAgent, CustomSupervisorAgent, CustomSequentialAgent, AllowedAgents


class AgentAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'description', 'category', 'input_params', 'output_params')
    list_filter = ('category',)


class CustomSupervisorAgentAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'description', 'status', 'created_by', 'created_on', 'is_deleted')
    list_filter = ('status', 'is_deleted', 'created_on')
    search_fields = ('name', 'description')
    readonly_fields = ('created_on',)


class CustomSequentialAgentAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'description', 'status', 'created_by', 'created_on', 'is_deleted')
    list_filter = ('status', 'is_deleted', 'created_on')
    search_fields = ('name', 'description')
    readonly_fields = ('created_on',)


admin.site.register(Category)
admin.site.register(Agent, AgentAdmin)
admin.site.register(CustomAgent)
admin.site.register(CustomSupervisorAgent, CustomSupervisorAgentAdmin)
admin.site.register(CustomSequentialAgent, CustomSequentialAgentAdmin)
admin.site.register(AllowedAgents)
