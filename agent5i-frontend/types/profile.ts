export type ProfileData = {
    recipe_count: number;
    recipe_data: Array<{
        recipe_id: number;
        recipe_name: string;
        tokens_used: number;
        execution_count: number;
        failed_count: number;
        completion_count: number;
        avg_recipe_execution_time: number;
    }>;
    all_recipe: {
        total_recipes: number;
        total_executions: number;
        total_passed: number;
        total_failed: number;
        total_tokens: number;
    };
};

export type User_Token = {
    user_token_usage_history: Array<{
        id: number;
        tokens_used: number;
        reset_time: string; // ISO 8601 format
        user: number;
    }>;
    user_access_data: Array<{
        id: number;
        user: {
            id: number;
            username: string;
            email: string;
            first_name: string;
            last_name: string;
        };
        max_executions: number;
        max_tokens: number;
        executions_used: number;
        tokens_used: number;
    }>;
};


export interface user {
    id: number;
    username: string;
    email: string;
    first_name: string;
    last_name: string;
    is_staff: boolean;
    is_active: boolean;
    date_joined: string; 
  }
  