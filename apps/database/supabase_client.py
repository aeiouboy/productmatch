"""
Supabase Client Module
Provides interface for interacting with Supabase database.
Handles CRUD operations, connection pooling, and error handling.
"""

import logging
import time
from typing import List, Dict, Optional, Any
from supabase import create_client, Client
from .database_config import DatabaseConfig

# Set up logging
logging.basicConfig(
    level=getattr(logging, DatabaseConfig.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class SupabaseClient:
    """
    Wrapper class for Supabase client with connection pooling and error handling.
    """

    def __init__(self, use_service_role: bool = False):
        """
        Initialize Supabase client.

        Args:
            use_service_role: If True, use service role key for admin operations
        """
        self.config = DatabaseConfig
        self.config.validate()

        # Select appropriate API key
        if use_service_role:
            api_key = self.config.get_service_role_key()
            if not api_key:
                raise ValueError("Service role key not configured but use_service_role=True")
            logger.info("Initializing Supabase client with service role key")
        else:
            api_key = self.config.SUPABASE_ANON_KEY
            logger.info("Initializing Supabase client with anon key")

        # Create Supabase client
        self.client: Client = create_client(
            self.config.SUPABASE_URL,
            api_key
        )

        logger.info(f"Supabase client initialized: {self.config.SUPABASE_URL}")

    def _retry_operation(self, operation, *args, **kwargs) -> Any:
        """
        Execute operation with retry logic.

        Args:
            operation: Function to execute
            *args: Positional arguments for operation
            **kwargs: Keyword arguments for operation

        Returns:
            Result of operation

        Raises:
            Exception: If all retries fail
        """
        last_exception = None

        for attempt in range(self.config.DB_MAX_RETRIES):
            try:
                return operation(*args, **kwargs)
            except Exception as e:
                last_exception = e
                logger.warning(
                    f"Operation failed (attempt {attempt + 1}/{self.config.DB_MAX_RETRIES}): {e}"
                )
                if attempt < self.config.DB_MAX_RETRIES - 1:
                    time.sleep(self.config.DB_RETRY_DELAY * (attempt + 1))
                else:
                    logger.error(f"All retry attempts failed: {e}")
                    raise last_exception

    def insert_products(self, products: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Batch insert products with upsert logic (ON CONFLICT UPDATE).

        Args:
            products: List of product dictionaries to insert

        Returns:
            Dict with success status and inserted count

        Raises:
            Exception: If insertion fails after retries
        """
        if not products:
            logger.warning("No products to insert")
            return {"success": False, "count": 0, "error": "Empty product list"}

        def _insert():
            response = self.client.table("products").upsert(
                products,
                on_conflict="product_key"
            ).execute()
            return response

        try:
            logger.info(f"Inserting {len(products)} products...")

            # DEBUG: Log field presence for first product
            if products:
                first = products[0]
                has_img_emb = 'image_embedding' in first and first.get('image_embedding') is not None
                logger.debug(f"DEBUG: First product has image_embedding: {has_img_emb}")
                if has_img_emb:
                    img_emb = first.get('image_embedding')
                    logger.debug(f"DEBUG: Upsert payload image_embedding - Type: {type(img_emb)}, Len: {len(img_emb)}")

            response = self._retry_operation(_insert)
            logger.info(f"Successfully inserted {len(products)} products")
            return {
                "success": True,
                "count": len(products),
                "data": response.data
            }
        except Exception as e:
            logger.error(f"Failed to insert products: {e}")
            return {
                "success": False,
                "count": 0,
                "error": str(e)
            }

    def get_product(self, product_key: str) -> Optional[Dict[str, Any]]:
        """
        Fetch a single product by product_key.

        Args:
            product_key: Unique product identifier

        Returns:
            Product dictionary or None if not found
        """
        def _get():
            response = self.client.table("products").select("*").eq(
                "product_key", product_key
            ).execute()
            return response

        try:
            logger.debug(f"Fetching product: {product_key}")
            response = self._retry_operation(_get)

            if response.data and len(response.data) > 0:
                logger.debug(f"Found product: {product_key}")
                return response.data[0]
            else:
                logger.debug(f"Product not found: {product_key}")
                return None
        except Exception as e:
            logger.error(f"Failed to fetch product {product_key}: {e}")
            return None

    def update_product(self, product_key: str, data: Dict[str, Any]) -> bool:
        """
        Update a single product.

        Args:
            product_key: Product to update
            data: Dictionary of fields to update

        Returns:
            True if update succeeded, False otherwise
        """
        def _update():
            response = self.client.table("products").update(data).eq(
                "product_key", product_key
            ).execute()
            return response

        try:
            logger.info(f"Updating product: {product_key}")
            response = self._retry_operation(_update)

            if response.data:
                logger.info(f"Successfully updated product: {product_key}")
                return True
            else:
                logger.warning(f"No product updated: {product_key}")
                return False
        except Exception as e:
            logger.error(f"Failed to update product {product_key}: {e}")
            return False

    def search_products(
        self,
        filters: Optional[Dict[str, Any]] = None,
        limit: int = 100,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """
        Search products with optional filters.

        Args:
            filters: Dictionary of field: value pairs to filter by
            limit: Maximum number of results
            offset: Number of results to skip

        Returns:
            List of matching products
        """
        def _search():
            query = self.client.table("products").select("*")

            # Apply filters
            if filters:
                for field, value in filters.items():
                    query = query.eq(field, value)

            # Apply pagination
            query = query.limit(limit).offset(offset)

            return query.execute()

        try:
            logger.info(f"Searching products with filters: {filters}")
            response = self._retry_operation(_search)
            logger.info(f"Found {len(response.data)} products")
            return response.data
        except Exception as e:
            logger.error(f"Failed to search products: {e}")
            return []

    def get_product_count(self, retailer: Optional[str] = None) -> int:
        """
        Get total product count, optionally filtered by retailer.

        Args:
            retailer: Optional retailer to filter by

        Returns:
            Total product count
        """
        def _count():
            query = self.client.table("products").select("id", count="exact")

            if retailer:
                query = query.eq("retailer", retailer)

            return query.execute()

        try:
            response = self._retry_operation(_count)
            count = response.count if response.count is not None else 0
            logger.info(f"Product count: {count}" + (f" (retailer: {retailer})" if retailer else ""))
            return count
        except Exception as e:
            logger.error(f"Failed to get product count: {e}")
            return 0

    def get_retailers(self) -> List[str]:
        """
        Get list of unique retailers in the database.

        Returns:
            List of retailer names
        """
        def _get_retailers():
            response = self.client.table("products").select("retailer").execute()
            return response

        try:
            response = self._retry_operation(_get_retailers)
            retailers = list(set(item["retailer"] for item in response.data if item.get("retailer")))
            logger.info(f"Found {len(retailers)} retailers: {retailers}")
            return sorted(retailers)
        except Exception as e:
            logger.error(f"Failed to get retailers: {e}")
            return []

    def delete_all_products(self, confirm: bool = False) -> bool:
        """
        Delete all products from database (USE WITH CAUTION).

        Args:
            confirm: Must be True to execute deletion

        Returns:
            True if deletion succeeded, False otherwise
        """
        if not confirm:
            logger.warning("delete_all_products called without confirmation")
            return False

        def _delete():
            # Supabase requires a filter, so we delete where id is not null (all rows)
            response = self.client.table("products").delete().neq("id", "00000000-0000-0000-0000-000000000000").execute()
            return response

        try:
            logger.warning("Deleting ALL products from database")
            self._retry_operation(_delete)
            logger.warning("All products deleted")
            return True
        except Exception as e:
            logger.error(f"Failed to delete products: {e}")
            return False

    def test_connection(self) -> bool:
        """
        Test database connection.

        Returns:
            True if connection is successful, False otherwise
        """
        try:
            # Try to fetch one product
            response = self.client.table("products").select("id").limit(1).execute()
            logger.info("Database connection test successful")
            return True
        except Exception as e:
            logger.error(f"Database connection test failed: {e}")
            return False

    def get_statistics(self) -> Dict[str, Any]:
        """
        Get database statistics

        Returns:
            Dictionary with product statistics
        """
        try:
            # Try to use RPC function first (fastest)
            try:
                result = self.client.rpc('get_product_statistics').execute()
                if result.data and len(result.data) > 0:
                    return result.data[0]
            except:
                pass  # Fall back to direct query

            # Direct query fallback
            result = self.client.table('products').select('*', count='exact').execute()

            return {
                'total_products': result.count if hasattr(result, 'count') else len(result.data),
                'products_with_embeddings': 0,  # Would need separate query
                'products_with_image_embeddings': 0,  # Would need separate query
            }
        except Exception as e:
            logger.error(f"Error getting statistics: {e}")
            return {'total_products': 0}


# Example usage and testing
if __name__ == "__main__":
    # Test connection
    try:
        client = SupabaseClient()
        success = client.test_connection()

        if success:
            print("✓ Database connection successful")

            # Get statistics
            total_count = client.get_product_count()
            print(f"✓ Total products: {total_count}")

            retailers = client.get_retailers()
            print(f"✓ Retailers: {', '.join(retailers)}")

            # Get count per retailer
            for retailer in retailers:
                count = client.get_product_count(retailer)
                print(f"  - {retailer}: {count} products")
        else:
            print("✗ Database connection failed")

    except Exception as e:
        print(f"✗ Error: {e}")
