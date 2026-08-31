from django.core.management.base import BaseCommand
from django.db import connections
from agents.models import Agent, Tool, CustomAgent, AgentTool
import logging
import sys

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Clone data from dev to prod database for Agent, Tool, CustomAgent and AgentTool tables'

    def add_arguments(self, parser):
        parser.add_argument('--dev-db', type=str, default='default', help='Dev database alias')
        parser.add_argument('--prod-db', type=str, default='production', help='Prod database alias')
        parser.add_argument('--dry-run', action='store_true', help='Perform a dry run without making changes')

    def handle(self, *args, **options):
        dev_db = options['dev_db']
        prod_db = options['prod_db']
        dry_run = options['dry_run']

        # Setup logging
        handler = logging.StreamHandler(sys.stdout)
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)

        if dry_run:
            logger.info("Running in dry-run mode - no changes will be made")

        # Validate database connections
        if dev_db not in connections.databases:
            logger.error(f"Dev database '{dev_db}' does not exist in settings")
            return

        if prod_db not in connections.databases:
            logger.error(f"Prod database '{prod_db}' does not exist in settings")
            return

        self.clone_agents(dev_db, prod_db, dry_run)
        self.clone_tools(dev_db, prod_db, dry_run)
        self.clone_custom_agents(dev_db, prod_db, dry_run)
        self.clone_agent_tools(dev_db, prod_db, dry_run)

    def clone_agents(self, dev_db, prod_db, dry_run):
        logger.info("Starting Agent migration...")

        # Get agents from dev database
        with connections[dev_db].cursor() as cursor:
            cursor.execute("SELECT id, name, description, category_id, input_params, output_params FROM agents_agent")
            agents = cursor.fetchall()

        logger.info(f"Found {len(agents)} agents to migrate")

        # Insert into prod database
        if not dry_run:
            with connections[prod_db].cursor() as cursor:
                for agent in agents:
                    id, name, description, category_id, input_params, output_params = agent

                    # Check if agent already exists in prod
                    cursor.execute("SELECT id FROM agents_agent WHERE id = %s", [id])
                    existing = cursor.fetchone()

                    if existing:
                        # Update existing agent
                        cursor.execute("""
                            UPDATE agents_agent 
                            SET name = %s, description = %s, category_id = %s, 
                                input_params = %s, output_params = %s
                            WHERE id = %s
                        """, [name, description, category_id, input_params, output_params, id])
                        logger.info(f"Updated agent: {name} (ID: {id})")
                    else:
                        # Insert new agent
                        cursor.execute("""
                            INSERT INTO agents_agent 
                            (id, name, description, category_id, input_params, output_params)
                            VALUES (%s, %s, %s, %s, %s, %s)
                        """, [id, name, description, category_id, input_params, output_params])
                        logger.info(f"Created agent: {name} (ID: {id})")

        logger.info("Agent migration completed")

    def clone_tools(self, dev_db, prod_db, dry_run):
        logger.info("Starting Tool migration...")

        # Get tools from dev database
        with connections[dev_db].cursor() as cursor:
            cursor.execute("SELECT id, name, description, input_params, output_params FROM agents_tool")
            tools = cursor.fetchall()

        logger.info(f"Found {len(tools)} tools to migrate")

        # Insert into prod database
        if not dry_run:
            with connections[prod_db].cursor() as cursor:
                for tool in tools:
                    id, name, description, input_params, output_params = tool

                    # Default values for new fields
                    custom_built = False
                    created_by_id = None
                    created_on = None
                    is_deleted = False
                    status = 'inactive'

                    # Check if tool already exists in prod
                    cursor.execute("SELECT id FROM agents_tool WHERE id = %s", [id])
                    existing = cursor.fetchone()

                    if existing:
                        # Update existing tool
                        cursor.execute("""
                            UPDATE agents_tool 
                            SET name = %s, description = %s, input_params = %s, output_params = %s,
                                custom_built = %s, created_by_id = %s, created_on = %s, 
                                is_deleted = %s, status = %s
                            WHERE id = %s
                        """, [name, description, input_params, output_params, 
                              custom_built, created_by_id, created_on, is_deleted, status, id])
                        logger.info(f"Updated tool: {name} (ID: {id})")
                    else:
                        # Insert new tool with default values for new fields
                        cursor.execute("""
                            INSERT INTO agents_tool 
                            (id, name, description, input_params, output_params,
                             custom_built, created_by_id, created_on, is_deleted, status)
                            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        """, [id, name, description, input_params, output_params,
                              custom_built, created_by_id, created_on, is_deleted, status])
                        logger.info(f"Created tool: {name} (ID: {id})")

        logger.info("Tool migration completed")

    def clone_custom_agents(self, dev_db, prod_db, dry_run):
        logger.info("Starting CustomAgent migration...")

        # Get custom agents from dev database
        with connections[dev_db].cursor() as cursor:
            cursor.execute("""
                SELECT id, name, description, system_prompt, input_params, output_params, 
                       rules, tools, created_by_id, created_on, is_deleted 
                FROM agents_customagent
            """)
            custom_agents = cursor.fetchall()

        logger.info(f"Found {len(custom_agents)} custom agents to migrate")

        # Insert into prod database
        if not dry_run:
            with connections[prod_db].cursor() as cursor:
                # First, check if default user exists
                cursor.execute("SELECT id FROM auth_user WHERE id = 1")
                if not cursor.fetchone():
                    logger.error("Default user (ID=1) not found in target database. Cannot continue with CustomAgent migration.")
                    return

                for agent in custom_agents:
                    id, name, description, system_prompt, input_params, output_params, rules, tools, created_by_id, created_on, is_deleted = agent

                    # Check if the user exists in the prod database
                    # cursor.execute("SELECT id FROM auth_user WHERE id = %s", [created_by_id])
                    # user_exists = cursor.fetchone()

                    # Always use default user_id=1 if the original user doesn't exist
                    # if not user_exists:
                    logger.warning(f"User with ID {created_by_id} does not exist in target database. Using default user_id=1 instead.")
                    created_by_id = 1

                    # Check if custom agent already exists in prod
                    cursor.execute("SELECT id FROM agents_customagent WHERE id = %s", [id])
                    existing = cursor.fetchone()

                    try:
                        if existing:
                            # Update existing custom agent
                            cursor.execute("""
                                UPDATE agents_customagent 
                                SET name = %s, description = %s, system_prompt = %s, 
                                    input_params = %s, output_params = %s, rules = %s,
                                    tools = %s, created_by_id = %s, created_on = %s, is_deleted = %s
                                WHERE id = %s
                            """, [name, description, system_prompt, input_params, output_params,
                                  rules, tools, created_by_id, created_on, is_deleted, id])
                            logger.info(f"Updated custom agent: {name} (ID: {id})")
                        else:
                            # Insert new custom agent
                            cursor.execute("""
                                INSERT INTO agents_customagent 
                                (id, name, description, system_prompt, input_params, output_params, 
                                 rules, tools, created_by_id, created_on, is_deleted)
                                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                            """, [id, name, description, system_prompt, input_params, output_params,
                                  rules, tools, created_by_id, created_on, is_deleted])
                            logger.info(f"Created custom agent: {name} (ID: {id})")
                    except Exception as e:
                        logger.error(f"Error processing agent {name} (ID: {id}): {str(e)}")
                        logger.error(f"Using user ID: {created_by_id}")
                        # Continue with next agent instead of failing the entire migration
                        continue

        logger.info("CustomAgent migration completed")

    def clone_agent_tools(self, dev_db, prod_db, dry_run):
        logger.info("Starting AgentTool migration...")

        # Get agent tools from dev database
        with connections[dev_db].cursor() as cursor:
            cursor.execute("SELECT id, name FROM agents_agenttool")
            agent_tools = cursor.fetchall()

        logger.info(f"Found {len(agent_tools)} agent tools to migrate")

        # Insert into prod database
        if not dry_run:
            with connections[prod_db].cursor() as cursor:
                for tool in agent_tools:
                    id, name = tool

                    # Check if agent tool already exists in prod
                    cursor.execute("SELECT id FROM agents_agenttool WHERE id = %s", [id])
                    existing = cursor.fetchone()

                    if existing:
                        # Update existing agent tool
                        cursor.execute("""
                            UPDATE agents_agenttool 
                            SET name = %s
                            WHERE id = %s
                        """, [name, id])
                        logger.info(f"Updated agent tool: {name} (ID: {id})")
                    else:
                        # Insert new agent tool
                        cursor.execute("""
                            INSERT INTO agents_agenttool 
                            (id, name)
                            VALUES (%s, %s)
                        """, [id, name])
                        logger.info(f"Created agent tool: {name} (ID: {id})")

        logger.info("AgentTool migration completed")
