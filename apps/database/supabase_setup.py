#!/usr/bin/env python3
"""
Supabase Setup Script
Initialize Supabase database schema and indexes.
Verifies pgvector extension and table creation.
"""

import sys
import logging
import argparse
from pathlib import Path
import psycopg2
from .database_config import DatabaseConfig

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class SupabaseSetup:
    """
    Initialize Supabase database schema.
    """

    def __init__(self, connection_string: str = None):
        """
        Initialize setup with database connection.

        Args:
            connection_string: PostgreSQL connection string (optional)
        """
        self.config = DatabaseConfig

        # Build connection string if not provided
        if not connection_string:
            # Note: For Supabase, we need the pooler connection string
            # Format: postgresql://postgres:[password]@[host]:5432/postgres
            # This requires the database password which is not in our config
            logger.warning("No connection string provided. Using Supabase client instead.")
            self.connection_string = None
        else:
            self.connection_string = connection_string

    def execute_schema_file(self, schema_file: Path) -> bool:
        """
        Execute SQL schema file.

        Args:
            schema_file: Path to SQL schema file

        Returns:
            True if successful, False otherwise
        """
        if not schema_file.exists():
            logger.error(f"Schema file not found: {schema_file}")
            return False

        if not self.connection_string:
            logger.error("Cannot execute schema without database connection string")
            logger.info("Please execute the schema manually in Supabase SQL Editor:")
            logger.info(f"1. Go to Supabase Dashboard > SQL Editor")
            logger.info(f"2. Copy contents of: {schema_file}")
            logger.info(f"3. Run the SQL script")
            return False

        try:
            # Read schema file
            with open(schema_file, 'r', encoding='utf-8') as f:
                schema_sql = f.read()

            logger.info(f"Executing schema from: {schema_file}")

            # Connect and execute
            conn = psycopg2.connect(self.connection_string)
            cursor = conn.cursor()

            # Execute schema
            cursor.execute(schema_sql)
            conn.commit()

            cursor.close()
            conn.close()

            logger.info("✓ Schema executed successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to execute schema: {e}")
            return False

    def validate_schema(self) -> bool:
        """
        Validate that schema is properly set up.

        Returns:
            True if validation passes, False otherwise
        """
        if not self.connection_string:
            logger.warning("Cannot validate schema without connection string")
            logger.info("Please validate manually:")
            logger.info("1. Check that 'products' table exists")
            logger.info("2. Check that pgvector extension is enabled")
            logger.info("3. Check that indexes exist")
            return False

        try:
            conn = psycopg2.connect(self.connection_string)
            cursor = conn.cursor()

            # Check pgvector extension
            cursor.execute(
                "SELECT EXISTS(SELECT 1 FROM pg_extension WHERE extname = 'vector');"
            )
            has_vector = cursor.fetchone()[0]

            if not has_vector:
                logger.error("✗ pgvector extension not found")
                return False
            else:
                logger.info("✓ pgvector extension is enabled")

            # Check products table
            cursor.execute(
                """
                SELECT EXISTS (
                    SELECT FROM information_schema.tables
                    WHERE table_name = 'products'
                );
                """
            )
            has_table = cursor.fetchone()[0]

            if not has_table:
                logger.error("✗ products table not found")
                return False
            else:
                logger.info("✓ products table exists")

            # Check vector columns
            cursor.execute(
                """
                SELECT column_name
                FROM information_schema.columns
                WHERE table_name = 'products'
                AND column_name LIKE '%_embedding';
                """
            )
            embedding_columns = [row[0] for row in cursor.fetchall()]

            expected_columns = ['name_embedding', 'description_embedding', 'combined_embedding']
            for col in expected_columns:
                if col in embedding_columns:
                    logger.info(f"✓ Column exists: {col}")
                else:
                    logger.error(f"✗ Missing column: {col}")
                    return False

            # Check indexes
            cursor.execute(
                """
                SELECT indexname
                FROM pg_indexes
                WHERE tablename = 'products';
                """
            )
            indexes = [row[0] for row in cursor.fetchall()]

            logger.info(f"✓ Found {len(indexes)} indexes on products table")

            cursor.close()
            conn.close()

            logger.info("✓ Schema validation successful")
            return True

        except Exception as e:
            logger.error(f"Schema validation failed: {e}")
            return False

    def get_setup_instructions(self) -> str:
        """
        Get manual setup instructions.

        Returns:
            Setup instructions as string
        """
        schema_path = Path(__file__).parent / "supabase_schema.sql"

        instructions = f"""
=== Supabase Setup Instructions ===

1. Go to your Supabase project dashboard:
   {self.config.SUPABASE_URL.replace('.supabase.co', '.supabase.co/project/_')}

2. Navigate to: SQL Editor (left sidebar)

3. Click "New Query"

4. Copy the contents of this file:
   {schema_path}

5. Paste into the SQL Editor and click "Run"

6. Verify setup:
   - Check that 'products' table appears in Table Editor
   - Verify pgvector extension is enabled
   - Confirm vector indexes are created

7. Test connection:
   python3 apps/database/supabase_client.py

For more details, see:
apps/docs/SUPABASE_SETUP.md
"""
        return instructions


def main():
    """Main setup function."""
    parser = argparse.ArgumentParser(description="Setup Supabase database schema")
    parser.add_argument(
        "--connection-string",
        type=str,
        help="PostgreSQL connection string (optional)"
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        help="Validate existing schema"
    )
    parser.add_argument(
        "--instructions",
        action="store_true",
        help="Show manual setup instructions"
    )

    args = parser.parse_args()

    setup = SupabaseSetup(connection_string=args.connection_string)

    if args.instructions:
        print(setup.get_setup_instructions())
        return 0

    if args.validate:
        logger.info("Validating database schema...")
        success = setup.validate_schema()
        return 0 if success else 1

    # Execute schema
    schema_file = Path(__file__).parent / "supabase_schema.sql"

    if not schema_file.exists():
        logger.error(f"Schema file not found: {schema_file}")
        return 1

    logger.info("Setting up Supabase database...")

    if not args.connection_string:
        # Show instructions for manual setup
        print(setup.get_setup_instructions())
        return 0

    success = setup.execute_schema_file(schema_file)

    if success:
        logger.info("✓ Database setup complete")
        return 0
    else:
        logger.error("✗ Database setup failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
