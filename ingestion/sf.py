"""Snowflake connection helper: every ingestion script imports connect() from here."""
import os
from dotenv import load_dotenv
import snowflake.connector

load_dotenv()  # read settings from .env into environment variables


def connect():
    """Open a Snowflake connection as the service user, using the key pair."""
    return snowflake.connector.connect(
        account=os.environ["SNOWFLAKE_ACCOUNT"],
        user=os.environ["SNOWFLAKE_USER"],
        authenticator="SNOWFLAKE_JWT",          # key-pair login, no password
        private_key_file=os.environ["SNOWFLAKE_PRIVATE_KEY_PATH"],
        role=os.environ["SNOWFLAKE_ROLE"],
        warehouse=os.environ["SNOWFLAKE_WAREHOUSE"],
        database=os.environ["SNOWFLAKE_DATABASE"],
        schema="RAW",
    )


def main():
    with connect() as conn:
        cur = conn.cursor()
        cur.execute("SELECT CURRENT_USER(), CURRENT_ROLE()")
        print(cur.fetchone())


if __name__ == "__main__":
    main()
