"""
Connector class for databases. 
"""

import re
import time
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import SQLAlchemyError

from hub.utils.logging_handler import Logger

class SQLDataBase:
    """
    Class to connect to a SQL database.
    """

    def __init__(self, config):
        self.config = config
        self.engine, self.conn = self.get_db_connection()

    def get_db_connection(self, ):
        """
        Connect to the database.
        """
        url_object = URL.create(
            "postgresql+psycopg2",
            username=self.config["user"],
            password=self.config["password"],
            host=self.config["host"],
            port=self.config["port"],
            database=self.config["database"]
        )
        engine = create_engine(url_object, connect_args={"options": "-c search_path={}".format(self.config["schema"])})
        conn = engine.connect() # Establish a connection

        Logger.info("successfully Establish a database connection!")

        return engine, conn
    
    @property
    def dialect(self):
        """
        Return string representation of dialect to use.
        """
        return self.conn.dialect.name
 
    def reconnect(self, retry_limit=5):
        counter = 0
        while counter < retry_limit:
            self.conn = self.engine.connect()
            Logger.info("Reconnecting database....")
            #_, self.conn = self.get_db_connection()
            if self.is_conn_closed() == False:
                break
            time.sleep(180) # retry after 3 mins
            counter += 1
    
    def disconnect(self, ):
        self.conn.close()
    
    def is_conn_closed(self, ):
        if self.conn.closed == 1:
            return True
        else:
            return False

    def validate_sql_query(self, query: str):
        """
        Validates that an SQL query is a SELECT statement and does not contain DML or DDL operations.
        
        Args:
        query (str): The SQL query string to be validated.
        
        Returns:
        bool: True if the query is a valid SELECT statement, False otherwise.
        """

        # Patterns to detect any DML/DDL statements
        dml_ddl_patterns = [
            re.compile(r"\bINSERT\b", re.IGNORECASE),
            re.compile(r"\bUPDATE\b", re.IGNORECASE),
            re.compile(r"\bDELETE\b", re.IGNORECASE),
            re.compile(r"\bDROP\b", re.IGNORECASE),
            re.compile(r"\bALTER\b", re.IGNORECASE),
            re.compile(r"\bCREATE\b", re.IGNORECASE),
            re.compile(r"\bTRUNCATE\b", re.IGNORECASE),
            re.compile(r"\bMODIFY\b", re.IGNORECASE)
        ]

        # Check if the query matches the SELECT pattern
        if not query.strip().lower().startswith("select"):
            return False

        # Check if any DML/DDL pattern is found in the query
        for pattern in dml_ddl_patterns:
            if pattern.search(query):
                return False
        return True

    def execute_sql(self, sql_query):
        """
        Function to execute the SQL query.

        Args:
        sql_query (str): The SQL query string to be executed.

        Returns:
        Dataframe: The dataframe returned by the sql query.
        """
        try:
            sql_query = sql_query.replace("%", "%%") #fix for bug in pandas
            sql_query = sql_query.replace(" like ", """ collate "default" like """)
            sql_query = sql_query.replace(" ilike ", """ collate "default" ilike """)
            if not self.validate_sql_query(sql_query):
                return f"Error: Only select statement is allowed and without any DML/DDL keywords."
            data = pd.read_sql_query(
                sql_query,
                self.conn)

            return data
        except SQLAlchemyError as e:
            """Format the error message"""
            return f"Error: {e}"
    
    def execute_sql_cursor(self, sql_query: str, fetch: str = "all") -> str:
        """
        Execute a SQL command and return a string representing the results.
        If the statement returns rows, a string of the results is returned.
        If the statement returns no rows, an empty string is returned.
        """
        with self.engine.begin() as connection:
            _schema = self.config["schema"]
            if _schema is not None:
                connection.exec_driver_sql(f"SET search_path TO {_schema}")
            if not self.validate_sql_query(sql_query):
                return f"Error: Only select statement is allowed and without any DML/DDL keywords."
            cursor = connection.execute(text(sql_query))
            if cursor.returns_rows:
                if fetch == "all":
                    result = cursor.fetchall()
                elif fetch == "one":
                    result = cursor.fetchone()[0]
                else:
                    raise ValueError("Fetch parameter must be either 'one' or 'all'")
                return str(result)
        return ""