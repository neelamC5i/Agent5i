import psycopg2
from psycopg2 import sql
from psycopg2.pool import SimpleConnectionPool
from datetime import datetime
import time
from hub.config import HLS_CI_URL_CONFIG

pool = None

def initialize_pool():
    global pool
    if pool is None:
        pool = SimpleConnectionPool(
            minconn = 1,
            maxconn = 20,
            host = HLS_CI_URL_CONFIG["host"],
            database = HLS_CI_URL_CONFIG["database"],
            user = HLS_CI_URL_CONFIG["user"],
            password = HLS_CI_URL_CONFIG["password"],
            port = 5432,
        )
        print("Connection pool created successfully.")
    else:
        print("Connection pool already exists.")
        print(pool)


def get_connection(max_retries = 5, retry_delay = 2):
    global pool
    for attempt in range(max_retries):
        try:
            return pool.getconn()
        except Exception as e:
            if pool is None:
                initialize_pool()
            if attempt == max_retries - 1:
                raise ValueError(f"Error getting connection from pool after {max_retries} attempts: {e}")
            time.sleep(retry_delay)

def release_connection(conn):
    try:
        pool.putconn(conn)
    except Exception as e:
        raise ValueError(f"Error releasing connection back to pool: {e}")

def log_pool_state():
    if pool is None:
        print("Pool closed, No pool available\n\n")
    else:
        print(f"Pool is available.\n\n")

def validate_connection(conn):
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT 1")
        return True
    except Exception:
        return False

def get_tables_names(conn):
    with conn.cursor() as cursor:
        query = sql.SQL("""
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public';
        """)
        cursor.execute(query)

        tables = cursor.fetchall()
        
        table_names = []
        for table in tables:
            table_names.append(table[0])
    return table_names

def fetch_blob_info(conn, date = None):
    with conn.cursor() as cursor:    
        if date is None:
            today = datetime.now()
            date = today.strftime("%Y-%m-%d")
        
        query = sql.SQL(f"""
            SELECT 
                a.id as article_id,
                a.uuid as article_uuid,
                a.source,
                a.title,
                a.category,
                a.published_date,
                a.article_date,
                a.article_url,
                a.scraping_date,
                a.scraping_time,
                a.status as article_status,
                a.created_at as article_created_at,
                a.updated_at as article_updated_at,
                array_agg(DISTINCT jsonb_build_object(
                    'attachment_id', att.id,
                    'attachment_uuid', att.uuid,
                    'attachment_url', att.attachment_url,
                    'attachment_status', att.status,
                    'attachment_created_at', att.created_at
                )) FILTER (WHERE att.id IS NOT NULL) as attachments,
                array_agg(DISTINCT jsonb_build_object(
                    'blob_id', b.id,
                    'blob_uuid', b.uuid,
                    'blob_url', b.blob_url,
                    'blob_status', b.status,
                    'blob_created_at', b.created_at
                )) FILTER (WHERE b.id IS NOT NULL) as blobs
            FROM articles a
            LEFT JOIN attachments att ON a.id = att.article_id
            LEFT JOIN blobs b ON a.id = b.article_id
            WHERE a.scraping_date = %s
            GROUP BY 
                a.id,
                a.uuid,
                a.source,
                a.title,
                a.category,
                a.published_date,
                a.article_date,
                a.article_url,
                a.scraping_date,
                a.scraping_time,
                a.status,
                a.created_at,
                a.updated_at
            ORDER BY a.scraping_time DESC;
        """)

        cursor.execute(query, (date, ))
        out = cursor.fetchall()
        
        relevant_info = [x for x in out if x[-1] is not None]
        return relevant_info


def close_pool():
    global pool
    if pool is not None:
        pool.closeall()
        pool = None
        print("Connection pool closed.")
    else:
        print("Connection pool is already closed.")



def get_column_names(conn, table_name):
    with conn.cursor() as cursor:
        table_names = get_tables_names(conn)
        if table_name not in table_names:
            print(f"Table : {table_name} not present in db.")
            return []
        
        sql_query = sql.SQL("""
            select column_name from information_schema.columns where table_name = %s order by ordinal_position
        """)

        cursor.execute(sql_query, (table_name, ))
        columns = [row[0] for row in cursor.fetchall()]
        return columns


def create_new_table_to_store(conn, table_name, sql_query = None, verbose = False):
    with conn.cursor() as cursor:
        if sql_query is None:
            sql_query = sql.SQL(f"""
            create table if not exists {table_name} (
                article_id TEXT,
                blob_id TEXT,
                blob_url TEXT,
                blob_uuid TEXT PRIMARY KEY,
                pdf_information TEXT,
                pdf_summary TEXT
            )
            """)
        else:
            sql_query = sql.SQL(sql_query)
        cursor.execute(sql_query)
        conn.commit()
        if verbose:
            print(f"Table {table_name} created.")
        return


def insert_into_table(conn, table_name, inputs, verbose = False):
    with conn.cursor() as cursor:
        try:
            table_names = get_tables_names(conn)
            if table_name not in table_names:
                raise ValueError(f"Table {table_name} does not exist.")
            
            blob_uuid = inputs.get("blob_uuid")
            if not blob_uuid:
                raise ValueError("blob_uuid is required for this insertion.")

            check_query = sql.SQL(f"""
                select 1 from {table_name} where blob_uuid = %s;
            """)
            cursor.execute(check_query, (blob_uuid,))
            result = cursor.fetchone()

            if result:
                if verbose:
                    print(f"blob_uuid '{blob_uuid}' already present.")
                return None

            columns = ', '.join(inputs.keys())
            placeholders = ', '.join(['%s'] * len(inputs))
            values = tuple(inputs.values())

            insert_query = sql.SQL(f"""
                INSERT INTO {table_name} ({columns})
                VALUES ({placeholders});
            """)

            cursor.execute(insert_query, values)
            conn.commit()
            
            if verbose:
                print(f"Data inserted into table '{table_name}' successfully.")

        except Exception as e:
            raise ValueError(f"Error inserting data into table '{table_name}': {e}")
    
def is_blob_id_present(conn, table_name, blob_uuid):
    with conn.cursor() as cursor:
        check_query = sql.SQL(f"""
            select 1 from {table_name} where blob_uuid = %s;
        """)
        cursor.execute(check_query, (blob_uuid,))
        result = cursor.fetchone()
        if result:
            return True
        return False

def delete_table(conn, table_name, verbose = False):
    try:
        with conn.cursor() as cursor:
            drop_table_query = sql.SQL(f"DROP TABLE IF EXISTS {table_name} CASCADE;")
            cursor.execute(drop_table_query)
            conn.commit()
            
            if verbose:
                print(f"Table '{table_name}' and all its content have been deleted successfully.")
        
    except Exception as e:
        raise ValueError(f"Error deleting table '{table_name}': {e}")

def num_data(conn, table_name, verbose = False):
    with conn.cursor() as cursor:
        cursor.execute(sql.SQL(f"select count(*) as cnt from {table_name}"))
        out = cursor.fetchall()[0][0]
        if verbose:
            print(f"Num of data : {out}")
        return out
